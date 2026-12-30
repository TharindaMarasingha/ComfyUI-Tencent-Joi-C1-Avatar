"""Joi worker installer. ComfyUI-Manager runs this after requirements.txt. By hand: python install.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from setup_runtime import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
