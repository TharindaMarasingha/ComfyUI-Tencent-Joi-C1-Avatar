"""RunPod/Linux operator entry point. Uses stdlib until official bootstrap."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from entry import ROOT
from joi_nodes.backend.config import BOOTSTRAP, DEFAULT, LOCAL, PROFILES, configure, settings
from joi_nodes.backend.model_manager import install_assets, plan
from joi_nodes.backend.process_manager import run_stream
from joi_nodes.backend.runtime_manager import check_repo, diagnostics, hardware_error, probe

URL = "https://github.com/Tencent/Joi-C1-Avatar.git"


def discover(explicit: str | None) -> Path:
    paths = (
        [Path(explicit)]
        if explicit
        else [
            Path("/workspace/ComfyUI"),
            Path("/workspace/runpod-slim/ComfyUI"),
            Path("/workspace/ComfyUI/custom_nodes"),
            *ROOT.parents,
            Path.cwd(),
        ]
    )
    for path in paths:
        path = path.expanduser().resolve()
        if path.name == "custom_nodes":
            path = path.parent
        if (
            (path / "main.py").is_file()
            and (path / "folder_paths.py").is_file()
            and (path / "custom_nodes").is_dir()
        ):
            return path
    raise SystemExit(
        "Existing ComfyUI not found. Set --comfy-path to its root or custom_nodes directory."
    )


def main(action="install"):
    config = settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comfy-path", default=config.get("comfy"))
    parser.add_argument("--runtime-path", default=config["runtime"])
    parser.add_argument("--model-path", default=config.get("models"))
    parser.add_argument("--profile", choices=PROFILES, default=config["profile"])
    parser.add_argument("--device", default=config.get("device", "auto"))
    for flag in ("skip-models", "diagnose", "dry-run", "existing", "install-prereqs", "verify-only"):
        parser.add_argument("--" + flag, action="store_true")
    opts = parser.parse_args()
    comfy = discover(opts.comfy_path)
    repo = Path(opts.runtime_path).expanduser().resolve()
    models = Path(opts.model_path or comfy / "models/joi_avatar").expanduser().resolve()
    os.environ.update(JOI_RUNTIME_PATH=str(repo), JOI_MODEL_ROOT=str(models), JOI_PROFILE=opts.profile)
    rt = configure(comfy, device=opts.device)
    dest = comfy / "custom_nodes/ComfyUI-Joi-Avatar"
    local = dict(
        comfy=str(comfy), runtime=str(repo), models=str(models), profile=rt.profile, device=opts.device
    )
    if config.get("python"):
        local["python"] = str(rt.python)
    print(json.dumps(local, indent=2), flush=True)
    if opts.diagnose or action == "diagnose":
        report, errors = diagnostics(rt)
        print(report)
        return int(bool(errors))

    if dest.resolve() != ROOT and (dest.is_symlink() or dest.exists()):
        raise SystemExit(f"Refusing to replace {dest}. Run the installed copy instead.")
    if (
        repo == comfy
        or repo == ROOT
        or models in (comfy, ROOT)
        or repo.is_relative_to(models)
        or models.is_relative_to(repo)
    ):
        raise SystemExit("Choose separate runtime and model paths.")
    tools = ("git", "ffmpeg", "ffprobe", "nvidia-smi")
    for tool in tools:
        print(tool, shutil.which(tool) or "MISSING")
    py = os.environ.get("JOI_PYTHON311", "python3.11")
    print("Bootstrap Python", shutil.which(py))
    for directory in (comfy, repo, models):
        parent = next(p for p in (directory, *directory.parents) if p.exists())
        print(directory, round(shutil.disk_usage(parent).free / 2**30, 1), "GiB free")
    if shutil.which("nvidia-smi"):
        subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=index,name,driver_version,memory.total,memory.free",
                "--format=csv",
            ],
            check=True,
        )
    if opts.dry_run:
        print("No changes. Would use", URL, DEFAULT["revision"], "and link", dest)
        if (repo / BOOTSTRAP).is_file():
            check_repo(rt)
            plan(rt, sys.executable)
        return 0
    if not all(shutil.which(t) for t in tools):
        raise SystemExit(
            "Check the NVIDIA container runtime and run bash install_runpod.sh --install-prereqs."
        )
    version = ctypes.c_int()
    try:
        status = ctypes.CDLL("libcuda.so.1").cuDriverGetVersion(ctypes.byref(version))
    except OSError as exc:
        raise SystemExit("Missing NVIDIA Linux driver library. Check the GPU container.") from exc
    if status or version.value < 12080:
        raise SystemExit("Choose an NVIDIA host with CUDA 12.8 or newer driver support.")
    if action == "install" and not opts.existing:
        if not shutil.which(py):
            raise SystemExit("Set JOI_PYTHON311 to CPython 3.11 or use --install-prereqs.")
        subprocess.run(
            [py, "-c", "import sys,venv,ensurepip; assert sys.version_info[:2]==(3,11)"], check=True
        )
        if not repo.exists() or (repo.is_dir() and not any(repo.iterdir())):
            repo.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "clone", "--no-checkout", URL, str(repo)], check=True)
            subprocess.run(["git", "checkout", "--detach", DEFAULT["revision"]], cwd=repo, check=True)
    check_repo(rt)
    if action == "install" and not opts.existing:
        if rt.python != repo / ".venv/bin/python":
            raise SystemExit("Use --existing with JOI_PYTHON, or unset it for a fresh runtime.")
        data = plan(rt, py)
        if not opts.skip_models and data["free_gib"] < data["estimated_asset_gib"]:
            raise SystemExit("Insufficient space for planned model assets.")
        run_stream(
            [py, "-Bu", BOOTSTRAP, "install", "--scope", "upload", "--profile", rt.profile],
            repo,
            rt.environment(),
            lambda line: print(line, flush=True),
            timeout=7200,
        )
    if not rt.python.is_file():
        raise SystemExit(f"Missing dedicated interpreter {rt.python}")
    info = probe(rt)
    if (
        info["errors"]
        or info["modules"]
        or not info["python"].startswith("3.11.")
        or info.get("cuda") != "12.8"
    ):
        raise SystemExit(
            "Worker dependencies or CUDA failed. Run --diagnose. "
            + str(info["errors"] + info["modules"])
        )
    issue = hardware_error(info["name"], info["total_mib"], rt.profile)
    if issue:
        raise SystemExit(issue)
    if not opts.skip_models:
        install_assets(rt, opts.verify_only)
    report, errors = diagnostics(rt, check_models=not opts.skip_models)
    print(report)
    if errors:
        return 1
    if action == "install":
        if ROOT.parent != comfy / "custom_nodes" and not dest.exists():
            dest.symlink_to(ROOT, target_is_directory=True)
        tmp = LOCAL.with_suffix(".tmp")
        tmp.write_text(json.dumps(local, indent=2), encoding="utf8")
        tmp.replace(LOCAL)
        if opts.skip_models:
            print("Assets skipped. Run python3 scripts/download_models.py before generation.")
        print(
            "Keep this directory on persistent storage. Restart ComfyUI manually and open workflows/basic_avatar.json."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
