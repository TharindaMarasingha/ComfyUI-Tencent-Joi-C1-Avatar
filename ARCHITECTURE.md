# Compatibility and design

Reviewed [Tencent cf860e4](https://github.com/Tencent/Joi-C1-Avatar/tree/cf860e43271218f5876c626d09df2a1dc807246a) and [ComfyUI 0.50.0 b123640](https://github.com/Comfy-Org/ComfyUI/tree/b1236404b5548be324833da7504bf4152eface82). These are the versions whose source was reviewed. See [test results](TESTING.md) for what has run on a GPU.

| Component | Contract |
| --- | --- |
| Host | Current ComfyUI, existing Python with torch, numpy, Pillow and PyAV. Legacy node mappings, latest VideoFromFile, SaveVideo preview |
| Worker | Linux x86_64 glibc ≥ 2.32, CPython 3.11, driver exposing CUDA ≥ 12.8, FFmpeg and ffprobe |
| Bootstrap | torch 2.8.0+cu128, torchvision 0.23.0+cu128, Triton 3.4.0, upstream FA2 wheel, comfy-kitchen 0.2.43 and requirements/turbo.txt. Upstream ranges can move |
| sr528 | Default QuickSRNet 1.5× after native 352, short side 528. RTX 4090 24 GB or Blackwell ≥16 GB |
| h3only352 | Same cards, native 352, no SR |
| recavsr720 | ReCaVSR-5B, 720 short side. Blackwell ≥32 GB, such as RTX 5090 |
| Optional | Standard IMAGE and AUDIO batches for VideoHelperSuite. No dependency on community wrappers |

The host validates operator-configured paths. A short probe in the worker environment queries PyTorch, driver, and scripts/turbo_assets.py inventory without loading a model. Setup runs the official plan, install, prepare and verify phases separately. The upload manifest includes VAE, Qwen, derived layers, core and optional SR. Fresh estimates include GGUF and the vision shard. Startup does no network or GPU work.

Generate holds a per-GPU OS lock during the worker lifetime. It writes a private RGB PNG and lossless PCM WAV and calls run.py infer once. infer_turbo.py runs prepare_input.py to completion before run_realtime_loop.py loads Packed44. The worker environment drops ComfyUI's PYTORCH_CUDA_ALLOC_CONF, because cudaMallocAsync breaks Triton calls during CUDA graph capture. It also sets JOI_H3_352_50SERIES_NVFP4=0, because the Linux install has no CUDA 13 cuBLASLt. The rest follows upstream: attention, warmup, temporal history and periodic clean KV refresh. Each child exits to release allocations. Progress uses H3_EVENT lines. ffprobe checks the original MP4 against the worker report. Decode requests only a bounded range and matching sound.

In scripts/serve_turbo.py finite generation still launches a subprocess and unloads the WebSocket runtime. Live sessions repeat a timeline or use streamed packets. Neither is a verified persistent replacement for finite upload generation with predictable GPU eviction. This release opens no server. The CLI deliberately exposes no seed control.

References include [model card](https://huggingface.co/tencent/Joi-C1-Avatar), [setup skill](https://github.com/Tencent/Joi-C1-Avatar/tree/cf860e43271218f5876c626d09df2a1dc807246a/skills/setup-joi-avatar-turbo), [workflow specification](https://docs.comfy.org/specs/workflow_json), [ComfyUI video nodes](https://github.com/Comfy-Org/ComfyUI/blob/b1236404b5548be324833da7504bf4152eface82/comfy_extras/nodes_video.py) and [VideoHelperSuite](https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite). A GitHub repository search for Joi-C1-Avatar plus ComfyUI found no matching dedicated wrapper during review.
