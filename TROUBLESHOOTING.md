# Troubleshooting

## Start here

1. Read the error text in ComfyUI. It usually says what to do.
2. Run the check below in the node folder. It changes nothing.

```bash
python3 install.py --diagnose
```

3. For a failed video, open `ComfyUI/output/joi_avatar/<job>/worker.log`. The error message shows the exact path. The real cause is usually near the end.

On RunPod, keep the pod running until you have read or copied the log. Without a network volume, stopping the pod deletes it.

## Installation

| Problem | What to do |
| --- | --- |
| `Joi is not installed at …` | The installer didn't run or didn't finish. Run `install.py` again as shown in the [installation guide](INSTALL.md#install). |
| `N missing or incorrect weights` | Models are missing or still downloading. Run the command in the message and wait until it ends. |
| `Existing ComfyUI not found` | Add `--comfy-path` with the folder that contains ComfyUI's `main.py`. |
| `uv is missing` | Run `python -m pip install -r requirements.txt` with ComfyUI's Python, then run the installer again. |
| `ResolutionImpossible`, with two different torch versions | Your node pack is older than 0.3.0. [Update it](README.md#update). |
| An error that mentions `NVFP4`, after the download finishes | Your node pack is older than 0.3.3. Update it and run the command again. |
| `Insufficient space for planned model assets` | Free some disk space, or choose a bigger disk with `--model-path`. |
| `Choose an NVIDIA host with CUDA 12.8` | The machine's NVIDIA driver is too old. On RunPod, choose another pod and filter for CUDA 12.8 or newer. |
| Git, FFmpeg or a compiler is missing | Run the installer again with `--install-prereqs`. |
| FlashAttention fails to install | Run `ldd --version`. You need glibc 2.32 or newer, so use Ubuntu 22.04 or later. |
| The error mentions the checkout or its revision | Another version of Tencent's code is in that folder. Choose a new folder with `--runtime-path`. |
| Everything is gone after a pod restart | The pod had no network volume. Attach one at `/workspace` and install again. |

## The nodes

| Problem | What to do |
| --- | --- |
| The nodes don't appear | Restart ComfyUI and refresh the browser. Then look for `IMPORT FAILED` in the ComfyUI log. |
| No upload button or audio player | Refresh the browser with Ctrl+Shift+R. |
| Your file isn't in the list | Upload it with the button, or copy it to `ComfyUI/input` and refresh. |
| The audio file can't be read | Convert it to WAV or MP3. |
| No video preview | Check that Generate is connected to Save Video. The file may still be in `ComfyUI/output/joi_avatar/exports`. |

## Making a video

| Problem | What to do |
| --- | --- |
| `Use an RTX 4090 class GPU…` | Your GPU is not supported. See the [GPU table](README.md#1-check-that-your-machine-can-run-it). |
| `720p needs an RTX 5090…` | Choose 540p, or use a Blackwell GPU with 32 GB or more. |
| `Only … MiB free`, or CUDA out of memory | Set `memory_mode` to `unload` in the Model Loader. Close other programs using the GPU, or choose a smaller size. |
| `cannot be accessed from Triton`, or `CUDA error: invalid argument` | Your node pack is older than 0.3.2. Update it and restart ComfyUI. |
| The GPU is busy with another Joi job | Wait for the other video to finish. Only one can run on each GPU. |
| Progress stays near 19% at 720p | Wait. The model is being compiled, which took about 4 to 5 minutes in our test. |
| It stops after 2 hours | Set `JOI_TIMEOUT_SECONDS` to a higher number and restart ComfyUI. |
| The video is slightly longer than the audio | This is normal. Joi works in fixed groups of frames and pads the end. |
| The face or movement changes too much | Use a clearer photo, a shorter clip and a simpler prompt with one or two movements. |
| Decode Frames says the range is too large | Lower `frame_count`. Start with 24. |

## Still stuck?

[Open an issue](https://github.com/TharindaMarasingha/ComfyUI-Tencent-Joi-C1-Avatar/issues) with:

- your GPU model and ComfyUI version
- the output of `python3 install.py --diagnose`
- the full error text or `worker.log`

Logs can contain file names, folder paths and prompts. Remove anything private first.

For problems inside Tencent's code, see [Tencent's setup notes](https://github.com/Tencent/Joi-C1-Avatar/blob/cf860e43271218f5876c626d09df2a1dc807246a/skills/setup-joi-avatar-turbo/SKILL.md).
