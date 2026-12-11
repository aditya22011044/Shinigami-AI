from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional

from PIL import ExifTags, Image

from app.config import Settings, get_settings
from app.database.entities import ImageRecord
from app.schemas.forensics import MetadataFieldItem, MetadataResponse
from app.services.c2pa_verifier import verify_c2pa_credentials
from app.services.image_storage import compute_aspect_ratio, get_image_file_path
from app.utils.security import sanitize_untrusted_text


def _find_exiftool(settings: Settings) -> Optional[str]:
    if settings.EXIFTOOL_PATH:
        p = Path(settings.EXIFTOOL_PATH)
        if p.exists() and p.is_file():
            return str(p)
    return shutil.which("exiftool")


def check_exiftool_availability(settings: Optional[Settings] = None) -> tuple[bool, Optional[str]]:
    settings = settings or get_settings()
    exe = _find_exiftool(settings)
    if not exe:
        return False, None
    try:
        res = subprocess.run(
            [exe, "-ver"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if res.returncode == 0:
            return True, res.stdout.strip()
    except Exception:
        pass
    return False, None


def _extract_pillow_exif(image_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    exif_out: dict[str, Any] = {}
    info_out: dict[str, Any] = {}
    mode_bits = {"1": 1, "L": 8, "P": 8, "RGB": 8, "RGBA": 8, "CMYK": 8, "YCbCr": 8, "I;16": 16, "I": 32, "F": 32}
    with Image.open(image_path) as img:
        info_out["color_mode"] = img.mode
        info_out["bit_depth"] = img.info.get("bits") or mode_bits.get(img.mode)
        dpi = img.info.get("dpi")
        if dpi:
            info_out["dpi"] = f"{round(float(dpi[0]), 1)} x {round(float(dpi[1]), 1)}"
        raw_exif = img.getexif()
        if raw_exif:
            for tag_id, value in raw_exif.items():
                tag_name = ExifTags.TAGS.get(tag_id, f"Tag_{tag_id}")
                exif_out[tag_name] = sanitize_untrusted_text(str(value), 300)
            # EXIF IFD (DateTimeOriginal, ExposureTime, etc.)
            try:
                ifd = raw_exif.get_ifd(ExifTags.IFD.Exif)
                for tag_id, value in ifd.items():
                    tag_name = ExifTags.TAGS.get(tag_id, f"Exif_{tag_id}")
                    exif_out[tag_name] = sanitize_untrusted_text(str(value), 300)
            except Exception:
                pass
            # GPS IFD
            try:
                gps_ifd = raw_exif.get_ifd(ExifTags.IFD.GPSInfo)
                if gps_ifd:
                    for tag_id, value in gps_ifd.items():
                        tag_name = ExifTags.GPSTAGS.get(tag_id, f"GPS_{tag_id}")
                        exif_out[f"GPS:{tag_name}"] = sanitize_untrusted_text(str(value), 200)
            except Exception:
                pass

        # Extract PNG text / XMP chunks if present
        for k, v in img.info.items():
            if k in ("XML:com.adobe.xmp", "xmp") and isinstance(v, (str, bytes)):
                text = v.decode("utf-8", errors="replace") if isinstance(v, bytes) else v
                info_out["raw_xmp_present"] = True
                info_out["raw_xmp_snippet"] = sanitize_untrusted_text(text, 400)
    return exif_out, info_out


def _run_exiftool(image_path: Path, exe: str) -> Optional[dict[str, Any]]:
    try:
        proc = subprocess.run(
            [exe, "-j", "-G", "-n", str(image_path)],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            parsed = json.loads(proc.stdout)
            if isinstance(parsed, list) and parsed:
                return parsed[0]
    except Exception:
        return None
    return None


def extract_all_metadata(
    image: ImageRecord,
    settings: Optional[Settings] = None,
) -> MetadataResponse:
    settings = settings or get_settings()
    image_path = get_image_file_path(image, settings)
    warnings: list[str] = []

    pillow_exif, pillow_extra = _extract_pillow_exif(image_path)
    exiftool_exe = _find_exiftool(settings)
    exiftool_data = _run_exiftool(image_path, exiftool_exe) if exiftool_exe else None
    exiftool_used = exiftool_data is not None
    if not exiftool_exe:
        warnings.append("ExifTool executable not configured/found; using Pillow EXIF extraction fallback.")

    exif: dict[str, Any] = {}
    iptc: dict[str, Any] = {}
    xmp: dict[str, Any] = {}
    all_fields: list[MetadataFieldItem] = []

    if exiftool_data:
        for key, val in exiftool_data.items():
            if key == "SourceFile":
                continue
            cleaned = sanitize_untrusted_text(str(val), 400)
            if ":" in key:
                ns, field = key.split(":", 1)
            else:
                ns, field = "File", key

            ns_upper = ns.upper()
            if ns_upper in ("EXIF", "MAKERNOTES", "COMPOSITE"):
                exif[field] = cleaned
            elif ns_upper == "IPTC":
                iptc[field] = cleaned
            elif ns_upper == "XMP":
                xmp[field] = cleaned
            all_fields.append(MetadataFieldItem(field=field, value=cleaned, namespace=ns_upper))
    else:
        for k, v in pillow_exif.items():
            exif[k] = v
            all_fields.append(MetadataFieldItem(field=k, value=v, namespace="EXIF"))
        if pillow_extra.get("raw_xmp_present"):
            xmp["RawXMP"] = pillow_extra.get("raw_xmp_snippet", "")
            all_fields.append(
                MetadataFieldItem(field="RawXMP", value=xmp["RawXMP"], namespace="XMP")
            )

    provenance = verify_c2pa_credentials(image_path, settings)

    file_information = {
        "image_id": image.id,
        "filename": image.original_filename,
        "format": image.file_format,
        "mime_type": image.mime_type,
        "size_bytes": image.size_bytes,
        "width": image.width,
        "height": image.height,
        "megapixels": round((image.width * image.height) / 1_000_000, 3),
        "aspect_ratio": compute_aspect_ratio(image.width, image.height),
        "color_mode": pillow_extra.get("color_mode"),
        "bit_depth": pillow_extra.get("bit_depth"),
        "dpi": pillow_extra.get("dpi"),
        "sha256": image.sha256,
        "variant_type": image.variant_type,
        "upload_timestamp": image.created_at.isoformat(),
    }

    camera_make = exif.get("Make")
    camera_model = exif.get("Model")
    camera_val = " ".join(x for x in [camera_make, camera_model] if x)
    capture_date = exif.get("DateTimeOriginal") or exif.get("CreateDate")
    software = exif.get("Software") or xmp.get("CreatorTool")
    gps_lat = exif.get("GPSLatitude") or exif.get("GPS:GPSLatitude")
    gps_lon = exif.get("GPSLongitude") or exif.get("GPS:GPSLongitude")
    has_gps = bool(gps_lat or gps_lon)
    has_iptc_xmp = bool(iptc or xmp)

    c2pa_status_pill = {
        "valid_trusted": ("Verified", "verified"),
        "valid_unestablished_trust": ("Unverified trust", "unverified"),
        "invalid_credentials": ("Invalid", "invalid"),
        "manifest_not_found": ("None found", "none_found"),
        "verification_unavailable": ("Verification unavailable", "verification_unavailable"),
        "unsupported_asset": ("Unsupported", "unsupported"),
    }.get(provenance.manifest_status, ("Unavailable", "not_available"))

    sig_pill = {
        "verified": ("Verified", "verified"),
        "invalid": ("Invalid", "invalid"),
        "none_found": ("None found", "none_found"),
        "verification_unavailable": ("Verification unavailable", "verification_unavailable"),
    }.get(provenance.signature_status, ("Not available", "not_available"))

    source_val = "Verified via C2PA" if provenance.manifest_status == "valid_trusted" else "Unverified"
    source_status = "verified" if provenance.manifest_status == "valid_trusted" else "unverified"

    summary_pills = {
        "camera": {
            "label": camera_val if camera_val else "Not available",
            "status": "available" if camera_val else "not_available",
        },
        "capture_date": {
            "label": str(capture_date) if capture_date else "Not available",
            "status": "available" if capture_date else "not_available",
        },
        "editing_software": {
            "label": str(software) if software else "Not available",
            "status": "available" if software else "not_available",
        },
        "gps": {
            "label": "Present (masked for privacy)" if has_gps else "None found",
            "status": "available" if has_gps else "none_found",
        },
        "c2pa_manifest": {
            "label": c2pa_status_pill[0],
            "status": c2pa_status_pill[1],
        },
        "digital_signature": {
            "label": sig_pill[0],
            "status": sig_pill[1],
        },
        "iptc_xmp": {
            "label": "Available" if has_iptc_xmp else "None found",
            "status": "available" if has_iptc_xmp else "none_found",
        },
        "source": {
            "label": source_val,
            "status": source_status,
        },
    }

    notice = None
    if not exif and not iptc and not xmp and provenance.manifest_status in ("manifest_not_found", "verification_unavailable"):
        notice = (
            "No usable provenance or EXIF metadata was found. "
            "This does not establish whether the image is real or AI-generated."
        )

    return MetadataResponse(
        image_id=image.id,
        extraction_status="completed" if exiftool_used or pillow_exif is not None else "partial",
        file_information=file_information,
        summary_pills=summary_pills,
        exif=exif,
        iptc=iptc,
        xmp=xmp,
        all_fields=all_fields,
        provenance=provenance,
        exiftool_used=exiftool_used,
        warnings=warnings,
        notice=notice,
    )
