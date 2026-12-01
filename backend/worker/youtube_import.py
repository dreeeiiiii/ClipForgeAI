import json
import os
import subprocess
import sys
import time
from threading import Event

from app.adapters.imports import SqliteImportQueue
from app.adapters.jobs import SqliteJobStore
from app.adapters.workspace import Workspace
from app.config import REPOSITORY_ROOT, Settings
from app.domain.errors.codes import ErrorCode
from app.domain.jobs import Job, JobStatus
from app.modules.ingest.models import YoutubeJobInput

from worker.youtube_child import CHILD_ERRORS, YoutubeChildRequest


class YoutubeImportHandler:
    def __init__(self, store: SqliteJobStore, settings: Settings) -> None:
        self.store, self.settings = store, settings

    def __call__(self, job: Job, stopped: Event) -> None:
        def transition(status: JobStatus, reason: str = "") -> None:
            self.store.transition(
                job.id, status, actor="worker", worker_id=job.worker_id, reason=reason
            )

        if stopped.is_set() or self.store.get(job.id).cancel_requested:
            transition(JobStatus.CANCELLED)
            return
        assert job.worker_id is not None
        request = YoutubeChildRequest(
            settings=self.settings,
            project_id=job.project_id,
            job_id=job.id,
            worker_id=job.worker_id,
            request=YoutubeJobInput.model_validate(job.input),
        )
        transition(JobStatus.RUNNING)
        workspace = Workspace(self.settings.data_dir)
        scratch = workspace.resolve(f"tmp/upload_{job.id[4:]}.part", write=True)
        if scratch.exists():
            scratch.unlink()
        environment = {
            key: value
            for key, value in os.environ.items()
            if key.upper()
            in {
                "SYSTEMROOT",
                "SYSTEMDRIVE",
                "WINDIR",
                "PROGRAMDATA",
                "USERPROFILE",
                "LOCALAPPDATA",
                "APPDATA",
                "HOMEDRIVE",
                "HOMEPATH",
                "TEMP",
                "TMP",
                "PATH",
            }
        }
        argv = [sys.executable, "-m", "worker.youtube_child"]
        child = subprocess.Popen(
            argv,
            cwd=REPOSITORY_ROOT / "backend",
            env=environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        failure = None
        try:
            assert child.stdin is not None
            child.stdin.write(
                json.dumps(request.model_dump(mode="json", by_alias=True)).encode()
            )
            child.stdin.close()
            deadline = time.monotonic() + self.settings.import_timeout_seconds
            while child.poll() is None:
                if stopped.wait(0.1) or self.store.get(job.id).cancel_requested:
                    failure = ErrorCode.IMPORT_CANCELLED
                    break
                if time.monotonic() >= deadline:
                    failure = ErrorCode.URL_FETCH_FAILED
                    break
            if child.poll() is None:
                child.terminate()
            child.wait(timeout=5)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
            if scratch.exists():
                workspace.resolve(f"tmp/{scratch.name}", write=True).unlink()
        source = SqliteImportQueue(self.store).import_status(job.id)["source_id"]
        if source is not None and child.returncode == 0:
            transition(JobStatus.CHECKPOINTING)
            transition(JobStatus.COMPLETED, str(source))
        elif failure == ErrorCode.IMPORT_CANCELLED:
            transition(JobStatus.CANCELLED, failure.value)
        else:
            reason = failure or CHILD_ERRORS.get(
                child.returncode, ErrorCode.URL_FETCH_FAILED
            )
            transition(JobStatus.FAILED, reason.value)
