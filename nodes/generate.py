import json
from dataclasses import replace
from pathlib import Path

from ..backend.cli_backend import generate
from ..backend.config import PROFILES, Runtime
from . import CATEGORY


def output_root() -> Path:
    import folder_paths

    base = Path(folder_paths.get_output_directory()).resolve()
    root = (base / "joi_avatar").resolve()
    if root.parent != base:
        raise ValueError("joi_avatar must stay inside the configured ComfyUI output directory.")
    return root


class JoiAvatarGenerate:
    CATEGORY = CATEGORY
    DESCRIPTION = "Powered by MiniMax H3. Generates one full recording in a separate process. Connect VIDEO to Save Video for preview."
    RETURN_TYPES = ("VIDEO", "AUDIO", "STRING", "STRING", "FLOAT")
    RETURN_NAMES = ("video", "audio", "video_path", "generation_info", "fps")
    FUNCTION = "run"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "runtime": (
                    "JOI_RUNTIME",
                    {"display_name": "model", "tooltip": "Connect the Model Loader."},
                ),
                "image": ("IMAGE", {"tooltip": "One portrait, ≤32 MP and aspect ratio ≤3:1."}),
                "audio": ("AUDIO", {"tooltip": "One mono or stereo clip up to 600 seconds."}),
            },
            "optional": {
                "motion_prompt": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "",
                        "tooltip": "One or two actions. Connect Motion Prompt or type here.",
                    },
                ),
                "output_prefix": (
                    "STRING",
                    {"default": "avatar", "tooltip": "Filename prefix only, no folders."},
                ),
                "resolution_profile": (
                    ["inherit", *PROFILES],
                    {
                        "advanced": True,
                        "tooltip": "Use the Model Loader choice unless overriding for this job.",
                    },
                ),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return float("nan")

    def run(
        self,
        runtime: Runtime,
        image,
        audio,
        motion_prompt="",
        output_prefix="avatar",
        resolution_profile="inherit",
    ):
        from comfy import model_management
        from comfy.utils import ProgressBar

        try:
            from comfy_api.latest import InputImpl, io, ui
        except ImportError as exc:
            raise RuntimeError(
                "Update ComfyUI to a release with comfy_api.latest VIDEO support."
            ) from exc
        if resolution_profile != "inherit":
            if resolution_profile not in PROFILES:
                raise ValueError("Invalid profile")
            runtime = replace(runtime, profile=resolution_profile)
        bar = ProgressBar(100)
        path, info = generate(
            runtime,
            image,
            audio,
            motion_prompt,
            output_prefix,
            output_root(),
            progress=bar.update_absolute,
            interrupt=model_management.throw_exception_if_processing_interrupted,
            unload=model_management.unload_all_models,
        )
        video = InputImpl.VideoFromFile(str(path))
        saved = ui.SavedResult(path.name, "joi_avatar/" + path.parent.name, io.FolderType.output)
        return {
            "ui": ui.PreviewVideo([saved]).as_dict(),
            "result": (
                video,
                audio,
                str(path),
                json.dumps(info, ensure_ascii=False, indent=2),
                info["fps"],
            ),
        }
