import hashlib
import json
import shutil
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from app.adapters.audio import SqliteAudioStore
from app.adapters.ffmpeg_audio import FfmpegAudioExtractor
from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.adapters.workspace import Workspace
from app.config import Settings
from app.domain.audio import AUDIO_EXTRACTION
from app.domain.jobs import Job, JobStatus
from app.domain.media import MediaError
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import text
from worker.audio_extraction import AudioExtractionHandler
from worker.runner import Worker

from backend.tests.contract.test_source_inspection import client, process, upload
from backend.tests.fixtures.media import generate_video

__all__ = ["client"]


@pytest.mark.parametrize("silence", [False, True])
def test_loudness_normalization_and_silent_audio_track(
    client: TestClient, app_settings: Settings, tmp_path: Path, silence: bool
) -> None:
    original = generate_video(tmp_path, silent_audio=silence, duration=3.2).read_bytes()
    source = upload(client, original)
    endpoint = f"/api/v1/sources/{source['id']}"
    client.post(endpoint + "/inspect")
    process(client, app_settings)
    client.post(endpoint + "/audio")
    job = run_audio(client, app_settings)
    assert client.get(f"/api/v1/jobs/{job}").json()["status"] == "completed"
    artifact = client.get(endpoint + "/audio").json()
    output = app_settings.data_dir / artifact["path"]
    if silence:
        with wave.open(str(output), "rb") as audio:
            assert not any(audio.readframes(audio.getnframes()))
    else:
        executable = shutil.which("ffmpeg")
        assert executable is not None
        measured = subprocess.run(
            [
                executable,
                "-nostdin",
                "-hide_banner",
                "-i",
                str(output),
                "-af",
                "loudnorm=I=-23:TP=-2:LRA=7:print_format=json",
                "-f",
                "null",
                "-",
            ],
            check=True,
            capture_output=True,
            timeout=15,
        )
        report = measured.stderr.decode()
        level, _ = json.JSONDecoder().raw_decode(report[report.rfind("{") :])
        assert float(level["input_i"]) == pytest.approx(-23, abs=1)
    assert (app_settings.data_dir / source["path"]).read_bytes() == original


@pytest.mark.parametrize("violation", ["cancel", "expired", "owner", "hash", "deleted"])
def test_publication_guard_cleans_generated_output(
    client: TestClient,
    app_settings: Settings,
    tmp_path: Path,
    monkeypatch: Any,
    violation: str,
) -> None:
    receipt = inspected(client, app_settings, tmp_path)
    jobs = SqliteJobStore(client.app.state.services.database)
    store = SqliteAudioStore(jobs)
    store.enqueue(receipt["id"])
    job = jobs.claim("worker_" + "b" * 32)
    assert job is not None
    jobs.transition(job.id, JobStatus.RUNNING, actor="worker", worker_id=job.worker_id)
    source = SqliteSourceInspectionStore(jobs).get_source(receipt["id"])
    publish = store.publish

    def raced(current: Job, artifact: Any) -> None:
        with jobs.engine.begin() as connection:
            updates = {
                "cancel": "UPDATE jobs SET cancel_requested=1 WHERE id=:id",
                "expired": "UPDATE jobs SET lease_expires_at=0 WHERE id=:id",
                "owner": "UPDATE jobs SET worker_id='other' WHERE id=:id",
            }
            if violation in updates:
                connection.execute(text(updates[violation]), {"id": job.id})
            elif violation == "hash":
                connection.execute(
                    text("UPDATE sources SET sha256=:sha WHERE id=:id"),
                    {"sha": "b" * 64, "id": source.id},
                )
            else:
                connection.execute(
                    text("UPDATE projects SET deleted_at=1 WHERE id=:id"),
                    {"id": source.project_id},
                )
        publish(current, artifact)

    monkeypatch.setattr(store, "publish", raced)
    with pytest.raises(MediaError):
        FfmpegAudioExtractor(Workspace(app_settings.data_dir), store, 15, 1, 0).extract(
            source, job, lambda: False
        )
    assert not list((app_settings.data_dir / "tmp").iterdir())
    assert not list(
        (app_settings.data_dir / f"projects/{source.project_id}/derived").iterdir()
    )
    with jobs.engine.connect() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM artifacts")).scalar_one() == 0
        )
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM job_events WHERE type='audio_ready'")
            ).scalar_one()
            == 0
        )
    assert (
        hashlib.sha256((app_settings.data_dir / source.path).read_bytes()).hexdigest()
        == source.sha256
    )


def test_audio_queue_admission_is_atomic_and_bounded(
    client: TestClient, app_settings: Settings, tmp_path: Path
) -> None:
    receipt = inspected(client, app_settings, tmp_path)
    jobs = SqliteJobStore(client.app.state.services.database, 1)
    store = SqliteAudioStore(jobs)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(store.enqueue, receipt["id"])
        second = pool.submit(store.enqueue, receipt["id"])
        assert first.result().id == second.result().id
    queued = first.result()
    jobs.transition(queued.id, JobStatus.CANCELLED, actor="user")
    jobs.enqueue(receipt["project_id"], "test_queue_bound")
    with pytest.raises(MediaError) as full:
        store.enqueue(receipt["id"])
    assert full.value.code == "QUEUE_FULL"


def inspected(
    client: TestClient, settings: Settings, tmp_path: Path, *, audio: bool = True
) -> dict[str, Any]:
    receipt = upload(client, generate_video(tmp_path, audio=audio).read_bytes())
    client.post(f"/api/v1/sources/{receipt['id']}/inspect")
    process(client, settings)
    return receipt


def run_audio(client: TestClient, settings: Settings, **options: Any) -> str:
    jobs = SqliteJobStore(client.app.state.services.database)
    worker = Worker(
        jobs,
        settings.data_dir / "audio-test.lock",
        handlers={
            AUDIO_EXTRACTION: AudioExtractionHandler(
                jobs,
                SqliteSourceInspectionStore(jobs),
                FfmpegAudioExtractor(
                    Workspace(settings.data_dir),
                    SqliteAudioStore(jobs),
                    options.get("timeout", 15),
                    1,
                    options.get("disk_floor", 0),
                ),
            )
        },
    )
    job = jobs.claim(worker.worker_id)
    assert job is not None
    worker._run_job(job)
    return job.id


def test_real_extraction_hash_wav_cache_restart_and_purge(
    client: TestClient, app_settings: Settings, tmp_path: Path, monkeypatch: Any
) -> None:
    source = inspected(client, app_settings, tmp_path)
    endpoint = f"/api/v1/sources/{source['id']}/audio"
    original = (app_settings.data_dir / source["path"]).read_bytes()
    assert client.get(endpoint).status_code == 404
    first = client.post(endpoint)
    assert first.status_code == 202, first.text
    assert client.post(endpoint).json()["job_id"] == first.json()["job_id"]
    job = run_audio(client, app_settings)
    assert client.get(f"/api/v1/jobs/{job}").json()["status"] == "completed"
    artifact = client.get(endpoint).json()
    output = app_settings.data_dir / artifact["path"]
    assert artifact["sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    assert artifact["size_bytes"] == output.stat().st_size
    with wave.open(str(output), "rb") as audio:
        assert (audio.getnchannels(), audio.getframerate(), audio.getsampwidth()) == (
            1,
            16000,
            2,
        )
        assert 6000 <= audio.getnframes() <= 7200
        assert any(audio.readframes(audio.getnframes()))
    assert not list((app_settings.data_dir / "tmp").iterdir())

    def forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("A valid cache hit must not invoke FFmpeg")

    monkeypatch.setattr(FfmpegAudioExtractor, "_run", forbidden)
    assert client.post(endpoint).status_code == 202
    second = run_audio(client, app_settings)
    assert second != job
    assert client.get(f"/api/v1/jobs/{second}").json()["status"] == "completed"
    assert client.get(endpoint).json() == artifact
    with client.app.state.services.database.connect() as connection:
        payload = connection.execute(
            text(
                "SELECT payload FROM job_events WHERE job_id=:id AND type='audio_ready'"
            ),
            {"id": second},
        ).scalar_one()
        assert json.loads(payload)["cache_hit"] is True
        assert (
            connection.execute(text("SELECT COUNT(*) FROM artifacts")).scalar_one() == 1
        )
    with TestClient(
        create_app(app_settings), base_url="http://127.0.0.1:8000"
    ) as restarted:
        assert restarted.get(endpoint).json() == artifact
    assert (app_settings.data_dir / source["path"]).read_bytes() == original
    project = f"/api/v1/projects/{source['project_id']}"
    assert client.delete(project).status_code == 204
    assert client.get(endpoint).status_code == 404
    assert (
        client.delete(
            project, params={"purge": True, "confirmation": source["project_id"]}
        ).status_code
        == 204
    )
    assert (
        output.exists()
        and (app_settings.data_dir / source["path"]).read_bytes() == original
    )
    with client.app.state.services.database.connect() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM artifacts")).scalar_one() == 0
        )
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()


@pytest.mark.parametrize(
    "damage", ["missing", "hash", "truncated", "profile", "metadata"]
)
def test_damaged_cache_is_regenerated(
    client: TestClient, app_settings: Settings, tmp_path: Path, damage: str
) -> None:
    source = inspected(client, app_settings, tmp_path)
    endpoint = f"/api/v1/sources/{source['id']}/audio"
    client.post(endpoint)
    run_audio(client, app_settings)
    first = client.get(endpoint).json()
    output = app_settings.data_dir / first["path"]
    if damage == "missing":
        output.unlink()
    elif damage == "hash":
        with output.open("r+b") as stream:
            stream.seek(-1, 2)
            stream.write(b"\xff")
    elif damage == "truncated":
        output.write_bytes(output.read_bytes()[:50])
    else:
        payload = {**first, "profile": "obsolete"}
        with client.app.state.services.database.begin() as connection:
            connection.execute(
                text("UPDATE artifacts SET metadata_json=:payload WHERE id=:id"),
                {
                    "payload": "invalid"
                    if damage == "metadata"
                    else json.dumps(payload),
                    "id": first["id"],
                },
            )
    client.post(endpoint)
    job = run_audio(client, app_settings)
    assert client.get(f"/api/v1/jobs/{job}").json()["status"] == "completed"
    assert client.get(endpoint).json()["id"] != first["id"]


def test_inspection_required_and_silent_source_rejected(
    client: TestClient, app_settings: Settings, tmp_path: Path
) -> None:
    source = upload(client, generate_video(tmp_path, audio=False).read_bytes())
    endpoint = f"/api/v1/sources/{source['id']}"
    assert client.post(endpoint + "/audio").status_code == 409
    client.post(endpoint + "/inspect")
    process(client, app_settings)
    response = client.post(endpoint + "/audio")
    assert (
        response.status_code == 400
        and response.json()["error"]["code"] == "AUDIO_MISSING"
    )
    assert client.post("/api/v1/sources/src_" + "a" * 32 + "/audio").status_code == 404
    assert client.post("/api/v1/sources/src_bad:stream/audio").status_code == 422


@pytest.mark.parametrize(
    "failure", ["cancel", "disk", "missing_tool", "timeout", "source_hash", "partial"]
)
def test_failed_jobs_preserve_source_and_remove_partial(
    client: TestClient,
    app_settings: Settings,
    tmp_path: Path,
    monkeypatch: Any,
    failure: str,
) -> None:
    source = inspected(client, app_settings, tmp_path)
    endpoint = f"/api/v1/sources/{source['id']}/audio"
    job = client.post(endpoint).json()["job_id"]
    options: dict[str, Any] = {}
    expected = {
        "cancel": "IMPORT_CANCELLED",
        "disk": "DISK_LOW",
        "missing_tool": "FFMPEG_UNAVAILABLE",
        "timeout": "AUDIO_EXTRACTION_TIMEOUT",
        "source_hash": "SOURCE_CHANGED",
        "partial": "AUDIO_EXTRACTION_FAILED",
    }[failure]
    if failure == "cancel":
        client.post(f"/api/v1/jobs/{job}/cancel")
    elif failure == "disk":
        options["disk_floor"] = 2**63
    elif failure == "missing_tool":
        monkeypatch.setattr("app.adapters.ffmpeg_audio.shutil.which", lambda _: None)
    elif failure == "timeout":
        options["timeout"] = 0
    elif failure == "source_hash":
        with client.app.state.services.database.begin() as connection:
            connection.execute(
                text("UPDATE sources SET sha256=:sha WHERE id=:id"),
                {"sha": "a" * 64, "id": source["id"]},
            )
    else:

        def partial(self: Any, argv: list[str], *args: Any) -> None:
            Path(argv[-1]).write_bytes(b"partial")

        monkeypatch.setattr(FfmpegAudioExtractor, "_run", partial)
    original = (app_settings.data_dir / source["path"]).read_bytes()
    assert run_audio(client, app_settings, **options) == job
    status = client.get(f"/api/v1/jobs/{job}").json()
    assert status["status"] == ("cancelled" if failure == "cancel" else "failed"), (
        status
    )
    if failure != "cancel":
        assert status["error_code"] == expected
    assert (app_settings.data_dir / source["path"]).read_bytes() == original
    assert not list((app_settings.data_dir / "tmp").iterdir())
    assert not list(
        (
            app_settings.data_dir / "projects" / source["project_id"] / "derived"
        ).iterdir()
    )
