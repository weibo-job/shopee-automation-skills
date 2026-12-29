"""Run local installation checks without connecting to a service."""

import sys, subprocess, os, shutil, argparse
from pathlib import Path


def check(dest, skill=None):
    errors = []
    for name, tools in {
        "material-collector": ["seal", "validate_collection"],
        "english-image-builder": [
            "approve_image_set",
            "provider",
            "build_source_comparisons",
            "validate_delivery",
            "validate_coverage_receipt",
            "validate_collection",
        ],
        "global-product-uploader": [
            "listing",
            "metadata",
            "approve_image_set",
            "validate_collection",
            "validate_delivery",
            "validate_coverage_receipt",
            "build_source_comparisons",
        ],
    }.items():
        if skill and skill != "shopee-" + name:
            continue
        if name != "material-collector":
            tools += ["validate_subject_reference_plan", "validate_subject_review"]
        if name == "global-product-uploader":
            tools.append("transport")
        d = dest / ("shopee-" + name)
        if not (d / "SKILL.md").is_file():
            errors.append(str(d))
            continue
        for tool in tools:
            path = d / "scripts" / (tool + ".py")
            if subprocess.run(
                [sys.executable, str(path), "--help"], capture_output=True
            ).returncode:
                errors.append(str(path))
    return errors


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument(
        "--dest", type=Path, default=Path(__file__).resolve().parent / "skills"
    )
    a.add_argument("--live-config", action="store_true")
    single = Path(__file__).resolve().parent
    a.add_argument(
        "--skill",
        choices=[
            "shopee-" + key
            for key in (
                "material-collector",
                "english-image-builder",
                "global-product-uploader",
            )
        ],
    )
    if (single / "SKILL.md").exists():
        a.set_defaults(dest=single.parent, skill=single.name)
    args = a.parse_args()
    if sys.version_info < (3, 9):
        sys.exit("Install Python >=3.9")
    try:
        import PIL

        if tuple(map(int, PIL.__version__.split(".")[:2])) < (10, 4):
            raise ImportError
    except ImportError:
        sys.exit("Run python -m pip install -r requirements.txt")
    errors = check(args.dest.expanduser(), args.skill)
    if args.live_config:
        keys = ["MERCHANT_ID"]
        mode = os.getenv("SHOPEE_CONNECTION_MODE", "direct")
        if mode not in ("direct", "vps"):
            errors.append("Unknown connection mode")
        if mode == "vps":
            if not shutil.which("ssh"):
                errors.append("Install OpenSSH")
        else:
            keys += ["PARTNER_ID", "PARTNER_KEY", "TOKEN_FILE"]
            if not Path(os.getenv("SHOPEE_TOKEN_FILE", "")).expanduser().is_file():
                errors.append("Token file missing")
            else:
                import json, time

                try:
                    token = json.loads(
                        Path(os.environ["SHOPEE_TOKEN_FILE"])
                        .expanduser()
                        .read_text(encoding="utf8")
                    )
                    if (
                        str(token["merchant_id"]) != os.getenv("SHOPEE_MERCHANT_ID")
                        or not token["access_token"]
                        or not token["refresh_token"]
                        or not token["expires_at"] > time.time() + 90
                    ):
                        errors.append(
                            "Token unusable: check expiry, merchant and fields"
                        )
                except (OSError, KeyError, TypeError, ValueError):
                    errors.append("Invalid token file")
        errors.extend(
            "Missing SHOPEE_" + k for k in keys if not os.getenv("SHOPEE_" + k)
        )
    if errors:
        sys.exit("\n".join(errors))
    print("OK: local scripts. Check browser, image tool and API access separately.")
