"""Static packaging checks for the clean-install WallVision identity."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DebianIdentityTests(unittest.TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding="utf-8")

    def test_package_has_only_wallvision_identity(self):
        control = self.read("debian/control")
        self.assertIn("Source: wallvision", control)
        self.assertIn("Package: wallvision", control)
        self.assertIn("iproute2", control)
        self.assertIn("Recommends: network-manager", control)
        legacy_identity = "view" + "pie"
        self.assertNotIn(legacy_identity, control.lower())

    def test_service_and_socket_use_wallvision_account_and_paths(self):
        unit = self.read("debian/wallvision.service")
        socket = self.read("debian/wallvision-update.socket")
        self.assertIn("User=wallvision", unit)
        self.assertIn("Group=wallvision", unit)
        self.assertIn("ExecStart=/usr/bin/wallvision /etc/wallvision/wallvision.yaml", unit)
        self.assertNotIn("Alias=", unit)
        self.assertIn("SocketGroup=wallvision", socket)
        self.assertIn("ListenStream=/run/wallvision-update.sock", socket)
        legacy_identity = "view" + "pie"
        self.assertNotIn(legacy_identity, socket.lower())

    def test_postinst_creates_only_wallvision_system_account(self):
        postinst = self.read("debian/postinst")
        self.assertIn("WV_USER=wallvision", postinst)
        self.assertIn("/etc/wallvision/wallvision.yaml", postinst)
        self.assertNotIn("migrate-paths.py", postinst)
        legacy_identity = "view" + "pie"
        self.assertNotIn(legacy_identity, postinst.lower())

    def test_remove_script_cleans_wallvision_owned_forwarding(self):
        prerm = self.read("debian/prerm")
        self.assertIn("--remove-network-state", prerm)
        self.assertIn("wallvision-network.socket", prerm)

    def test_network_broker_is_packaged_and_socket_activated(self):
        rules = self.read("debian/rules")
        service = self.read("debian/wallvision-network.service")
        socket = self.read("debian/wallvision-network.socket")
        helper = self.read("debian/wallvision-network-helper.py")
        self.assertIn("network-helper.py", rules)
        self.assertIn("SO_PEERCRED", helper)
        self.assertIn("RuntimeDirectory=wallvision-network", service)
        self.assertIn("SocketGroup=wallvision", socket)

    def test_release_tagging_requires_manual_dispatch(self):
        workflow = self.read(".github/workflows/tag-versioned-release.yml")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("\n  push:", workflow)


if __name__ == "__main__":
    unittest.main()
