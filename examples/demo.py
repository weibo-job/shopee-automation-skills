"""Synthetic offline fixture. No browser, remote account or image provider."""

import json, sys, hashlib, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw

base = Path(__file__).resolve().parents[1]


def write(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=2),
        encoding="utf8",
    )


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(stage, tool, root, *args):
    path = next((base / "skills").glob("*" + stage + "/scripts/" + tool + ".py"))
    subprocess.run([sys.executable, str(path), str(root), *args], check=True)


def fixture(root, n=2):
    root.mkdir(parents=True)
    write(root / "DEMO_ONLY", "Offline test fixtures only")

    def picture(f, i, size=(800, 800)):
        p = root / f
        p.parent.mkdir(parents=True, exist_ok=True)
        im = Image.new("RGB", size, "#f5f6f8")
        d = ImageDraw.Draw(im)
        d.rounded_rectangle(
            (175, 185, 625, 615), radius=65, fill=["#284773", "#b07962"][i % 2]
        )
        d.text((205, 365), f"TEST ONLY  /  {i}", fill="white", font_size=38)
        im.save(p)
        return digest(p)

    evidence = root / "采集证据"
    groups = dict(video=[])
    skus = []
    for key, folder in zip(("main", "detail", "sku"), ("主图", "详情图", "SKU图")):
        rows = []
        groups[key] = []
        for i in range(1, (n if key == "sku" else 1) + 1):
            f = f"原版素材/{folder}/{i}.jpg"
            item = dict(source_order=i, source_url=f"https://example.invalid/{key}/{i}")
            groups[key].append(item)
            rows.append(
                dict(
                    **item,
                    download_status="complete",
                    local_file=f,
                    sha256=picture(f, i),
                )
            )
            if key == "sku":
                skus.append(
                    dict(
                        source_order=i,
                        source_name=f"样品{i}",
                        english_name=f"Sample {i}",
                        source_image=f,
                        source_price=5 + i,
                        source_currency="CNY",
                        stock=4,
                        stock_source="fixture",
                        price_rule="deferred_to_listing",
                        pricing_status="pending_pricing",
                        selling_price=None,
                    )
                )
        write(evidence / (key + "_manifest.json"), rows)
    for i in [1, 2]:
        write(
            evidence / f"source_scan_{i:03}.json",
            dict(
                groups=groups,
                sku_snapshot=[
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
                ],
                scan_evidence=dict(full_scroll=True, reached_region_end=True),
            ),
        )
    title = "Test Tile"
    desc = "Synthetic sample for local validation only."
    write(
        root / "商品信息.json",
        dict(
            goods_id=root.name,
            skus=skus,
            title=dict(english=title),
            description=dict(english=desc),
            scan_evidence=dict(stable=True, consecutive_matching_passes=2),
        ),
    )
    for f, v in zip(
        ["英文标题.txt", "英文描述.txt", "source-design-language.md"],
        [title, desc, "Solid tile, cream field. Test only."],
    ):
        write(root / f, v)
    run("collector", "seal", root)
    work = root / "工作文件"
    manifest = dict(
        schema_version=2,
        approvals=dict.fromkeys(
            ["facts_sku", "design_sample", "package_audit"], "APPROVED"
        ),
        source_skus=skus,
    )
    screens = []
    files = []
    coverage = {}
    white = "工作文件/white.jpg"

    def review(src, output, h, i):
        def evidence(label, j):
            path = f"工作文件/evidence/{label}-{i}.jpg"
            return dict(file=path, sha256=picture(path, j))

        source_hash = digest(root / src)
        checks = {
            key: dict(
                status="PASS",
                source_observation="TEST_ONLY",
                final_observation="TEST_ONLY",
                reason="TEST_ONLY",
            )
            for key in (
                "silhouette",
                "structure",
                "sku_appearance",
                "markings",
                "usage_relation",
            )
        }
        return dict(
            source_file=src,
            source_sha256=source_hash,
            final_file=output,
            final_sha256=h,
            subject_review=dict(
                reviewer="TEST_ONLY",
                source_sha256=source_hash,
                final_sha256=h,
                checks=checks,
                overview=evidence("overview", 100 + i),
                details=evidence("details", 200 + i),
            ),
        )

    whites = []
    for i in range(4):
        path = white if i == 0 else f"工作文件/white{i}.jpg"
        whites.append(
            review("原版素材/主图/1.jpg", path, picture(path, 30 + i), 30 + i)
        )
    write(work / "white-audit.json", dict(files=whites))
    wh = digest(root / white)
    for g, count, folder in zip(
        ["main", "sku", "detail"], [9, n, 2], ["主图", "SKU图", "详情图"]
    ):
        images = manifest[g + "_images"] = []
        for i in range(1, count + 1):
            sid = f"{g.upper()}-{i:02}"
            f = f"英文版/已确认/{folder}/{sid}.jpg"
            h = picture(f, len(files) + 1, (900, 1200) if g == "detail" else (800, 800))
            row = dict(id=sid, file=f)
            if g == "sku":
                row.update(source_order=i, source_name=skus[i - 1]["source_name"])
            images.append(row)
            src = f"原版素材/{folder}/{i if g=='sku' else 1}.jpg"
            rec = dict(screen_id=sid, final_file=f, final_sha256=h)
            screens.append(
                dict(
                    **rec,
                    primary_source=src,
                    primary_source_sha256=digest(root / src),
                    white_reference=white,
                    white_reference_sha256=wh,
                    actual_pixel_sources=[],
                    pixel_provenance="generated_from_references",
                )
            )
            files.append(
                dict(**rec, asset_group=g, visual_pass=True, reviewer="TEST_ONLY")
            )
        coverage[g] = dict(
            human_interaction=files[-2] if count > 1 else files[-1],
            usage_scene=files[-1],
        )
    write(work / "screen_contracts.json", dict(screen_contracts=screens))
    write(work / "delivery-manifest.json", manifest)
    run("builder", "build_source_comparisons", root)
    ix = "工作文件/source_comparison_index.json"
    for row, board in zip(
        files, json.loads((root / ix).read_text(encoding="utf8"))["screens"]
    ):
        row["source_comparison"] = dict(
            board_file=board["board_file"],
            board_sha256=board["board_sha256"],
            status="PASS",
            observation="Synthetic fixture for structural tests only.",
            reviewed_at="TEST_ONLY",
        )
    for i, (row, screen) in enumerate(zip(files, screens)):
        row.update(
            review(screen["primary_source"], row["final_file"], row["final_sha256"], i)
        )
    write(
        work / "asset_audit_receipt.json",
        dict(
            ok=True,
            files=files,
            source_comparison_index=dict(file=ix, sha256=digest(root / ix)),
        ),
    )
    write(
        work / "coverage_receipt.json",
        dict(
            ok=True,
            product_display_type="non_wearable",
            groups=coverage,
            representative_samples=dict(
                **coverage["main"],
                subject_white=dict(
                    final_file=white,
                    final_sha256=wh,
                    visual_pass=True,
                    reviewer="TEST_ONLY",
                ),
            ),
        ),
    )
    run("builder", "approve_image_set", root, "--mark-approved")
    write(
        root / "listing.json",
        json.loads((base / "examples/listing.json").read_text(encoding="utf8")),
    )


if __name__ == "__main__":
    root = Path(tempfile.mkdtemp()) / "10001"
    fixture(root)
    print(root, flush=True)
    run("uploader", "listing", root, "--simulate")
