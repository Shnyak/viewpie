"""Tests for the Viewpie-to-WallVision persistent-path migration."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "wallvision_path_migration", ROOT / "debian" / "migrate-paths.py"
)
migration = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(migration)


class PathMigrationTests(unittest.TestCase):
    def test_moves_legacy_directory_and_keeps_legacy_symlink(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            legacy = root / "etc" / "viewpie"
            canonical = root / "etc" / "wallvision"
            legacy.mkdir(parents=True)
            (legacy / "viewpie.yaml").write_text("camera credentials stay here")
            migration.migrate_paths(((legacy, canonical, 0o755),))
            self.assertEqual((canonical / "viewpie.yaml").read_text(),
                             "camera credentials stay here")
            self.assertTrue(legacy.is_symlink())
            self.assertEqual(legacy.resolve(), canonical)

    def test_migration_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            legacy = root / "var" / "lib" / "viewpie"
            canonical = root / "var" / "lib" / "wallvision"
            legacy.mkdir(parents=True)
            (legacy / "update.log").write_text("history")
            paths = ((legacy, canonical, 0o755),)
            migration.migrate_paths(paths)
            migration.migrate_paths(paths)
            self.assertEqual((canonical / "update.log").read_text(), "history")
            self.assertTrue(legacy.is_symlink())

    def test_rejects_a_symlink_as_the_canonical_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            legacy = root / "etc" / "viewpie"
            canonical = root / "etc" / "wallvision"
            target = root / "outside"
            target.mkdir()
            legacy.parent.mkdir(parents=True)
            legacy.symlink_to(canonical, target_is_directory=True)
            canonical.symlink_to(target, target_is_directory=True)
            with self.assertRaises(RuntimeError):
                migration.migrate_paths(((legacy, canonical, 0o755),))

    def test_existing_destination_aborts_without_moving_legacy_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            legacy = root / "etc" / "viewpie"
            canonical = root / "etc" / "wallvision"
            legacy.mkdir(parents=True)
            canonical.mkdir()
            (legacy / "original.yaml").write_text("keep")
            (canonical / "other.yaml").write_text("also keep")
            with self.assertRaises(RuntimeError):
                migration.migrate_paths(((legacy, canonical, 0o755),))
            self.assertEqual((legacy / "original.yaml").read_text(), "keep")
            self.assertEqual((canonical / "other.yaml").read_text(), "also keep")
            self.assertFalse(legacy.is_symlink())


if __name__ == "__main__":
    unittest.main()
