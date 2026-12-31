from ..utils.video import checked_path, decode_range
from . import CATEGORY
from .generate import output_root


class JoiAvatarDecodeFrames:
    CATEGORY = CATEGORY
    DESCRIPTION = "Decode a bounded range from the original Joi MP4. Audio matches the selected frames."
    RETURN_TYPES = ("IMAGE", "AUDIO", "FLOAT", "INT")
    RETURN_NAMES = ("images", "audio", "fps", "frame_count")
    FUNCTION = "run"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "start_frame": (
                    "INT",
                    {
                        "min": 0,
                        "max": 1000000,
                        "default": 0,
                        "tooltip": "Zero-based offset in the original video.",
                    },
                ),
                "frame_count": (
                    "INT",
                    {
                        "min": 1,
                        "max": 512,
                        "default": 24,
                        "tooltip": "Maximum frames, clamped at end. IMAGE batch limit 1 GiB.",
                    },
                ),
            },
            "optional": {
                "video": ("VIDEO", {"tooltip": "Connect directly from Generate."}),
                "video_path": (
                    "STRING",
                    {
                        "default": "",
                        "tooltip": "Alternatively paste an absolute path under output/joi_avatar.",
                    },
                ),
            },
        }

    def run(self, start_frame, frame_count, video=None, video_path=""):
        from comfy.model_management import throw_exception_if_processing_interrupted

        if video is not None:
            from comfy_api.latest import InputImpl

            if video_path or not isinstance(video, InputImpl.VideoFromFile):
                raise ValueError("Connect only the original Joi VIDEO or supply its path.")
            # ComfyUI 0.35 has no video cropping, so the method is missing there.
            crop = getattr(video, "get_active_crop_rect", lambda: None)()
            if any(video.get_active_trim_window()) or crop is not None:
                raise ValueError(
                    "Connect the untrimmed, uncropped original and use start_frame and frame_count."
                )
            video_path = video.get_stream_source()
        path = checked_path(output_root(), video_path)
        return decode_range(path, start_frame, frame_count, throw_exception_if_processing_interrupted)
