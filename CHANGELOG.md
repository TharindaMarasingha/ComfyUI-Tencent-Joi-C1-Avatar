# Changelog

## 0.3.4

Rewrote the README, installation and troubleshooting guides for new users. Fixed Decode Frames, and with it the upscale workflow, on ComfyUI versions without video cropping such as 0.35.0.

## 0.3.3

Installing 720p on Linux no longer stops with an NVFP4 error after the download. The worker uses W4A8, which it already fell back to during generation. The missing weights message now gives the exact command for the selected model.

## 0.3.2

Fixed the crash about two minutes into every generation. ComfyUI's cudaMallocAsync memory setting was passed on to the worker, where it breaks Joi's CUDA graphs. The worker now ignores it.

## 0.3.1

The GPU check now uses the CUDA architecture and memory instead of card names, so RTX PRO Blackwell and other cards Tencent's code supports are accepted.

## 0.3.0

Added a Model Loader node that replaces Runtime. Runtime stays registered as deprecated, so saved workflows still run. Renamed all nodes and the category to Tencent-Joi-C1-Avatar by Tharinda. Replaced install_runpod.sh with install.py, which ComfyUI-Manager runs automatically. It downloads Python 3.11 when missing and ignores the pip constraints in RunPod ComfyUI images, which blocked the worker's PyTorch. Voice Upload now has the same audio player and upload button as ComfyUI's Load Audio. Worker crash reports now show the error message instead of native stack frames.

## 0.2.0

Added Image Upload, Voice Upload and Save Video to the Joi Avatar category. Updated all four workflows and the GPU verification graph to use them. Saved MP4s appear in output/joi_avatar/exports.

## 0.1.0

Initial source release with five nodes, isolated CLI, Linux setup, upload preparation, three upstream profiles, MP4 validation, bounded decoding, four workflows and CPU and GPU verification utilities. GPU acceptance pending.
