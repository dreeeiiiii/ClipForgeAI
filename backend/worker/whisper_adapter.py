"""Worker-side inference primitive for registered Phase 2 audio artifacts."""

import hashlib
import json
import multiprocessing
import os
import re
import time
import wave
from collections.abc import Callable
from multiprocessing.connection import Connection
from pathlib import Path

from app.adapters.diagnostics import WindowsResourceMonitor
from app.adapters.workspace import Workspace
from app.config import Settings
from app.modules.ingest.audio_models import AudioArtifact
from pydantic import BaseModel, Field


class InferenceSegment(BaseModel):
    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(ge=0, allow_inf_nan=False)
    text: str = Field(max_length=8192)


def _infer(audio: Path, model: Path, threads: int, output: Connection) -> None:
    # Set native library limits before importing NumPy or CTranslate2 in the child.
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = str(threads)
    os.environ["HF_HUB_OFFLINE"] = "1"
    import numpy as np
    from faster_whisper import WhisperModel  # type: ignore[import-untyped]

    with output, wave.open(str(audio), "rb") as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (
            16000,
            1,
            2,
        ):
            raise ValueError("Expected mono 16 kHz PCM16")
        engine = WhisperModel(
            str(model),
            device="cpu",
            compute_type="int8",
            cpu_threads=threads,
            num_workers=1,
            local_files_only=True,
        )
        while wav.tell() < wav.getnframes():
            offset = wav.tell() / 16000
            block = wav.readframes(30 * 16000)
            if not block:
                raise ValueError("Truncated audio artifact")
            samples = np.frombuffer(block, dtype="<i2").astype(np.float32) / 32768
            segments, _ = engine.transcribe(
                samples,
                beam_size=1,
                best_of=1,
                condition_on_previous_text=False,
                vad_filter=False,
            )
            for segment in segments:
                msg = InferenceSegment(
                    start=offset + segment.start,
                    end=offset + segment.end,
                    text=segment.text,
                )
                output.send_bytes(msg.model_dump_json().encode())
        output.send_bytes(b"null")


def transcribe_audio(
    settings: Settings,
    project_id: str,
    artifact: AudioArtifact,
    emit: Callable[[InferenceSegment], None],
    cancelled: Callable[[], bool],
    *,
    timeout_seconds: float = 7200,
) -> None:
    """Called under the single worker slot. A raised error invalidates partial results."""
    workspace = Workspace(settings.data_dir)
    if (
        not re.fullmatch(r"prj_[A-Za-z0-9_-]{1,80}", project_id)
        or artifact.path != f"projects/{project_id}/derived/audio_{artifact.id}.wav"
    ):
        raise ValueError("Invalid audio artifact path")
    audio = workspace.resolve(artifact.path)
    digest = hashlib.sha256()
    if audio.stat().st_size != artifact.size_bytes:
        raise ValueError("Audio artifact size mismatch")
    with audio.open("rb") as stream:
        while block := stream.read(1048576):
            if cancelled():
                raise InterruptedError("Transcription cancelled")
            digest.update(block)
    if digest.hexdigest() != artifact.sha256:
        raise ValueError("Audio artifact hash mismatch")
    model = workspace.resolve("models/faster-whisper-base")
    for name in ("model.bin", "tokenizer.json", "config.json", "vocabulary.txt"):
        if not workspace.resolve("models/faster-whisper-base/" + name).is_file():
            raise FileNotFoundError("Multilingual base model is incomplete")
    resources = WindowsResourceMonitor(settings).resources()
    available = min(
        resources.memory.available_bytes, resources.memory.commit_available_bytes
    )
    headroom = available - settings.system_safety_reserve_bytes
    # Initial base INT8 working-set ESTIMATE, not a measured hardware benchmark.
    need = 512 * 1024**2
    if (
        headroom < need
        or not resources.ollama.residency_known
        or resources.ollama.resident_models
    ):
        raise RuntimeError(
            "Transcription preflight requires memory headroom and confirmed Ollama unload"
        )
    threads = min(
        settings.whisper_threads,
        max(1, (os.cpu_count() or 1) - 2),
        max(1, headroom // need),
    )
    ctx = multiprocessing.get_context("spawn")
    receive, send = ctx.Pipe(duplex=False)
    child = ctx.Process(target=_infer, args=(audio, model, threads, send))
    deadline = time.monotonic() + timeout_seconds
    with receive, send:
        if cancelled():
            raise InterruptedError("Transcription cancelled")
        child.start()
        send.close()
        try:
            while True:
                if cancelled():
                    raise InterruptedError("Transcription cancelled")
                if time.monotonic() >= deadline:
                    raise TimeoutError("Transcription deadline exceeded")
                if receive.poll(0.1):
                    packet = json.loads(receive.recv_bytes(65536))
                    if packet is None:
                        break
                    emit(InferenceSegment.model_validate(packet))
            child.join(timeout=5)
            if child.exitcode != 0:
                raise RuntimeError("Inference child did not exit successfully")
        except EOFError as error:
            raise RuntimeError("Inference child exited without completing") from error
        finally:
            if child.is_alive():
                child.kill()
            child.join()
            child.close()
