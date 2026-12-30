"""Publish complete MP4 files through ComfyUI's VIDEO protocol."""

import tempfile
import uuid
from pathlib import Path

from ..backend.cli_backend import safe_prefix
from . import CATEGORY
from .generate import output_root


class JoiAvatarSaveVideo:
    CATEGORY = CATEGORY
    DESCRIPTION = (
        "Save and preview an MP4 under output/joi_avatar/exports. Compatible streams are reused."
    )
    RETURN_TYPES = ("VIDEO", "STRING")
    RETURN_NAMES = ("video", "video_path")
    FUNCTION = "save"
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "video": (
                    "VIDEO",
                    {"tooltip": "Connect Generate or Create Video, including the desired soundtrack."},
                ),
                "filename_prefix": (
                    "STRING",
                    {
                        "default": "avatar",
                        "tooltip": "Filename only. A unique suffix and .mp4 are added.",
                    },
                ),
            }
        }

    def save(self, video, filename_prefix="avatar"):
        from comfy_api.latest import InputImpl, Types, io, ui

        prefix = safe_prefix(filename_prefix)
        root = output_root()
        folder = root / "exports"
        if folder.resolve() != folder:
            raise ValueError("The Joi export directory cannot redirect to another folder.")
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{prefix}_{uuid.uuid4().hex}.mp4"
        with tempfile.TemporaryDirectory(prefix=".saving-", dir=folder) as tmp:
            staged = Path(tmp) / "video.mp4"
            video.save_to(str(staged), format=Types.VideoContainer.MP4, codec=Types.VideoCodec.AUTO)
            if not staged.is_file() or not staged.stat().st_size:
                raise RuntimeError(
                    "ComfyUI did not write a video. Check the codec and available storage."
                )
            staged.replace(target)
        saved = ui.SavedResult(target.name, "joi_avatar/exports", io.FolderType.output)
        return {
            "ui": ui.PreviewVideo([saved]).as_dict(),
            "result": (InputImpl.VideoFromFile(str(target)), str(target)),
        }
