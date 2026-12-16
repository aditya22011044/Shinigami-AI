#!/bin/bash -l
# ==========================================================================
# Shinigami — PARAM Shavak (C-DAC) Slurm batch job
#
# Trains BOTH models end-to-end on one GPU:
#   1. Shinigami_Image_Notebook_final.ipynb  (EfficientNet-B0, ConvNeXt-Tiny, ViT-B/16)
#   2. Shinigami_Video_Notebook_final.ipynb  (EfficientNet-B0 + BiLSTM)
#
# How to use (from the project root on Shavak):
#     sbatch train_shavak.slurm
#
# Read the results when the job finishes:
#     squeue -u $USER                       # R = running, PD = pending
#     cat shinigami-<JOBID>.out             # full log
#
# The conda environment is created and populated automatically on the FIRST
# run only; later runs reuse it. Hyperparameters are already 8 GB-safe and
# still leave plenty of headroom on Shavak's 48 GB GPU, so no OOM.
# ==========================================================================

#SBATCH --job-name=shinigami
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=%x-%j.out
#SBATCH --error=%x-%j.err
## If your admin gave you a partition name, uncomment the next line:
##SBATCH --partition=NAME

set -o pipefail

# --------------------------------------------------------------------------
# Project + environment
# --------------------------------------------------------------------------
PROJECT_DIR="${SLURM_SUBMIT_DIR:-$(pwd)}"
NOTEBOOKS_DIR="${PROJECT_DIR}/notebooks"
OUT_DIR="${NOTEBOOKS_DIR}/executed"
ENV_NAME="${ENV_NAME:-shinigami}"          # change with: ENV_NAME=myenv sbatch ...

echo "==================================================================="
echo "Shinigami training job"
echo "  job id      : ${SLURM_JOB_ID}"
echo "  running on  : $(hostname)"
echo "  GPU         : ${CUDA_VISIBLE_DEVICES} (do NOT set this manually)"
echo "  project dir : ${PROJECT_DIR}"
echo "  conda env   : ${ENV_NAME}"
echo "==================================================================="

# The module system activates conda for us. Never run `conda init` here.
module load miniforge3

# --------------------------------------------------------------------------
# One-time environment bootstrap (skipped on later runs)
# --------------------------------------------------------------------------
if conda env list | awk '{print $1}' | grep -qx "${ENV_NAME}"; then
    echo ">>> conda env '${ENV_NAME}' already exists, reusing it."
    conda activate "${ENV_NAME}"
else
    echo ">>> Creating conda env '${ENV_NAME}' (first run only, ~3 GB download)..."
    conda create -n "${ENV_NAME}" python=3.12 -y
    conda activate "${ENV_NAME}"
    pip install --upgrade pip

    # PyTorch for Blackwell (compute capability 12.0) MUST be CUDA 12.8+.
    # The default wheel is a CUDA 13 build, which is correct. Do NOT use
    # cu118/cu121/cu124 — they fail with "no kernel image is available".
    pip install torch torchvision

    # Project + notebook dependencies (includes the backend imports the
    # video notebook's verification cell needs).
    pip install -r "${PROJECT_DIR}/backend/requirements.txt"
    pip install ipykernel jupyter nbconvert
fi

echo ">>> CUDA sanity check"
python - <<'PY'
import torch
print("torch        :", torch.__version__)
print("torch cuda   :", torch.version.cuda)
print("cuda available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("device       :", torch.cuda.get_device_name(0),
          torch.cuda.get_device_capability(0))
PY

# --------------------------------------------------------------------------
# Run the notebooks headlessly (outputs saved to notebooks/executed/)
# --------------------------------------------------------------------------
mkdir -p "${OUT_DIR}"
cd "${NOTEBOOKS_DIR}"

run_notebook () {
    local nb="$1"
    echo ""
    echo "==================================================================="
    echo ">>> Executing ${nb}"
    echo "==================================================================="
    jupyter nbconvert --to notebook --execute \
        --ExecutePreprocessor.timeout=-1 \
        --ExecutePreprocessor.kernel_name=python3 \
        --output-dir "${OUT_DIR}" \
        "${NOTEBOOKS_DIR}/${nb}"
}

STATUS=0
run_notebook "Shinigami_Image_Notebook_final.ipynb" || STATUS=1
run_notebook "Shinigami_Video_Notebook_final.ipynb" || STATUS=1

echo ""
echo "==================================================================="
if [ "${STATUS}" -eq 0 ]; then
    echo ">>> ALL NOTEBOOKS COMPLETED SUCCESSFULLY"
else
    echo ">>> ONE OR MORE NOTEBOOKS FAILED — check the log above"
fi
echo ">>> Executed notebooks: ${OUT_DIR}"
echo ">>> Trained checkpoints: ${PROJECT_DIR}/checkpoints"
echo "==================================================================="
exit "${STATUS}"
