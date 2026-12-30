"""ComfyUI-Joi-Avatar. Never load a worker, weights or CUDA at import time."""

from .nodes.decode import JoiAvatarDecodeFrames
from .nodes.generate import JoiAvatarGenerate
from .nodes.motion_prompt import JoiAvatarMotionPrompt
from .nodes.runtime import JoiAvatarDiagnostics, JoiAvatarRuntime
from .nodes.save_video import JoiAvatarSaveVideo
from .nodes.uploads import JoiAvatarImageUpload, JoiAvatarVoiceUpload

NODE_CLASS_MAPPINGS = {
    node.__name__: node
    for node in (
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
    "JoiAvatarRuntime": "Joi Avatar Runtime",
    "JoiAvatarGenerate": "Joi Avatar Generate",
    "JoiAvatarDecodeFrames": "Joi Avatar Decode Frames",
    "JoiAvatarMotionPrompt": "Joi Avatar Motion Prompt",
    "JoiAvatarDiagnostics": "Joi Avatar Diagnostics",
    "JoiAvatarImageUpload": "Joi Avatar Image Upload",
    "JoiAvatarVoiceUpload": "Joi Avatar Voice Upload",
    "JoiAvatarSaveVideo": "Joi Avatar Save Video",
}
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
