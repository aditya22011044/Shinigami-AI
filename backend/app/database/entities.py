from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ImageRecord(Base):
    __tablename__ = "images"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_format: Mapped[str] = mapped_column(String(32), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    variant_type: Mapped[str] = mapped_column(String(32), nullable=False, default="original")
    parent_image_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("images.id", ondelete="SET NULL"), nullable=True, index=True
    )
    thumbnail_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    analyses: Mapped[list["AnalysisRecord"]] = relationship(back_populates="image", cascade="all, delete-orphan")


class AnalysisRecord(Base):
    __tablename__ = "analyses"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    image_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_variant: Mapped[str] = mapped_column(String(32), nullable=False, default="original")
    model_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    configuration_snapshot: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    classifier_prediction: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    authentic_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ai_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    final_assessment: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    requires_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    result_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    events_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)

    image: Mapped["ImageRecord"] = relationship(back_populates="analyses")
    agent_executions: Mapped[list["AgentExecutionRecord"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    evidence_items: Mapped[list["EvidenceRecord"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    artifacts: Mapped[list["ArtifactRecord"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    reports: Mapped[list["ReportRecord"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_analyses_status_started", "status", "started_at"),
    )


class AgentExecutionRecord(Base):
    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    input_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    analysis: Mapped["AnalysisRecord"] = relationship(back_populates="agent_executions")


class EvidenceRecord(Base):
    __tablename__ = "evidence"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_agent: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    observation: Mapped[str] = mapped_column(Text, nullable=False)
    measured_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)
    limitations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    analysis: Mapped["AnalysisRecord"] = relationship(back_populates="evidence_items")


class MetadataResultRecord(Base):
    __tablename__ = "metadata_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    image_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    exif_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    iptc_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    xmp_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    provenance_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    extraction_status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ForensicResultRecord(Base):
    __tablename__ = "forensic_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    image_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    measurements_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    limitations_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EnhancementRecord(Base):
    __tablename__ = "enhancements"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    original_image_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    enhanced_image_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parameters_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    processing_duration: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ArtifactRecord(Base):
    __tablename__ = "artifacts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    analysis_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    image_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("images.id", ondelete="CASCADE"), nullable=True, index=True
    )
    artifact_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    analysis: Mapped[Optional["AnalysisRecord"]] = relationship(back_populates="artifacts")


class ReportRecord(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    structured_report_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    pdf_artifact_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    json_artifact_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    analysis: Mapped["AnalysisRecord"] = relationship(back_populates="reports")


class SettingRecord(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
