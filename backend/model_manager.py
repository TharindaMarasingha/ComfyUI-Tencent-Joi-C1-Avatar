import json
import subprocess
from pathlib import Path

from .config import BOOTSTRAP, Runtime
from .process_manager import run_stream


def plan(rt: Runtime, python: str | Path) -> dict:
    result = subprocess.run(
        [python, "-B", BOOTSTRAP, "plan", "--scope", "upload", "--profile", rt.profile],
        cwd=rt.repo,
        env=rt.environment(False),
        capture_output=True,
        encoding="utf8",
        timeout=120,
        check=True,
    )
    data = json.loads(result.stdout)
    need, free = data["estimated_asset_gib"], data["free_gib"]
    print(
        f"Upstream plan for {rt.profile} needs about {need} GiB, {free} GiB free. Missing groups {data['missing']}",
        flush=True,
    )
    return data


def install_assets(rt: Runtime, verify_only: bool = False) -> None:
    data = plan(rt, rt.python)
    if not verify_only:
        if data["estimated_asset_gib"] > data["free_gib"]:
            raise RuntimeError("Insufficient model storage. Use --model-path on a larger volume.")
        rt.models.mkdir(parents=True, exist_ok=True)
    for mode in ["verify"] if verify_only else ["prepare", "verify"]:
        print(f"Running official upload {mode} and CUDA checks", flush=True)
        run_stream(
            [rt.python, "-Bu", "run.py", "assets", mode, "--scope", "upload", "--profile", rt.profile],
            rt.repo,
            rt.environment(mode == "verify"),
            lambda line: print(line, flush=True),
            timeout=86400,
        )
