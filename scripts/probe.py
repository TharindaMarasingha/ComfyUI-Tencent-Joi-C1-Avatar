"""Executed by the isolated interpreter from the trusted Tencent checkout."""

import ctypes
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "scripts"))
import turbo_assets as assets

assets.setup_sys_path()

profile = sys.argv[1]
status = assets.inventory()
groups = assets.groups("upload", profile)
missing = [
    name
    for key in groups
    for name in status["missing"][key]
    if profile == "sr528" or name != assets.QUICKSR_NAME
]
modules = status["modules"]["core"]
if profile == "recavsr720":
    modules += status["modules"]["recavsr720"]
info = dict(python=status["python"], missing=missing, modules=modules, free_gib=status["free_gib"])
errors = []
try:
    import torch

    info.update(torch=torch.__version__, cuda=torch.version.cuda)
    version = ctypes.c_int()
    if ctypes.CDLL("libcuda.so.1").cuDriverGetVersion(ctypes.byref(version)) != 0:
        raise RuntimeError("NVIDIA driver query failed")
    info["driver_api"] = version.value
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable in worker PyTorch")
    props = torch.cuda.get_device_properties(0)
    free, total = torch.cuda.mem_get_info(0)
    info.update(
        name=props.name,
        uuid=str(getattr(props, "uuid", "single-worker")),
        total_mib=total // 2**20,
        free_mib=free // 2**20,
        sm=props.major * 10 + props.minor,
    )
    if not modules:
        import importlib

        for module in ("torchvision", "triton", "comfy_kitchen", "av"):
            importlib.import_module(module)
        from avatar.h3 import attention  # noqa: F401
except Exception as exc:
    errors.append(str(exc))
info["errors"] = errors
print(json.dumps(info))
