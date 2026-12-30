# Installation

Review [third-party terms](THIRD_PARTY_NOTICES.md) before choosing a pod region. Use an existing Ubuntu x86_64 GPU pod and persistent /workspace storage. Confirm that the account running ComfyUI can read the checkout and models and write to the output and compiler cache directories. Use the same account for installation and execution where possible.

## RunPod

Extract the archive at /workspace/ComfyUI-Joi-Avatar. Run from that folder.

```bash
nvidia-smi
df -h /workspace
python3.11 --version
bash install_runpod.sh --dry-run
bash install_runpod.sh --install-prereqs
bash install_runpod.sh --diagnose
```

Automatic discovery checks /workspace/ComfyUI, /workspace/runpod-slim/ComfyUI, /workspace/ComfyUI/custom_nodes and checkout ancestors. On a 5090, this command selects a custom location and the optional 720p profile.

```bash
bash install_runpod.sh \
  --comfy-path /workspace/runpod-slim/ComfyUI \
  --runtime-path /workspace/joi-runtime/Joi-C1-Avatar \
  --model-path /workspace/runpod-slim/ComfyUI/models/joi_avatar \
  --profile recavsr720
```

| Option | Effect |
| --- | --- |
| --install-prereqs | Allow apt to install missing Git, FFmpeg, compiler and Python 3.11 packages as root. No driver replacement |
| --dry-run | Read-only discovery and plan when checkout already exists. No clone or package installation |
| --skip-models | Install and check runtime only. Prepare assets later |
| --existing | Reuse existing pinned checkout and interpreter without pip or clone. Combine with --verify-only to avoid downloading |
| --diagnose | Read-only dependency, inventory and device checks |
| --profile | sr528, h3only352 or recavsr720. Prepares only the chosen profile |
| --device | Visible index such as cuda:0 for installer checks and Runtime auto selection. JOI_DEVICE overrides the saved choice |

A successful install writes configs/local.json and links the source folder into ComfyUI unless installed there already. Re-running reuses assets and checks hashes. It never force-resets a checkout, replaces an existing custom node folder or restarts services.

If apt cannot provide Python 3.11, use an image with that interpreter or an existing standalone Python. On a host with [uv](https://docs.astral.sh/uv/concepts/python-versions/) available, you can install the base interpreter on the volume.

```bash
export UV_PYTHON_INSTALL_DIR=/workspace/python
uv python install 3.11
export JOI_PYTHON311="$(uv python find --managed-python 3.11)"
bash install_runpod.sh --install-prereqs
```

Keep the base interpreter on persistent storage or use the same pod image when resuming. The worker venv depends on it.

## Manual setup

Install the adapter itself directly under the existing custom_nodes directory or run the final linking step from its persistent source. Keep ComfyUI's interpreter unchanged. Use a fresh runtime path for the initial clone.

```bash
export COMFYUI_PATH=/workspace/ComfyUI
export JOI_RUNTIME_PATH=/workspace/joi-runtime/Joi-C1-Avatar
export JOI_MODEL_ROOT="$COMFYUI_PATH/models/joi_avatar"
export JOI_PROFILE=sr528
export JOI_HF_MIRROR=0
git clone --no-checkout https://github.com/Tencent/Joi-C1-Avatar.git "$JOI_RUNTIME_PATH"
cd "$JOI_RUNTIME_PATH"
git checkout --detach cf860e43271218f5876c626d09df2a1dc807246a
python3.11 skills/setup-joi-avatar-turbo/scripts/bootstrap.py plan --scope upload --profile "$JOI_PROFILE"
python3.11 skills/setup-joi-avatar-turbo/scripts/bootstrap.py install --scope upload --profile "$JOI_PROFILE"
source .venv/bin/activate
python run.py assets prepare --scope upload --profile "$JOI_PROFILE"
python run.py assets verify --scope upload --profile "$JOI_PROFILE"
deactivate
cd /workspace/ComfyUI-Joi-Avatar
bash install_runpod.sh --existing --verify-only
```

If you already have the official runtime, set the three paths above and run only the final installer command from this adapter. Set JOI_PYTHON to the absolute path of an alternate dedicated 3.11 interpreter if needed. The bootstrap-managed venv always lives inside Tencent's checkout. COMFYUI_PATH, JOI_RUNTIME_PATH, JOI_MODEL_ROOT, JOI_PROFILE and JOI_PYTHON override saved settings. JOI_PYTHON311 selects the base installer interpreter. JOI_TIMEOUT_SECONDS sets the offline job timeout, default 7200. ComfyUI's configured output directory determines the output root.

## Model preparation

```bash
cd /workspace/ComfyUI-Joi-Avatar
python3 scripts/download_models.py
python3 scripts/download_models.py --verify-only
python3 scripts/verify_installation.py
```

Use Python 3.10+ for the adapter's helper scripts. For a second profile pass --profile recavsr720 to download_models.py, then choose it in Runtime. Use --profile sr528 to add QuickSRNet after a 720-only setup.

The [official upload preparer](https://github.com/Tencent/Joi-C1-Avatar/blob/cf860e43271218f5876c626d09df2a1dc807246a/docs/weights.md) downloads Tencent files, H3 assets and vision shard, converts the Unsloth GGUF layer cache, and prepares profile-specific SR. It verifies SHA-256 against scripts/turbo_assets.json and probes CUDA. A recognized legacy TAEH3 may be upgraded by the official preparer. Back up custom files first. The plan estimates missing assets and converted layers. It excludes pip, compiler caches and working space.

Public files normally need no token. For restricted access run the worker venv's `hf auth login` interactively or supply HF_TOKEN through a secret manager only during preparation. Do not paste tokens into prompts or configuration files. The adapter disables automatic third-party mirror fallback. Avoid credentials in endpoint URLs. Rerun preparation after a network failure and retain the model directory including its hidden download cache. The hub client can resume where supported. Valid final assets are reused. Offline generation uses local files and does not run preparation.

## Registry and Manager

Install the source with Manager's Git workflow once a trusted remote exists, or extract into custom_nodes. The empty host requirements file is intentional. Run the separate installer manually. This source has no published identity. Before [Registry publication](https://docs.comfy.org/registry/specifications), add the real Repository URL under [project.urls] and assigned PublisherId under [tool.comfy] in pyproject.toml. Use a clean source checkout and review subprocess handling and the archive exclusions with the Registry scanner. No upload or publication is performed here.
