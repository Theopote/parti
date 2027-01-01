"""License terms stay as decided (increment 248).

Navi decided 2027-01-01: the repository (code and docs, including the
style-gene documents) is Apache-2.0, the Parti name/trademark is
reserved, and a future Fab package would use the Fab Standard License
separately. These tests pin that so the license cannot silently drift
or vanish in a later cleanup.
"""

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LICENSE = (ROOT / "LICENSE").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")


class LicenseTests(unittest.TestCase):
    def test_license_file_is_full_apache_2_0(self):
        for marker in (
            "Apache License",
            "Version 2.0, January 2004",
            "TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION",
            "2. Grant of Copyright License",
            "3. Grant of Patent License",
            "6. Trademarks",
            "END OF TERMS AND CONDITIONS",
        ):
            self.assertIn(marker, LICENSE)

    def test_readme_states_license_and_trademark_reservation(self):
        self.assertIn("## 许可证", README)
        self.assertIn("[Apache License 2.0](LICENSE)", README)
        self.assertIn("Parti 名称与商标保留", README)

    def test_style_gene_docs_under_same_license(self):
        self.assertIn("docs/style-genes/", README)
        self.assertIn("风格文化基因文档）以", README)
        self.assertTrue(any((ROOT / "docs/style-genes").glob("*.md")))

    def test_fab_package_separate_and_pyproject_declares(self):
        self.assertIn("Fab Standard License", README)
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('license = { text = "Apache-2.0" }', pyproject)


if __name__ == "__main__":
    unittest.main()
