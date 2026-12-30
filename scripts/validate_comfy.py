"""Offline CPU validation against an actual checkout, including media I/O."""

import asyncio
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

root = Path(__file__).resolve().parents[1]
checkout = Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0, str(checkout))
sys.argv = ["main.py", "--cpu", "--disable-metadata"]
import comfy.options

comfy.options.enable_args_parsing()
import execution
import folder_paths
from comfy_api.latest import InputImpl
from PIL import Image

import nodes

WIDGETS = {
    "LoadImage": ["image"],
    "LoadAudio": ["audio"],
    "JoiAvatarGenerate": ["motion_prompt", "output_prefix", "resolution_profile"],
    "JoiAvatarRuntime": [
        "runtime_path",
        "model_directory",
        "device",
        "inference_backend",
        "resolution_profile",
        "memory_mode",
    ],
    "JoiAvatarMotionPrompt": ["preset", "instructions", "override"],
    "JoiAvatarDecodeFrames": ["start_frame", "frame_count", "video_path"],
    "ImageScaleBy": ["upscale_method", "scale_by"],
    "CreateVideo": ["fps", "bit_depth", "color_space", "chroma_subsampling", "codec"],
    "SaveVideo": ["filename_prefix", "format", "format.codec"],
}


def as_prompt(graph):
    prompt = {}
    links = {link[0]: link for link in graph["links"]}
    for node in graph["nodes"]:
        name = node["type"]
        cls = nodes.NODE_CLASS_MAPPINGS[name]
        schema = cls.INPUT_TYPES()
        known = {**schema.get("required", {}), **schema.get("optional", {})}
        values = node["widgets_values"]
        keys = WIDGETS[name]
        assert len(values) == len(keys) + int(name in ("LoadAudio", "LoadImage")), name
        fields = dict(zip(keys, values))
        for key in fields:
            if key != "format.codec":
                assert key in known, (name, key, known)
        for port in node["inputs"]:
            key = port["name"]
            assert known[key][0] == port["type"], (name, port, known)
            _, source, index, *_ = links[port["link"]]
            fields[key] = [str(source), index]
        assert list(cls.RETURN_TYPES) == [port["type"] for port in node["outputs"]], name
        prompt[str(node["id"])] = dict(class_type=name, inputs=fields)
    return prompt


async def main(tmp):
    folder_paths.set_input_directory(str(tmp))
    folder_paths.set_output_directory(str(tmp))
    Image.new("RGB", (40, 64), "gray").save(tmp / "portrait.png")
    with wave.open(str(tmp / "speech.wav"), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "uncompressed"))
        wav.writeframes(bytes(32000))
    for module in ("nodes_video.py", "nodes_audio.py"):
        assert await nodes.load_custom_node(
            str(checkout / "comfy_extras" / module), module_parent="comfy_extras"
        )
    assert await nodes.load_custom_node(str(root))
    from types import SimpleNamespace

    from benchmark import benchmark_graph

    args = SimpleNamespace(device="auto", profile="auto", memory="preserve")
    graph = benchmark_graph(args, "portrait.png", "speech.wav", "Natural talking")
    valid, error, outputs, issues = await execution.validate_prompt("joi-benchmark", graph, None)
    assert valid and outputs and not issues, (error, issues)
    print("Benchmark queue prompt validated")
    registry = nodes.NODE_CLASS_MAPPINGS
    photo, _ = registry["LoadImage"]().load_image("portrait.png")
    sound = registry["LoadAudio"].execute("speech.wav").result[0]
    assert photo.shape == (1, 64, 40, 3) and sound["sample_rate"] == 16000
    for path in sorted((root / "workflows").glob("*.json")):
        prompt = as_prompt(json.loads(path.read_text()))
        valid, error, outputs, issues = await execution.validate_prompt("joi-test", prompt, None)
        assert valid and outputs and not issues, (error, issues)
        print("Validated", path.name)
    # Exercise VIDEO, preview, audio and range decoding on a codec test pattern.
    output = tmp / "joi_avatar"
    output.mkdir()
    path = output / "pattern.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=160x96:rate=24:duration=1",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=32000:cl=stereo",
            "-t",
            "1",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(path),
        ],
        check=True,
    )
    video = InputImpl.VideoFromFile(str(path))
    images, audio, fps, n = nodes.NODE_CLASS_MAPPINGS["JoiAvatarDecodeFrames"]().run(2, 6, video=video)
    assert n == 6 and fps == 24 and images.shape[0] == 6 and audio["waveform"].shape[-1] == 8000
    result = nodes.NODE_CLASS_MAPPINGS["SaveVideo"].execute(video, "check", "mp4")
    assert list(tmp.glob("check*.mp4")) and result.ui
    scaled = registry["ImageScaleBy"]().upscale(images, "lanczos", 2.0)[0]
    combined = registry["CreateVideo"].execute(scaled, fps, audio).result[0]
    registry["SaveVideo"].execute(combined, "combined", "mp4")
    exported = InputImpl.VideoFromFile(str(next(tmp.glob("combined*.mp4"))))
    assert exported.get_dimensions() == (320, 192)
    print("Core loaders, ImageScaleBy, CreateVideo and scaled export passed")
    print("ComfyUI VIDEO range, audio, SaveVideo and preview passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(main(Path(tmp)))
