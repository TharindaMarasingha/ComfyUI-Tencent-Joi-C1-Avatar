# Installation guide

The [README](README.md#2-install) has the short version. This page covers RunPod setup, options, adding models and manual installation.

## Set up a RunPod pod

1. Read the [third-party terms](THIRD_PARTY_NOTICES.md) first, because they affect which region you can use.
2. Create a **network volume** of at least 150 GB. It keeps the installation and models when you stop the pod.
3. Choose a supported GPU, such as an RTX 4090, RTX 5090 or RTX PRO 5000 Blackwell.
4. In the pod filters, choose **CUDA 12.8** or newer.
5. Choose a ComfyUI template and attach the volume at `/workspace`.
6. When the pod is running, open its terminal and check the GPU and disk:

```bash
nvidia-smi
df -h /workspace
```

## Install

Run these with the Python that starts ComfyUI. On the RunPod ComfyUI template used for testing, that is `/workspace/runpod-slim/ComfyUI/.venv-cu128/bin/python`.

```bash
cd /workspace/runpod-slim/ComfyUI/custom_nodes
git clone https://github.com/TharindaMarasingha/ComfyUI-Tencent-Joi-C1-Avatar
cd ComfyUI-Tencent-Joi-C1-Avatar
../../.venv-cu128/bin/python -m pip install -r requirements.txt
../../.venv-cu128/bin/python install.py
```

When you see `CLI checks passed`, restart ComfyUI and refresh the browser.

If Git, FFmpeg or a compiler is missing, add `--install-prereqs` to the last command. This needs root on Ubuntu or Debian.

### What the installer does

1. Finds your ComfyUI folder.
2. Downloads Tencent's code, pinned to one tested version, to `/workspace/joi-runtime/Joi-C1-Avatar`.
3. Creates a separate Python 3.11 environment for it. If your machine has no Python 3.11, the installer downloads one with [uv](https://docs.astral.sh/uv/concepts/python-versions/).
4. Downloads the models to `ComfyUI/models/joi_avatar` and checks them.

It doesn't change ComfyUI's own packages, replace the NVIDIA driver or restart anything. You can run it again safely, because finished downloads are kept.

### If you don't use RunPod

The default folder is under `/workspace`. On another Linux machine, choose a folder you can write to:

```bash
python install.py --runtime-path ~/joi-runtime/Joi-C1-Avatar
```

Use the same user account to install and to run ComfyUI.

## Add another model

352p and 540p are installed by default. To add 720p, run this in the node folder, then choose 720p in the Model Loader:

```bash
python3 scripts/download_models.py --profile recavsr720
```

| Model in ComfyUI | Name in commands | Size of a full download |
| --- | --- | --- |
| 540p | `sr528` | 89 GiB |
| 352p | `h3only352` | 89 GiB |
| 720p | `recavsr720` | 100 GiB |

The models share most of their files, so adding 720p to an existing installation downloads only about 10 GiB. If you installed only 720p, run the same command with `sr528` to add 540p.

To check every file, which takes a few minutes, run `python3 scripts/download_models.py --verify-only`.

## Installer options

| Option | What it does |
| --- | --- |
| `--profile` | Model to install: `sr528`, `h3only352` or `recavsr720` |
| `--comfy-path` | Your ComfyUI folder, if it isn't found automatically |
| `--runtime-path` | Where to put Tencent's code and its Python environment |
| `--model-path` | Where to put the models |
| `--device` | GPU to use, such as `cuda:0` |
| `--install-prereqs` | Installs missing Git, FFmpeg and compiler packages with apt |
| `--dry-run` | Shows what would happen without changing anything |
| `--diagnose` | Checks the installation without changing anything |
| `--skip-models` | Installs everything except the models |
| `--existing` | Uses a Tencent checkout you already installed |
| `--verify-only` | Checks the models without downloading them |

The installer saves your choices in `configs/local.json`. These environment variables override them:

| Variable | Meaning |
| --- | --- |
| `COMFYUI_PATH` | ComfyUI folder |
| `JOI_RUNTIME_PATH` | Tencent's code |
| `JOI_MODEL_ROOT` | Models |
| `JOI_PROFILE` | Default model |
| `JOI_DEVICE` | Default GPU |
| `JOI_PYTHON` | Python environment that runs Joi |
| `JOI_PYTHON311` | Python 3.11 used to create that environment |
| `JOI_TIMEOUT_SECONDS` | Time limit for one video. The default is 7200 |

## Download problems

The model files are public and normally need no login. If Hugging Face asks for one, set `HF_TOKEN` only while downloading. Never put a token in a prompt, a workflow or a settings file.

After a network failure, run the same command again. Keep the hidden `.cache` folder inside the model folder, because it can hold partial downloads.

## Manual installation

Use this only if the installer doesn't work for you. It needs Python 3.11.

```bash
export COMFYUI_PATH=/workspace/runpod-slim/ComfyUI
export JOI_RUNTIME_PATH=/workspace/joi-runtime/Joi-C1-Avatar
export JOI_MODEL_ROOT="$COMFYUI_PATH/models/joi_avatar"
export JOI_PROFILE=sr528
export JOI_HF_MIRROR=0
export JOI_H3_352_50SERIES_NVFP4=0
unset PIP_CONSTRAINT PIP_BUILD_CONSTRAINT
git clone --no-checkout https://github.com/Tencent/Joi-C1-Avatar.git "$JOI_RUNTIME_PATH"
cd "$JOI_RUNTIME_PATH"
git checkout --detach cf860e43271218f5876c626d09df2a1dc807246a
python3.11 skills/setup-joi-avatar-turbo/scripts/bootstrap.py install --scope upload --profile "$JOI_PROFILE"
.venv/bin/python run.py assets prepare --scope upload --profile "$JOI_PROFILE"
cd "$COMFYUI_PATH/custom_nodes/ComfyUI-Tencent-Joi-C1-Avatar"
python3 install.py --existing --verify-only
```

Two of these lines matter on RunPod. `unset PIP_CONSTRAINT` removes a RunPod setting that blocks Joi's PyTorch version. `JOI_H3_352_50SERIES_NVFP4=0` avoids a check that fails on Linux with Blackwell GPUs.
