"""Bind completed source files without modifying the source facts."""

from validate_collection import sha256, validate, mark_ready
from pathlib import Path
import argparse, json
from datetime import datetime, timezone


def seal(root):
    if any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("No symbolic links in product folder")
    files = ["采集证据/" + k + "_manifest.json" for k in ("main", "detail", "sku")] + [
        "商品信息.json",
        "英文标题.txt",
        "英文描述.txt",
        "source-design-language.md",
    ]
    if (root / "采集证据/review_manifest.json").is_file():
        files.append("采集证据/review_manifest.json")
    state = root / "workflow_state.json"
    data = json.loads(state.read_text(encoding="utf8")) if state.exists() else {}
    if data.get("current_stage") not in (None, "collecting", "collected"):
        raise ValueError("refuse to reset downstream state")
    data.update(
        updated_at=datetime.now(timezone.utc).isoformat(),
        goods_id=root.name,
        current_stage="collected",
        collection_complete=True,
        evidence_sha256={p: sha256(root / p) for p in files},
    )
    old = state.read_bytes() if state.exists() else None
    try:
        state.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8"
        )
        errors, hashes, gid = validate(root)
        if errors:
            raise ValueError(errors)
        mark_ready(root, hashes, gid)
    except BaseException:
        if old is None:
            state.unlink(missing_ok=True)
        else:
            state.write_bytes(old)
        raise


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("product", type=Path)
    root = a.parse_args().product.resolve()
    if not root.is_dir():
        a.error("商品目录不存在 / Product directory missing: " + str(root))
    try:
        seal(root)
        print("READY:", root / "COLLECTED_READY")
    except FileNotFoundError as exc:
        a.error(
            "缺少采集文件 / Missing input: "
            + str(exc.filename)
            + " | references/collection-contract.md"
        )
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        a.error("采集资料校验失败 / Invalid collection: " + str(exc))
