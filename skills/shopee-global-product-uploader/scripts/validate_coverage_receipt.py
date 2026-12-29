#!/usr/bin/env python3
"""Validate recorded human/scene coverage against the approved asset audit.

This checks evidence structure, file membership, and SHA binding. It does not
pretend to judge whether an image semantically depicts a correct model or scene;
that remains an explicit human visual-review conclusion in the receipt.
"""
import argparse
import hashlib
import json
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fail(message):
    raise SystemExit(json.dumps({"ok": False, "error": message}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("coverage_receipt")
    parser.add_argument("asset_audit_receipt")
    args = parser.parse_args()

    root = Path(args.coverage_receipt).resolve().parent.parent
    coverage = load(args.coverage_receipt)
    audit = load(args.asset_audit_receipt)
    if coverage.get("ok") is not True or audit.get("ok") is not True:
        fail("coverage and asset audit must both be approved")
    display_type = coverage.get("product_display_type")
    if display_type not in {"wearable", "non_wearable"}:
        fail("product_display_type must be wearable or non_wearable")

    approved = {row.get("final_file"): row for row in audit.get("files", [])}
    human_role = "model_wearing" if display_type == "wearable" else "human_interaction"
    required = {
        "representative.subject_white": (
            ("representative_samples", "subject_white"),
            None,
            False,
        ),
        f"representative.{human_role}": (
            ("representative_samples", human_role),
            None,
            True,
        ),
        "representative.usage_scene": (
            ("representative_samples", "usage_scene"),
            None,
            True,
        ),
        f"main.{human_role}": (("groups", "main", human_role), "main", True),
        "main.usage_scene": (("groups", "main", "usage_scene"), "main", True),
        f"detail.{human_role}": (("groups", "detail", human_role), "detail", True),
        "detail.usage_scene": (("groups", "detail", "usage_scene"), "detail", True),
    }
    checked = []
    for label, (keys, expected_group, must_be_audited) in required.items():
        node = coverage
        for key in keys:
            node = (node or {}).get(key)
        if not isinstance(node, dict):
            fail(f"missing evidence object: {label}")
        path = node.get("final_file")
        if (
            not path
            or Path(path).is_absolute()
            or not (root / path).resolve().is_relative_to(root)
            or not (root / path).is_file()
        ):
            fail(f"evidence file is missing: {label}")
        if node.get("visual_pass") is not True or not node.get("reviewer"):
            fail(f"missing visual approval: {label}")
        actual = sha256(root / path)
        if actual != node.get("final_sha256"):
            fail(f"SHA mismatch: {label}")
        if must_be_audited:
            if path not in approved or actual != approved[path].get("final_sha256"):
                fail(f"file is not in approved asset audit: {label}")
            if expected_group and approved[path].get("asset_group") != expected_group:
                fail(f"wrong asset group: {label}")
        checked.append({"role": label, "final_file": path, "final_sha256": actual})

    print(
        json.dumps(
            {"ok": True, "product_display_type": display_type, "checked": checked},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
