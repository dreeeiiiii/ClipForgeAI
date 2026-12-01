"""Generate tiny original test media; never read or overwrite owner media."""

import shutil
import subprocess
from pathlib import Path


def generate_video(
    directory: Path,
    *,
    audio: bool = True,
    silent_audio: bool = False,
    duration: float = 0.4,
    size: str = "64x48",
) -> Path:
    executable = shutil.which("ffmpeg")
    assert executable is not None, (
        "The existing FFmpeg tool must be available for real media verification"
    )
    path = directory / ("generated-av.mp4" if audio else "generated-silent.mp4")
    assert not path.exists()
    argv = [
        executable,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c=blue:s={size}:r=30000/1001",
    ]
    if audio:
        argv += [
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo"
            if silent_audio
            else "sine=frequency=440:sample_rate=48000",
        ]
    argv += [
        "-t",
        str(duration),
        "-c:v",
        "libx264",
        "-threads",
        "1",
        "-pix_fmt",
        "yuv420p",
    ]
    argv += ["-c:a", "aac", "-ac", "2"] if audio else ["-an"]
    subprocess.run([*argv, str(path)], check=True, capture_output=True, timeout=15)
    return path
