#!/usr/bin/env python3
"""Validate original evidence for producing 4-5 white-background outputs."""

import argparse
import hashlib
import json
from pathlib import Path


def fail(message):
    raise ValueError(message)


def validate(path):
    path = Path(path).expanduser().resolve()
    data = json.loads(path.read_text(encoding="utf-8"))

    def resolve(value):
        target = Path(value).expanduser()
        return (target if target.is_absolute() else path.parent / target).resolve()

    for key in ("goods_id", "product_identity", "overall_structure", "facts_file"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            fail(
                f"product cognition card requires {key}; merge existing plan and anchors"
            )
    if not resolve(data["facts_file"]).is_file():
        fail("product cognition facts_file is missing")
    for key in ("sku_differences", "unknown_regions"):
        values = data.get(key)
        if not isinstance(values, list) or any(
            not isinstance(x, str) or not x.strip() for x in values
        ):
            fail(f"product cognition card requires explicit {key} list")
    if not data["sku_differences"]:
        fail("product cognition card requires SKU scope/differences")
    structure_sensitive = data.get("structure_sensitive")
    if type(structure_sensitive) is not bool:
        fail("product cognition card requires explicit structure_sensitive boolean")
    refs = data.get("references") or []
    if not refs:
        fail("subject reference plan requires original source evidence")
    ids, angles, anchors_by_id, structure_state_by_id = set(), set(), {}, {}
    for index, ref in enumerate(refs, 1):
        prefix = f"reference {index}"
        reference_id = str(ref.get("reference_id") or "").strip()
        angle = str(ref.get("angle") or "").strip().lower()
        sources = ref.get("source_files") or []
        anchors = [
            str(x).strip() for x in (ref.get("visible_anchors") or []) if str(x).strip()
        ]
        if not reference_id or reference_id in ids:
            fail(f"{prefix}: missing or duplicate reference_id")
        if not angle:
            fail(f"{prefix}: missing angle")
        if not sources:
            fail(f"{prefix}: source_files is required")
        resolved = [resolve(x) for x in sources]
        if any(not source.is_file() for source in resolved):
            fail(f"{prefix}: source file is missing")
        if not anchors:
            fail(f"{prefix}: visible_anchors is required")
        forbidden = ref.get("forbidden_features")
        if not isinstance(forbidden, list) or any(
            not isinstance(x, str) or not x.strip() for x in forbidden
        ):
            fail(f"{prefix}: forbidden_features must be an explicit string list")
        if not isinstance(ref.get("sku_scope"), str) or not ref["sku_scope"].strip():
            fail(f"{prefix}: sku_scope is required")
        structure_state = str(ref.get("structure_state") or "").strip()
        spatial_relations = ref.get("spatial_relations")
        if structure_sensitive:
            if not structure_state:
                fail(
                    f"{prefix}: structure_state is required for a structure-sensitive product"
                )
            if (
                not isinstance(spatial_relations, list)
                or not spatial_relations
                or any(
                    not isinstance(x, str) or not x.strip() for x in spatial_relations
                )
            ):
                fail(
                    f"{prefix}: spatial_relations requires explicit non-empty descriptions"
                )
        hashes = ref.get("source_hashes") or {}
        for value, source in zip(sources, resolved):
            if hashes.get(value) != hashlib.sha256(source.read_bytes()).hexdigest():
                fail(f"{prefix}: source hash missing or stale")
        regions = ref.get("anchor_regions") or []
        covered = set()
        for node in regions:
            if (
                not isinstance(node, dict)
                or node.get("anchor") not in anchors
                or node.get("source_file") not in sources
            ):
                fail(
                    f"{prefix}: anchor region must reference its original and visible anchor"
                )
            box = node.get("region")
            if (
                not isinstance(box, list)
                or len(box) != 4
                or any(type(v) not in (int, float) for v in box)
            ):
                fail(f"{prefix}: region requires normalized x/y/width/height")
            x, y, width, height = box
            if not (
                0 <= x < 1
                and 0 <= y < 1
                and width > 0
                and height > 0
                and x + width <= 1
                and y + height <= 1
            ):
                fail(f"{prefix}: region is outside original bounds")
            covered.add(node["anchor"])
        if covered != set(anchors):
            fail(f"{prefix}: every visible anchor requires an original region")
        if ref.get("generation_status") not in {
            "NOT_STARTED",
            "GENERATED",
            "PASS",
            "FAIL",
        }:
            fail(f"{prefix}: invalid generation_status")
        ids.add(reference_id)
        angles.add(angle)
        anchors_by_id[reference_id] = set(anchors)
        structure_state_by_id[reference_id] = structure_state
    outputs = data.get("white_background_outputs")
    if not isinstance(outputs, list) or len(outputs) not in (4, 5):
        fail("product cognition card requires 4-5 white-background outputs")
    output_ids = set()
    for index, output in enumerate(outputs, 1):
        prefix = f"white-background output {index}"
        if not isinstance(output, dict):
            fail(f"{prefix}: output must be an object")
        output_id = str(output.get("output_id") or "").strip()
        main_reference_id = str(output.get("main_reference_id") or "").strip()
        cross_reference_ids = output.get("cross_reference_ids")
        required_anchors = output.get("required_anchors")
        output_structure_state = str(output.get("structure_state") or "").strip()
        if not output_id or output_id in output_ids:
            fail(f"{prefix}: missing or duplicate output_id")
        if main_reference_id not in ids:
            fail(
                f"{prefix}: main_reference_id must name an existing original reference"
            )
        if not isinstance(cross_reference_ids, list) or any(
            x not in ids or x == main_reference_id for x in cross_reference_ids
        ):
            fail(f"{prefix}: cross_reference_ids must name other existing references")
        if (
            not isinstance(required_anchors, list)
            or not required_anchors
            or any(x not in anchors_by_id[main_reference_id] for x in required_anchors)
        ):
            fail(f"{prefix}: required_anchors must come from the main reference")
        if (
            structure_sensitive
            and output_structure_state != structure_state_by_id[main_reference_id]
        ):
            fail(f"{prefix}: structure_state must match the main reference")
        output_ids.add(output_id)
    return {
        "ok": True,
        "goods_id": str(data.get("goods_id") or ""),
        "reference_count": len(refs),
        "angles": sorted(angles),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan")
    args = parser.parse_args()
    try:
        result = validate(args.plan)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
