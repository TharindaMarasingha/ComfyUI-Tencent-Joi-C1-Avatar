"""ComfyUI input-directory uploads with content-based cache invalidation."""

import hashlib
from pathlib import Path

from . import CATEGORY

IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
# Select an actual demuxer so a renamed playlist cannot load additional URLs or files.
AUDIO_FORMATS = {
    ".mp3": "mp3",
    ".wav": "wav",
    ".flac": "flac",
    ".ogg": "ogg",
    ".oga": "ogg",
    ".opus": "ogg",
    ".m4a": "mov",
    ".aac": "aac",
    ".webm": "matroska",
    ".wma": "asf",
    ".aif": "aiff",
    ".aiff": "aiff",
}


def choices(extensions) -> list[str]:
    try:
        import folder_paths
    except ModuleNotFoundError:
        return []
    directory = Path(folder_paths.get_input_directory())
    if not directory.is_dir():
        return []
    return sorted(
        p.name
        for p in directory.iterdir()
        if p.suffix.lower() in extensions and p.is_file() and not p.is_symlink()
    )


def input_file(name: str, extensions) -> Path:
    import folder_paths

    root = Path(folder_paths.get_input_directory()).resolve()
    if not isinstance(name, str) or not name or "\x00" in name:
        raise ValueError("Choose a file using the upload button.")
    name = name.removesuffix(" [input]")
    relative = Path(name)
    if relative.anchor or ".." in relative.parts or relative.suffix.lower() not in extensions:
        raise ValueError("Select a supported upload from the ComfyUI input folder.")
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file() or path.suffix.lower() not in extensions:
        raise ValueError("Upload is missing or outside the ComfyUI input folder. Upload it again.")
    return path


class Upload:
    CATEGORY = CATEGORY
    FUNCTION = "load"

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        try:
            input_file(kwargs[cls.field], cls.extensions)
        except (OSError, ValueError, KeyError) as exc:
            return str(exc)
        return True

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        path = input_file(kwargs[cls.field], cls.extensions)
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()


class JoiAvatarImageUpload(Upload):
    DESCRIPTION = "Upload a single portrait or choose an image already in ComfyUI input."
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    field = "image"
    extensions = IMAGES

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": (
                    choices(cls.extensions),
                    {
                        "image_upload": True,
                        "tooltip": "Choose a portrait. JPEG, PNG, WebP, BMP or TIFF.",
                    },
                )
            }
        }

    def load(self, image: str):
        import numpy as np
        import torch
        from PIL import Image, ImageOps

        path = input_file(image, self.extensions)
        try:
            with Image.open(path) as source:
                if source.width * source.height > 32_000_000 or max(source.size) > 3 * min(source.size):
                    raise ValueError(
                        "Use a portrait up to 32 megapixels with an aspect ratio within 3:1."
                    )
                if getattr(source, "n_frames", 1) != 1:
                    raise ValueError(
                        "Upload one still image. Export a single frame from this file first."
                    )
                oriented = ImageOps.exif_transpose(source)
                if "A" in oriented.getbands() or "transparency" in oriented.info:
                    rgba = oriented.convert("RGBA")
                    oriented = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
                pixels = np.array(oriented.convert("RGB"), dtype=np.float32)
        except (OSError, Image.DecompressionBombError) as exc:
            raise ValueError("Could not read the portrait. Try a smaller PNG or JPEG.") from exc
        return (torch.from_numpy(pixels).div_(255).unsqueeze(0),)


class JoiAvatarVoiceUpload(Upload):
    DESCRIPTION = (
        "Upload a voice recording. Mono and stereo are preserved. Surround audio is mixed to stereo."
    )
    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    field = "audio"
    extensions = AUDIO_FORMATS

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": (
                    choices(cls.extensions),
                    {
                        "audio_upload": True,
                        "tooltip": "Upload MP3, WAV, FLAC, M4A, AAC, Ogg, Opus, WebM, AIFF or WMA.",
                    },
                )
            }
        }

    def load(self, audio: str):
        import av
        import torch

        path = input_file(audio, self.extensions)
        chunks = []
        samples = 0
        try:
            with av.open(
                str(path),
                format=AUDIO_FORMATS[path.suffix.lower()],
                options={"protocol_whitelist": "file"},
            ) as container:
                if not container.streams.audio:
                    raise ValueError("The upload contains no audio track.")
                stream = container.streams.audio[0]
                rate = stream.codec_context.sample_rate
                if not rate or not 1 <= rate <= 384000:
                    raise ValueError("Unsupported sample rate. Export a 44.1 or 48 kHz WAV.")
                layout = "mono" if stream.codec_context.channels == 1 else "stereo"
                converter = av.AudioResampler(format="fltp", layout=layout, rate=rate)

                def append(frame):
                    nonlocal samples
                    for converted in converter.resample(frame):
                        samples += converted.samples
                        if samples > 600 * rate:
                            raise ValueError(
                                "The voice recording exceeds Joi's 600-second upload limit."
                            )
                        chunks.append(torch.from_numpy(converted.to_ndarray()))

                for frame in container.decode(stream):
                    append(frame)
                append(None)
        except (av.error.FFmpegError, OSError) as exc:
            raise ValueError("Could not decode the voice recording. Try MP3 or PCM WAV.") from exc
        if not samples:
            raise ValueError("The voice recording is empty.")
        return ({"waveform": torch.cat(chunks, dim=1).unsqueeze(0), "sample_rate": rate},)
