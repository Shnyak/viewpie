"""Static packaging checks for the WallVision Debian identity transition."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DebianIdentityTests(unittest.TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding="utf-8")

    def test_new_package_replaces_legacy_package(self):
        control = self.read("debian/control")
        self.assertIn("Source: wallvision", control)
        self.assertIn("Package: wallvision", control)
        self.assertIn("Breaks: viewpie (<< ${binary:Version})", control)
        self.assertIn("Replaces: viewpie (<< ${binary:Version})", control)
        self.assertIn("Provides: viewpie (= ${binary:Version})", control)

    def test_service_uses_new_identity_and_keeps_alias(self):
        unit = self.read("debian/wallvision.service")
        self.assertIn("ExecStart=/usr/bin/wallvision /etc/wallvision/viewpie.yaml", unit)
        self.assertIn("Alias=viewpie.service", unit)

    def test_path_migration_is_run_before_config_is_initialized(self):
        postinst = self.read("debian/postinst")
        self.assertLess(postinst.index("migrate-paths.py"), postinst.index("VP_CONFIG="))
        self.assertIn("/etc/wallvision/viewpie.yaml", postinst)

    def test_release_tagging_requires_manual_dispatch(self):
        workflow = self.read(".github/workflows/tag-versioned-release.yml")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("\n  push:", workflow)


if __name__ == "__main__":
    unittest.main()
