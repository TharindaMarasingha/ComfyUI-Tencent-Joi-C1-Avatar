"""Process-group lifetime and bounded, redacted logs."""

from __future__ import annotations

import contextlib
import os
import queue
import re
import signal
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable


def redact(line: str) -> str:
    for key in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HUGGINGFACE_TOKEN"):
        value = os.getenv(key)
        if value:
            line = line.replace(value, "[redacted]")
    return re.sub(r"(?i)hf_[\w-]{8,}|(bearer\s+|token=)\S+", "[redacted]", line)


@contextlib.contextmanager
def device_lock(uuid: str):
    import fcntl

    name = re.sub("[^A-Za-z0-9_-]", "", uuid)
    lock = Path("/tmp") / f"comfy-joi-{name}.lock"
    with os.fdopen(os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), "r+") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another Joi job is using this GPU. Wait for it to finish.") from exc
        yield


def stop_process(proc: subprocess.Popen) -> None:
    if os.name == "posix":
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                pass
            os.killpg(proc.pid, signal.SIGKILL)
    elif proc.poll() is None:
        proc.kill()
    proc.wait(timeout=10)


def run_stream(
    args: list,
    cwd: Path,
    env: dict,
    on_line: Callable[[str], None],
    *,
    timeout: float,
    interrupt: Callable = lambda: None,
) -> None:
    interrupt()
    proc = subprocess.Popen(
        args,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        start_new_session=os.name == "posix",
        text=True,
        encoding="utf8",
        errors="replace",
    )
    messages = queue.Queue(maxsize=256)
    done = threading.Event()

    def read():
        try:
            while not done.is_set():
                line = proc.stdout.readline(65536)
                if not line:
                    break
                while not done.is_set():
                    try:
                        messages.put(line.rstrip(), timeout=0.2)
                        break
                    except queue.Full:
                        continue
        finally:
            proc.stdout.close()

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    tail = deque(maxlen=25)
    deadline = time.monotonic() + timeout
    oom = False
    try:
        while reader.is_alive() or not messages.empty() or proc.poll() is None:
            interrupt()
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Joi exceeded {timeout:g}s. Check logs and JOI_TIMEOUT_SECONDS.")
            try:
                line = redact(messages.get(timeout=0.2))
            except queue.Empty:
                continue
            oom |= "out of memory" in line.lower() or "outofmemoryerror" in line.lower()
            # Native crashes print dozens of stack frames after the actual error message.
            if line.strip() and not re.match(r"\s*frame #\d+:", line):
                tail.append(line[:500])
            on_line(line)
        if proc.wait():
            hint = (
                "Free VRAM, choose unload and sr528, and stop other GPU jobs."
                if oom
                else "Check the worker log and diagnostics."
            )
            raise RuntimeError(f"Joi exited {proc.returncode}. {hint}\n" + "\n".join(tail))
    except BaseException:
        done.set()
        stop_process(proc)
        raise
    finally:
        reader.join(timeout=2)
