from pathlib import Path

from ..backend.config import PROFILES, Runtime, configure
from ..backend.runtime_manager import diagnostics


def current(**kwargs) -> Runtime:
    import folder_paths

    return configure(Path(folder_paths.base_path), models_base=Path(folder_paths.models_dir), **kwargs)


class JoiAvatarRuntime:
    CATEGORY = "Joi Avatar"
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
                        "tooltip": "Auto follows installation. sr528 is 540p class, recavsr720 requires 5090 32 GB."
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
    CATEGORY = "Joi Avatar"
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
