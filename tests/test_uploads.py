"""Real media decoders with a temporary ComfyUI input/output root."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import torch
from PIL import Image

from scripts.entry import package


class UploadTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.inputs = self.root / "input"
        self.inputs.mkdir()
        paths = SimpleNamespace(
            get_input_directory=lambda: str(self.inputs),
            get_output_directory=lambda: str(self.root / "output"),
        )
        modules = patch.dict(sys.modules, {"folder_paths": paths})
        modules.start()
        self.addCleanup(modules.stop)
        nodes = package.NODE_CLASS_MAPPINGS
        self.photo = nodes["JoiAvatarImageUpload"]()
        self.voice = nodes["JoiAvatarVoiceUpload"]()
        self.save = nodes["JoiAvatarSaveVideo"]()

    def test_portrait_and_cache(self):
        name = "portrait 画像.png"
        path = self.inputs / name
        Image.new("RGBA", (20, 30), (10, 20, 30, 0)).save(path)
        choices, options = self.photo.INPUT_TYPES()["required"]["image"]
        self.assertIn(name, choices)
        self.assertTrue(options["image_upload"])
        first = self.photo.IS_CHANGED(image=name)
        (pixels,) = self.photo.load(name)
        self.assertEqual(tuple(pixels.shape), (1, 30, 20, 3))
        self.assertTrue(torch.all(pixels == 1))
        Image.new("RGB", (20, 30), "red").save(path)
        self.assertNotEqual(first, self.photo.IS_CHANGED(image=name))
        self.assertEqual(self.photo.load(name + " [input]")[0][0, 0, 0].tolist(), [1, 0, 0])

    def test_oriented_jpeg(self):
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (32, 20), "green").save(self.inputs / "phone.jpg", exif=exif)
        self.assertEqual(tuple(self.photo.load("phone.jpg")[0].shape), (1, 32, 20, 3))

    def test_audio_formats(self):
        for suffix in ("mp3", "wav", "flac", "ogg", "m4a", "aac", "opus", "webm", "wma", "aiff"):
            with self.subTest(suffix=suffix):
                name = "音声 sample." + suffix
                path = self.inputs / name
                subprocess.run(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        "-f",
                        "lavfi",
                        "-i",
                        "sine=frequency=330:sample_rate=48000:duration=0.25",
                        "-ac",
                        "2",
                        str(path),
                    ],
                    check=True,
                )
                choices, options = self.voice.INPUT_TYPES()["required"]["audio"]
                self.assertTrue(options["audio_upload"])
                self.assertIn(name, choices)
                (audio,) = self.voice.load(name)
                self.assertEqual(audio["sample_rate"], 48000)
                waveform = audio["waveform"]
                self.assertEqual(tuple(waveform.shape[:2]), (1, 2))
                self.assertGreater(waveform.shape[2], 8000)
                self.assertEqual(waveform.dtype, torch.float32)
                self.assertGreater(float(waveform.abs().max()), 0.01)
                self.assertTrue(path.is_file())

    def test_reject_invalid_inputs(self):
        outside = self.root / "outside.wav"
        outside.touch()
        for name in ("../outside.wav", str(outside), "missing.wav", "bad.wav [output]", "voice.py", ""):
            self.assertIsInstance(self.voice.VALIDATE_INPUTS(audio=name), str)
        self.assertTrue(outside.exists())
        for loader, name in ((self.voice, "bad.mp3"), (self.photo, "bad.png")):
            (self.inputs / name).write_bytes(b"broken")
            with self.assertRaises(ValueError):
                loader.load(name)

    def test_export_failure_cleanup(self):
        class BrokenVideo:
            def save_to(self, path, **kwargs):
                Path(path).write_bytes(b"partial")
                raise OSError("disk full")

        api = SimpleNamespace(
            InputImpl=None,
            io=None,
            ui=None,
            Types=SimpleNamespace(
                VideoContainer=SimpleNamespace(MP4="mp4"), VideoCodec=SimpleNamespace(AUTO="auto")
            ),
        )
        with patch.dict(sys.modules, {"comfy_api.latest": api}):
            with self.assertRaises(ValueError):
                self.save.save(BrokenVideo(), "../unsafe")
            with self.assertRaisesRegex(OSError, "disk full"):
                self.save.save(BrokenVideo(), "valid")
        self.assertEqual(list((self.root / "output/joi_avatar/exports").iterdir()), [])
