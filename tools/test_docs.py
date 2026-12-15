"""Keep repository documentation from turning into a build catalog."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def recipe_names(directory: str) -> set[str]:
    root = ROOT / directory
    return {
        path.relative_to(root).with_suffix("").as_posix()
        for path in root.rglob("*.py")
        if not path.name.startswith("_") and "__pycache__" not in path.parts
    }


class ReadmeCatalogTests(unittest.TestCase):
    def test_readme_does_not_link_bundled_builds(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        names = recipe_names("builds") | recipe_names("sites")
        for name in sorted(names):
            with self.subTest(name=name):
                self.assertNotIn(f"builds/{name}.py", readme)
                self.assertNotIn(f"sites/{name}.py", readme)
                self.assertNotIn(f"previews/{name}", readme)


if __name__ == "__main__":
    unittest.main()
