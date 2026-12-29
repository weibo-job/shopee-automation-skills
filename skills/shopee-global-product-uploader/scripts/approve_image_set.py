#!/usr/bin/env python3
"""Validate the collected input and approved English image handoff."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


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


def run_validator(command: list[str], cwd: Path, label: str, errors: list[str]) -> None:
    result = subprocess.run(
        command, cwd=cwd, text=True, capture_output=True, check=False
    )
    if result.returncode != 0:
        detail = (result.stdout + "\n" + result.stderr).strip()
        if "Traceback (most recent call last)" in detail:
            detail = detail.splitlines()[-1]
        errors.append(f"{label} failed: {detail}")


def validate_collected_ready(root: Path, skills_dir: Path, errors: list[str]) -> str:
    validator = Path(__file__).resolve().parent / "validate_collection.py"
    if not validator.is_file():
        errors.append(f"missing collector validator: {validator}")
        return ""
    from validate_collection import require_ready

    try:
        return require_ready(root)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        errors.append(str(exc))
        return ""


def manifest_files(root: Path, manifest: dict, errors: list[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for field in ("main_images", "sku_images", "detail_images"):
        records = manifest.get(field)
        if not isinstance(records, list):
            errors.append(f"delivery manifest {field} must be an array")
            continue
        for index, record in enumerate(records, 1):
            relative = record.get("file") if isinstance(record, dict) else None
            if not isinstance(relative, str) or not relative:
                errors.append(f"delivery manifest {field}[{index}] has no file")
                continue
            path = (root / relative).resolve()
            try:
                path.relative_to(root.resolve())
            except ValueError:
                errors.append(f"delivery file escapes product directory: {relative}")
                continue
            if not path.is_file():
                errors.append(f"delivery file is missing: {relative}")
                continue
            hashes[relative] = sha256(path)
    return hashes


def validate_source_comparisons(
    root: Path, audit: dict, skills_dir: Path, errors: list[str]
) -> None:
    """Require hash-bound boards and a human observation for each final screen."""
    tool = Path(__file__).resolve().parent / "build_source_comparisons.py"
    if not tool.is_file():
        errors.append(f"missing source comparison tool: {tool}")
        return
    run_validator(
        [sys.executable, str(tool), str(root), "--check"],
        root,
        "source comparison",
        errors,
    )
    index_record = audit.get("source_comparison_index")
    if not isinstance(index_record, dict):
        errors.append("asset audit lacks source_comparison_index")
        return
    relative = index_record.get("file")
    expected = index_record.get("sha256")
    if relative != "工作文件/source_comparison_index.json" or not isinstance(
        expected, str
    ):
        errors.append("source comparison index reference is invalid")
        return
    index_path = root / relative
    if not index_path.is_file() or sha256(index_path) != expected:
        errors.append("source comparison index SHA changed")
        return
    index = load_json(index_path, errors)
    if not isinstance(index, dict):
        return
    boards = {
        row.get("screen_id"): row
        for row in index.get("screens", [])
        if isinstance(row, dict)
    }
    for row in audit.get("files", []):
        if not isinstance(row, dict):
            continue
        sid = row.get("screen_id")
        comparison = row.get("source_comparison")
        board = boards.get(sid)
        if not isinstance(comparison, dict) or not isinstance(board, dict):
            errors.append(f"missing source comparison review: {sid}")
            continue
        if (
            comparison.get("board_file") != board.get("board_file")
            or comparison.get("board_sha256") != board.get("board_sha256")
            or comparison.get("status") != "PASS"
            or not isinstance(comparison.get("observation"), str)
            or len(comparison["observation"].strip()) < 20
            or not comparison.get("reviewed_at")
        ):
            errors.append(f"incomplete or stale source comparison review: {sid}")


def validate(root: Path) -> tuple[list[str], dict]:
    errors: list[str] = []
    if not root.is_dir():
        return [f"product directory does not exist: {root}"], {}
    skills_dir = Path(__file__).resolve().parents[2]
    goods_id = validate_collected_ready(root, skills_dir, errors)
    if errors:
        return errors, {}

    work = root / "工作文件"
    manifest_path = work / "delivery-manifest.json"
    audit_path = work / "asset_audit_receipt.json"
    coverage_path = work / "coverage_receipt.json"
    for path in (manifest_path, audit_path, coverage_path):
        if not path.is_file():
            errors.append(f"missing required handoff file: {path.relative_to(root)}")

    suite_validator = Path(__file__).resolve().parent / "validate_delivery.py"
    coverage_validator = (
        Path(__file__).resolve().parent / "validate_coverage_receipt.py"
    )
    if suite_validator.is_file():
        run_validator(
            [sys.executable, str(suite_validator), "--product-dir", str(root)],
            root,
            "English suite delivery validation",
            errors,
        )
    else:
        errors.append(f"missing English suite validator: {suite_validator}")
    if (
        coverage_validator.is_file()
        and coverage_path.is_file()
        and audit_path.is_file()
    ):
        run_validator(
            [
                sys.executable,
                str(coverage_validator),
                str(coverage_path),
                str(audit_path),
            ],
            root,
            "coverage validation",
            errors,
        )
    elif not coverage_validator.is_file():
        errors.append(f"missing coverage validator: {coverage_validator}")

    manifest = load_json(manifest_path, errors) if manifest_path.is_file() else None
    final_hashes = (
        manifest_files(root, manifest, errors) if isinstance(manifest, dict) else {}
    )
    audit = load_json(audit_path, errors) if audit_path.is_file() else None
    if isinstance(audit, dict):
        if audit.get("ok") is not True:
            errors.append("asset audit receipt is not approved")
        audited = {
            row.get("final_file"): row.get("final_sha256")
            for row in audit.get("files", [])
            if isinstance(row, dict)
        }
        for relative, actual in final_hashes.items():
            candidates = {relative, str((root / relative).resolve())}
            if not any(audited.get(candidate) == actual for candidate in candidates):
                errors.append(
                    f"final file lacks matching approved audit SHA: {relative}"
                )
        validate_source_comparisons(root, audit, skills_dir, errors)

    if not isinstance(audit, dict):
        errors.append("Invalid asset audit")
    if not errors:
        rows = audit["files"]
        if manifest.get("schema_version") != 2 or any(
            not r.get("reviewer") or r.get("visual_pass") is not True for r in rows
        ):
            errors.append("missing individual visual reviews")
        from PIL import Image

        for path in final_hashes:
            with Image.open(root / path) as im:
                im.load()
                if im.format not in ("JPEG", "PNG"):
                    errors.append("final must be JPEG or PNG")
        if len({r["screen_id"] for r in rows}) != len(rows):
            errors.append("duplicate screen")
        if any(not p.startswith("英文版/已确认/") for p in final_hashes):
            errors.append("invalid final path")
        screens = json.loads(
            (work / "screen_contracts.json").read_text(encoding="utf-8")
        )["screen_contracts"]
        expected = {
            (r["id"], r["file"], group)
            for group in ("main", "sku", "detail")
            for r in manifest[group + "_images"]
        }
        if (
            len(expected) != len(final_hashes)
            or len(rows) != len(expected)
            or {(r["screen_id"], r["final_file"], r["asset_group"]) for r in rows}
            != expected
        ):
            errors.append("audit mapping mismatch")
        if len(screens) != len(expected) or {
            (r["screen_id"], r["final_file"]) for r in screens
        } != {(i, f) for i, f, g in expected}:
            errors.append("screen mapping mismatch")
        skus = json.loads((root / "商品信息.json").read_text(encoding="utf-8"))["skus"]
        if [(x["source_order"], x["source_name"]) for x in skus] != [
            (x["source_order"], x["source_name"]) for x in manifest["source_skus"]
        ]:
            errors.append("source SKU mismatch")
    white_path = work / "white-audit.json"
    if not white_path.is_file():
        errors.append("missing 工作文件/white-audit.json")
    if not errors:
        by_screen = {x["screen_id"]: x for x in screens}
        for sku, image in zip(skus, manifest["sku_images"]):
            if by_screen[image["id"]]["primary_source"] != sku["source_image"]:
                errors.append("Wrong SKU reference: " + image["id"])
    if not errors:
        from validate_subject_review import validate as review

        for audit_file in (white_path, audit_path):
            errors.extend(review(audit_file, audit_file == white_path)["errors"])
        white_files = {x["final_file"] for x in load_json(white_path, errors)["files"]}
        if any(x["white_reference"] not in white_files for x in screens):
            errors.append("unapproved white reference")
        if {(x["screen_id"], x["primary_source"]) for x in screens} != {
            (x["screen_id"], x["source_file"]) for x in rows
        }:
            errors.append("review source differs")
    handoff_hashes = {}
    for path in (
        white_path,
        work / "screen_contracts.json",
        work / "source_comparison_index.json",
        root / "COLLECTED_READY",
        manifest_path,
        audit_path,
        coverage_path,
    ):
        if path.is_file():
            handoff_hashes[path.relative_to(root).as_posix()] = sha256(path)
    payload = {
        "schema_version": 1,
        "status": "IMAGE_SET_APPROVED",
        "goods_id": goods_id,
        "handoff_sha256": handoff_hashes,
        "final_files": final_hashes,
    }
    return errors, payload


def mark_approved(root: Path, payload: dict) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=".IMAGE_SET_APPROVED.", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, root / "IMAGE_SET_APPROVED")
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("product_dir", type=Path)
    parser.add_argument("--mark-approved", action="store_true")
    args = parser.parse_args()
    root = args.product_dir.resolve()
    try:
        errors, payload = validate(root)
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        print(f"ERROR: invalid handoff: {exc}")
        return 1
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    if args.mark_approved:
        mark_approved(root, payload)
        print(f"APPROVED: {root / 'IMAGE_SET_APPROVED'}")
    else:
        print(f"VALID: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
