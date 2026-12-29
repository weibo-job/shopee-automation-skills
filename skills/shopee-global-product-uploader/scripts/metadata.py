"""Read-only merchant metadata query."""

from transport import api, env
import json, argparse

if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument(
        "operation", choices=["get_category", "get_attributes", "get_brand_list"]
    )
    a.add_argument("parameters", nargs="?", default="{}")
    args = a.parse_args()
    print(
        json.dumps(
            api(int(env("MERCHANT_ID")), args.operation, json.loads(args.parameters)),
            ensure_ascii=False,
            indent=2,
        )
    )
