"""Metadata checks and bounded constant-frame-rate decoding."""

from __future__ import annotations

import json
import math
import subprocess
from fractions import Fraction
from pathlib import Path


def checked_path(root: Path, source: str) -> Path:
    if not isinstance(source, str) or not source:
        raise ValueError("Connect generated VIDEO or its MP4 path.")
    path = Path(source).resolve(strict=True)
    if not path.is_relative_to(root.resolve()) or path.suffix.lower() != ".mp4" or not path.is_file():
        raise ValueError("Choose an MP4 under ComfyUI output/joi_avatar.")
    return path


def inspect_video(path: Path) -> dict:
    # Tencent writes a fragmented MP4. nb_frames may be absent, count H.264 packets without decoding.
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-f",
        "mov",
        "-count_packets",
        "-show_streams",
        "-of",
        "json",
        str(path),
    ]
    result = subprocess.run(cmd, check=True, capture_output=True, timeout=180)
    streams = json.loads(result.stdout)["streams"]
    try:
        v = next(s for s in streams if s["codec_type"] == "video")
        a = next(s for s in streams if s["codec_type"] == "audio")
        # AAC encoder priming can extend the first video packet. The average
        # then underestimates the CFR clock, particularly for short clips.
        fps = float(Fraction(v["r_frame_rate"]))
        count = int(v.get("nb_read_packets") or v["nb_frames"])
        vd, ad = float(v["duration"]), float(a["duration"])
        vs, ast = float(v.get("start_time", 0)), float(a.get("start_time", 0))
        width, height = int(v["width"]), int(v["height"])
        rate = int(a["sample_rate"])
    except (StopIteration, KeyError, ValueError, ZeroDivisionError) as exc:
        raise ValueError(
            "Expected MP4 with timed video and audio streams. Check ffprobe output."
        ) from exc
    if v["codec_name"] != "h264" or a["codec_name"] != "aac":
        raise ValueError("Expected H.264 and AAC from Joi.")
    if not (
        1 <= fps <= 120
        and count > 0
        and 0 < min(width, height)
        and max(width, height) <= 4096
        and 0 < rate <= 192000
        and min(vd, ad) > 0
        and all(map(math.isfinite, [vd, ad, vs, ast]))
    ):
        raise ValueError("Invalid video dimensions, duration, sample rate or frame count.")
    drift = max(abs(vs - ast), abs((vs + vd) - (ast + ad)), abs(vd - count / fps))
    if drift > max(0.1, 2 / fps):
        raise ValueError(f"A/V timing differs by {drift:.3f}s. Check source timestamps and worker log.")
    return dict(
        width=width,
        height=height,
        fps=fps,
        frame_count=count,
        duration=vd,
        audio_duration=ad,
        priming_seconds=max(0, vd - count / fps),
        sample_rate=rate,
        video_start=vs,
        audio_start=ast,
        drift_seconds=drift,
        video_codec="h264",
        audio_codec="aac",
    )


def validate_output(meta: dict, report: dict, profile: str, seconds: float) -> None:
    dims = sorted([meta["width"], meta["height"]])
    short, long = {"sr528": (528, 960), "recavsr720": (720, 1280), "h3only352": (352, 640)}[profile]
    if dims not in ([short, short], [short, long]) or (report["width"], report["height"]) != (
        meta["width"],
        meta["height"],
    ):
        raise ValueError("Unexpected dimensions for " + profile)
    if report["video_frames"] != meta["frame_count"] or abs(meta["fps"] - 24) > 0.1:
        raise ValueError("Frame count or playback clock differs from the pinned runtime.")
    if not -0.1 <= meta["duration"] - seconds <= 1.05:
        raise ValueError("Video duration differs from input beyond the encoder's frame alignment.")


def decode_range(path: Path, start: int, count: int, interrupt=lambda: None):
    import av
    import torch

    meta = inspect_video(path)
    if start < 0 or start >= meta["frame_count"] or not 1 <= count <= 512:
        raise ValueError("Choose a start within the clip and 1–512 frames.")
    count = min(count, meta["frame_count"] - start)
    size = count * meta["width"] * meta["height"] * 12
    if size > 2**30:
        raise ValueError("Requested IMAGE exceeds 1 GiB. Select fewer frames.")
    fps = meta["fps"]
    images = torch.empty((count, meta["height"], meta["width"], 3), dtype=torch.float32, device="cpu")
    read = 0
    with av.open(str(path), format="mov", options={"protocol_whitelist": "file"}) as container:
        stream = container.streams.video[0]
        origin = stream.start_time or 0
        if start:
            container.seek(origin + int(start / fps / stream.time_base), stream=stream, backward=True)
        for frame in container.decode(stream):
            interrupt()
            timestamp = float((frame.pts - origin) * stream.time_base)
            index = round((timestamp - meta["priming_seconds"]) * fps) if timestamp else 0
            if index < start:
                continue
            if index != start + read:
                raise ValueError(
                    "Inconsistent video timestamps. Decode the original constant-rate Joi output."
                )
            images[read].copy_(torch.from_numpy(frame.to_ndarray(format="rgb24"))).div_(255)
            read += 1
            if read == count:
                break
    if read != count:
        raise ValueError("Video ended before the requested range.")
    rate = meta["sample_rate"]
    start_time = max(
        0, start / fps + meta["video_start"] - meta["audio_start"] + meta["priming_seconds"]
    )
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-ss",
        str(start_time),
        "-f",
        "mov",
        "-i",
        str(path),
        "-map",
        "0:a:0",
        "-t",
        str(count / fps),
        "-ac",
        "2",
        "-ar",
        str(rate),
        "-f",
        "f32le",
        "pipe:1",
    ]
    raw = subprocess.run(cmd, capture_output=True, check=True, timeout=120).stdout
    if not raw:
        raise ValueError("No audio for selected frames.")
    sound = torch.frombuffer(bytearray(raw), dtype=torch.float32).view(-1, 2).T
    samples = round((start + count) * rate / fps) - round(start * rate / fps)
    sound = torch.nn.functional.pad(sound[:, :samples], (0, max(0, samples - sound.size(1))))
    return images, {"waveform": sound.unsqueeze(0), "sample_rate": rate}, fps, count
