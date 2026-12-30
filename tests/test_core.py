import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch
from PIL import Image

from scripts.entry import ROOT, package

# isort: split
from joi_nodes.backend.cli_backend import Events, command, generate, safe_prefix
from joi_nodes.backend.config import Runtime, configure
from joi_nodes.backend.process_manager import redact, run_stream
from joi_nodes.backend.runtime_manager import diagnostics, hardware_error
from joi_nodes.nodes.motion_prompt import PRESETS, JoiAvatarMotionPrompt
from joi_nodes.utils.media import write_audio, write_image
from joi_nodes.utils.video import checked_path, decode_range, inspect_video, validate_output


class Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="Joi 你好 ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.rt = Runtime(self.root, self.root, self.root / "python", "sr528", "0", "preserve")
        self.img = torch.rand(1, 12, 10, 3)
        self.audio = {"sample_rate": 44100, "waveform": torch.rand(1, 2, 44100) * 2 - 1}

    def test_registry(self):
        self.assertEqual(len(package.NODE_CLASS_MAPPINGS), 8)
        for key, node in package.NODE_CLASS_MAPPINGS.items():
            self.assertTrue(package.NODE_DISPLAY_NAME_MAPPINGS[key].startswith("Joi Avatar"))
            self.assertIn("required", node.INPUT_TYPES())
            self.assertTrue(hasattr(node, node.FUNCTION))
            self.assertEqual(node.CATEGORY, "Joi Avatar")

    def test_prompts(self):
        self.assertEqual(len(PRESETS), 12)
        self.assertEqual(JoiAvatarMotionPrompt().compose("Custom", "🙂\n動作"), ("🙂\n動作",))
        self.assertEqual(JoiAvatarMotionPrompt().compose("Gentle smile", "二", "one"), ("one\n二",))

    def test_image(self):
        path = self.root / "顔.png"
        for channels in (1, 3, 4):
            data = torch.ones(1, 8, 8, channels) * 0.5
            write_image(data, path)
            with Image.open(path) as im:
                self.assertEqual(im.mode, "RGB")
                self.assertEqual(im.getpixel((0, 0))[0], 191 if channels == 4 else 128)
        with self.assertRaises(ValueError):
            write_image(self.img.repeat(2, 1, 1, 1), path)

    def test_audio(self):
        import wave

        for channels in (1, 2):
            for rate in (16000, 44100, 48000):
                path = self.root / "音声.wav"
                data = self.audio["waveform"][:, :channels]
                self.assertAlmostEqual(
                    write_audio(dict(waveform=data, sample_rate=rate), path), 44100 / rate
                )
                with wave.open(str(path), "rb") as stream:
                    self.assertEqual((stream.getnchannels(), stream.getframerate()), (channels, rate))
                raw = subprocess.check_output(
                    ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-"]
                )
                np.testing.assert_allclose(
                    np.frombuffer(raw, "<f4").reshape(-1, channels), data[0].T.numpy(), atol=2e-7
                )

    def test_invalid_audio(self):
        for shape in ((2, 1, 10), (1, 3, 10), (1, 2, 0), (1, 1, 601)):
            with self.assertRaises(ValueError):
                write_audio(dict(waveform=torch.zeros(*shape), sample_rate=1), self.root / "x.wav")

    def test_paths(self):
        for value in ("../x", "/etc", "..", "a\\x", "a:x", ""):
            with self.assertRaises(ValueError):
                safe_prefix(value)
        self.assertEqual(safe_prefix("夜の 声"), "夜の 声")
        with self.assertRaises(ValueError):
            configure(self.root, runtime_path=str(self.root / "untrusted"))
        file = self.root / "valid.mp4"
        file.touch()
        self.assertEqual(checked_path(self.root, str(file)), file.resolve())
        with self.assertRaises(ValueError):
            checked_path(self.root / "sub", str(file))

    def test_command(self):
        prompt = "--model-root\n語 $() ' x"
        args = command(self.rt, self.root, prompt)
        self.assertIn("--prompt=" + prompt, args)
        self.assertNotIn("--seed", args)
        self.assertEqual(args[args.index("--image") + 1], str(self.root / "portrait.png"))

    def test_runtime_missing(self):
        report, errors = diagnostics(self.rt)
        self.assertTrue(errors)
        self.assertIn("checkout", report)

    def test_weights_missing(self):
        details = dict(
            python="3.11.5",
            torch="2.8",
            cuda="12.8",
            driver_api=12080,
            free_gib=90,
            missing=["weights/turbo/avatar.pt"],
            errors=[],
            modules=[],
        )
        with (
            patch("joi_nodes.backend.runtime_manager.check_repo"),
            patch("joi_nodes.backend.runtime_manager.probe", return_value=details),
        ):
            self.assertIn("avatar.pt", diagnostics(self.rt)[0])

    def test_hardware(self):
        self.assertTrue(hardware_error("RTX 4090", 24564, "recavsr720"))
        self.assertFalse(hardware_error("NVIDIA GeForce RTX 5090 D", 32000, "recavsr720"))
        self.assertFalse(hardware_error("RTX 5080", 16000, "sr528"))
        self.assertTrue(hardware_error("RTX 5070", 12000, "sr528"))

    def test_failure(self):
        lines = []
        with self.assertRaisesRegex(RuntimeError, "Free VRAM"):
            run_stream(
                [sys.executable, "-c", "print('CUDA out of memory hf_exampletoken');exit(9)"],
                self.root,
                os.environ.copy(),
                lines.append,
                timeout=10,
            )
        self.assertNotIn("exampletoken", str(lines))
        with patch.dict(os.environ, {"HF_TOKEN": "private_value"}):
            self.assertEqual(redact("private_value"), "[redacted]")
            self.assertNotIn("HF_TOKEN", self.rt.environment())

    def test_cancel_and_timeout(self):
        args = [sys.executable, "-uc", "import time;print('started');time.sleep(20)"]
        lines = []

        def stop():
            if lines:
                raise InterruptedError("cancel")

        with self.assertRaises(InterruptedError):
            run_stream(args, self.root, os.environ.copy(), lines.append, timeout=10, interrupt=stop)
        with self.assertRaises(TimeoutError):
            run_stream(args, self.root, os.environ.copy(), lines.append, timeout=0.15)

    def test_cleanup_on_failure(self):
        import contextlib

        def preflight(rt, details):
            details.update(uuid="gpu", free_mib=23500)
            return "", []

        with (
            patch("joi_nodes.backend.cli_backend.diagnostics", preflight),
            patch("joi_nodes.backend.cli_backend.device_lock", return_value=contextlib.nullcontext()),
            patch("joi_nodes.backend.cli_backend.run_stream", side_effect=InterruptedError),
        ):
            with self.assertRaises(InterruptedError):
                generate(self.rt, self.img, self.audio, "", "test", self.root)
        self.assertEqual([p.name for p in self.root.rglob("*") if p.is_file()], ["worker.log"])

    def test_progress(self):
        values = []
        event = Events(values.append)
        for msg in [
            dict(kind="phase", phase="warming", warmup_total=2),
            dict(kind="warmup", warmup_done=2),
            dict(kind="phase", phase="streaming"),
            dict(kind="chunk", index=2),
        ]:
            event("H3_EVENT " + json.dumps(msg))
        self.assertEqual(values, [15, 53, 54, 96])

    def test_media_fixture(self):
        # Deterministic codec test pattern only. This never substitutes for an avatar worker.
        path = self.root / "試験 video.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=160x96:rate=24:duration=2",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=400:sample_rate=32000:duration=2",
                "-ac",
                "2",
                "-c:a",
                "aac",
                "-c:v",
                "libx264",
                "-bf",
                "0",
                "-g",
                "12",
                "-movflags",
                "empty_moov+frag_keyframe+default_base_moof",
                "-video_track_timescale",
                "24000",
                str(path),
            ],
            check=True,
        )
        meta = inspect_video(path)
        self.assertEqual(meta["frame_count"], 48)
        self.assertEqual(meta["fps"], 24)
        frames, audio, fps, count = decode_range(path, 21, 9)
        import av

        with av.open(str(path)) as container:
            expected = next(frame for i, frame in enumerate(container.decode(video=0)) if i == 21)
            np.testing.assert_array_equal(
                (frames[0] * 255).byte().numpy(), expected.to_ndarray(format="rgb24")
            )
        self.assertEqual(tuple(frames.shape), (9, 96, 160, 3))
        self.assertEqual(
            tuple(audio["waveform"].shape), (1, 2, round(30 * 32000 / fps) - round(21 * 32000 / fps))
        )
        self.assertEqual(decode_range(path, 45, 12)[-1], 3)
        with self.assertRaises(ValueError):
            decode_range(path, 48, 1)

    def test_report(self):
        meta = dict(fps=24, width=960, height=528, frame_count=124, duration=124 / 24)
        report = dict(width=960, height=528, video_frames=124)
        validate_output(meta, report, "sr528", 5)
        with self.assertRaises(ValueError):
            validate_output(meta, report, "sr528", 9)

    def test_workflows(self):
        paths = list((ROOT / "workflows").glob("*.json"))
        self.assertEqual(len(paths), 4)
        for path in paths:
            graph = json.loads(path.read_text())
            nodes = {node["id"]: node for node in graph["nodes"]}
            self.assertEqual(graph["version"], 0.4)
            self.assertEqual(nodes[graph["last_node_id"]]["type"], "JoiAvatarSaveVideo")
            self.assertTrue(
                {"JoiAvatarVoiceUpload", "JoiAvatarImageUpload"} <= {n["type"] for n in nodes.values()}
            )
            for link, src, out, dst, slot, kind in graph["links"]:
                a, b = nodes[src]["outputs"][out], nodes[dst]["inputs"][slot]
                self.assertEqual(a["type"], kind)
                self.assertEqual(b["type"], kind)
                self.assertEqual(b["link"], link)
                self.assertIn(link, a["links"])

    @unittest.skipUnless(
        os.getenv("JOI_SOURCE_TEST"), "set JOI_SOURCE_TEST to a pinned official checkout"
    )
    def test_official_parser(self):
        from joi_nodes.backend.model_manager import plan
        from joi_nodes.backend.runtime_manager import check_repo, probe

        for profile in ("sr528", "h3only352", "recavsr720"):
            rt = Runtime(
                Path(os.environ["JOI_SOURCE_TEST"]).resolve(),
                self.root,
                Path(sys.executable),
                profile,
                "0",
                "preserve",
            )
            check_repo(rt)
            missing = probe(rt)["missing"]
            self.assertIn("weights/turbo/avatar.pt", missing)
            self.assertEqual(any("quicksrnet" in path for path in missing), profile == "sr528")
            self.assertEqual(any("recavsr" in path for path in missing), profile == "recavsr720")
            args = command(rt, self.root, "--model-root\n語")
            data = json.loads(
                subprocess.check_output(
                    args + ["--dry-run"], cwd=rt.repo, env=rt.environment(), timeout=45
                )
            )
            self.assertEqual(data["profile"], profile)
            self.assertEqual(Path(data["command"][-1]), self.root / f"avatar_custom_{profile}.mp4")
            self.assertGreater(plan(rt, sys.executable)["estimated_asset_gib"], 80)
