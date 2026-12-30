"""ComfyUI-Joi-Avatar. Never load a worker, weights or CUDA at import time."""

from .nodes.decode import JoiAvatarDecodeFrames
from .nodes.generate import JoiAvatarGenerate
from .nodes.motion_prompt import JoiAvatarMotionPrompt
from .nodes.runtime import JoiAvatarDiagnostics, JoiAvatarRuntime

NODE_CLASS_MAPPINGS = {
    node.__name__: node
    for node in (
        JoiAvatarRuntime,
        JoiAvatarGenerate,
        JoiAvatarDecodeFrames,
        JoiAvatarMotionPrompt,
        JoiAvatarDiagnostics,
    )
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "JoiAvatarRuntime": "Joi Avatar Runtime",
    "JoiAvatarGenerate": "Joi Avatar Generate",
    "JoiAvatarDecodeFrames": "Joi Avatar Decode Frames",
    "JoiAvatarMotionPrompt": "Joi Avatar Motion Prompt",
    "JoiAvatarDiagnostics": "Joi Avatar Diagnostics",
}
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
