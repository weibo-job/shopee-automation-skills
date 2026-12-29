"""Optional local adapter. Use only a trusted executable set by the operator."""

import os, subprocess, json, argparse, io
from pathlib import Path
from PIL import Image


def generate(request, out):
    tool = Path(os.environ["SHOPEE_IMAGE_ADAPTER"])
    if not tool.is_absolute() or not tool.is_file() or out.exists():
        raise ValueError("adapter or output invalid")
    data = json.loads(request.read_text(encoding="utf8"))
    if not data["references"] or not data["prompt"]:
        raise ValueError("missing references or prompt")
    for p in data["references"]:
        path = (request.parent / p).resolve()
        path.relative_to(request.parent.resolve())
        with Image.open(path) as image:
            image.verify()
    result = subprocess.run(
        [str(tool)],
        input=json.dumps(data).encode(),
        cwd=request.parent,
        stdout=subprocess.PIPE,
        check=True,
        timeout=600,
    )
    with Image.open(io.BytesIO(result.stdout)) as im:
        im.load()
        if im.format != "PNG":
            raise ValueError("expected PNG")
    with out.open("xb") as f:
        f.write(result.stdout)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("request", type=Path)
    a.add_argument("output", type=Path)
    args = a.parse_args()
    generate(args.request.resolve(), args.output.resolve())
