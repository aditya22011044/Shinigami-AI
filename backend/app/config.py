from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


def _resolve_path(value: str | Path, base: Path = PROJECT_ROOT) -> Path:
    p = Path(value)
    if p.is_absolute():
        return p
    return (base / p).resolve()


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Shinigami"
    APP_ENV: str = "development"
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    FRONTEND_ORIGIN: str = "http://localhost:5173"

    DATABASE_URL: str = ""
    STORAGE_DIR: str = "storage"
    CHECKPOINT_DIR: str = "checkpoints"

    DEFAULT_MODEL: str = "efficientnet_b0"
    MODEL_DEVICE: str = "auto"  # auto | cpu | cuda
    MAX_UPLOAD_MB: int = Field(default=20, ge=1, le=200)
    MAX_IMAGE_PIXELS: int = Field(default=40_000_000, ge=100_000)

    AUTHENTIC_THRESHOLD: float = Field(default=0.25, ge=0.01, le=0.49)
    AI_GENERATED_THRESHOLD: float = Field(default=0.75, ge=0.51, le=0.99)

    # Cascade detection: run the GAN-specialist gate first; only if it reports
    # authentic, fall through to the modern-AI transformer detector.
    ENABLE_CASCADE_DETECTION: bool = True
    GAN_GATE_MODEL: str = "convnext_tiny"
    MODERN_AI_MODEL: str = "modern_ai"

    LLM_PROVIDER: Literal[
        "disabled",
        "auto",
        "chain",
        "gemini",
        "openrouter",
        "groq",
        "nvidia",
        "openai",
        "azure_openai",
        "ollama",
    ] = "disabled"
    LLM_PROVIDERS: str = "gemini,openrouter,groq,nvidia"
    LLM_MODEL: str = ""
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-flash-latest"
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "qwen/qwen4-35b-a3b"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = ""
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_API_KEY: str = ""
    AZURE_OPENAI_DEPLOYMENT: str = ""
    AZURE_OPENAI_API_VERSION: str = "2024-08-01-preview"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    NVIDIA_API_KEY: str = ""
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODELS: str = ""

    EXIFTOOL_PATH: str = ""
    C2PA_TOOL_PATH: str = ""

    ENABLE_EXTERNAL_IMAGE_SHARING: bool = False
    ENABLE_LLM_EXPLANATION: bool = True
    ENABLE_FORENSIC_VISUALIZATIONS: bool = True
    ENABLE_C2PA_VERIFICATION: bool = True
    ENABLE_GRADCAM: bool = True
    AGENT_TIMEOUT_SECONDS: int = Field(default=60, ge=5, le=300)
    AGENT_MAX_RETRIES: int = Field(default=1, ge=0, le=3)
    MAX_CONCURRENT_ANALYSES: int = Field(default=2, ge=1, le=8)
    ENABLE_DEMO_MODE: bool = False

    # --- Video Analysis module -------------------------------------------------
    VIDEO_ANALYSIS_ENABLED: bool = True
    VIDEO_MAX_UPLOAD_MB: int = Field(default=100, ge=1, le=2000)
    VIDEO_MAX_DURATION_SECONDS: int = Field(default=120, ge=1, le=3600)
    VIDEO_MAX_PIXELS: int = Field(default=2_073_600, ge=100_000)
    VIDEO_DEFAULT_MODEL: str = "efficientnet_bilstm"
    VIDEO_DEFAULT_FRAME_COUNT: int = Field(default=16, ge=4, le=64)
    VIDEO_FRAME_STRIDE: int = Field(default=2, ge=1, le=30)
    VIDEO_MAX_SAMPLED_FRAMES: int = Field(default=256, ge=8, le=2048)
    VIDEO_MAX_CLIPS: int = Field(default=16, ge=1, le=128)
    VIDEO_SAMPLING_STRATEGY: str = "temporal_clips"  # temporal_clips | uniform | contiguous | fixed_fps
    VIDEO_MIN_CLASS_SCORE: float = Field(default=0.75, ge=0.34, le=0.999)
    VIDEO_MIN_CLASS_MARGIN: float = Field(default=0.15, ge=0.0, le=0.9)
    VIDEO_DECISIVE_CLASS_SCORE: float = Field(default=0.70, ge=0.34, le=0.999)
    VIDEO_MIN_VALID_COVERAGE: float = Field(default=0.6, ge=0.0, le=1.0)
    VIDEO_MODEL_DIR: str = "checkpoints/video"
    VIDEO_DEVICE: str = "auto"  # auto | cpu | cuda
    VIDEO_ENABLE_FACE_TRACKING: bool = False
    VIDEO_ENABLE_OPTICAL_FLOW: bool = True
    VIDEO_ENABLE_GRADCAM: bool = True
    VIDEO_ENABLE_TEMPORAL_OCCLUSION: bool = False
    VIDEO_ENABLE_TEMPORAL_CONSISTENCY: bool = True
    VIDEO_ENABLE_FFT: bool = True
    VIDEO_MAX_EXPLANATION_FRAMES: int = Field(default=8, ge=1, le=64)
    VIDEO_OVERLAY_OPACITY: float = Field(default=0.6, ge=0.0, le=1.0)
    VIDEO_ALLOW_EXTERNAL_FRAME_ANALYSIS: bool = False
    VIDEO_REQUIRE_LOCAL_ONLY: bool = True
    VIDEO_INFERENCE_BATCH_SIZE: int = Field(default=8, ge=1, le=64)
    FFMPEG_PATH: str = "ffmpeg"
    FFPROBE_PATH: str = "ffprobe"
    VIDEO_FFMPEG_TIMEOUT_SECONDS: int = Field(default=120, ge=5, le=1800)

    @property
    def storage_path(self) -> Path:
        raw = self.STORAGE_DIR
        if raw.startswith("../"):
            return _resolve_path(raw, BACKEND_DIR)
        return _resolve_path(raw, PROJECT_ROOT)

    @property
    def checkpoint_path(self) -> Path:
        raw = self.CHECKPOINT_DIR
        if raw.startswith("../"):
            return _resolve_path(raw, BACKEND_DIR)
        return _resolve_path(raw, PROJECT_ROOT)

    @property
    def resolved_database_url(self) -> str:
        if self.DATABASE_URL:
            if self.DATABASE_URL.startswith("sqlite:///../"):
                rel = self.DATABASE_URL.replace("sqlite:///../", "")
                db_path = (PROJECT_ROOT / rel).resolve()
                db_path.parent.mkdir(parents=True, exist_ok=True)
                return f"sqlite:///{db_path.as_posix()}"
            return self.DATABASE_URL
        db_path = (self.storage_path / "database" / "aiguard.db").resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path.as_posix()}"

    @property
    def originals_dir(self) -> Path:
        return self.storage_path / "originals"

    @property
    def thumbnails_dir(self) -> Path:
        return self.storage_path / "thumbnails"

    @property
    def enhanced_dir(self) -> Path:
        return self.storage_path / "enhanced"

    @property
    def heatmaps_dir(self) -> Path:
        return self.storage_path / "heatmaps"

    @property
    def overlays_dir(self) -> Path:
        return self.storage_path / "overlays"

    @property
    def forensic_vis_dir(self) -> Path:
        return self.storage_path / "forensic_visualizations"

    @property
    def reports_dir(self) -> Path:
        return self.storage_path / "reports"

    # --- Video Analysis paths --------------------------------------------------
    @property
    def video_model_path(self) -> Path:
        raw = self.VIDEO_MODEL_DIR
        if raw.startswith("../"):
            return _resolve_path(raw, BACKEND_DIR)
        return _resolve_path(raw, PROJECT_ROOT)

    @property
    def videos_dir(self) -> Path:
        return self.storage_path / "videos"

    @property
    def video_originals_dir(self) -> Path:
        return self.videos_dir / "originals"

    @property
    def video_previews_dir(self) -> Path:
        return self.videos_dir / "previews"

    @property
    def video_thumbnails_dir(self) -> Path:
        return self.videos_dir / "thumbnails"

    @property
    def video_frames_dir(self) -> Path:
        return self.storage_path / "video_frames"

    @property
    def video_heatmaps_dir(self) -> Path:
        return self.storage_path / "video_heatmaps"

    @property
    def video_overlays_dir(self) -> Path:
        return self.storage_path / "video_overlays"

    @property
    def video_forensics_dir(self) -> Path:
        return self.storage_path / "video_forensics"

    def ensure_directories(self) -> None:
        for d in [
            self.storage_path,
            self.storage_path / "database",
            self.originals_dir,
            self.thumbnails_dir,
            self.enhanced_dir,
            self.heatmaps_dir,
            self.overlays_dir,
            self.forensic_vis_dir,
            self.reports_dir,
            self.checkpoint_path,
            self.checkpoint_path / "efficientnet",
            self.checkpoint_path / "convnext",
            self.checkpoint_path / "vit",
            self.checkpoint_path / "modern_ai",
            self.video_model_path,
            self.videos_dir,
            self.video_originals_dir,
            self.video_previews_dir,
            self.video_thumbnails_dir,
            self.video_frames_dir,
            self.video_heatmaps_dir,
            self.video_overlays_dir,
            self.video_forensics_dir,
        ]:
            d.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
