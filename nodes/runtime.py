from pathlib import Path

from ..backend.config import MODELS, PROFILES, Runtime, configure
from ..backend.runtime_manager import diagnostics
from . import CATEGORY


def current(**kwargs) -> Runtime:
    import folder_paths

    return configure(Path(folder_paths.base_path), models_base=Path(folder_paths.models_dir), **kwargs)


class JoiAvatarModelLoader:
    CATEGORY = CATEGORY
    DESCRIPTION = (
        "Powered by MiniMax H3. Selects the Joi C1-Avatar model. Weights load when Generate runs."
    )
    RETURN_TYPES = ("JOI_RUNTIME",)
    RETURN_NAMES = ("model",)
    FUNCTION = "load_model"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": (
                    list(MODELS),
                    {
                        "tooltip": "Auto uses the model chosen at installation. 720p needs a Blackwell GPU with 32 GB, such as RTX 5090."
                    },
                ),
                "device": (
                    ["auto", *(f"cuda:{index}" for index in range(8))],
                    {"advanced": True, "tooltip": "Auto uses the first visible CUDA GPU."},
                ),
                "memory_mode": (
                    ["preserve", "unload"],
                    {
                        "tooltip": "Unload evicts ComfyUI models on all devices before generation. Preserve leaves them resident."
                    },
                ),
            }
        }

    def load_model(self, model, device="auto", memory_mode="preserve"):
        return (current(device=device, resolution_profile=MODELS[model], memory_mode=memory_mode),)


class JoiAvatarRuntime:
    """Kept so workflows saved before 0.3.0 still run. Hidden from the node menu."""

    CATEGORY = CATEGORY
    DEPRECATED = True
    DESCRIPTION = "Powered by MiniMax H3. Checks a separate Python worker and upload inventory without loading the avatar."
    RETURN_TYPES = ("JOI_RUNTIME", "STRING")
    RETURN_NAMES = ("runtime", "status")
    FUNCTION = "build"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "runtime_path": (
                    "STRING",
                    {
                        "default": "",
                        "advanced": True,
                        "tooltip": "Blank uses host configuration. Must match JOI_RUNTIME_PATH if supplied.",
                    },
                ),
                "model_directory": (
                    "STRING",
                    {
                        "default": "",
                        "advanced": True,
                        "tooltip": "Blank uses configured JOI_MODEL_ROOT or models/joi_avatar.",
                    },
                ),
                "device": (
                    "STRING",
                    {
                        "default": "auto",
                        "advanced": True,
                        "tooltip": "First visible CUDA GPU, or enter cuda:1 etc.",
                    },
                ),
                "inference_backend": (
                    ["cli"],
                    {"advanced": True, "tooltip": "Fresh isolated Tencent process per clip."},
                ),
                "resolution_profile": (
                    ["auto", *PROFILES],
                    {
                        "tooltip": "Auto follows installation. sr528 is 540p class, recavsr720 needs a Blackwell GPU with 32 GB, such as RTX 5090."
                    },
                ),
                "memory_mode": (
                    ["preserve", "unload"],
                    {
                        "tooltip": "Unload evicts ComfyUI models on all devices before generation. Preserve leaves them resident."
                    },
                ),
            }
        }

    def build(self, **kwargs):
        runtime = current(**kwargs)
        return runtime, diagnostics(runtime)[0]


class JoiAvatarDiagnostics:
    CATEGORY = CATEGORY
    DESCRIPTION = (
        "Check the worker environment. Read the report in the console or connect a text viewer."
    )
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("report",)
    FUNCTION = "run"
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {}, "optional": {"runtime": ("JOI_RUNTIME",)}}

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return float("nan")

    def run(self, runtime=None):
        try:
            report = diagnostics(runtime or current())[0]
        except (ValueError, OSError) as exc:
            report = f"Invalid host configuration. Check JOI_DEVICE and configured paths. {exc}"
        print(report)
        return {"ui": {"text": [report]}, "result": (report,)}
