"""FORMA — 2-Pass FFmpeg Video Compressor engine."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SUPPORTED_VIDEO_EXTENSIONS: tuple[str, ...] = (
    ".mp4",
    ".mkv",
    ".mov",
    ".avi",
    ".webm",
    ".flv",
    ".wmv",
    ".m4v",
    ".ts",
    ".mts",
    ".3gp",
    ".mpg",
    ".mpeg",
)

VIDEO_CODECS: tuple[str, ...] = ("h264", "h265")

VIDEO_PRESETS: tuple[str, ...] = (
    "ultrafast",
    "superfast",
    "veryfast",
    "faster",
    "fast",
    "medium",
    "slow",
    "slower",
    "veryslow",
)

_SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


@dataclass
class VideoCompressOptions:
    """Configuration for a 2-pass video compression job."""

    target_mb: float = 25.0
    codec: str = "h264"  # "h264" | "h265"
    preset: str = "slow"
    max_height: int | None = None
    conflict_policy: str = "rename"  # "rename" | "overwrite" | "skip"


@dataclass
class VideoCompressResult:
    """Outcome of compressing a single video file."""

    source: Path
    destination: Path | None
    status: str  # "ok" | "skipped" | "error"
    message: str
    input_mb: float = 0.0
    output_mb: float = 0.0
    duration: float = 0.0


def check_ffmpeg_dependencies() -> tuple[str, str]:
    """Ensure ffmpeg and ffprobe are available on PATH and return their paths."""
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path is None:
        raise RuntimeError(
            "'ffmpeg' was not found on PATH. Please install FFmpeg and add it to PATH."
        )
    ffprobe_path = shutil.which("ffprobe")
    if ffprobe_path is None:
        raise RuntimeError(
            "'ffprobe' was not found on PATH. Please install FFmpeg and add it to PATH."
        )
    return ffmpeg_path, ffprobe_path


def collect_video_files(paths: list[Path], recursive: bool = False) -> list[Path]:
    """Expand files and directories into a deduplicated, sorted list of videos."""
    found: list[Path] = []
    seen: set[Path] = set()
    exts = set(SUPPORTED_VIDEO_EXTENSIONS)

    for raw_path in paths:
        p = Path(raw_path)
        if not p.exists():
            continue
        if p.is_file():
            if p.suffix.lower() in exts:
                resolved = p.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(p)
        elif p.is_dir():
            iterator = p.rglob("*") if recursive else p.iterdir()
            for child in sorted(iterator):
                if child.is_file() and child.suffix.lower() in exts:
                    resolved = child.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        found.append(child)
    return found


def resolve_video_destination(
    source: Path,
    output_dir: Path | None,
    target_mb: float,
    conflict_policy: str,
) -> tuple[Path, bool]:
    """Compute target .mp4 path and whether to skip based on conflict policy."""
    mb_label = int(target_mb) if float(target_mb).is_integer() else target_mb
    base_dir = output_dir if output_dir is not None else source.parent
    base_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{source.stem}_compressed_{mb_label}MB"
    candidate = base_dir / f"{stem}.mp4"

    if not candidate.exists() or conflict_policy == "overwrite":
        return candidate, False
    if conflict_policy == "skip":
        return candidate, True

    counter = 1
    while True:
        numbered = base_dir / f"{stem}_{counter}.mp4"
        if not numbered.exists():
            return numbered, False
        counter += 1


def probe_video(input_path: Path) -> dict:
    """Return duration (seconds), has_audio (bool), and size_mb using ffprobe."""
    _, ffprobe_path = check_ffmpeg_dependencies()
    cmd = [
        ffprobe_path,
        "-v", "error",
        "-show_entries", "format=duration,size:stream=codec_type,bit_rate",
        "-of", "json",
        str(input_path),
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=True,
        creationflags=_SUBPROCESS_FLAGS,
    )
    data = json.loads(result.stdout)

    fmt = data.get("format", {})
    duration = float(fmt.get("duration", 0))
    if duration <= 0:
        raise ValueError(f"Could not determine video duration for {input_path.name}.")

    streams = data.get("streams", [])
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    size_mb = input_path.stat().st_size / (1024 * 1024)

    return {
        "duration": duration,
        "has_audio": has_audio,
        "size_mb": size_mb,
    }


def calculate_bitrates(
    target_mb: float,
    duration: float,
    has_audio: bool,
) -> tuple[int, int]:
    """Compute target video and audio bitrates in kbps with container overhead margin."""
    if target_mb <= 0:
        raise ValueError("Target size must be greater than 0 MB.")
    if duration <= 0:
        raise ValueError("Video duration must be greater than 0 seconds.")

    # Use 97% of target size (in MiB -> bits) to leave room for MP4 container overhead
    usable_bits = target_mb * 1024 * 1024 * 8 * 0.97
    total_kbps = usable_bits / duration / 1000.0

    if not has_audio:
        audio_kbps = 0
    elif total_kbps >= 800:
        audio_kbps = 128
    elif total_kbps >= 400:
        audio_kbps = 96
    elif total_kbps >= 200:
        audio_kbps = 64
    else:
        audio_kbps = max(32, int(total_kbps * 0.2))

    video_kbps = int(total_kbps - audio_kbps)
    if video_kbps < 50:
        min_mb = ((50 + audio_kbps) * 1000 * duration) / (1024 * 1024 * 8 * 0.97)
        raise ValueError(
            f"Target size ({target_mb} MB) is too small for a {duration:.1f}s video. "
            f"Try at least {min_mb:.1f} MB."
        )

    return video_kbps, audio_kbps


def _run_ffmpeg_pass(
    cmd: list[str],
    duration: float,
    pass_num: int,
    on_progress: Callable[[int, str], None] | None,
) -> None:
    """Execute an ffmpeg pass with -progress pipe:1 and emit 0..100% progress."""
    base_pct = 0 if pass_num == 1 else 50
    label = "Pass 1/2 (analyzing)" if pass_num == 1 else "Pass 2/2 (encoding)"
    last_pct = base_pct
    log_tail: list[str] = []

    with subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        creationflags=_SUBPROCESS_FLAGS,
    ) as proc:
        if proc.stdout is not None:
            for raw_line in proc.stdout:
                line = raw_line.strip()
                if not line:
                    continue
                if line.startswith("out_time_us="):
                    try:
                        us = int(line.split("=", 1)[1])
                        ratio = min(1.0, max(0.0, (us / 1_000_000.0) / duration))
                        pct = base_pct + int(ratio * 50)
                        if pct != last_pct:
                            last_pct = pct
                            if on_progress is not None:
                                on_progress(pct, f"{label} {int(ratio * 100)}%")
                    except ValueError:
                        pass
                elif "=" not in line:
                    log_tail.append(line)
                    if len(log_tail) > 8:
                        log_tail.pop(0)

        returncode = proc.wait()
    if returncode != 0:
        tail = "\n".join(log_tail)
        raise RuntimeError(f"FFmpeg {label} failed (code {returncode}): {tail}")


def compress_video(
    source: Path,
    output_dir: Path | None,
    options: VideoCompressOptions,
    on_progress: Callable[[int, str], None] | None = None,
) -> VideoCompressResult:
    """Compress a video file to target_mb using 2-pass FFmpeg encoding."""
    source = Path(source)
    try:
        ffmpeg_path, _ = check_ffmpeg_dependencies()
        dest, should_skip = resolve_video_destination(
            source, output_dir, options.target_mb, options.conflict_policy
        )
        if should_skip:
            return VideoCompressResult(
                source, dest, "skipped", "Destination exists (skipped)"
            )

        info = probe_video(source)
        duration = info["duration"]
        has_audio = info["has_audio"]
        input_mb = info["size_mb"]

        video_kbps, audio_kbps = calculate_bitrates(
            options.target_mb, duration, has_audio
        )
        vcodec = "libx265" if options.codec == "h265" else "libx264"
        preset = options.preset if options.preset in VIDEO_PRESETS else "slow"

        if on_progress is not None:
            on_progress(
                0,
                f"{source.name} ({input_mb:.2f} MB, {duration:.1f}s) -> "
                f"{vcodec} {video_kbps}k video / {audio_kbps}k audio",
            )

        vf_args: list[str] = []
        if options.max_height is not None and options.max_height > 0:
            vf_args = ["-vf", f"scale=-2:'min({options.max_height},ih)'"]

        null_sink = "NUL" if os.name == "nt" else "/dev/null"

        with tempfile.TemporaryDirectory() as tmpdir:
            passlog = str(Path(tmpdir) / "ffmpeg2pass")
            common_video_args = [
                "-c:v", vcodec,
                "-b:v", f"{video_kbps}k",
                "-preset", preset,
                "-pix_fmt", "yuv420p",
                *vf_args,
            ]
            if options.codec == "h265":
                common_video_args += ["-tag:v", "hvc1"]

            pass1_cmd = [
                ffmpeg_path, "-y",
                "-i", str(source),
                *common_video_args,
                "-pass", "1",
                "-passlogfile", passlog,
                "-an",
                "-f", "mp4",
                "-progress", "pipe:1",
                "-nostats",
                null_sink,
            ]
            _run_ffmpeg_pass(pass1_cmd, duration, 1, on_progress)

            audio_args = (
                ["-c:a", "aac", "-b:a", f"{audio_kbps}k"] if has_audio else ["-an"]
            )
            pass2_cmd = [
                ffmpeg_path, "-y",
                "-i", str(source),
                *common_video_args,
                "-pass", "2",
                "-passlogfile", passlog,
                *audio_args,
                "-movflags", "+faststart",
                "-progress", "pipe:1",
                "-nostats",
                str(dest),
            ]
            _run_ffmpeg_pass(pass2_cmd, duration, 2, on_progress)

        output_mb = dest.stat().st_size / (1024 * 1024)
        saved_pct = ((input_mb - output_mb) / input_mb * 100.0) if input_mb > 0 else 0.0
        msg = (
            f"Compressed {input_mb:.2f} MB -> {output_mb:.2f} MB "
            f"({saved_pct:+.1f}% saved) -> {dest.name}"
        )
        if on_progress is not None:
            on_progress(100, msg)
        return VideoCompressResult(
            source=source,
            destination=dest,
            status="ok",
            message=msg,
            input_mb=input_mb,
            output_mb=output_mb,
            duration=duration,
        )
    except Exception as exc:
        return VideoCompressResult(source, None, "error", f"{source.name}: {exc}")


def compress_video_batch(
    files: list[Path],
    output_dir: Path | None,
    options: VideoCompressOptions,
    on_file_progress: Callable[[int, int, int, str], None] | None = None,
    on_file_done: Callable[[int, int, VideoCompressResult], None] | None = None,
) -> list[VideoCompressResult]:
    """Compress a list of video files sequentially with progress callbacks."""
    results: list[VideoCompressResult] = []
    total = len(files)
    for idx, file_path in enumerate(files, start=1):
        def _progress(pct: int, msg: str, _idx: int = idx) -> None:
            if on_file_progress is not None:
                on_file_progress(_idx, total, pct, msg)

        res = compress_video(file_path, output_dir, options, on_progress=_progress)
        results.append(res)
        if on_file_done is not None:
            on_file_done(idx, total, res)
    return results
