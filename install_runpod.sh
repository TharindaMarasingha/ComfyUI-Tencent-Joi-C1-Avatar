#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
export PYTHONNOUSERSITE=1 PYTHONUTF8=1
unset PYTHONPATH PYTHONHOME PIP_TARGET PIP_PREFIX PIP_USER
prereqs=0
for arg in "$@"; do
  case "$arg" in
    --install-prereqs) prereqs=1 ;;
    --dry-run|--diagnose|--help|-h) prereqs=-1; break ;;
  esac
done

if [[ "$prereqs" == 1 ]]; then
  if [[ "$(id -u)" != 0 ]] || ! command -v apt-get >/dev/null; then
    echo "Prerequisite installation needs root on Ubuntu/Debian." >&2
    exit 1
  fi
  packages=()
  command -v git >/dev/null || packages+=(git)
  if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then packages+=(ffmpeg); fi
  if ! command -v gcc >/dev/null || ! command -v g++ >/dev/null; then packages+=(build-essential); fi
  if ! "${JOI_PYTHON311:-python3.11}" -c 'import venv,ensurepip' 2>/dev/null; then
    packages+=(python3.11 python3.11-venv python3.11-dev)
  fi
  if (( ${#packages[@]} )); then
    apt-get update
    apt-get install -y --no-install-recommends "${packages[@]}" || {
      echo "Use a Python 3.11 image or set JOI_PYTHON311 to a standalone interpreter." >&2
      exit 1
    }
  fi
fi
launcher="$(command -v "${JOI_PYTHON311:-python3.11}" || command -v python3)"
exec "$launcher" -B "$root/scripts/setup_runtime.py" "$@"
