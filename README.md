# AIGuard — Agentic AI-Powered Image Authenticity Detection, Enhancement and Digital Forensics System

**Tagline:** *Detect. Explain. Enhance. Verify.*

AIGuard is a modular, research-oriented local web application combining PyTorch deep learning detectors (EfficientNet-B0, ConvNeXt-Tiny, ViT-B/16), Grad-CAM explainable AI, LangGraph multi-agent orchestration, configurable LLM/rule-based evidence synthesis, EXIF/IPTC/XMP + C2PA metadata & provenance verification, frequency-domain (2D FFT) & compression forensics, non-destructive image enhancement, and ReportLab PDF/JSON forensic reporting.

---

## Architecture Overview

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Recharts, React Router, TanStack React Query, Zustand, Sonner.
  - Six dedicated pages: **Dashboard** (`/dashboard`), **Image Analysis** (`/analysis`), **Enhancement** (`/enhancement`), **Forensics** (`/forensics`), **History** (`/history`), **Settings** (`/settings`).
  - Four selectable dark themes: *Cyber Cyan*, *Solar Orange*, *Emerald Matrix*, *Violet Spectrum*.
- **Backend (`backend/`)**: FastAPI, Uvicorn, Pydantic v2, SQLAlchemy + SQLite, PyTorch, Torchvision, OpenCV, Pillow, SciPy, ReportLab, LangGraph.
  - **6-Agent LangGraph Workflow**:
    1. **Detection Agent** — PyTorch inference + threshold & calibration reporting.
    2. **Metadata Agent** — Pillow / ExifTool header extraction + C2PA Content Credentials verification.
    3. **Forensic Agent** — 2D FFT magnitude spectrum, radial frequency ratios, JPEG quantization/blockiness, optional ELA heuristic, RGB/spatial statistics.
    4. **Explainability Agent** — Genuine Grad-CAM activation & gradient hooks mapped back to original coordinates.
    5. **LLM Analysis Agent** — Evidence-referenced explanation via OpenAI-compatible, Azure OpenAI, Ollama, or deterministic rule-based fallback.
    6. **Report Agent** — Structured JSON & multi-page ReportLab PDF report generation.
  - **Real-time SSE**: `/api/analyses/{analysis_id}/events` streams live agent state updates with reconnection replay and polling fallback.
- **Research Notebooks (`notebooks/`)**: Eight completely independent Jupyter notebooks (`01` through `08`) for dataset exploration (`../Data/` or CIFAKE/GenImage), leakage-free splitting, training EfficientNet-B0 / ConvNeXt-Tiny / ViT-B/16, model comparison, Grad-CAM experiments, and held-out calibration/robustness evaluation.

---

## Quick Start (Local Development)

### 1. Backend Setup (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```

FastAPI OpenAPI docs will be available at `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Environment & Optional External Tools

Edit `backend/.env` (never commit `.env` with real keys):

- **ExifTool (optional, enhanced metadata parsing)**: Install [ExifTool](https://exiftool.org/) and ensure `exiftool` is on `PATH` or set `EXIFTOOL_PATH` in `backend/.env`. When absent, AIGuard uses Pillow EXIF/XMP fallback and reports `ExifTool unavailable` transparently.
- **C2PA Verification (optional)**: Install `c2pa-python` (if supported by your Python wheel platform) or `c2patool` CLI (`C2PA_TOOL_PATH`). When absent, provenance checks cleanly report `verification_unavailable` without fabricating trust.
- **LLM Integration (optional)**: Set `LLM_PROVIDER` to `openai`, `azure_openai`, `ollama`, `nvidia`, or `disabled`. API keys stay strictly in backend environment variables and are never returned to the frontend. External image sharing is disabled by default (`ENABLE_EXTERNAL_IMAGE_SHARING=false`), and GPS coordinates are stripped from LLM payloads.
- **NVIDIA NIM (optional)**: Set `LLM_PROVIDER=nvidia` with `NVIDIA_API_KEY` and `NVIDIA_BASE_URL` (default `https://integrate.api.nvidia.com/v1`, an OpenAI-compatible endpoint). A comma-separated `NVIDIA_MODELS` list is tried in order, falling through to the next model on any failure; leave it blank to use the built-in fallback chain. Set `LLM_MODEL` to pin a single model.

---

## Dataset

This project uses the **10000 Real vs Fake Faces (StyleGAN3)** dataset — 10,000 authentic face images (`Real faces/`) and 10,000 StyleGAN3-generated face images (`Fake faces/`), 256×256 PNG. The dataset is **not** committed to this repository; place it under `Data/` following the layout described in the notebooks. Supplementary benchmarks referenced for cross-evaluation are **CIFAKE** and **GenImage**.

---

## Research Notebooks & Checkpoint Integration

The `notebooks/` directory is completely decoupled from the web runtime:

1. Run `notebooks/01_dataset_exploration.ipynb` and `notebooks/02_data_preprocessing.ipynb` (preconfigured for the **10000 Real vs Fake Faces (StyleGAN3)** dataset under `Data/Real faces` and `Data/Fake faces`, with notes for CIFAKE and GenImage).
2. Train one or more models using notebooks `03`, `04`, or `05`.
3. Each training notebook exports a `safetensors` checkpoint and `manifest.json` directly into:
   - `checkpoints/efficientnet/`
   - `checkpoints/convnext/`
   - `checkpoints/vit/`
4. Click **Refresh Model Registry** in Settings (or restart the backend). Until a trained checkpoint is exported, AIGuard discloses `model_not_configured` and never uses random weights or ImageNet classifiers as fake AI detectors.

---

## Running Automated Tests

### Backend (`pytest`)

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

### Frontend (`Vitest`)

```powershell
cd frontend
npm test
npm run build
```

---

## Known Limitations & Scientific Caveats

1. **Probabilistic Classifier Outputs**: Deep learning scores (even if calibrated) reflect learned patterns on training distributions and are not definitive proof of authenticity or synthetic generation.
2. **Dataset & Resolution Generalization**: Models trained on 256×256 face datasets or low-resolution benchmarks (e.g., CIFAKE) may degrade on high-resolution scenes or unseen diffusion/GAN generators.
3. **Grad-CAM Attribution**: Grad-CAM shows coarse regions influencing the classifier logit, not a pixel-level forgery segmentation mask.
4. **Metadata & C2PA**: Missing EXIF/C2PA is common on web-shared photos and is **not** evidence of AI generation. EXIF headers are untrusted claims unless corroborated by valid C2PA signatures.
5. **Enhancement Effects**: Sharpening, denoising, or resizing modifies pixel statistics and can alter detector probabilities; enhanced versions are always stored as separate derivatives linked to immutable originals.
6. **Local Scope**: Designed for local academic/research execution on `127.0.0.1` without public internet exposure or multi-user authentication.
