"""Install into an empty destination or an unused set of skill names."""

import argparse, shutil, sys, os
from pathlib import Path


def install(dest, skill=None):
    src = Path(__file__).resolve().parent / "skills"
    names = sorted(p.name for p in src.iterdir() if (p / "SKILL.md").is_file())
    if not names:
        raise ValueError("No skills found")
    if skill:
        if skill not in names:
            raise ValueError("Unknown skill")
        names = [skill]
    dest = dest.expanduser().resolve()
    if dest.is_relative_to(src):
        raise ValueError("Choose a separate directory")
    dest.mkdir(exist_ok=True, parents=True)
    for name in names:
        p = dest / name
        if p.exists() or p.is_symlink():
            raise FileExistsError(
                f"Already installed: {p}. Choose --dest or isolate the existing installation."
            )
    for name in names:
        shutil.copytree(
            src / name,
            dest / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )
        print(dest / name)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--dest", type=Path)
    a.add_argument("--skill")
    a.add_argument("--host", choices=["codex", "claude"], default="codex")
    args = a.parse_args()
    try:
        home = (
            Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
            if args.host == "codex"
            else Path.home() / ".claude"
        )
        install(args.dest or home / "skills", args.skill)
    except (ValueError, OSError) as e:
        sys.exit(str(e))
