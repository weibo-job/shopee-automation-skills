#!/usr/bin/env python3
"""Make hash-bound, per-screen visual source boards. This never decides visual PASS."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def contract_digest(screen: dict) -> str:
    payload = json.dumps(
        screen, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def inside(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    path.relative_to(root.resolve())
    return path


def font(size: int):
    for path in (
        "C:/Windows/Fonts/msyh.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def sources(root: Path, screen: dict) -> list[dict]:
    entries = [
        (screen["primary_source"], screen["primary_source_sha256"], "PRIMARY ORIGINAL")
    ]
    entries += [
        (row["file"], row["sha256"], "SUPPORTING ORIGINAL")
        for row in screen.get("supporting_sources", [])
    ]
    entries.append(
        (screen["white_reference"], screen["white_reference_sha256"], "WHITE REFERENCE")
    )
    seen = {}
    for relative, expected, role in entries:
        path = inside(root, relative)
        if not path.is_file() or digest(path) != expected:
            raise ValueError(
                f"missing or changed source: {screen['screen_id']} {relative}"
            )
        if relative not in seen:
            seen[relative] = {"file": relative, "sha256": expected, "roles": [role]}
        else:
            seen[relative]["roles"].append(role)
    pixel_sources = screen.get("actual_pixel_sources")
    provenance = screen.get("pixel_provenance", "source_pixels")
    if not isinstance(pixel_sources, list):
        raise ValueError(f"actual_pixel_sources list required: {screen['screen_id']}")
    if provenance == "source_pixels":
        if not pixel_sources:
            raise ValueError(
                f"source pixel image requires actual_pixel_sources: {screen['screen_id']}"
            )
    elif provenance == "generated_from_references":
        if pixel_sources:
            raise ValueError(
                f"generated image cannot claim source pixels: {screen['screen_id']}"
            )
    else:
        raise ValueError(f"unknown pixel_provenance: {screen['screen_id']}")
    if len(set(pixel_sources)) != len(pixel_sources) or not set(pixel_sources) <= set(
        seen
    ):
        raise ValueError(
            f"actual pixel source must be one of the cited sources: {screen['screen_id']}"
        )
    for relative in pixel_sources:
        seen[relative]["roles"].append("ACTUAL PRODUCT PIXELS")
    return list(seen.values())


def tile(
    canvas: Image.Image, x: int, y: int, label: str, path: Path, subtitle: str
) -> None:
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        (x + 5, y + 5, x + 365, y + 428),
        radius=12,
        fill="#ffffff",
        outline="#c8d3df",
        width=2,
    )
    short_label = label.replace("SUPPORTING ORIGINAL", "SUPPORT").replace(
        "ACTUAL PRODUCT PIXELS", "PIXELS"
    )
    draw.text((x + 17, y + 17), short_label[:35], font=font(18), fill="#111923")
    draw.text((x + 17, y + 45), subtitle[:36], font=font(13), fill="#455566")
    with Image.open(path) as raw:
        im = ImageOps.contain(raw.convert("RGB"), (336, 342), Image.Resampling.LANCZOS)
    canvas.paste(im, (x + 185 - im.width // 2, y + 77 + (342 - im.height) // 2))


def build(root: Path, screen_id: str | None = None) -> None:
    contracts_path = root / "工作文件/screen_contracts.json"
    contracts = json.loads(contracts_path.read_text(encoding="utf-8"))
    board_dir = root / "英文版/预览/来源对照"
    board_dir.mkdir(parents=True, exist_ok=True)
    screens = contracts["screen_contracts"]
    if screen_id is not None:
        screens = [screen for screen in screens if screen["screen_id"] == screen_id]
        if len(screens) != 1:
            raise ValueError(f"unknown or duplicate screen_id: {screen_id}")
    records = []
    if screen_id is not None:
        index_path = root / "工作文件/source_comparison_index.json"
        if index_path.is_file():
            prior = json.loads(index_path.read_text(encoding="utf-8"))
            if prior.get("goods_id") != root.name:
                raise ValueError("source comparison index belongs to another product")
            records = [
                row
                for row in prior.get("screens", [])
                if row.get("screen_id") != screen_id
            ]
    for screen in screens:
        sid = screen["screen_id"]
        if not __import__("re").fullmatch(r"[A-Za-z0-9_-]+", sid):
            raise ValueError("invalid screen id")
        refs = sources(root, screen)
        final_relative = screen["final_file"]
        final_path = inside(root, final_relative)
        if not final_path.is_file() or digest(final_path) != screen["final_sha256"]:
            raise ValueError(f"changed final image: {sid}")
        final_role = (
            "GENERATED FINAL"
            if screen.get("pixel_provenance") == "generated_from_references"
            else "FINAL IMAGE"
        )
        items = [
            {
                "file": final_relative,
                "sha256": screen["final_sha256"],
                "roles": [final_role],
            }
        ] + refs
        cols = min(3, len(items))
        rows = (len(items) + cols - 1) // cols
        board = Image.new("RGB", (cols * 375, rows * 440), "#eaf0f6")
        for i, item in enumerate(items):
            label = " + ".join(item["roles"])
            tile(
                board,
                (i % cols) * 375,
                (i // cols) * 440,
                label,
                inside(root, item["file"]),
                item["file"],
            )
        relative_board = f"英文版/预览/来源对照/{sid}.jpg"
        board.save(root / relative_board, quality=93)
        records.append(
            {
                "screen_id": sid,
                "contract_sha256": contract_digest(screen),
                "final_file": final_relative,
                "final_sha256": screen["final_sha256"],
                "pixel_provenance": screen.get("pixel_provenance", "source_pixels"),
                "actual_pixel_sources": screen["actual_pixel_sources"],
                "references": refs,
                "board_file": relative_board,
                "board_sha256": digest(root / relative_board),
            }
        )
    order = {
        screen["screen_id"]: i for i, screen in enumerate(contracts["screen_contracts"])
    }
    records.sort(key=lambda row: order.get(row["screen_id"], len(order)))
    index = {
        "schema_version": 1,
        "goods_id": root.name,
        "contracts_sha256": digest(contracts_path),
        "screens": records,
    }
    (root / "工作文件/source_comparison_index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"BUILT: {len(screens)} source comparison boards")


def check(root: Path, screen_id: str | None = None) -> None:
    contracts_path = root / "工作文件/screen_contracts.json"
    contracts = json.loads(contracts_path.read_text(encoding="utf-8"))
    index = json.loads(
        (root / "工作文件/source_comparison_index.json").read_text(encoding="utf-8")
    )
    if index.get("goods_id") != root.name or (
        screen_id is None and index.get("contracts_sha256") != digest(contracts_path)
    ):
        raise ValueError("source comparison index is stale")
    indexed = {row["screen_id"]: row for row in index["screens"]}
    if screen_id is None and len(indexed) != len(contracts["screen_contracts"]):
        raise ValueError("source comparison board count differs from screen contracts")
    screens = contracts["screen_contracts"]
    if screen_id is not None:
        screens = [screen for screen in screens if screen["screen_id"] == screen_id]
        if len(screens) != 1:
            raise ValueError(f"unknown or duplicate screen_id: {screen_id}")
    for screen in screens:
        sid = screen["screen_id"]
        if not __import__("re").fullmatch(r"[A-Za-z0-9_-]+", sid):
            raise ValueError("invalid screen id")
        row = indexed.get(sid)
        if row is None or row["references"] != sources(root, screen):
            raise ValueError(f"source comparison references changed: {sid}")
        if row.get("contract_sha256") not in (None, contract_digest(screen)):
            raise ValueError(f"screen contract changed: {sid}")
        if (
            row.get("pixel_provenance", "source_pixels")
            != screen.get("pixel_provenance", "source_pixels")
            or row["actual_pixel_sources"] != screen["actual_pixel_sources"]
        ):
            raise ValueError(f"actual pixel sources changed: {sid}")
        if row["final_file"] != screen["final_file"] or row["final_sha256"] != digest(
            inside(root, screen["final_file"])
        ):
            raise ValueError(f"final image changed: {sid}")
        board = inside(root, row["board_file"])
        if not board.is_file() or row["board_sha256"] != digest(board):
            raise ValueError(f"comparison board missing or changed: {sid}")
    print(f"VALID: {len(screens)} source comparison boards")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("product_dir", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--screen-id",
        help="Build or check one completed screen before the full suite is ready",
    )
    args = parser.parse_args()
    root = args.product_dir.resolve()
    from validate_collection import require_ready

    try:
        require_ready(root)
        check(root, args.screen_id) if args.check else build(root, args.screen_id)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
