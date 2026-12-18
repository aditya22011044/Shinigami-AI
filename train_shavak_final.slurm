#!/bin/bash -l
#SBATCH --job-name=shinigami
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=12:00:00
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
cd "$ROOT"
for f in "$NB/Shinigami_Image_Notebook_final.ipynb" "$NB/Shinigami_Video_Notebook_final.ipynb" "$ROOT/backend/requirements.txt"; do
  test -f "$f" || { echo "Missing: $f" >&2; exit 1; }
done
quota -s || true
nvidia-smi
"$PY" - <<'PY'
import sys, torch, torchvision
print(sys.executable, torch.__version__, torch.version.cuda)
assert torch.cuda.is_available(), 'CUDA unavailable'
print(torch.cuda.get_device_name(0), torch.cuda.get_arch_list())
x=torch.randn(512,512,device='cuda'); y=x@x; torch.cuda.synchronize()
print('GPU computation successful')
PY
C=$(mktemp)
trap 'rm -f "$C"' EXIT
"$PY" - <<'PY' > "$C"
from importlib.metadata import version
for p in ('torch','torchvision'):
    print(f'{p}=={version(p)}')
print('pillow>=11,<13')
PY
"$PY" -m pip install --user --no-cache-dir -c "$C" -r "$ROOT/backend/requirements.txt" 'pillow>=11,<13' ipykernel nbconvert timm tqdm 'kagglehub[pandas-datasets]'
"$PY" -m ipykernel install --user --name shinigami --display-name 'Python (Shinigami GPU)'
"$PY" - <<'PY'
import torch, torchvision, PIL, nbconvert, sys
from jupyter_client.kernelspec import KernelSpecManager
from pathlib import Path
assert Path(KernelSpecManager().get_kernel_spec('shinigami').argv[0]).resolve()==Path(sys.executable).resolve()
x=torch.ones(2,2,device='cuda'); print(x@x); torch.cuda.synchronize()
print('Environment verified:', sys.executable, torch.__version__, PIL.__version__)
PY
mkdir -p "$NB/executed" "$ROOT/checkpoints"
cd "$NB"
for notebook in Shinigami_Image_Notebook_final.ipynb Shinigami_Video_Notebook_final.ipynb; do
  echo "START $notebook $(date)"
  "$PY" -m nbconvert --to notebook --execute --ExecutePreprocessor.timeout=-1 --ExecutePreprocessor.kernel_name=shinigami --output-dir="$NB/executed" "$NB/$notebook"
  echo "COMPLETE $notebook $(date)"
done
echo 'ALL NOTEBOOKS COMPLETED SUCCESSFULLY'
