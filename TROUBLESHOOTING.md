# Troubleshooting

Run `python install.py --diagnose` in the adapter directory or queue Tencent-Joi-C1-Avatar Diagnostics by Tharinda. Check the ComfyUI console and the affected job's worker.log, upstream.json and info.json where available. Logs and ComfyUI history may contain personal data, paths and prompts. Remove sensitive information before sharing.

## Installation

| Symptom | Next action |
| --- | --- |
| ComfyUI missing or imports fail | Pass --comfy-path to the folder with main.py, folder_paths.py and custom_nodes. Avoid nested ZIP directories and duplicate copies. Check the symlink target and service account. Restart manually. Update ComfyUI if Load Audio or the current VIDEO API is missing. |
| Wrong Python | The installer uses python3.11 from PATH, or downloads its own copy beside the runtime. Set JOI_PYTHON311 to choose another one. Check the worker with `/workspace/joi-runtime/Joi-C1-Avatar/.venv/bin/python -V`. Never replace torch in the host environment. |
| Incorrect checkout | Use a new --runtime-path for the exact revision. The adapter rejects tracked changes. Fix ownership for the account running ComfyUI if Git reports dubious ownership. |
| FlashAttention wheel failure | Check Python 3.11, x86_64, `ldd --version` for glibc ≥2.32, CUDA ABI and access to GitHub releases. Retry bootstrap. For a custom compatible build, use --existing and run explicit verification. |
| Triton compilation errors | Check gcc, g++, Python headers, glibc and write and execute permissions for worker caches. Use a new writable TRITON_CACHE_DIR and TORCHINDUCTOR_CACHE_DIR after a GPU or driver change. Check the pinned torch 2.8.0+cu128 and Triton 3.4.0 versions. |
| CUDA driver or library failure | Confirm nvidia-smi works inside the pod and exposes a compatible host driver, with CUDA driver API ≥12080. Check container GPU assignment and LD_LIBRARY_PATH. Select a compatible pod image or host. Do not replace ComfyUI packages to fix driver issues. |
| Missing FFmpeg | Install the Ubuntu ffmpeg package with --install-prereqs. Verify `ffmpeg -version` and `ffprobe -version` from the service PATH. |
| Missing weights or failed SHA-256 | Check the absolute JOI_MODEL_ROOT and profile. Run `python3 scripts/download_models.py --verify-only`. Move only the specifically identified corrupt file aside after backup and repeat preparation. Keep converted layers and incomplete hub caches for reuse. |
| Hugging Face authorization or network error | Review repository access and terms. Authenticate via the worker's hf auth login on a trusted terminal. Remove incorrect endpoint overrides. Do not post secret values. Automatic mirror fallback is disabled here. |
| RunPod storage lost or full | Check `df -h /workspace`, quota and mount persistence. Keep worker, base Python and models on a retained volume. The estimates exclude compiler caches, pip and outputs. Reattach the same volume and recreate the link with --existing. |

## Generation

- **CUDA out of memory** · Inspect free memory with nvidia-smi. Use unload if ComfyUI can evict its current models. This affects all ComfyUI devices. Close competing jobs yourself, try sr528, or h3only352 if prepared. ReCaVSR needs substantial headroom. The adapter's preflight thresholds of 10,000 MiB and 27,000 MiB for 720p are conservative early checks and do not guarantee sufficient VRAM.
- **Busy GPU** · Wait for the other job to exit. Linux advisory locks release at exit. Do not delete active lock files. Locks coordinate adapters sharing /tmp. They cannot exclude other containers, unrelated jobs or a separately started studio.
- **Slow or timed out** · Check CPU load, RAM and free disk, then look for conditioning, warming and chunk events in worker.log. First compilation and the full warmup can dominate. Increase JOI_TIMEOUT_SECONDS on the host and restart ComfyUI if appropriate. An interrupt during a dependency check or metadata scan may wait for that bounded operation.
- **A/V sync or duration** · Compare input length, video duration, audio duration, start offsets and frame count in info.json. The upstream clock is 24 fps. Ignore per_loop_fps for playback. Frame alignment may pad the tail. Keep the embedded audio or use the matching Decode Frames audio range. Do not attach the entire source to a subset. If validation fails, inspect unverified.mp4 and the report. Stream timing does not establish perceptual lip sync.
- **Decode range too large** · Start at 24 frames. The tensor alone costs width × height × 12 bytes per frame. Reserve additional RAM for resizing and re-encoding. Use the original untrimmed VIDEO or its path.
- **Motion or identity drift** · Prefer a well-lit portrait, clear speech and one or two simple motions. Test short segments before committing to longer takes.
- **Upload button missing** · Restart ComfyUI and refresh the browser after updating. Add the new nodes from Tencent-Joi-C1-Avatar-by Tharinda. If your browser filters a file out, place it in ComfyUI input and refresh the file list. For unsupported audio codecs, export a PCM WAV.
- **Missing preview** · Connect VIDEO to Tencent-Joi-C1-Avatar Save Video by Tharinda. Verify ComfyUI can serve the configured output directory and the browser supports H.264/AAC. Check output/joi_avatar/exports on the ComfyUI host.

For isolated worker troubleshooting, follow [Tencent's setup skill](https://github.com/Tencent/Joi-C1-Avatar/blob/cf860e43271218f5876c626d09df2a1dc807246a/skills/setup-joi-avatar-turbo/SKILL.md).
