"""Queue real uploads on a local ComfyUI host and verify resulting media."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import entry  # noqa: F401
from joi_nodes.backend.config import PROFILES, settings
from joi_nodes.utils.video import checked_path, inspect_video


def api(port: int, path: str, body=None):
    request = Request(
        f"http://127.0.0.1:{port}" + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=45) as response:
            return json.loads(response.read() or b"{}")
    except HTTPError as exc:
        raise RuntimeError(exc.read().decode(errors="replace")[:3000]) from exc


def benchmark_graph(args, image: str, audio: str, preset: str) -> dict:
    return {
        "1": dict(class_type="LoadImage", inputs=dict(image=image)),
        "2": dict(class_type="LoadAudio", inputs=dict(audio=audio)),
        "3": dict(
            class_type="JoiAvatarRuntime",
            inputs=dict(
                runtime_path="",
                model_directory="",
                device=args.device,
                inference_backend="cli",
                resolution_profile=args.profile,
                memory_mode=args.memory,
            ),
        ),
        "4": dict(
            class_type="JoiAvatarMotionPrompt", inputs=dict(preset=preset, instructions="", override="")
        ),
        "5": dict(
            class_type="JoiAvatarGenerate",
            inputs=dict(
                runtime=["3", 0],
                image=["1", 0],
                audio=["2", 0],
                motion_prompt=["4", 0],
                output_prefix="benchmark",
                resolution_profile="inherit",
            ),
        ),
        "6": dict(
            class_type="SaveVideo",
            inputs={
                "video": ["5", 0],
                "filename_prefix": "video/Joi_benchmark",
                "format": "mp4",
                "format.codec": "auto",
            },
        ),
    }


def queue(args, image: str, audio: str, preset: str, cancel=False):
    graph = benchmark_graph(args, image, audio, preset)
    response = api(args.port, "/prompt", {"prompt": graph})
    job = response["prompt_id"]
    print("Queued", job, preset, flush=True)
    deadline = time.monotonic() + args.timeout
    running = None
    interrupted = False
    while time.monotonic() < deadline:
        result = api(args.port, "/history/" + job).get(job)
        if result:
            status = result["status"]
            if cancel:
                if not interrupted or not any(
                    m[0] == "execution_interrupted" for m in status["messages"]
                ):
                    raise RuntimeError(f"Targeted cancellation was not confirmed for {job}")
                print("Targeted interruption confirmed. Retrying.")
                return
            if status["status_str"] != "success":
                raise RuntimeError(f"ComfyUI job failed. Inspect history for {job}.")
            outputs = result["outputs"]
            paths = []
            for node in ("5", "6"):
                saved = outputs[node]["images"][0]
                path = (args.output / saved["subfolder"] / saved["filename"]).resolve(strict=True)
                if not path.is_relative_to(args.output):
                    raise ValueError("Invalid output path")
                paths.append(path)
            return paths
        if cancel and not interrupted:
            active = api(args.port, "/queue")["queue_running"]
            if any(entry[1] == job for entry in active):
                running = running or time.monotonic()
                if time.monotonic() - running > args.interrupt_after:
                    api(args.port, "/api/jobs/" + job + "/cancel", {})
                    interrupted = True
        time.sleep(1)
    api(args.port, "/api/jobs/" + job + "/cancel", {})
    raise TimeoutError(f"ComfyUI job {job} timed out")


def snapshot():
    ram = next(
        line
        for line in Path("/proc/meminfo").read_text().splitlines()
        if line.startswith("MemAvailable:")
    )
    gpu = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=uuid,name,driver_version,memory.total,memory.free",
            "--format=csv,noheader",
        ],
        text=True,
    )
    return dict(available_ram_kib=int(ram.split()[1]), gpu=gpu.strip().splitlines())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portrait", required=True, type=Path)
    parser.add_argument("--landscape", type=Path)
    parser.add_argument("--audio", required=True, type=Path)
    parser.add_argument("--seconds", nargs="+", type=int, choices=[5, 30, 60], default=[5, 30])
    parser.add_argument("--profile", choices=["auto", *PROFILES], default="auto")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--port", type=int, default=8188)
    parser.add_argument("--memory", choices=["preserve", "unload"], default="preserve")
    parser.add_argument("--device", default="auto")
    parser.add_argument(
        "--interrupt-after",
        type=int,
        default=0,
        help="Test targeted cancellation after N running seconds before the suite",
    )
    parser.add_argument("--timeout", type=int, default=10800)
    args = parser.parse_args()
    comfy = Path(settings().get("comfy", "/workspace/ComfyUI"))
    args.input = (args.input or comfy / "input").resolve(strict=True)
    args.output = (args.output or comfy / "output").resolve(strict=True)
    if not api(args.port, "/object_info/JoiAvatarGenerate"):
        raise RuntimeError("Install and enable the Joi nodes first.")
    cases = [(args.portrait, n, "Natural talking") for n in args.seconds]
    cases.append((args.portrait, args.seconds[0], "Gentle smile"))
    if args.landscape:
        cases.append((args.landscape, args.seconds[0], "Professional presenter"))
    with tempfile.TemporaryDirectory(dir=args.input, prefix="joi-verify-") as name:
        base = Path(name)
        for index, (image, seconds, preset) in enumerate(cases):
            photo = base / (str(index) + image.suffix.lower())
            sound = base / f"{index}.wav"
            shutil.copyfile(image.resolve(strict=True), photo)
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-nostdin",
                    "-i",
                    str(args.audio.resolve(strict=True)),
                    "-t",
                    str(seconds),
                    "-vn",
                    "-ac",
                    "2",
                    "-c:a",
                    "pcm_s24le",
                    str(sound),
                ],
                check=True,
            )
            duration = float(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "format=duration",
                        "-of",
                        "csv=p=0",
                        str(sound),
                    ]
                )
            )
            if abs(duration - seconds) > 0.01:
                raise ValueError(
                    f"Provide at least {seconds}s of audio. No looping or padding is applied."
                )
            inputs = [p.relative_to(args.input).as_posix() for p in (photo, sound)]
            if index == 0 and args.interrupt_after:
                queue(args, *inputs, preset, cancel=True)
            before = snapshot()
            original, saved = queue(args, *inputs, preset)
            after = snapshot()
            checked_path(args.output / "joi_avatar", str(original))
            metrics = json.loads((original.parent / "info.json").read_text("utf8"))
            for path in (original, saved):
                subprocess.run(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-xerror",
                        "-v",
                        "error",
                        "-i",
                        str(path),
                        "-map",
                        "0:v:0",
                        "-map",
                        "0:a:0",
                        "-f",
                        "null",
                        "-",
                    ],
                    timeout=1800,
                    check=True,
                )
                meta = inspect_video(path)
                if (
                    meta["frame_count"] != metrics["frame_count"]
                    or abs(meta["duration"] - seconds) > 1.05
                ):
                    raise RuntimeError(f"Timing or frame count mismatch in {path}")
            metrics.update(
                before=before,
                after=after,
                preset=preset,
                original=str(original),
                saved=str(saved),
                full_decode=True,
                requested_seconds=seconds,
            )
            (original.parent / "benchmark.json").write_text(
                json.dumps(metrics, indent=2), encoding="utf8"
            )
            print(json.dumps(metrics, indent=2), flush=True)


if __name__ == "__main__":
    main()
