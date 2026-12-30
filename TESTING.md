# Validation record

Source review and CPU checks were performed on a Windows host with CPython 3.14.3, torch 2.12.0+cpu, FFmpeg, ffprobe and a separate ComfyUI validation environment. No NVIDIA device was exposed. The host Python version used for adapter tests differs from the required 3.11 worker.

| Check | Result |
| --- | --- |
| CPU unittest suite | 23 passed with JOI_SOURCE_TEST pointing to Tencent cf860e43271218f5876c626d09df2a1dc807246a |
| Uploads | JPEG orientation, PNG alpha compositing, file-change detection and real MP3, WAV, FLAC, Ogg, M4A, AAC, Opus, WebM, WMA and AIFF decoding passed |
| Official CLI | Real infer --dry-run and bootstrap plan --scope upload for sr528, h3only352 and recavsr720. Fresh plans reported 89.44, 89.44 and 99.53 GiB |
| Media | RGB, grayscale and RGBA conversion, mono and stereo PCM round trips at 16, 44.1 and 48 kHz, fragmented H.264/AAC timing, exact frame selection and audio length |
| Safety | Unicode and spaced paths, prefix validation, missing files, process failure, cancellation, timeout, redaction and temporary cleanup tested |
| Workflow structure | Four files passed the [official v0.4 JSON schema](https://docs.comfy.org/specs/workflow_json_0.4) and socket checks |
| ComfyUI b1236404b5548be324833da7504bf4152eface82 | Loaded all eight Joi nodes. Validated all four workflows and the benchmark prompt. Tested Joi uploads, VideoFromFile range decoding, repeated Joi MP4 saves with preview metadata, full audio and video decode, and scaled export from CreateVideo |
| Installer | Bash syntax and offline discovery with the pinned checkout checked. Diagnostics identified the absent GPU tooling and worker |
| Outstanding | Browser canvas and queue behavior, Linux setup, downloads, CUDA kernels, GPU lock contention and process-tree cleanup, all avatar generation, peak VRAM and quality |

CPU media tests use disposable codec patterns. No test-generated media represents an avatar result. Workflow validation translates widget values to API inputs with the supplied mapping. It does not exercise browser serialization or drag-and-drop.

## Repeat CPU tests

From the adapter root, use the existing ComfyUI Python environment with FFmpeg available. Set JOI_SOURCE_TEST to enable the official parser and missing-asset checks. The latter use an empty temporary model directory.

```bash
export JOI_SOURCE_TEST=/workspace/joi-runtime/Joi-C1-Avatar
python -m unittest discover -s tests -v
python scripts/validate_comfy.py /workspace/ComfyUI
bash -n install_runpod.sh
```

## GPU verification

Start the tested ComfyUI version locally. Keep the queue idle and confirm the adapter and worker have access to the same storage. Use consented source files, ideally a short clear portrait recording for the first smoke test. No material is submitted outside the local server. The script stages new copies in a private subdirectory of ComfyUI input and removes them after testing. It leaves both generated MP4s and reports. Run the following from the adapter root.

```bash
python3 scripts/benchmark.py --portrait /workspace/media/portrait.png \
  --audio /workspace/media/voice.wav --seconds 5
```

For the extended suite supply at least 60 seconds of speech. Omit 60 if memory or time is limited. Each run repeats the first duration with a second prompt. The optional landscape input adds a separate case. The interruption test targets only its own prompt ID and requires the current ComfyUI job cancellation endpoint.

```bash
python3 scripts/benchmark.py --portrait /workspace/media/portrait.png \
  --landscape /workspace/media/landscape.png --audio /workspace/media/voice.wav \
  --seconds 5 30 60 --interrupt-after 30 --memory unload
```

Use --input and --output for custom ComfyUI directories, --port for the local HTTP port and --profile recavsr720 on a prepared 5090. The command requires local access to the ComfyUI queue API. It checks both streams with ffprobe, fully decodes both files with FFmpeg and saves benchmark.json beside each original. Inspect the recorded GPU, available RAM, before and after VRAM, upstream sampled board and allocator peaks, dimensions, durations, playback fps, frame count and timing. Real-time factor is adapter elapsed seconds divided by MP4 duration. Worker startup through backbone load includes preparation inside run_realtime_loop and is not an isolated weights-only measurement. Generation time excludes warmup. Missing upstream samples remain unset.

Compare repeated runs and watch the clips at normal speed for mouth timing, head motion, continuity and identity, including the start and end. Hardware-specific performance and quality remain unverified until those tests run.
