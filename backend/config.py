import json
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = json.loads((ROOT / "configs/default.json").read_text("utf8"))
LOCAL = ROOT / "configs/local.json"
PROFILES = ("sr528", "h3only352", "recavsr720")
# Model Loader choices. All use Tencent's single avatar checkpoint with a different output stage.
MODELS = {
    "auto (installed model)": "auto",
    "Joi-C1-Avatar-Turbo 540p": "sr528",
    "Joi-C1-Avatar-Turbo 352p": "h3only352",
    "Joi-C1-Avatar-Turbo 720p": "recavsr720",
}
BOOTSTRAP = "skills/setup-joi-avatar-turbo/scripts/bootstrap.py"


def settings() -> dict:
    config = DEFAULT.copy()
    if LOCAL.is_file():
        config.update(json.loads(LOCAL.read_text("utf8")))
    for key, env in (
        ("runtime", "JOI_RUNTIME_PATH"),
        ("models", "JOI_MODEL_ROOT"),
        ("profile", "JOI_PROFILE"),
        ("device", "JOI_DEVICE"),
        ("comfy", "COMFYUI_PATH"),
        ("python", "JOI_PYTHON"),
    ):
        if os.getenv(env):
            config[key] = os.environ[env]
    return config


@dataclass(frozen=True)
class Runtime:
    repo: Path
    models: Path
    python: Path
    profile: str
    gpu: str
    memory: str

    def environment(self, offline: bool = True) -> dict:
        env = os.environ.copy()
        for key in (
            "PYTHONPATH",
            "PYTHONHOME",
            "H3_CACHE_DIR",
            "JOI_RECAVSR_DIR",
            "VIRTUAL_ENV",
            "PIP_USER",
            "PIP_PREFIX",
            "PIP_TARGET",
            # ComfyUI sets cudaMallocAsync here. Joi runs Triton kernels while recording CUDA
            # graphs, and that allocator's memory cannot be used until the graph is replayed.
            "PYTORCH_CUDA_ALLOC_CONF",
            "PYTORCH_ALLOC_CONF",
        ):
            env.pop(key, None)
        env.update(
            JOI_MODEL_ROOT=str(self.models),
            CUDA_VISIBLE_DEVICES=self.gpu,
            PYTHONNOUSERSITE="1",
            PYTHONUTF8="1",
            JOI_HF_MIRROR="0",
        )
        # Tencent's Linux install lacks the CUDA 13 cuBLASLt that NVFP4 needs. Generation falls back
        # to W4A8 by itself, but asset preparation stops with an error unless W4A8 is chosen here.
        env.setdefault("JOI_H3_352_50SERIES_NVFP4", "0")
        if offline:
            env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
            for key in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HUGGINGFACE_TOKEN"):
                env.pop(key, None)
        return env


def configure(
    comfy: Path,
    runtime_path="",
    model_directory="",
    device="auto",
    resolution_profile="auto",
    memory_mode="preserve",
    inference_backend="cli",
    *,
    models_base=None,
) -> Runtime:
    config = settings()
    repo = Path(config["runtime"]).expanduser().resolve()
    models = (
        Path(config.get("models", (models_base or comfy / "models") / "joi_avatar"))
        .expanduser()
        .resolve()
    )
    # Workflow JSON is untrusted. Only an operator may select executable code or model roots.
    for value, allowed in ((runtime_path, repo), (model_directory, models)):
        if value.strip() and Path(value).expanduser().resolve() != allowed:
            raise ValueError(
                f"Path must match the configured directory {allowed}. Set JOI_RUNTIME_PATH or JOI_MODEL_ROOT on the host."
            )
    profile = config["profile"] if resolution_profile == "auto" else resolution_profile
    if (
        profile not in PROFILES
        or inference_backend != "cli"
        or memory_mode not in ("preserve", "unload")
    ):
        raise ValueError("Unsupported profile, backend or memory mode")
    visible = os.getenv("CUDA_VISIBLE_DEVICES")
    if device == "auto":
        device = config.get("device", "auto")
    index = 0 if device == "auto" else int(device.removeprefix("cuda:"))
    if not 0 <= index < 64:
        raise ValueError("Use auto or a visible CUDA device index, e.g. cuda:0")
    ids = visible.split(",") if visible is not None else None
    if ids is not None and (index >= len(ids) or ids[index].strip() in ("", "-1")):
        raise ValueError("Device is hidden by CUDA_VISIBLE_DEVICES")
    gpu = ids[index].strip() if ids else str(index)
    python = Path(config.get("python", repo / ".venv/bin/python")).expanduser().absolute()
    return Runtime(repo, models, python, profile, gpu, memory_mode)
