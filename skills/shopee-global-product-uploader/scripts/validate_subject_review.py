#!/usr/bin/env python3
"""Check subject-review evidence and hashes, never visual identity itself."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image


REQUIRED_CHECKS = {
    "silhouette",
    "structure",
    "sku_appearance",
    "markings",
    "usage_relation",
}
OPTIONAL_CHECKS = {"markings", "usage_relation"}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_file(root, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("file path is required")
    path = Path(value).expanduser()
    result = (root / path).resolve()
    result.relative_to(root.resolve())
    return result


def validate_record(item, package_dir):
    """Return structural errors. Observations must come from actual image review."""
    errors = []
    review = item.get("subject_review")
    if not isinstance(review, dict):
        return ["subject_review is required"]
    if not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
        errors.append("subject_review.reviewer is required")
    bound = {}
    for role in ("source", "final"):
        try:
            path = resolve_file(package_dir, item.get(f"{role}_file"))
            digest = sha256(path)
            with Image.open(path) as image:
                image.verify()
            if digest != item.get(f"{role}_sha256") or digest != review.get(
                f"{role}_sha256"
            ):
                errors.append(f"subject_review {role} hash is stale")
            bound[role] = path
        except (OSError, ValueError) as exc:
            errors.append(f"subject_review invalid {role} image: {exc}")
    if bound.get("source") is not None and bound.get("source") == bound.get("final"):
        errors.append("subject_review source and final must be separate files")
    evidence_hashes = []
    for role in ("overview", "details"):
        node = review.get(role)
        if not isinstance(node, dict):
            errors.append(f"subject_review.{role} evidence is required")
            continue
        try:
            path = resolve_file(package_dir, node.get("file"))
            digest = sha256(path)
            with Image.open(path) as image:
                image.verify()
            if digest != node.get("sha256"):
                errors.append(f"subject_review.{role} hash is stale")
            if path in bound.values():
                errors.append(
                    f"subject_review.{role} must be a comparison, not a source/final file"
                )
            evidence_hashes.append(digest)
        except (OSError, ValueError) as exc:
            errors.append(f"subject_review invalid {role} evidence: {exc}")
    if len(evidence_hashes) == 2 and evidence_hashes[0] == evidence_hashes[1]:
        errors.append("subject_review overview and details must be distinct evidence")
    checks = review.get("checks")
    if not isinstance(checks, dict):
        return errors + ["subject_review.checks is required"]
    for key in sorted(REQUIRED_CHECKS - checks.keys()):
        errors.append(f"subject_review missing check: {key}")
    for key, node in checks.items():
        if not isinstance(node, dict):
            errors.append(f"subject_review invalid check: {key}")
            continue
        status = node.get("status")
        if status != "PASS" and not (
            status == "NOT_APPLICABLE" and key in OPTIONAL_CHECKS
        ):
            errors.append(f"subject_review {key} is not verified: {status}")
        for field in ("source_observation", "final_observation", "reason"):
            if not isinstance(node.get(field), str) or not node[field].strip():
                errors.append(f"subject_review {key}.{field} is required")
    return errors


def validate(path, white_background=False):
    path = Path(path).expanduser().resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("audit must be an object")
    root = path.parent.parent
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("audit files must be a non-empty list")
    errors = []
    if white_background and len(files) not in (4, 5):
        errors.append("white-background audit requires 4 to 5 outputs")
    paths, hashes = [], []
    for index, item in enumerate(files, 1):
        if not isinstance(item, dict):
            errors.append(f"file[{index}] must be an object")
            continue
        errors.extend(
            f"file[{index}]: {error}" for error in validate_record(item, root)
        )
        try:
            final = resolve_file(root, item.get("final_file"))
            paths.append(str(final))
            hashes.append(sha256(final))
        except (OSError, ValueError):
            pass  # Already reported by validate_record.
    if white_background and (
        len(paths) != len(set(paths)) or len(hashes) != len(set(hashes))
    ):
        errors.append("white-background outputs cannot repeat files or bytes")
    return {"ok": not errors, "errors": errors, "reviewed_file_count": len(files)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit_json")
    parser.add_argument("--white-background", action="store_true")
    args = parser.parse_args()
    try:
        result = validate(args.audit_json, args.white_background)
    except (OSError, ValueError) as exc:
        result = {"ok": False, "errors": [str(exc)]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
