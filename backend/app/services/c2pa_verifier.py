from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import Settings, get_settings
from app.schemas.forensics import ProvenanceResultSchema
from app.utils.security import sanitize_untrusted_text


def _find_c2patool(settings: Settings) -> Optional[str]:
    if settings.C2PA_TOOL_PATH:
        p = Path(settings.C2PA_TOOL_PATH)
        if p.exists() and p.is_file():
            return str(p)
    return shutil.which("c2patool")


def check_c2pa_availability(settings: Optional[Settings] = None) -> tuple[bool, Optional[str]]:
    settings = settings or get_settings()
    try:
        import c2pa  # type: ignore

        ver = getattr(c2pa, "__version__", None) or (c2pa.sdk_version() if hasattr(c2pa, "sdk_version") else "0.39+")
        return True, f"c2pa-python ({ver})"
    except ImportError:
        pass

    cli = _find_c2patool(settings)
    if cli:
        try:
            res = subprocess.run(
                [cli, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0:
                return True, res.stdout.strip() or "c2patool"
        except Exception:
            pass
    return False, None


def verify_c2pa_credentials(
    image_path: Path,
    settings: Optional[Settings] = None,
) -> ProvenanceResultSchema:
    settings = settings or get_settings()
    now = datetime.now(timezone.utc)
    base_limitations = [
        "A valid C2PA signature verifies integrity against the declared manifest at signing time, not real-world truth of depicted events.",
        "Absence of a C2PA manifest does not indicate AI generation; most standard cameras and editors omit Content Credentials.",
    ]

    if not settings.ENABLE_C2PA_VERIFICATION:
        return ProvenanceResultSchema(
            manifest_status="verification_unavailable",
            signature_status="verification_unavailable",
            asset_binding_status="verification_unavailable",
            trust_status="verification_unavailable",
            validation_errors=["C2PA verification is disabled in settings."],
            verification_timestamp=now,
            verifier_version=None,
            limitations=base_limitations,
        )

    # 1. Try official c2pa-python library if installed
    try:
        import c2pa  # type: ignore

        ver = getattr(c2pa, "__version__", None) or (c2pa.sdk_version() if hasattr(c2pa, "sdk_version") else "")
        verifier_ver = f"c2pa-python {ver}".strip()
        try:
            if hasattr(c2pa.Reader, "from_file"):
                reader = c2pa.Reader.from_file(str(image_path))
                manifest_json = json.loads(reader.json())
            else:
                with c2pa.Reader(str(image_path)) as reader:
                    manifest_json = json.loads(reader.json())
            return _parse_c2pa_manifest_store(manifest_json, verifier_ver, now, base_limitations)
        except Exception as exc:
            msg = str(exc)
            cls_name = type(exc).__name__
            if "ManifestNotFound" in cls_name or "ManifestNotFound" in msg or "no JUMBF" in msg.lower() or "not found" in msg.lower():
                return ProvenanceResultSchema(
                    manifest_status="manifest_not_found",
                    signature_status="none_found",
                    asset_binding_status="not_applicable",
                    trust_status="not_applicable",
                    verification_timestamp=now,
                    verifier_version=verifier_ver,
                    limitations=base_limitations,
                )
            if "NotSupported" in cls_name or "not supported" in msg.lower():
                return ProvenanceResultSchema(
                    manifest_status="unsupported_asset",
                    signature_status="unsupported",
                    asset_binding_status="not_applicable",
                    trust_status="not_applicable",
                    validation_errors=[sanitize_untrusted_text(msg, 300)],
                    verification_timestamp=now,
                    verifier_version=verifier_ver,
                    limitations=base_limitations,
                )
            return ProvenanceResultSchema(
                manifest_status="invalid_credentials",
                signature_status="invalid",
                asset_binding_status="invalid",
                trust_status="unverified",
                validation_errors=[sanitize_untrusted_text(msg, 300)],
                verification_timestamp=now,
                verifier_version=verifier_ver,
                limitations=base_limitations,
            )
    except ImportError:
        pass

    # 2. Try official c2patool CLI if available
    cli = _find_c2patool(settings)
    if cli:
        try:
            proc = subprocess.run(
                [cli, str(image_path), "--output", "-"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                manifest_json = json.loads(proc.stdout)
                return _parse_c2pa_manifest_store(manifest_json, "c2patool", now, base_limitations)
            stderr = (proc.stderr or "").lower()
            if "no claim found" in stderr or "manifest not found" in stderr or "no jumbf" in stderr:
                return ProvenanceResultSchema(
                    manifest_status="manifest_not_found",
                    signature_status="none_found",
                    asset_binding_status="not_applicable",
                    trust_status="not_applicable",
                    verification_timestamp=now,
                    verifier_version="c2patool",
                    limitations=base_limitations,
                )
            return ProvenanceResultSchema(
                manifest_status="invalid_credentials",
                signature_status="invalid",
                asset_binding_status="invalid",
                trust_status="unverified",
                validation_errors=[sanitize_untrusted_text(proc.stderr or "c2patool validation failed", 300)],
                verification_timestamp=now,
                verifier_version="c2patool",
                limitations=base_limitations,
            )
        except Exception as exc:
            return ProvenanceResultSchema(
                manifest_status="verification_unavailable",
                signature_status="verification_unavailable",
                asset_binding_status="verification_unavailable",
                trust_status="verification_unavailable",
                validation_errors=[f"c2patool execution failed: {sanitize_untrusted_text(str(exc), 200)}"],
                verification_timestamp=now,
                verifier_version="c2patool",
                limitations=base_limitations,
            )

    # 3. Graceful disclosure when neither c2pa-python nor c2patool is installed
    return ProvenanceResultSchema(
        manifest_status="verification_unavailable",
        signature_status="verification_unavailable",
        asset_binding_status="verification_unavailable",
        trust_status="verification_unavailable",
        validation_errors=[
            "No C2PA verification tool (c2pa-python or c2patool CLI) is installed in this environment."
        ],
        verification_timestamp=now,
        verifier_version=None,
        limitations=base_limitations,
    )


def _parse_c2pa_manifest_store(
    store: dict[str, Any],
    verifier_ver: str,
    now: datetime,
    base_limitations: list[str],
) -> ProvenanceResultSchema:
    active_id = store.get("active_manifest")
    manifests = store.get("manifests") or {}
    active = manifests.get(active_id, {}) if active_id else {}
    if not active and manifests:
        active = next(iter(manifests.values()))

    val_statuses = store.get("validation_status") or []
    errors = [
        sanitize_untrusted_text(f"{s.get('code', '')}: {s.get('explanation', '')}", 250)
        for s in val_statuses
        if isinstance(s, dict) and "error" in str(s.get("code", "")).lower() or s.get("passed") is False
    ]

    sig_info = active.get("signature_info") or {}
    signer_info = {
        "issuer": sanitize_untrusted_text(str(sig_info.get("issuer", ""))) if sig_info.get("issuer") else None,
        "common_name": sanitize_untrusted_text(str(sig_info.get("common_name", ""))) if sig_info.get("common_name") else None,
        "time": sanitize_untrusted_text(str(sig_info.get("time", ""))) if sig_info.get("time") else None,
    }
    assertions_raw = active.get("assertions") or []
    assertions = []
    declared_actions: list[str] = []
    for a in assertions_raw[:25]:
        if isinstance(a, dict):
            label = sanitize_untrusted_text(str(a.get("label", "unknown")))
            assertions.append({"label": label, "data_preview": sanitize_untrusted_text(str(a.get("data", "")), 200)})
            if "actions" in label:
                data = a.get("data") or {}
                for act in data.get("actions", []) if isinstance(data, dict) else []:
                    if isinstance(act, dict) and act.get("action"):
                        declared_actions.append(sanitize_untrusted_text(str(act.get("action"))))

    ingredients = []
    for ing in (active.get("ingredients") or [])[:15]:
        if isinstance(ing, dict):
            ingredients.append(
                {
                    "title": sanitize_untrusted_text(str(ing.get("title", "Unknown"))),
                    "format": sanitize_untrusted_text(str(ing.get("format", ""))),
                    "relationship": sanitize_untrusted_text(str(ing.get("relationship", ""))),
                }
            )

    if errors:
        manifest_status = "invalid_credentials"
        signature_status = "invalid"
        asset_binding_status = "invalid"
        trust_status = "unverified"
    else:
        trust_eval = store.get("validation_results", {}).get("activeManifest", {}).get("success", [])
        is_trusted = any("trusted" in str(item).lower() for item in trust_eval) if isinstance(trust_eval, list) else False
        manifest_status = "valid_trusted" if is_trusted else "valid_unestablished_trust"
        signature_status = "verified"
        asset_binding_status = "verified"
        trust_status = "trusted" if is_trusted else "unverified"

    return ProvenanceResultSchema(
        manifest_status=manifest_status,
        signature_status=signature_status,
        asset_binding_status=asset_binding_status,
        trust_status=trust_status,
        signer_information=signer_info if any(signer_info.values()) else None,
        assertions=assertions,
        ingredients=ingredients,
        declared_actions=declared_actions,
        validation_errors=errors,
        verification_timestamp=now,
        verifier_version=verifier_ver,
        limitations=base_limitations,
    )
