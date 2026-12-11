from __future__ import annotations

import operator
from typing import Annotated, Any, Optional, TypedDict


def _merge_dicts(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    out = dict(a or {})
    out.update(b or {})
    return out


class InvestigationState(TypedDict, total=False):
    analysis_id: str
    image_id: str
    image_variant: str
    original_image_reference: Optional[str]
    selected_model: str
    model_configuration_snapshot: dict[str, Any]
    analysis_configuration: dict[str, Any]

    # Outputs from parallel / sequential agents
    detection_result: Optional[dict[str, Any]]
    metadata_result: Optional[dict[str, Any]]
    provenance_result: Optional[dict[str, Any]]
    forensic_result: Optional[dict[str, Any]]
    explainability_result: Optional[dict[str, Any]]

    # Reducers for concurrent safety
    evidence_items: Annotated[list[dict[str, Any]], operator.add]
    supporting_evidence: list[dict[str, Any]]
    conflicting_evidence: list[dict[str, Any]]
    warnings: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    agent_execution_records: Annotated[dict[str, dict[str, Any]], _merge_dicts]

    final_assessment: Optional[dict[str, Any]]
    requires_review: bool
    llm_explanation: Optional[dict[str, Any]]
    report_artifacts: Optional[dict[str, Any]]

    started_at: str
    completed_at: Optional[str]
