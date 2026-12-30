from __future__ import annotations

import json
import logging
import os
import re
import shutil
import tempfile
import time
import uuid
from pathlib import Path

from ..utils.media import write_audio, write_image
from ..utils.video import inspect_video, validate_output
from .config import DEFAULT, Runtime
from .process_manager import device_lock, run_stream
from .runtime_manager import diagnostics

LOG = logging.getLogger(__name__)


def command(rt: Runtime, directory: Path, prompt: str) -> list[str]:
    if "\0" in prompt or len(prompt.encode("utf8")) > 65536:
        raise ValueError("Use a motion prompt under 64 KiB without NUL characters.")
    return [
        str(rt.python),
        "-Bu",
        "run.py",
        "infer",
        "--image",
        str(directory / "portrait.png"),
        "--audio",
        str(directory / "speech.wav"),
        "--prompt=" + prompt,
        "--out",
        str(directory),
        "--profile",
        rt.profile,
    ]


def safe_prefix(value: str) -> str:
    if not re.fullmatch(r"[\w -]{1,64}", value) or not value.strip():
        raise ValueError(
            "Prefix must be 1–64 letters, digits, spaces, hyphens or underscores. No directories."
        )
    return value.strip()


class Events:
    def __init__(self, progress):
        self.progress = progress
        self.total = 1
        self.started = time.monotonic()
        self.timings = {}
        self.loaded_at = None

    def __call__(self, line: str):
        if not line.startswith("H3_EVENT "):
            return
        try:
            e = json.loads(line[9:])
        except ValueError:
            return
        if e.get("kind") == "phase":
            if e["phase"] == "loading":
                # The pinned worker emits this after constructing Packed44.
                self.loaded_at = e.get("time")
            self.timings[e["phase"]] = round(time.monotonic() - self.started, 3)
            self.total = max(1, e.get("warmup_total", self.total))
            self.progress({"loading": 12, "warming": 15, "streaming": 54}.get(e["phase"], 10))
        elif e.get("kind") == "warmup":
            self.progress(min(53, 15 + int(38 * e["warmup_done"] / self.total)))
        elif e.get("kind") == "chunk":
            self.progress(min(96, 54 + int(42 * e["index"] / self.total)))


def generate(
    rt: Runtime,
    image,
    audio: dict,
    prompt: str,
    prefix: str,
    root: Path,
    progress=lambda n: None,
    interrupt=lambda: None,
    unload=None,
) -> tuple[Path, dict]:
    started = time.monotonic()
    prefix = safe_prefix(prefix)
    if rt.memory == "unload" and unload:
        unload()
    progress(1)
    gpu = {}
    report, errors = diagnostics(rt, details=gpu)
    if errors:
        raise RuntimeError(report)
    root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(root).free < 2**30:
        raise RuntimeError("Less than 1 GiB free on output volume. Free space before running.")
    with device_lock(gpu["uuid"]):
        if gpu["free_mib"] < (27000 if rt.profile == "recavsr720" else 10000):
            raise RuntimeError(
                f"Only {gpu['free_mib']} MiB free. Choose unload, close GPU jobs or use sr528."
            )
        token = uuid.uuid4().hex
        job = root / token
        job.mkdir(mode=0o700)
        target = job / f"{prefix}_{token[:12]}.mp4"
        LOG.info("Joi generation started", extra={"job": token, "profile": rt.profile})
        with (
            tempfile.TemporaryDirectory(prefix=".work-", dir=job) as name,
            (job / "worker.log").open("w", encoding="utf8") as log,
        ):
            tmp = Path(name)
            write_image(image, tmp / "portrait.png")
            seconds = write_audio(audio, tmp / "speech.wav")
            progress(6)
            events = Events(progress)

            def line(text):
                log.write(text + "\n")
                log.flush()
                events(text)

            env = rt.environment()
            env["JOI_CONDITION_CACHE"] = str(tmp / "features")
            try:
                run_stream(
                    command(rt, tmp, prompt),
                    rt.repo,
                    env,
                    line,
                    timeout=float(os.getenv("JOI_TIMEOUT_SECONDS", "7200")),
                    interrupt=interrupt,
                )
            except (RuntimeError, TimeoutError) as exc:
                raise RuntimeError(f"Job log {log.name}\n{exc}") from exc
            interrupt()
            progress(97)
            stem = tmp / f"avatar_custom_{rt.profile}"
            stem.with_suffix(".json").replace(job / "upstream.json")
            worker = json.loads((job / "upstream.json").read_text("utf8"))
            video = job / "unverified.mp4"
            stem.with_suffix(".mp4").replace(video)
            try:
                info = inspect_video(video)
                validate_output(info, worker, rt.profile, seconds)
            except Exception as exc:
                raise RuntimeError(
                    f"Output check failed. Inspect {video} and {log.name}. {exc}"
                ) from exc
            elapsed = round(time.monotonic() - started, 3)
            if events.loaded_at and worker.get("started_at"):
                info["worker_start_through_backbone_seconds"] = round(
                    events.loaded_at - worker["started_at"], 3
                )
            if worker.get("measured_at") and worker.get("streaming_at"):
                info["generation_seconds"] = round(worker["measured_at"] - worker["streaming_at"], 3)
            info.update(
                profile=rt.profile,
                revision=DEFAULT["revision"],
                gpu=gpu["name"],
                free_before_mib=gpu["free_mib"],
                elapsed_seconds=elapsed,
                real_time_factor=elapsed / info["duration"],
                input_seconds=seconds,
                phase_offsets_seconds=events.timings,
                **{
                    k: worker.get(k)
                    for k in ("warmup_seconds", "peak_mib", "gpu_peak_mib", "per_loop_fps")
                },
            )
            (job / "info.json").write_text(json.dumps(info, indent=2), encoding="utf8")
            video.replace(target)
    progress(100)
    LOG.info("Joi generation complete", extra={"job": token, "seconds": elapsed})
    return target, info
