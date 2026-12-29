#!/usr/bin/env python3
"""Validate deterministic contracts for a Shopee English image suite."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Sequence

from PIL import Image


REQUIRED_APPROVALS = (
    "source_audited",
    "source_screen_ledger",
    "insight_pool",
    "subject_anchors",
    "main_content_plan",
    "detail_content_plan",
    "sku_plan",
    "main_html_layout",
    "detail_html_layout",
    "visual_judgment",
    "style_lock",
)

GROUPED_APPROVALS = ("facts_sku", "design_sample", "package_audit")


def image_dimensions(path: Path) -> tuple[int, int]:
    """Return image dimensions on macOS and Windows."""
    try:
        with Image.open(path) as image:
            return image.size
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot read image dimensions: {exc}") from exc


def load_manifest(product_dir: Path) -> dict[str, Any]:
    """Load and return 工作文件/delivery-manifest.json."""
    manifest_path = product_dir / "工作文件" / "delivery-manifest.json"
    try:
        raw = manifest_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read manifest {manifest_path}: {exc}") from exc

    try:
        manifest = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"manifest is not valid JSON: {exc}") from exc

    if not isinstance(manifest, dict):
        raise ValueError("manifest root must be a JSON object")
    return manifest


def _records(value: Any, field: str, errors: list[str]) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        errors.append(f"{field} must be a JSON array")
        return []
    records: list[dict[str, Any]] = []
    for index, item in enumerate(value, start=1):
        if not isinstance(item, dict):
            errors.append(f"{field}[{index}] must be a JSON object")
            continue
        records.append(item)
    return records


def _approved_file(
    product_dir: Path,
    record: dict[str, Any],
    label: str,
    errors: list[str],
) -> Path | None:
    raw_path = record.get("file")
    if not isinstance(raw_path, str) or not raw_path.strip():
        errors.append(f"{label}: file must be a non-empty relative path")
        return None

    relative = Path(raw_path)
    if relative.is_absolute() or ".." in relative.parts:
        errors.append(f"{label}: file path must stay beneath the product directory")
        return None
    if "已确认" not in relative.parts:
        errors.append(f"{label}: final file path must contain an 已确认 directory")

    root = product_dir.resolve()
    resolved = (root / relative).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        errors.append(f"{label}: resolved file path escapes the product directory")
        return None

    if not resolved.is_file():
        errors.append(f"{label}: file does not exist: {raw_path}")
        return None
    return resolved


def _check_dimensions(
    path: Path | None,
    label: str,
    expected: tuple[int, int],
    errors: list[str],
) -> None:
    if path is None:
        return
    try:
        actual = image_dimensions(path)
    except ValueError as exc:
        errors.append(f"{label}: {exc}")
        return
    if actual != expected:
        errors.append(
            f"{label}: dimensions must be {expected[0]}x{expected[1]}, "
            f"found {actual[0]}x{actual[1]}"
        )


def validate_delivery(product_dir: Path) -> list[str]:
    """Return every deterministic delivery-contract violation."""
    product_dir = Path(product_dir)
    errors: list[str] = []
    try:
        manifest = load_manifest(product_dir)
    except ValueError as exc:
        return [str(exc)]

    version = manifest.get("schema_version")
    if type(version) is not int or version not in (1, 2):
        errors.append("schema_version must equal 1 or 2")

    approvals = manifest.get("approvals")
    if not isinstance(approvals, dict):
        errors.append("approvals must be a JSON object")
        approvals = {}
    required = GROUPED_APPROVALS if version == 2 else REQUIRED_APPROVALS
    for key in required:
        if approvals.get(key) != "APPROVED":
            errors.append(f"approval {key} must equal APPROVED")

    main_images = _records(manifest.get("main_images"), "main_images", errors)
    if len(main_images) != 9:
        errors.append(
            f"main_images must contain exactly 9 records, found {len(main_images)}"
        )
    for index, record in enumerate(main_images, start=1):
        expected_id = f"MAIN-{index:02d}"
        label = str(record.get("id") or expected_id)
        if record.get("id") != expected_id:
            errors.append(
                f"main image order mismatch at position {index}: expected {expected_id}, "
                f"found {record.get('id')!r}"
            )
        path = _approved_file(product_dir, record, label, errors)
        _check_dimensions(path, label, (800, 800), errors)

    source_skus = _records(manifest.get("source_skus"), "source_skus", errors)
    sku_images = _records(manifest.get("sku_images"), "sku_images", errors)
    if len(source_skus) != len(sku_images):
        errors.append(
            "SKU count mismatch: "
            f"source_skus={len(source_skus)}, sku_images={len(sku_images)}"
        )

    for index, sku_record in enumerate(sku_images, start=1):
        if sku_record.get("id") != f"SKU-{index:02d}":
            errors.append(f"Expected SKU-{index:02d} in source order")
        label = f"SKU-{index:02d}"
        if index <= len(source_skus):
            source = source_skus[index - 1]
            source_key = (source.get("source_order"), source.get("source_name"))
            image_key = (
                sku_record.get("source_order"),
                sku_record.get("source_name"),
            )
            if image_key != source_key:
                errors.append(
                    f"SKU order mismatch at position {index}: "
                    f"expected {source_key!r}, found {image_key!r}"
                )
        path = _approved_file(product_dir, sku_record, label, errors)
        _check_dimensions(path, label, (800, 800), errors)

    detail_images = _records(manifest.get("detail_images"), "detail_images", errors)
    if not detail_images:
        errors.append("detail_images must contain at least 1 approved master")
    if len(detail_images) > 12:
        errors.append(
            f"detail_images must contain at most 12 records, found {len(detail_images)}"
        )
    for index, record in enumerate(detail_images, start=1):
        if record.get("id") != f"DETAIL-{index:02d}":
            errors.append(f"Expected DETAIL-{index:02d} in source order")
        label = str(record.get("id") or f"DETAIL-{index:02d}")
        path = _approved_file(product_dir, record, label, errors)
        if path is None:
            continue
        try:
            width, height = image_dimensions(path)
        except ValueError as exc:
            errors.append(f"{label}: {exc}")
            continue

        if width != 900 or not 901 <= height <= 1800:
            errors.append(f"{label}: expected 900 x 901–1800, found {width}x{height}")

    return errors


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate a Shopee English image suite delivery manifest and files."
    )
    parser.add_argument(
        "--product-dir",
        required=True,
        type=Path,
        help="Product directory containing 工作文件/delivery-manifest.json",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    errors = validate_delivery(args.product_dir)
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("PASS: deterministic delivery checks succeeded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
