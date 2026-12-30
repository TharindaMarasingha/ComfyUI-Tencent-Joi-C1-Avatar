"""ComfyUI-Joi-Avatar. Never load a worker, weights or CUDA at import time."""

from .nodes import display_name
from .nodes.decode import JoiAvatarDecodeFrames
from .nodes.generate import JoiAvatarGenerate
from .nodes.motion_prompt import JoiAvatarMotionPrompt
from .nodes.runtime import JoiAvatarDiagnostics, JoiAvatarModelLoader, JoiAvatarRuntime
from .nodes.save_video import JoiAvatarSaveVideo
from .nodes.uploads import JoiAvatarImageUpload, JoiAvatarVoiceUpload

NODE_CLASS_MAPPINGS = {
    node.__name__: node
    for node in (
        JoiAvatarModelLoader,
        JoiAvatarRuntime,
        JoiAvatarGenerate,
        JoiAvatarDecodeFrames,
        JoiAvatarMotionPrompt,
        JoiAvatarDiagnostics,
        JoiAvatarImageUpload,
        JoiAvatarVoiceUpload,
        JoiAvatarSaveVideo,
    )
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "JoiAvatarModelLoader": display_name("Model Loader"),
    "JoiAvatarRuntime": display_name("Runtime (old)"),
    "JoiAvatarGenerate": display_name("Generate"),
    "JoiAvatarDecodeFrames": display_name("Decode Frames"),
    "JoiAvatarMotionPrompt": display_name("Motion Prompt"),
    "JoiAvatarDiagnostics": display_name("Diagnostics"),
    "JoiAvatarImageUpload": display_name("Image Upload"),
    "JoiAvatarVoiceUpload": display_name("Voice Upload"),
    "JoiAvatarSaveVideo": display_name("Save Video"),
}
WEB_DIRECTORY = "./web"
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
