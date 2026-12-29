"""Merchant transport. No redirects, retries, log of request URLs or publish routes."""

import os, time, hmac, json, base64, secrets, subprocess, sys, hashlib
from urllib.parse import urlencode
from http.client import HTTPSConnection
from pathlib import Path

HOST = "partner.shopeemobile.com"
READ = {
    "get_global_item_list",
    "get_global_item_info",
    "get_global_model_list",
    "get_category",
    "get_attributes",
    "get_brand_list",
}
WRITE = {"upload_image", "add_global_item", "init_tier_variation"}


def env(name):
    v = os.environ.get("SHOPEE_" + name)
    if not v:
        raise ValueError("Missing SHOPEE_" + name)
    return v


def send(path, params, method, body, kind):
    con = HTTPSConnection(HOST, timeout=35)
    try:
        con.request(
            method, path + "?" + urlencode(params), body, {"Content-Type": kind}
        )
        r = con.getresponse()
        if r.status != 200:
            raise RuntimeError(f"Shopee HTTP {r.status}")
        data = json.loads(r.read())
        if data.get("error"):
            raise RuntimeError("Shopee rejected request; check token, scope and schema")
        return data
    finally:
        con.close()


def signed(path, extra=""):
    pid = int(env("PARTNER_ID"))
    stamp = int(time.time())
    sig = hmac.new(
        env("PARTNER_KEY").encode(),
        f"{pid}{path}{stamp}{extra}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return dict(partner_id=pid, timestamp=stamp, sign=sig)


def token_file():
    return Path(env("TOKEN_FILE")).expanduser()


def token():
    t = json.loads(token_file().read_text(encoding="utf8"))
    if str(t["merchant_id"]) != env("MERCHANT_ID"):
        raise ValueError("merchant mismatch")
    if t["expires_at"] < time.time() + 90:
        raise ValueError("token expiring; run transport.py refresh")
    return t["access_token"]


def authorize(action):
    mid = int(env("MERCHANT_ID"))
    body = dict(partner_id=int(env("PARTNER_ID")), merchant_id=mid)
    if action == "exchange":
        path = "/api/v2/auth/token/get"
        body["code"] = env("CODE")
        if token_file().exists():
            raise ValueError("choose unused token file")
    elif action == "refresh":
        path = "/api/v2/auth/access_token/get"
        old = json.loads(token_file().read_text(encoding="utf8"))
        if old["merchant_id"] != mid:
            raise ValueError("merchant mismatch")
        body["refresh_token"] = old["refresh_token"]
    else:
        raise ValueError("exchange or refresh")
    res = send(
        path, signed(path), "POST", json.dumps(body).encode(), "application/json"
    )
    if mid not in res.get("merchant_id_list", [res.get("merchant_id", mid)]):
        raise ValueError("merchant mismatch")
    data = dict(
        merchant_id=mid,
        access_token=res["access_token"],
        refresh_token=res["refresh_token"],
        expires_at=time.time() + int(res["expire_in"]),
    )
    f = token_file()
    tmp = f.with_name(f.name + "." + secrets.token_hex(6))
    with os.fdopen(
        os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
    ) as out:
        json.dump(data, out)
    os.replace(tmp, f)


def direct(mid, op, payload):
    if op not in READ | WRITE or str(mid) != env("MERCHANT_ID"):
        raise ValueError("operation or merchant refused")
    key = token()
    path = (
        "/api/v2/"
        + ("media_space/" if op == "upload_image" else "global_product/")
        + op
    )
    params = dict(**signed(path, key + str(mid)), merchant_id=mid, access_token=key)
    body = None
    kind = "application/json"
    if op in READ:
        if params.keys() & payload.keys():
            raise ValueError("reserved parameter")
        params.update(payload)
    elif op == "upload_image":
        boundary = secrets.token_hex(18)
        kind = "multipart/form-data; boundary=" + boundary
        image = base64.b64decode(payload["image"], validate=True)
        ext = "png" if image.startswith(b"\x89PNG") else "jpeg"
        body = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="image.{ext}"\r\nContent-Type: image/{ext}\r\n\r\n'.encode()
            + image
            + f"\r\n--{boundary}--\r\n".encode()
        )
    else:
        body = json.dumps(payload).encode()
    return send(path, params, "GET" if op in READ else "POST", body, kind)["response"]


def api(mid, op, payload):
    mode = os.getenv("SHOPEE_CONNECTION_MODE", "direct")
    if mode == "direct":
        return direct(mid, op, payload)
    if mode != "vps":
        raise ValueError("unknown mode")
    out = subprocess.run(
        [
            "ssh",
            "-T",
            "-oBatchMode=yes",
            "-oStrictHostKeyChecking=yes",
            "shopee-helper",
            "shopee-rpc",
        ],
        input=json.dumps([mid, op, payload]).encode(),
        stdout=subprocess.PIPE,
        timeout=55,
        check=True,
    )
    return json.loads(out.stdout)


if __name__ == "__main__":
    try:
        import argparse

        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("action", choices=["exchange", "refresh", "rpc"])
        action = parser.parse_args().action
        if action == "rpc":
            mid, op, data = json.load(sys.stdin)
            print(json.dumps(direct(mid, op, data)))
        else:
            authorize(action)
    except Exception:
        sys.exit(
            "Request failed. Check account, authorization, expiry and network before retrying."
        )
