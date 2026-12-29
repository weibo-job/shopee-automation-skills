#!/usr/bin/env python3
"""Validate a material collection folder and optionally mark it ready."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
CJK_RE = re.compile(r"[\u3400-\u9fff]")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path, errors: list[str]):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"invalid JSON: {path}: {exc}")
        return None


def validate_manifest(
    root: Path, path: Path, group: str, errors: list[str]
) -> list[dict]:
    data = load_json(path, errors)
    if not isinstance(data, list):
        errors.append(f"{path} must contain a JSON array")
        return []
    seen: set[int] = set()
    for index, item in enumerate(data, 1):
        label = f"{group} manifest item {index}"
        if not isinstance(item, dict):
            errors.append(f"{label} must be an object")
            continue
        order = item.get("source_order")
        if type(order) is not int or order < 1 or order in seen:
            errors.append(f"{label} has invalid or duplicate source_order")
        else:
            seen.add(order)
        if item.get("download_status") != "complete":
            errors.append(f"{label} download_status is not complete")
        relative = item.get("local_file")
        if not isinstance(relative, str) or not relative:
            errors.append(f"{label} has no local_file")
            continue
        local = root / relative
        if (
            not (root / relative)
            .resolve()
            .is_relative_to((root / "原版素材" / group).resolve())
        ):
            errors.append("source outside group")
            continue
        if not relative.startswith(f"原版素材/{group}/"):
            errors.append(f"{label} is outside 原版素材/{group}/")
        if not local.is_file():
            errors.append(f"{label} missing file: {relative}")
            continue
        expected = item.get("sha256")
        if not isinstance(expected, str) or not SHA256_RE.fullmatch(expected):
            errors.append(f"{label} has invalid sha256")
        elif sha256(local) != expected:
            errors.append(f"{label} sha256 mismatch: {relative}")
    if seen and seen != set(range(1, len(data) + 1)):
        errors.append(f"{group} source_order must be contiguous from 1")
    return data


def ordered_group(
    scan: dict, group: str, label: str, errors: list[str]
) -> list[tuple[int, str]]:
    groups = scan.get("groups")
    data = groups.get(group) if isinstance(groups, dict) else None
    if not isinstance(data, list):
        errors.append(f"{label} groups.{group} must be an array")
        return []
    result = []
    for index, item in enumerate(data, 1):
        if (
            not isinstance(item, dict)
            or type(item.get("source_order")) is not int
            or not item.get("source_url")
        ):
            errors.append(f"{label} groups.{group} item {index} is invalid")
            continue
        result.append((item["source_order"], str(item["source_url"])))
    if [order for order, _ in result] != list(range(1, len(result) + 1)):
        errors.append(f"{label} groups.{group} order is not contiguous")
    return result


def validate_last_two_scans(root: Path, errors: list[str]) -> None:
    paths = sorted((root / "采集证据").glob("source_scan_*.json"))
    if len(paths) < 2:
        errors.append("at least two source_scan_*.json files are required")
        return
    scans = []
    for path in paths[-2:]:
        scan = load_json(path, errors)
        if not isinstance(scan, dict):
            continue
        evidence = scan.get("scan_evidence")
        if not isinstance(evidence, dict) or evidence.get("full_scroll") is not True:
            errors.append(f"{path.name} did not record a full scroll")
        if (
            not isinstance(evidence, dict)
            or evidence.get("reached_region_end") is not True
        ):
            errors.append(f"{path.name} did not reach the product-region end")
        scans.append(scan)
    if len(scans) != 2:
        return
    if scans[0].get("sku_snapshot") != scans[1].get("sku_snapshot"):
        errors.append("SKU scans differ")
    for group in ("main", "detail", "sku", "video"):
        first = ordered_group(scans[0], group, paths[-2].name, errors)
        second = ordered_group(scans[1], group, paths[-1].name, errors)
        if first != second:
            errors.append(f"last two scans differ for ordered group: {group}")


def validate(root: Path) -> tuple[list[str], dict[str, str], str]:
    errors: list[str] = []
    if not root.name.isdecimal() or any(p.is_symlink() for p in root.rglob("*")):
        return ["numeric goods ID and no symlinks required"], {}, ""
    required_dirs = ["原版素材/主图", "原版素材/详情图", "原版素材/SKU图", "采集证据"]
    bound_files = [
        "采集证据/main_manifest.json",
        "采集证据/detail_manifest.json",
        "采集证据/sku_manifest.json",
        "商品信息.json",
        "英文标题.txt",
        "英文描述.txt",
        "source-design-language.md",
    ]
    if (root / "采集证据/review_manifest.json").is_file():
        bound_files.append("采集证据/review_manifest.json")
    required_files = bound_files + ["workflow_state.json"]
    for relative in required_dirs:
        if not (root / relative).is_dir():
            errors.append(f"missing directory: {relative}")
    for relative in required_files:
        if not (root / relative).is_file():
            errors.append(f"missing file: {relative}")
    if errors:
        return errors, {}, ""

    main = validate_manifest(root, root / bound_files[0], "主图", errors)
    validate_manifest(root, root / bound_files[1], "详情图", errors)
    sku_images = validate_manifest(root, root / bound_files[2], "SKU图", errors)
    validate_last_two_scans(root, errors)
    if not main:
        errors.append("main manifest must contain at least one image")

    info = load_json(root / "商品信息.json", errors)
    state = load_json(root / "workflow_state.json", errors)
    if not isinstance(info, dict) or not isinstance(state, dict):
        return errors, {}, ""

    goods_id = str(info.get("goods_id", ""))
    if not goods_id or goods_id != root.name:
        errors.append("goods_id must equal the product folder name")
    if str(state.get("goods_id", "")) != goods_id:
        errors.append("workflow_state goods_id mismatch")

    scan = info.get("scan_evidence")
    if not isinstance(scan, dict):
        errors.append("missing scan_evidence")
    else:
        if scan.get("stable") is not True:
            errors.append("scan_evidence.stable must be true")
        passes = scan.get("consecutive_matching_passes")
        if not isinstance(passes, int) or passes < 2:
            errors.append("at least two consecutive matching full scans are required")

    title_text = (root / "英文标题.txt").read_text(encoding="utf-8").strip()
    description_text = (root / "英文描述.txt").read_text(encoding="utf-8").strip()
    title = info.get("title")
    description = info.get("description")
    if (
        not isinstance(title, dict)
        or str(title.get("english", "")).strip() != title_text
    ):
        errors.append("English title file and 商品信息.json must match")
    elif not title_text or CJK_RE.search(title_text) or len(title_text) >= 180:
        errors.append(
            "English title must contain no CJK text and be fewer than 180 characters"
        )
    if (
        not isinstance(description, dict)
        or str(description.get("english", "")).strip() != description_text
    ):
        errors.append("English description file and 商品信息.json must match")
    elif (
        not description_text
        or CJK_RE.search(description_text)
        or len(description_text.split()) >= 500
    ):
        errors.append(
            "English description must contain no CJK text and be fewer than 500 words"
        )
    if not (root / "source-design-language.md").read_text(encoding="utf-8").strip():
        errors.append("source-design-language.md is empty")

    skus = info.get("skus")
    if not isinstance(skus, list) or not skus:
        errors.append("商品信息.json must contain at least one SKU")
    else:
        orders = []
        for index, sku in enumerate(skus, 1):
            if not isinstance(sku, dict):
                errors.append(f"SKU {index} must be an object")
                continue
            orders.append(sku.get("source_order"))
            if not sku.get("source_name") or not sku.get("english_name"):
                errors.append(f"SKU {index} is missing source or English name")
            if len(str(sku.get("english_name", ""))) > 30:
                errors.append(f"SKU {index} English name exceeds 30 characters")
            if type(sku.get("source_price")) not in (int, float):
                errors.append(f"SKU {index} source_price is missing")
            deferred_pricing = (
                sku.get("selling_price") is None
                and sku.get("price_rule") == "deferred_to_listing"
                and sku.get("pricing_status") == "pending_pricing"
            )
            if not deferred_pricing and not isinstance(
                sku.get("selling_price"), (int, float)
            ):
                errors.append(f"SKU {index} selling_price is missing")
            if not sku.get("source_currency"):
                errors.append(f"SKU {index} source_currency is missing")
            if type(sku.get("stock")) is not int or sku["stock"] < 0:
                errors.append(f"SKU {index} stock is invalid")
            if not sku.get("stock_source") or not sku.get("price_rule"):
                errors.append(f"SKU {index} lacks stock_source or price_rule")
            image = sku.get("source_image")
            if not isinstance(image, str) or not (root / image).is_file():
                errors.append(f"SKU {index} source_image is missing")
        if orders != list(range(1, len(skus) + 1)):
            errors.append("SKU source_order must be contiguous and ordered")
        if not sku_images:
            errors.append("SKU image manifest must contain at least one source image")

    if (
        state.get("current_stage") != "collected"
        or state.get("collection_complete") is not True
    ):
        errors.append("workflow_state must be at completed collection stage")
    evidence = state.get("evidence_sha256")
    if not isinstance(evidence, dict) or not evidence:
        errors.append("workflow_state.evidence_sha256 must bind current evidence")
    hashes = {relative: sha256(root / relative) for relative in bound_files}
    if isinstance(evidence, dict):
        for relative, actual in hashes.items():
            if evidence.get(relative) != actual:
                errors.append(f"workflow_state evidence hash mismatch: {relative}")
    if not errors:
        scan_paths = sorted((root / "采集证据").glob("source_scan_*.json"))[-2:]
        groups = json.loads(scan_paths[-1].read_text(encoding="utf-8"))["groups"]
        for path in scan_paths:
            hashes[path.relative_to(root).as_posix()] = sha256(path)
        from PIL import Image

        for key in ("main", "sku", "detail"):
            rows = load_json(root / f"采集证据/{key}_manifest.json", errors)
            if [(r["source_order"], r.get("source_url")) for r in rows] != [
                (i, r["source_url"]) for i, r in enumerate(groups[key], 1)
            ]:
                errors.append("scan and manifest mismatch: " + key)
            for r in rows:
                try:
                    with Image.open(root / r["local_file"]) as im:
                        im.load()
                except OSError:
                    errors.append("Unreadable source image: " + r["local_file"])
        if json.loads(scan_paths[-1].read_text(encoding="utf8")).get(
            "sku_snapshot"
        ) != [
            {
                k: r[k]
                for k in (
                    "source_order",
                    "source_name",
                    "source_price",
                    "source_currency",
                    "stock",
                    "stock_source",
                    "source_image",
                )
            }
            for r in skus
        ]:
            errors.append("missing or changed SKU snapshot")
        for sku in skus:
            if sku["source_image"] not in [
                r["local_file"] for r in sku_images
            ] or not 0 < sku["source_price"] < float("inf"):
                errors.append("invalid SKU image or price")
    return errors, hashes, goods_id


def mark_ready(root: Path, hashes: dict[str, str], goods_id: str) -> None:
    payload = {
        "schema_version": 1,
        "status": "COLLECTED_READY",
        "goods_id": goods_id,
        "evidence_sha256": hashes,
    }
    fd, temp_name = tempfile.mkstemp(prefix=".COLLECTED_READY.", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, root / "COLLECTED_READY")
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def require_ready(root):
    errors, hashes, goods_id = validate(root)
    if errors:
        raise ValueError("; ".join(errors))
    marker = root / "COLLECTED_READY"
    if not marker.is_file():
        raise ValueError(
            "Missing COLLECTED_READY. Review and seal in the collector first."
        )
    record = load_json(marker, errors)
    if record != dict(
        schema_version=1,
        status="COLLECTED_READY",
        goods_id=goods_id,
        evidence_sha256=hashes,
    ):
        raise ValueError(
            "Invalid or stale COLLECTED_READY. Review current evidence before resealing."
        )
    return goods_id


def main():
    parser = argparse.ArgumentParser(
        description="Check the completed, sealed collection including COLLECTED_READY."
    )
    parser.add_argument("product_dir", type=Path)
    args = parser.parse_args()
    root = args.product_dir.resolve()
    try:
        require_ready(root)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"VALID: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
