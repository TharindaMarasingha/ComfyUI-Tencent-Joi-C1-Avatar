<img width="500" height="500" alt="Red and White Video Centric Coming Soon Instagram Post" src="https://github.com/user-attachments/assets/83951424-46d4-4110-899e-7746d66cf3e7" />

# ComfyUI Tencent Joi C1-Avatar

**Turn one photo and one voice recording into a talking video, inside ComfyUI.**

This node pack runs [Tencent Joi C1-Avatar Turbo](https://huggingface.co/tencent/Joi-C1-Avatar). You upload a portrait and an audio clip, press Run, and get an MP4 with lip movement and sound. Made by Tharinda. Powered by MiniMax H3.

```mermaid
flowchart LR
    L[Model Loader] --> G[Generate]
    I[Image Upload] --> G
    V[Voice Upload] --> G
    P["Motion Prompt (optional)"] -.-> G
    G --> S[Save Video]
```

> [!IMPORTANT]
> **Read the license before you start.** The [MiniMax H3 agreement](https://github.com/Tencent/Joi-C1-Avatar/blob/cf860e43271218f5876c626d09df2a1dc807246a/LICENSE-Model.txt) excludes the EU, the UK, South Korea and the US, and it also limits how you use the videos. Check your own location, your server's region and your audience. See [third-party terms](THIRD_PARTY_NOTICES.md).

## 1. Check that your machine can run it

| You need | Details |
| --- | --- |
| **Linux** | 64-bit Ubuntu, such as a RunPod ComfyUI pod. Windows and Mac are not supported. |
| **A supported NVIDIA GPU** | See the next table. |
| **NVIDIA driver** | CUDA 12.8 or newer. Run `nvidia-smi` to see the version. |
| **150 GB of free disk** | The models alone take about 90 GB, or 100 GB with 720p. |
| **System RAM** | Tested with 50 GB. Smaller amounts are untested. |
| **A recent ComfyUI** | Tested with 0.35.0. |

| GPU | 352p | 540p | 720p |
| --- | --- | --- | --- |
| RTX PRO 5000 Blackwell 48 GB | Tested | Tested | Tested |
| RTX 5090, or another Blackwell card with 32 GB or more | Yes | Yes | Yes |
| RTX 50 series or RTX PRO Blackwell with 16 GB or more | Yes | Yes | No |
| RTX 4090 24 GB | Yes | Yes | No |
| RTX 3090, A40, A100 and other older cards, AMD | No | No | No |

"Yes" means Tencent's code supports the card, but no finished video has been confirmed with this node pack yet. An RTX 4090 crashed on versions before 0.3.2 and has not been retested since the fix.

> [!WARNING]
> **On RunPod, attach a network volume at `/workspace`.** Without one, stopping the pod deletes the installation and all the models.

## 2. Install

Open a terminal on the machine that runs ComfyUI. On RunPod, use JupyterLab or the web terminal. These commands match the RunPod ComfyUI template:

```bash
cd /workspace/runpod-slim/ComfyUI/custom_nodes
git clone https://github.com/TharindaMarasingha/ComfyUI-Tencent-Joi-C1-Avatar
cd ComfyUI-Tencent-Joi-C1-Avatar
../../.venv-cu128/bin/python -m pip install -r requirements.txt
../../.venv-cu128/bin/python install.py
```

If your ComfyUI is somewhere else, change the first path, and replace `../../.venv-cu128/bin/python` with the Python that starts your ComfyUI.

The installer downloads about 90 GB, so give it time. **It is finished when you see `CLI checks passed`.** Then restart ComfyUI and refresh your browser.

- **It stopped halfway?** Run the last command again. Finished downloads are kept.
- **Your ComfyUI is safe.** Joi gets its own separate Python environment, so your ComfyUI packages are not changed.
- **Prefer ComfyUI-Manager?** Choose **Install via Git URL** and paste this repository's address. Manager then runs the same installer. Some Manager security settings block this option. If yours does, use the commands above.

More options are in the [installation guide](INSTALL.md).

## 3. Make your first video

1. Download [basic_avatar.json](workflows/basic_avatar.json) and drag it onto the ComfyUI canvas.
2. In **Image Upload**, choose a portrait photo.
3. In **Voice Upload**, choose a short voice clip. Start with 5 to 10 seconds.
4. Leave **Model Loader** as it is.
5. Press **Run**.

The video appears in the **Save Video** node. The file is saved in `ComfyUI/output/joi_avatar/exports/`.

**How long does it take?** These are the times for a 5.9 second video on an RTX PRO 5000 Blackwell:

| Size | Total time | GPU memory used |
| --- | --- | --- |
| 540p | 2 min 11 s | 15 GB |
| 720p, first run | 6 min 27 s | 26 GB |

At 720p the progress bar stays near 19% for several minutes while the model is compiled. That is normal, so don't cancel it.

## Choose the video size

Pick the model in the **Model Loader** node.

| Model | Portrait video | Landscape video | Installed by default |
| --- | --- | --- | --- |
| Joi-C1-Avatar-Turbo 352p | 352 × 640 | 640 × 352 | Yes |
| **Joi-C1-Avatar-Turbo 540p** | 528 × 960 | 960 × 528 | Yes |
| Joi-C1-Avatar-Turbo 720p | 720 × 1280 | 1280 × 720 | No |

`auto (installed model)` uses the size chosen during installation, which is normally 540p. All videos are 24 fps.

**To add 720p**, run this in the node folder. It downloads another 10 GB:

```bash
python3 scripts/download_models.py --profile recavsr720
```

## Get better results

- **Photo:** use a sharp, well-lit face looking at the camera. The limit is 32 megapixels, and the long side can be at most 3 times the short side.
- **Voice:** use clear speech without music or noise. The limit is 10 minutes, but only short clips have been tested.
- **Motion prompt:** write one or two simple sentences, such as "The presenter looks into the camera and smiles gently while speaking." Ask for one or two movements per 5 seconds.
- **Try it short first.** Check a 5 second clip before you make a long one.

Tencent has a longer [prompt guide](https://github.com/Tencent/Joi-C1-Avatar/blob/cf860e43271218f5876c626d09df2a1dc807246a/docs/prompts.md).

## Ready-made workflows

| Workflow | Use it for |
| --- | --- |
| [Basic](workflows/basic_avatar.json) | Your first video. You write the prompt yourself. |
| [UGC creator](workflows/ugc_avatar.json) | A relaxed, social media style. |
| [Presenter](workflows/presenter_avatar.json) | A professional speaking style. |
| [Upscale](workflows/upscale_avatar.json) | Doubles the size of the first 24 frames. An example to build on, not for full videos. |

## The nodes

Find them in the node menu under **Tencent-Joi-C1-Avatar-by Tharinda**. Every name starts with "Tencent-Joi-C1-Avatar" and ends with "by Tharinda".

| Node | What it does |
| --- | --- |
| Model Loader | Chooses the video size, the GPU and the memory mode. Set `memory_mode` to `unload` if other ComfyUI models are using your GPU memory. |
| Image Upload | Loads a JPEG, PNG, WebP, BMP or TIFF photo. |
| Voice Upload | Loads and plays an MP3, WAV, FLAC, M4A, AAC, Ogg, Opus, WebM, AIFF or WMA file. |
| Motion Prompt | Offers 11 ready-made speaking styles. You can add your own instructions. |
| Generate | Makes the video. |
| Save Video | Saves the MP4 and shows a preview. |
| Decode Frames | Turns part of a video into images and matching audio for other nodes, up to 512 frames at a time. |
| Diagnostics | Checks the installation and prints a report. |

## If something goes wrong

| Message or problem | What to do |
| --- | --- |
| `Joi is not installed` | Run the last command from [step 2](#2-install) again and wait for `CLI checks passed`. |
| `missing or incorrect weights` | The models are missing or still downloading. Run the command shown in the message. |
| `Use an RTX 4090 class GPU…` or `720p needs an RTX 5090…` | Your GPU can't run that size. Choose a smaller one or another GPU. |
| `Only … MiB free` | Set `memory_mode` to `unload`, or close other programs using the GPU. |
| `cannot be accessed from Triton` | Your version is older than 0.3.2. [Update the node pack](#update). |
| The nodes don't appear | Restart ComfyUI, then refresh the browser. |

There is more in the [troubleshooting guide](TROUBLESHOOTING.md). If you [open an issue](https://github.com/TharindaMarasingha/ComfyUI-Tencent-Joi-C1-Avatar/issues), include your GPU model and the full error text. Remove private file names and prompts first.

## Update

```bash
cd /workspace/runpod-slim/ComfyUI/custom_nodes/ComfyUI-Tencent-Joi-C1-Avatar
git pull
```

Then restart ComfyUI. The models stay in place. The [changelog](CHANGELOG.md) lists what is new.

## Uninstall

Delete the node folder from `custom_nodes` and restart ComfyUI. To free the disk space too, delete `/workspace/joi-runtime` and `ComfyUI/models/joi_avatar`. Your finished videos stay in `ComfyUI/output/joi_avatar`.

## Use it responsibly

Only use photos and voices you have permission to use. Tell viewers that the video is AI-generated, and don't use it to impersonate or mislead anyone.

## License and credits

The code in this repository is under the [MIT license](LICENSE). The models are not: they come from Tencent, MiniMax, Qwen and others under [their own terms](THIRD_PARTY_NOTICES.md).

For developers: [how it works](ARCHITECTURE.md) · [test results](TESTING.md)
