# ComfyUI-Joi-Avatar

Upload a portrait and a voice recording, generate a talking avatar with Tencent Joi C1-Avatar Turbo, then preview and save an MP4. All eight nodes are under **Joi Avatar**. Powered by MiniMax H3.

**Status** · CPU validation completed against the pinned source and ComfyUI 0.50.0. Linux installation, CUDA inference, visual quality, lip sync and sustained performance still require GPU testing. See [validation results](TESTING.md).

**Check deployment rights first.** The [H3 agreement](https://github.com/Tencent/Joi-C1-Avatar/blob/cf860e43271218f5876c626d09df2a1dc807246a/LICENSE-Model.txt) excludes the EU, UK, Republic of Korea and US and also restricts outputs. Check the pod region, your location, distribution and commercial terms. Read [third-party notices](THIRD_PARTY_NOTICES.md). Use portraits and recordings with permission and label AI-generated exports.

## What you need

- Existing Linux x86_64 ComfyUI with core Load Audio, VIDEO, Create Video and Save Video. The adapter uses the host's existing torch, NumPy, Pillow and PyAV.
- One supported NVIDIA GPU and a driver exposing CUDA 12.8 or later. Use an Ubuntu image with glibc ≥2.32, Git, a compiler, FFmpeg, ffprobe and CPython 3.11 with venv for the separate worker.
- Persistent storage. Tencent's fresh upload plan estimates **89.44 GiB** for sr528 or **99.53 GiB** for recavsr720. Budget additional space for dependencies, download caches, compilation and output. A practical starting allocation is 150 GiB free. Allow substantial system RAM for CPU prompt conditioning and the Qwen layer cache.

| Profile | Output for a landscape portrait | Target hardware per upstream |
| --- | --- | --- |
| sr528, default | 960 × 528, 540p class with QuickSRNet | RTX 4090 24 GB or RTX 50 series ≥16 GB |
| h3only352 | 640 × 352 native | Same |
| recavsr720 | 1280 × 720 with ReCaVSR-5B | RTX 5090 or 5090 D 32 GB |

Portrait orientation reverses dimensions. Square inputs use the short edge. The [model card](https://huggingface.co/tencent/Joi-C1-Avatar) reports generation throughput separately from playback. This revision encodes at 24 fps. We measure the file clock via ffprobe and retain the original H.264/AAC MP4.

## Quick install on RunPod

Upload the ZIP to persistent storage on an existing pod. Extract once to a new directory.

```bash
cd /workspace
unzip -n ComfyUI-Joi-Avatar.zip
cd ComfyUI-Joi-Avatar
bash install_runpod.sh --dry-run
bash install_runpod.sh --install-prereqs
bash install_runpod.sh --diagnose
```

The prerequisites flag permits apt installs as root. Omit it if prerequisites are present. If the image lacks Python 3.11 packages, [select a standalone interpreter](INSTALL.md). Restart ComfyUI manually once the installer finishes. The installer links this folder into custom_nodes. Keep the source folder in place.

For manual installation or machines with a pinned runtime, install the adapter in custom_nodes and follow [INSTALL.md](INSTALL.md). Run `python3 scripts/download_models.py` for model preparation and `python3 scripts/download_models.py --verify-only` for explicit SHA-256 and GPU checks after setup. No weights download on ComfyUI startup.

## First video

1. Drag [basic_avatar.json](workflows/basic_avatar.json) onto the canvas. Use **Joi Avatar Image Upload** to select a portrait and **Joi Avatar Voice Upload** to choose a short MP3 or WAV. Replace both example filenames.
2. Leave Runtime fields at their defaults. Enter a short prompt such as “The presenter looks into the camera and smiles gently while speaking.”
3. Queue the graph. Expect separate conditioning, warmup and generation phases. Use ComfyUI's interrupt control to cancel.
4. Inspect the **Joi Avatar Save Video** preview and listen to the result. The node writes a uniquely named MP4 to `output/joi_avatar/exports/` on the ComfyUI host. The original stays under `output/joi_avatar/<job>/` alongside worker.log, upstream.json and info.json.

For a new graph, connect the Image Upload, Voice Upload and Runtime outputs to Generate. Connect Generate's VIDEO to Save Video. The soundtrack is already embedded. Existing graphs using ComfyUI's core loaders and saver remain compatible.

## Nodes

| Node | Inputs and behavior | Outputs |
| --- | --- | --- |
| Joi Avatar Image Upload | Upload a JPEG, PNG, WebP, BMP or TIFF. Honors phone orientation and composites transparency on white. | RGB IMAGE |
| Joi Avatar Voice Upload | Upload MP3, WAV, FLAC, M4A, AAC, Ogg, Opus, WebM, AIFF or WMA. Uses the first audio track. | AUDIO |
| Joi Avatar Save Video | Connect VIDEO and choose a filename prefix without a directory or extension. Saves an MP4 with preview and reuses compatible streams. | Saved VIDEO, absolute video_path |
| Joi Avatar Runtime | Checks the configured worker, paths, upload inventory, CUDA, free memory and disk. Auto selects the first visible GPU and installed profile. CLI is the available backend. | JOI_RUNTIME, status |
| Joi Avatar Generate | One RGB-compatible IMAGE, one mono/stereo AUDIO and Runtime. Optional prompt, filename prefix and per-job profile. Each execution creates a new job. | File-backed VIDEO, original AUDIO, absolute path, JSON metrics, playback fps |
| Joi Avatar Decode Frames | Original generated VIDEO or absolute MP4 path within output/joi_avatar. Zero-based offset and up to 512 frames with a 1 GiB decoded batch limit. | Float BHWC IMAGE, stereo segment AUDIO, fps, count |
| Joi Avatar Motion Prompt | Pick a preset, optionally replace its wording and append details. Custom starts empty. | STRING |
| Joi Avatar Diagnostics | Run by itself or connect Runtime. Prints the report to the server console. Connect a text viewer for canvas display. | STRING |

Use a single image ≤32 megapixels with aspect ratio ≤3:1. Voice Upload preserves mono and stereo, mixes additional channels to stereo and limits recordings to 600 seconds. Codec availability depends on the host PyAV build. Uploaded originals remain in ComfyUI's input directory.

The adapter writes 24-bit WAV preserving the input rate. Tencent internally converts to 32 kHz stereo and aligns to at least 22 frames, then 17n+5 frames. A short padded tail is expected. Generate returns the audio it received. Decode returns audio from the selected video range.

## Workflows and prompts

- [Friendly UGC creator](workflows/ugc_avatar.json) uses an editable prompt and the built-in save preview. Try “The creator raises an eyebrow and leans forward slightly.”
- [Presenter](workflows/presenter_avatar.json) uses a professional speaking preset. Try “The presenter pauses and makes one small open-palm gesture.”
- [External upscale](workflows/upscale_avatar.json) connects core ImageScaleBy and CreateVideo to Joi Avatar Save Video after decoding the **first 24 frames**. Increase the count for a short clip within the RAM limit. The supplied 2× Lanczos operation doubles both dimensions. For exact 1080p or 4K, use a separate aspect-aware crop or pad and resize stage, or a suitable external video upscaler. A 2× 528p frame is 1056p.
- VideoHelperSuite is optional. Its video combine workflow can consume the decoded images, matching audio and fps. None of these graphs requires it.

Follow the [official prompt guide](https://github.com/Tencent/Joi-C1-Avatar/blob/cf860e43271218f5876c626d09df2a1dc807246a/docs/prompts.md). Start with one or two natural sentences and one or two actions per five seconds. Keep background, clothing and framing consistent. The singing preset describes motion for an authorized vocal track. No prompt guarantees identity consistency.

## Performance and limitations

Each job uses Tencent's upload encoder followed by its 44-layer worker, preserving attention, W4A8 and automatic NVFP4 routing. A Linux lock serializes access by rejecting concurrent jobs on the same GPU within a shared lock namespace. Other containers and unrelated GPU programs can still use VRAM. Select **unload** to evict ComfyUI models across all devices before inference. The default preserves resident models. Prefer sr528 on constrained cards.

The adapter sends the whole recording in one invocation. The pinned upload code caps input at 600 seconds. Duration, RAM use, identity consistency and GPU stability at that limit are untested. Warmup includes a full pass. No independent clip stitching, persistent service or seed control is provided. Use [troubleshooting](TROUBLESHOOTING.md) for memory errors, installation issues and diagnostics.

## Maintenance

For updates, stop queuing jobs, back up configs/local.json, update the adapter from your trusted source and review [CHANGELOG.md](CHANGELOG.md). Run the installer again. If the pinned revision changes, install it into a fresh runtime directory and point to the existing asset store after checking compatibility. Existing checkouts at another revision are rejected.

To uninstall, stop using the nodes and remove the ComfyUI custom_nodes link or installed package. Restart ComfyUI. The dedicated runtime, model directory, compiler caches and generated outputs remain. Remove them separately only if unshared and no longer needed.

[Architecture and dependencies](ARCHITECTURE.md) · [Installation](INSTALL.md) · [Testing](TESTING.md) · [MIT adapter license](LICENSE) · [Third-party terms](THIRD_PARTY_NOTICES.md)
