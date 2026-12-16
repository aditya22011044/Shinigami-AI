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
#
# Disk quota: Shavak counts everything in your home folder (~/.conda,
# ~/.cache/pip) against your quota. To avoid "Disk quota exceeded" this job
# redirects the conda package cache, the pip cache and the temp files to
# node-local /tmp, disables the pip cache, and rebuilds a half-finished
# environment instead of reusing it.
#
# If the job still runs out of space, free the old environment first:
#     conda env remove -n shinigami -y
#     conda clean --all -y ; pip cache purge
# then resubmit.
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
# Project + environment names
# --------------------------------------------------------------------------
PROJECT_DIR="${SLURM_SUBMIT_DIR:-$(pwd)}"
NOTEBOOKS_DIR="${PROJECT_DIR}/notebooks"
OUT_DIR="${NOTEBOOKS_DIR}/executed"
ENV_NAME="${ENV_NAME:-shinigami}"          # change with: ENV_NAME=myenv sbatch ...
REQ_FILE="${PROJECT_DIR}/requirements.txt"

# --------------------------------------------------------------------------
# Keep conda/pip caches + temp files OFF the home quota.
# Your home directory is small; node-local /tmp is not counted the same way.
# --------------------------------------------------------------------------
JOB_TMP="/tmp/shinigami_${USER:-${UID}}"
export TMPDIR="${JOB_TMP}/tmp"
export CONDA_PKGS_DIRS="${JOB_TMP}/conda_pkgs"
export PIP_CACHE_DIR="${JOB_TMP}/pip_cache"
export PIP_NO_CACHE_DIR=1
if ! mkdir -p "${TMPDIR}" "${CONDA_PKGS_DIRS}" "${PIP_CACHE_DIR}" 2>/dev/null; then
    echo ">>> /tmp is not usable here, falling back to home caches."
    unset TMPDIR CONDA_PKGS_DIRS PIP_CACHE_DIR
fi

echo "==================================================================="
echo "Shinigami training job"
echo "  job id      : ${SLURM_JOB_ID}"
echo "  running on  : $(hostname)"
echo "  GPU         : ${CUDA_VISIBLE_DEVICES} (do NOT set this manually)"
echo "  project dir : ${PROJECT_DIR}"
echo "  conda env   : ${ENV_NAME}"
echo "  temp dir    : ${TMPDIR:-<home>}"
echo "==================================================================="

# --------------------------------------------------------------------------
# Disk diagnostics — helps you spot a full quota early.
# --------------------------------------------------------------------------
echo ">>> Disk usage before install"
df -h "${PROJECT_DIR}" 2>/dev/null || true
du -sh ~/.conda ~/.cache/pip 2>/dev/null || true

# The module system activates conda for us. Never run `conda init` here.
module load miniforge3
# Make `conda activate` work inside a non-interactive batch script.
source "$(conda info --base)/etc/profile.d/conda.sh"

env_exists () { conda env list | awk '{print $1}' | grep -qx "$1"; }

# --------------------------------------------------------------------------
# Create the environment, or rebuild it if a previous run left it broken.
# --------------------------------------------------------------------------
if env_exists "${ENV_NAME}"; then
    echo ">>> conda env '${ENV_NAME}' already exists, checking it..."
    conda activate "${ENV_NAME}"
    if ! python -c "import torch" 2>/dev/null; then
        echo ">>> env is incomplete (a previous run was interrupted). Rebuilding it."
        conda deactivate
        conda env remove -n "${ENV_NAME}" -y
        conda create -n "${ENV_NAME}" python=3.12 -y
        conda activate "${ENV_NAME}"
    fi
else
    echo ">>> Creating conda env '${ENV_NAME}' (first run only)."
    conda create -n "${ENV_NAME}" python=3.12 -y
    conda activate "${ENV_NAME}"
fi

# --------------------------------------------------------------------------
# Install packages only if the environment is not already usable.
# --------------------------------------------------------------------------
if python -c "import torch, torchvision, nbconvert" 2>/dev/null; then
    echo ">>> Environment already has the required packages."
else
    echo ">>> Installing PyTorch + requirements (this can take a few minutes)..."
    python -m pip install --upgrade pip
    # Install PyTorch first: for Blackwell (compute capability 12.0) it must
    # be a CUDA 12.8+ build. The PyPI default is a CUDA 13 build, which is
    # correct. Do NOT use cu118/cu121/cu124 — they fail with
    # "no kernel image is available".
    python -m pip install torch torchvision
    # Training / notebook dependencies.
    python -m pip install -r "${REQ_FILE}"
fi

# --------------------------------------------------------------------------
# Sanity check — fail early with a clear message if the env is unusable.
# --------------------------------------------------------------------------
echo ">>> CUDA sanity check"
if ! python - <<'PY'
import torch
print("torch        :", torch.__version__)
print("torch cuda   :", torch.version.cuda)
print("cuda available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("device       :", torch.cuda.get_device_name(0),
          torch.cuda.get_device_capability(0))
PY
then
    echo ">>> ERROR: torch could not be imported in env '${ENV_NAME}'."
    echo ">>> Free disk space, then resubmit:"
    echo ">>>   conda env remove -n ${ENV_NAME} -y"
    echo ">>>   conda clean --all -y ; pip cache purge"
    exit 1
fi

# Reclaim anything that still landed in the home cache.
conda clean --all -y >/dev/null 2>&1 || true

# --------------------------------------------------------------------------
# Run the notebooks headlessly (outputs saved to notebooks/executed/).
# Use `python -m nbconvert` so the ENV's nbconvert is used, not the system one.
# --------------------------------------------------------------------------
mkdir -p "${OUT_DIR}"
cd "${NOTEBOOKS_DIR}"

run_notebook () {
    local nb="$1"
    echo ""
    echo "==================================================================="
    echo ">>> Executing ${nb}"
    echo "==================================================================="
    python -m nbconvert --to notebook --execute \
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
