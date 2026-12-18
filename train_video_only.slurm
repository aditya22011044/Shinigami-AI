#!/bin/bash -l
# ==========================================================================
# Shinigami — PARAM Shavak (C-DAC) Slurm batch job (VIDEO ONLY)
#
# Runs ONLY the video notebook (the image models are already trained):
#   notebooks/Shinigami_Video_Notebook_final.ipynb
#
# Why a separate job: the combined runner (train_shavak_final.slurm) has a 12 h
# wall-clock limit and runs the image notebook first, so the video notebook
# (clip caching + training) can get killed before it exports the .safetensors
# weights. This job gives the video notebook the whole window and then verifies
# that the checkpoint was actually written.
#
# Usage (from the project root on Shavak):
#     sbatch train_video_only.slurm
#     squeue -u $USER
#     cat shinigami-video-<JOBID>.out
#
# The video notebook now fetches FaceForensics++ C23 straight from Kaggle via
# kagglehub, so local Data_Video/ is no longer needed. Kaggle credentials must
# be available (KAGGLE_USERNAME + KAGGLE_KEY, or ~/.kaggle/kaggle.json). The C23
# archive is ~18 GB; if the home directory is quota-limited, point the cache at
# node-local storage before submitting:
#     export KAGGLEHUB_CACHE=/tmp/$USER/kagglehub ; sbatch train_video_only.slurm
# ==========================================================================

#SBATCH --job-name=shinigami-video
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=24:00:00
#SBATCH --output=%x-%j.out
#SBATCH --error=%x-%j.err
set -eo pipefail
trap 'echo "ERROR at line $LINENO" >&2' ERR
source /usr/local/miniconda3/etc/profile.d/conda.sh
conda activate base
set -u
PY=/usr/local/miniconda3/bin/python
ROOT="${SLURM_SUBMIT_DIR:-$PWD}"
NB="$ROOT/notebooks"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export PATH="$HOME/.local/bin:$PATH"
# Honor KAGGLEHUB_CACHE if the caller redirected the Kaggle download off the
# quota-limited home directory (see the note above).
if [ -n "${KAGGLEHUB_CACHE:-}" ]; then
  mkdir -p "$KAGGLEHUB_CACHE"
  export KAGGLEHUB_CACHE
fi
cd "$ROOT"

VIDEO_NB="$NB/Shinigami_Video_Notebook_final.ipynb"
VIDEO_CKPT_DIR="$ROOT/checkpoints/video/efficientnet_bilstm"
VIDEO_CKPT="$VIDEO_CKPT_DIR/efficientnet_bilstm_best.safetensors"

for f in "$VIDEO_NB" "$ROOT/backend/requirements.txt"; do
  test -f "$f" || { echo "Missing: $f" >&2; exit 1; }
done

echo "=== Pre-run state ==="
quota -s || true
nvidia-smi
if [ -f "$VIDEO_CKPT_DIR/training_state.pt" ]; then
  echo "Resume checkpoint found -> training continues from the last completed epoch"
else
  echo "No resume checkpoint -> training starts fresh"
fi

"$PY" - <<'PY'
import sys, torch, torchvision
print(sys.executable, torch.__version__, torch.version.cuda)
assert torch.cuda.is_available(), 'CUDA unavailable'
print(torch.cuda.get_device_name(0), torch.cuda.get_arch_list())
x = torch.randn(512, 512, device='cuda'); y = x @ x; torch.cuda.synchronize()
print('GPU computation successful')
PY

C=$(mktemp)
trap 'rm -f "$C"' EXIT
"$PY" - <<'PY' > "$C"
from importlib.metadata import version
for p in ('torch', 'torchvision'):
    print(f'{p}=={version(p)}')
print('pillow>=11,<13')
PY
"$PY" -m pip install --user --no-cache-dir -c "$C" -r "$ROOT/backend/requirements.txt" 'pillow>=11,<13' ipykernel nbconvert timm tqdm 'kagglehub[pandas-datasets]'
"$PY" -m ipykernel install --user --name shinigami --display-name 'Python (Shinigami GPU)'

"$PY" - <<'PY'
import torch, PIL, nbconvert, sys
from jupyter_client.kernelspec import KernelSpecManager
from pathlib import Path
assert Path(KernelSpecManager().get_kernel_spec('shinigami').argv[0]).resolve() == Path(sys.executable).resolve()
x = torch.ones(2, 2, device='cuda'); print(x @ x); torch.cuda.synchronize()
print('Environment verified:', sys.executable, torch.__version__, PIL.__version__)
PY

mkdir -p "$NB/executed" "$ROOT/checkpoints"
cd "$NB"
echo "START Shinigami_Video_Notebook_final.ipynb $(date)"
"$PY" -m nbconvert --to notebook --execute --ExecutePreprocessor.timeout=-1 --ExecutePreprocessor.kernel_name=shinigami --output-dir="$NB/executed" "$VIDEO_NB"
echo "COMPLETE Shinigami_Video_Notebook_final.ipynb $(date)"

echo "=== Checking exported video checkpoint ==="
if [ -f "$VIDEO_CKPT" ]; then
  ls -lh "$VIDEO_CKPT" "$VIDEO_CKPT_DIR/manifest.json"
  echo "VIDEO CHECKPOINT EXPORTED SUCCESSFULLY"
else
  echo "ERROR: $VIDEO_CKPT was NOT created." >&2
  echo "Check the notebook output above for a Traceback, and confirm clip caching finished." >&2
  exit 1
fi
echo "ALL DONE"
