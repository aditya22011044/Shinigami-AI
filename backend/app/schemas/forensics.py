from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class MetadataRequest(BaseModel):
    image_id: str


class MetadataFieldItem(BaseModel):
    field: str
    value: Any
    namespace: str
    availability: Literal["available", "not_available"] = "available"


class ProvenanceResultSchema(BaseModel):
    manifest_status: Literal[
        "valid_trusted",
        "valid_unestablished_trust",
        "invalid_credentials",
        "manifest_not_found",
        "verification_unavailable",
        "unsupported_asset",
    ]
    signature_status: str
    asset_binding_status: str
    trust_status: str
    signer_information: Optional[dict[str, Any]] = None
    assertions: list[dict[str, Any]] = Field(default_factory=list)
    ingredients: list[dict[str, Any]] = Field(default_factory=list)
    declared_actions: list[str] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)
    verification_timestamp: datetime
    verifier_version: Optional[str] = None
    limitations: list[str] = Field(default_factory=list)


class MetadataResponse(BaseModel):
    image_id: str
    extraction_status: Literal["completed", "partial", "unavailable"]
    file_information: dict[str, Any]
    summary_pills: dict[str, dict[str, str]]
    exif: dict[str, Any]
    iptc: dict[str, Any]
    xmp: dict[str, Any]
    all_fields: list[MetadataFieldItem] = Field(default_factory=list)
    provenance: ProvenanceResultSchema
    exiftool_used: bool = False
    warnings: list[str] = Field(default_factory=list)
    notice: Optional[str] = None


class ForensicsRequest(BaseModel):
    image_id: str
    requested_methods: list[str] = Field(
        default_factory=lambda: ["fft", "compression", "statistics", "ela"]
    )


class ForensicsResponse(BaseModel):
    image_id: str
    fft: dict[str, Any]
    frequency_statistics: dict[str, Any]
    compression_analysis: dict[str, Any]
    image_statistics: dict[str, Any]
    artifacts: dict[str, Optional[str]] = Field(default_factory=dict)
    categorized_findings: dict[str, list[str]] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
