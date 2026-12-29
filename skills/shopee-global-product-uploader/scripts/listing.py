"""Default mode is local preview. Explicit simulation uses in-memory responses."""

import argparse, hashlib, json, sys, os, base64
from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_UP
from approve_image_set import validate, sha256
from transport import api, env


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def save(p, obj):
    t = p.with_suffix(".tmp")
    with t.open("x", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(t, p)


def price(cost, g, p):
    fx, fee, margin, discount, freight = [
        D(str(p[k]))
        for k in ("cny_per_unit", "fees", "margin", "discount", "freight_per_10g")
    ]
    require(
        fx > 0
        and fee >= 0
        and margin >= 0
        and fee + margin < 1
        and 0 < discount <= 1
        and freight >= 0
        and cost > 0
        and g > 0,
        "invalid pricing",
    )
    result = float(
        (
            (D(str(cost)) / fx + D(str(g)) * freight / 10)
            / (discount * (1 - fee - margin))
        ).quantize(D(".01"), ROUND_HALF_UP)
    )
    require(0 < result < float("inf"), "price out of range")
    return result


def prepare(root):
    require(
        (root / "listing.json").is_file(),
        "Missing listing.json. Copy references/listing.example.json into product directory as listing.json and replace example values.",
    )
    errors, marker = validate(root)
    require(not errors, errors)
    require(read(root / "IMAGE_SET_APPROVED") == marker, "stale image approval")
    info = read(root / "商品信息.json")
    cfg = read(root / "listing.json")
    manifest = read(root / "工作文件/delivery-manifest.json")
    require(
        cfg["merchant_id"] > 0
        and cfg["category_id"] > 0
        and cfg["category_evidence"]
        and cfg["currency_evidence"]
        and cfg["pricing"]["currency"],
        "metadata or currency missing",
    )
    import re

    require(
        re.fullmatch("[A-Z]{3}", cfg["pricing"]["currency"])
        and all(
            isinstance(cfg[k], str) and cfg[k].strip()
            for k in ("category_evidence", "currency_evidence")
        ),
        "Invalid currency or missing evidence",
    )
    skus = info["skus"]
    require(
        len(skus) == len(cfg["weights"])
        and len({s["english_name"] for s in skus}) == len(skus),
        "SKU mismatch",
    )
    require(
        all(type(cfg[k]) is int for k in ("category_id", "merchant_id"))
        and isinstance(cfg["brand"], dict)
        and type(cfg["brand"]["brand_id"]) is int
        and isinstance(cfg["attribute_list"], list),
        "category fields",
    )
    if "dimension" in cfg:
        require(
            all(
                cfg["dimension"][k] > 0
                for k in ("package_length", "package_height", "package_width")
            ),
            "package dimensions",
        )
    models = []
    for i, (s, w) in enumerate(zip(skus, cfg["weights"])):
        require(
            s["source_currency"] == "CNY"
            and w["source_order"] == i + 1
            and isinstance(w["evidence"], str)
            and w["evidence"].strip()
            and type(w["grams"]) in (float, int)
            and 0 < w["grams"] < float("inf")
            and s["stock_source"]
            and (
                s["stock_source"] != "default_100"
                or cfg.get("confirm_default_stock") is True
            ),
            "source basis missing",
        )
        stock = dict(stock=s["stock"])
        if cfg.get("location_id"):
            stock["location_id"] = cfg["location_id"]
        models.append(
            dict(
                tier_index=[i],
                global_model_sku=f"{root.name}-{i+1}",
                original_price=price(s["source_price"], w["grams"], cfg["pricing"]),
                seller_stock=[stock],
            )
        )
    item = {k: cfg[k] for k in ("brand", "attribute_list", "condition", "category_id")}
    if "dimension" in cfg:
        item["dimension"] = cfg["dimension"]
    item.update(
        global_item_name=info["title"]["english"],
        global_item_sku=root.name,
        weight=max(w["grams"] for w in cfg["weights"]) / 1000,
        original_price=models[0]["original_price"],
        seller_stock=models[0]["seller_stock"],
        description_type="extended",
    )
    groups = {
        k: [x["file"] for x in manifest[k + "_images"]]
        for k in ("main", "sku", "detail")
    }
    return dict(
        merchant=cfg["merchant_id"],
        item=item,
        models=models,
        names=[s["english_name"] for s in skus],
        description=info["description"]["english"],
        groups=groups,
        hashes=marker["final_files"],
        approval=sha256(root / "IMAGE_SET_APPROVED"),
        config=cfg,
    )


def digest(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


class Simulator:
    def __init__(self):
        self.item = None
        self.models = []
        self.calls = []

    def __call__(self, mid, op, p):
        self.calls.append(op)
        if op == "get_global_item_list":
            return dict(
                global_item_list=[dict(global_item_id=1)] if self.item else [],
                has_next_page=False,
            )
        if op == "upload_image":
            return dict(
                image_info=dict(
                    image_id=hashlib.sha256(p["image"].encode()).hexdigest()[:16]
                )
            )
        if op == "add_global_item":
            self.item = dict(**p, global_item_id=1)
            return dict(global_item_id=1)
        if op == "init_tier_variation":
            from copy import deepcopy

            self.tiers = deepcopy(p["tier_variation"])
            self.models = deepcopy(p["global_model"])
            return {}
        if op == "get_global_model_list":
            return dict(
                global_model=self.models, tier_variation=getattr(self, "tiers", [])
            )
        if op == "get_global_item_info":
            return dict(global_item_list=[self.item])
        raise ValueError("unexpected operation")


def find(call, sku):
    offset = ""
    seen = set()
    matches = []
    while offset not in seen:
        seen.add(offset)
        page = call("get_global_item_list", dict(offset=offset, page_size=50))
        for r in page["global_item_list"]:
            records = call(
                "get_global_item_info",
                dict(global_item_id_list=str(r["global_item_id"])),
            )["global_item_list"]
            require(
                len(records) == 1
                and records[0]["global_item_id"] == r["global_item_id"],
                "incomplete duplicate scan",
            )
            if records[0]["global_item_sku"] == sku:
                matches.append(r["global_item_id"])
        if page["has_next_page"] is False:
            return matches
        offset = page["offset"]
    raise ValueError("pagination stalled")


def execute(root, plan, client, statefile):
    mid = plan["merchant"]

    def call(op, p):
        for attempt in range(3):
            try:
                return client(mid, op, p)
            except (TimeoutError, ConnectionError):
                if (
                    op
                    not in (
                        "get_global_item_list",
                        "get_global_item_info",
                        "get_global_model_list",
                    )
                    or attempt == 2
                ):
                    raise

    state = (
        read(statefile) if statefile.exists() else dict(plan=digest(plan), images={})
    )
    require(state["plan"] == digest(plan), "changed plan; reconcile prior writes")

    def commit():
        save(statefile, state)

    if state.pop("structural_readback", False):
        commit()
    found = find(call, root.name)
    gid = state.get("id")
    require(
        found == ([gid] if gid else []),
        "existing or ambiguous item; inspect before any write",
    )
    if state.get("pending"):
        if (
            state["pending"] == "init_tier_variation"
            and gid
            and call("get_global_model_list", dict(global_item_id=gid))["global_model"]
        ):
            state.pop("pending")
            state["initialized"] = True
            commit()
        else:
            raise ValueError(
                "unresolved request; inspect remote response before recovery"
            )

    def write(op, p):
        state["pending"] = op
        commit()
        result = call(op, p)
        del state["pending"]
        return result

    ids = state["images"]
    for paths in plan["groups"].values():
        for path in paths:
            if path in ids:
                continue
            data = (root / path).read_bytes()
            require(
                hashlib.sha256(data).hexdigest() == plan["hashes"][path],
                "changed media",
            )
            image = write("upload_image", dict(image=base64.b64encode(data).decode()))[
                "image_info"
            ]["image_id"]
            require(image, "missing image id")
            ids[path] = image
            commit()

    def images(k):
        return [ids[f] for f in plan["groups"][k]]

    fields = [dict(field_type="text", text=plan["description"])] + [
        dict(field_type="image", image_info=dict(image_id=i)) for i in images("detail")
    ]
    item = dict(
        plan["item"],
        image=dict(image_id_list=images("main")),
        description_info=dict(extended_description=dict(field_list=fields)),
    )
    if not gid:
        require(not find(call, root.name), "duplicate item")
        gid = write("add_global_item", item)["global_item_id"]
        require(gid, "missing global id")
        state["id"] = gid
        commit()
    opts = [
        dict(option=n, image=dict(image_id=i))
        for n, i in zip(plan["names"], images("sku"))
    ]
    if not state.get("initialized"):
        require(
            not call("get_global_model_list", dict(global_item_id=gid))["global_model"],
            "existing models",
        )
        write(
            "init_tier_variation",
            dict(
                global_item_id=gid,
                tier_variation=[dict(name="Variant", option_list=opts)],
                global_model=plan["models"],
            ),
        )
        state["initialized"] = True
        commit()
    actual = call("get_global_item_info", dict(global_item_id_list=str(gid)))[
        "global_item_list"
    ][0]
    require(
        actual["global_item_id"] == gid
        and all(actual[k] == v for k, v in item.items()),
        "remote item mismatch; manual reconciliation",
    )
    result = call("get_global_model_list", dict(global_item_id=gid))
    tiers = result.get("tier_variation", [])
    require(
        len(tiers) == 1
        and tiers[0]["name"] == "Variant"
        and [(r["option"], r["image"]["image_id"]) for r in tiers[0]["option_list"]]
        == list(zip(plan["names"], images("sku"))),
        "remote SKU options or image order mismatch",
    )
    models = result["global_model"]
    require(
        len(models) == len(plan["models"])
        and all(
            all(a[k] == v for k, v in b.items()) for a, b in zip(models, plan["models"])
        ),
        "remote model mismatch",
    )
    state["structural_readback"] = True
    commit()
    return gid


def authorize(root, plan, confirmation):
    require(
        not (root / "DEMO_ONLY").exists()
        and "TEST_ONLY" not in json.dumps(plan)
        and "TEST_ONLY"
        not in (root / "工作文件/asset_audit_receipt.json").read_text(encoding="utf8"),
        "fixture refused",
    )
    require(
        digest(plan) == confirmation
        and env("MERCHANT_ID") == str(plan["merchant"])
        and env("CONFIRM_GOODS_ID") == root.name,
        "authorization mismatch",
    )
    require(
        env("API_SCHEMA_VERIFIED") == "yes",
        "review current merchant API contract first",
    )


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("product", type=Path)
    g = a.add_mutually_exclusive_group()
    g.add_argument("--simulate", action="store_true")
    g.add_argument("--apply", metavar="PLAN_SHA256")
    args = a.parse_args()
    root = args.product.resolve()
    plan = prepare(root)
    if args.simulate:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            execute(root, plan, Simulator(), Path(tmp) / "mock.json")
        print("OFFLINE SIMULATION OK")
    elif args.apply:
        authorize(root, plan, args.apply)
        lock = root / ".listing.lock"
        lock.mkdir()
        try:
            print(
                "Structural readback only. Review remote media:",
                execute(root, plan, api, root / "remote-state.json"),
            )
        finally:
            lock.rmdir()
    else:
        print(json.dumps(plan, indent=2, ensure_ascii=False), digest(plan))


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:
        sys.exit("Missing required file: " + Path(e.filename).name)
    except KeyError as e:
        sys.exit("Missing input or response field: " + str(e))
    except Exception as e:
        sys.exit(
            f"Stopped ({type(e).__name__}). "
            + (
                str(e)
                if type(e) in (ValueError, RuntimeError)
                else "Check input, account and saved state."
            )
        )
