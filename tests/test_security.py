import re, unittest
from pathlib import Path


class Hygiene(unittest.TestCase):
    def test_source(self):
        for p in Path(__file__).resolve().parents[1].rglob("*"):
            if not p.is_file() or any(
                part in {".venv", ".git", "__pycache__"} for part in p.parts
            ):
                continue
            self.assertNotIn(p.name, (".DS_Store", ".env", "token.json"))
            if p.suffix not in {".py", ".md", ".yaml", ".yml", ".json"}:
                continue
            text = p.read_text(encoding="utf8")
            self.assertNotRegex(
                text,
                r"/(?:Users|home)/[^/]+/|\b(?:\d{1,3}\.){3}\d{1,3}\b|-----BEGIN [A-Z]+ PRIVATE KEY-----|(?:ghp_|sk-)[A-Za-z0-9]{20,}",
            )
            if p.name == "SKILL.md":
                self.assertTrue(text.startswith("---\nname: " + p.parent.name + "\n"))
                for link in re.findall(r"\]\(([^)]+)\)", text):
                    self.assertTrue((p.parent / link).exists(), link)
