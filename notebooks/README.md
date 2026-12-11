# AIGuard Research & Model Training Notebooks

This directory contains the standalone academic experiments for training, comparing, explaining, and evaluating the three AI-generated image detection models used by **AIGuard**:

1. `01_dataset_exploration.ipynb` — Directory inspection, class balance, image dimensions, format distribution, corruption & exact/perceptual duplicate checks, sample grids, and dataset limitations.
2. `02_data_preprocessing.ipynb` — Validation, duplicate-aware stratified train/validation/test splitting (`splits.csv`), reproducible seeds, and model-specific PyTorch transforms (augmentation on training only).
3. `03_efficientnet_training.ipynb` — Transfer learning & fine-tuning with **EfficientNet-B0**, AdamW, CosineAnnealingLR, early stopping, ROC/PR curves, and backend-compatible checkpoint + `manifest.json` export.
4. `04_convnext_training.ipynb` — Transfer learning & fine-tuning with **ConvNeXt-Tiny** on the exact same dataset splits, exporting checkpoint + `manifest.json`.
5. `05_vit_training.ipynb` — Transfer learning & fine-tuning with **ViT-B/16** (patch embeddings, self-attention, encoder) on the exact same dataset splits, exporting checkpoint + `manifest.json`.
6. `06_model_comparison.ipynb` — Side-by-side comparison of validation metrics, parameter counts, checkpoint sizes, inference latency, and ROC curves from saved experiment outputs.
7. `07_gradcam_experiments.ipynb` — Grad-CAM spatial attribution across architectures (EfficientNet-B0, ConvNeXt-Tiny, ViT-B/16), analyzing true positives, true negatives, false positives, and false negatives.
8. `08_model_evaluation.ipynb` — Held-out test evaluation, threshold sensitivity, temperature-scaling calibration (Brier score, ECE, reliability diagram), cross-generator evaluation (GenImage), and robustness against JPEG compression, blur, sharpening, brightness, and contrast perturbations.

## Datasets

- **Local Workspace Dataset (`../Data/`)**: Contains `Real faces/` (10,000 PNGs, 256×256) and `Fake faces/` (10,000 PNGs, 256×256).
- **CIFAKE (Baseline Benchmark)**: https://www.kaggle.com/datasets/birdy654/cifake-real-and-ai-generated-synthetic-images (32×32 low-resolution synthetic vs real images; not sufficient alone for modern high-resolution generalization).
- **GenImage (Cross-Generator Evaluation)**: https://genimage-dataset.github.io/ (multi-generator evaluation across diffusion and GAN families).

## Backend Checkpoint Contract

Notebooks `03`, `04`, and `05` export checkpoints to `../checkpoints/{efficientnet,convnext,vit}/` containing:
- `<arch>_best.safetensors` (or `.pt` state_dict)
- `manifest.json` with `architecture`, `model_version`, `class_to_idx: {"authentic": 0, "ai_generated": 1}`, `input_size`, `resize_strategy`, `normalization_mean`, `normalization_std`, `checkpoint_filename`, `sha256`, `calibration_temperature`, `decision_thresholds`, `dataset_info`, `validation_metrics`, and `test_metrics`.

No training executes automatically when starting the web application.
