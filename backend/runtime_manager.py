from __future__ import annotations

import json
import re
import shutil
import subprocess

from .config import DEFAULT, ROOT, Runtime
from .process_manager import redact


def check_repo(rt: Runtime) -> None:
    if not all(
        (rt.repo / file).is_file()
        for file in (
            "run.py",
            "scripts/infer_turbo.py",
            "scripts/turbo_assets.json",
            "scripts/run_realtime_loop.py",
        )
    ):
        raise RuntimeError(
            f"Joi is not installed at {rt.repo}. Run python install.py in the node folder."
        )

    def git(*args):
        return subprocess.check_output(
            ["git", "-C", rt.repo, *args], text=True, stderr=subprocess.STDOUT, timeout=30
        ).strip()

    if git("rev-parse", "HEAD") != DEFAULT["revision"] or git("status", "--porcelain", "-uno"):
        raise RuntimeError(
            "Expected clean Tencent revision " + DEFAULT["revision"] + ". Use a separate --runtime-path."
        )


def hardware_error(sm: int, total: int, profile: str) -> str:
    """Match Tencent's checks, which use the CUDA architecture (89 is RTX 4090, 120 is Blackwell)."""
    if profile == "recavsr720":
        if sm < 120 or total < 31000:
            return "720p needs an RTX 5090 or another Blackwell GPU with at least 32 GB. Choose 540p."
    elif not ((sm >= 89 and total >= 23000) or (sm >= 120 and total >= 15500)):
        return "Use an RTX 4090 class GPU with 24 GB, or an RTX 50 / RTX PRO Blackwell GPU with at least 16 GB."
    return ""


def probe(rt: Runtime) -> dict:
    if not rt.python.is_file():
        raise RuntimeError(
            f"Missing isolated Python at {rt.python}. Run python install.py in the node folder."
        )
    result = subprocess.run(
        [rt.python, "-B", ROOT / "scripts/probe.py", rt.profile],
        cwd=rt.repo,
        env=rt.environment(),
        capture_output=True,
        encoding="utf8",
        errors="replace",
        timeout=120,
    )
    if result.returncode:
        raise RuntimeError(redact(result.stderr[-1800:]) or "Worker probe failed")
    if not result.stdout.strip():
        raise RuntimeError("Worker returned no probe data. Verify the JOI_PYTHON interpreter.")
    return json.loads(result.stdout.strip().splitlines()[-1])


def diagnostics(rt: Runtime, check_models=True, *, details=None) -> tuple[str, list[str]]:
    lines = [
        f"Powered by MiniMax H3 | CLI · {rt.profile} · device {rt.gpu}",
        str(rt.repo),
        str(rt.models),
    ]
    errors = []
    for binary in ("ffmpeg", "ffprobe", "git", "nvidia-smi"):
        path = shutil.which(binary)
        lines.append(f"{binary}  {path or 'missing'}")
        if not path:
            errors.append(f"Install {binary} or check PATH and NVIDIA container support.")
    if shutil.which("nvidia-smi"):
        try:
            lines.append(
                subprocess.check_output(
                    [
                        "nvidia-smi",
                        "--query-gpu=name,driver_version,memory.total,memory.free",
                        "--format=csv",
                    ],
                    text=True,
                    timeout=10,
                ).strip()
            )
        except (OSError, subprocess.SubprocessError) as exc:
            errors.append(str(exc))
    try:
        check_repo(rt)
        lines.append("Verified checkout " + DEFAULT["revision"])
        data = probe(rt)
        if details is not None:
            details.update(data)
        lines.append(
            f"Python {data['python']} | PyTorch {data.get('torch')} | CUDA {data.get('cuda')} | driver API {data.get('driver_api')}"
        )
        lines.append(
            f"GPU {data.get('name')} | {data.get('free_mib')} / {data.get('total_mib')} MiB free"
        )
        lines.append(f"Model disk free {data['free_gib']} GiB")
        if (
            not data["python"].startswith("3.11.")
            or data.get("cuda") != "12.8"
            or data.get("driver_api", 0) < 12080
        ):
            errors.append(
                "Use the official Python 3.11 cu128 environment and a driver supporting CUDA 12.8."
            )
        if data["modules"]:
            errors.append("Re-run bootstrap install. Missing " + ", ".join(data["modules"]))
        errors.extend(data["errors"])
        if "name" in data:
            problem = hardware_error(data["sm"], data["total_mib"], rt.profile)
            if problem:
                errors.append(problem)
        missing = data["missing"]
        if missing:
            message = (
                f"{len(missing)} missing or incorrect weights. On the ComfyUI machine, run "
                f"python3 {ROOT / 'scripts/download_models.py'} --profile {rt.profile} and wait for it to finish. "
                + ", ".join(missing[:4])
            )
            (errors if check_models else lines).append(message)
        else:
            lines.append(
                "Upload inventory complete by size. Use --verify-only for SHA-256 and kernel checks."
            )
    except (RuntimeError, OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        errors.append(f"{exc} Check paths and permissions with python install.py --diagnose.")
    lines.extend("ERROR  " + str(err) for err in errors)
    lines.append("CLI unavailable" if errors else "CLI checks passed. No avatar model loaded.")
    return redact("\n".join(lines)), errors
