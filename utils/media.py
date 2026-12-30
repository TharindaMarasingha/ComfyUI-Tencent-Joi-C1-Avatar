"""Host-side tensor interchange. Optional imports stay off the node discovery path."""

from __future__ import annotations

import wave
from pathlib import Path


def write_image(image, path: Path) -> None:
    import torch
    from PIL import Image

    if image.ndim != 4 or image.size(0) != 1 or image.size(-1) not in (1, 3, 4):
        raise ValueError("Supply one portrait as IMAGE [1,H,W,1/3/4]. Select a single batch item.")
    _, height, width, _ = image.shape
    if (
        not min(height, width)
        or max(height, width) > 3 * min(height, width)
        or height * width > 32_000_000
    ):
        raise ValueError("Portrait must be at most 32 megapixels with aspect ratio within 3:1.")
    rgb = image[0].detach().cpu().float()
    if not torch.isfinite(rgb).all():
        raise ValueError("Portrait has non-finite pixels.")
    if rgb.size(-1) == 1:
        rgb = rgb.expand(-1, -1, 3)
    if rgb.size(-1) == 4:
        alpha = rgb[..., 3:].clamp(0, 1)
        rgb = rgb[..., :3] * alpha + (1 - alpha)
    Image.fromarray((rgb.clamp(0, 1) * 255).round().byte().numpy()).save(path, "PNG")


def write_audio(audio: dict, path: Path) -> float:
    import numpy as np
    import torch

    rate = audio.get("sample_rate")
    data = audio.get("waveform")
    if not isinstance(rate, int) or not 1 <= rate <= 384000 or not isinstance(data, torch.Tensor):
        raise ValueError("AUDIO requires a waveform tensor and a positive integer sample_rate.")
    if data.ndim == 2:
        data = data.unsqueeze(0)
    if data.ndim != 3 or data.shape[0] != 1 or data.shape[1] not in (1, 2):
        raise ValueError("Supply one mono or stereo AUDIO [1,channels,samples].")
    duration = data.shape[2] / rate
    if not 0 < duration <= 600:
        raise ValueError("The pinned upload encoder accepts up to 600 seconds of non-empty audio.")
    with wave.open(str(path), "wb") as stream:
        stream.setparams((data.size(1), 3, rate, 0, "NONE", "not compressed"))
        for block in data[0].detach().split(262144, dim=1):
            samples = block.cpu().float().T.contiguous().numpy()
            if not np.isfinite(samples).all():
                raise ValueError("Audio contains non-finite samples.")
            pcm = np.rint(samples * 8388608).clip(-8388608, 8388607).astype("<i4")
            stream.writeframesraw(pcm.view("u1").reshape(-1, 4)[:, :3].tobytes())
    return duration
