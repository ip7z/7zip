#!/usr/bin/env python3
"""Functional extraction checks using only paths inside a temporary test directory.

Usage: python3 tests/extraction_links.py --binary /path/to/7zz --work-dir /path/to/work
Requires Python 3.8+ and symlink creation permission for the link checks.
"""

import argparse
import io
import os
from pathlib import Path
import stat
import subprocess
import tarfile
import tempfile
import unittest
import warnings
import zipfile


BINARY = None
WORK_DIR = None
SFX_MODULE = None
REQUIRE_SYMLINKS = False


class ExtractionLinks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="extract-links-", dir=WORK_DIR)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.output = self.root / "out"

    def run7z(self, *args):
        return subprocess.run(
            [str(BINARY), *map(str, args)], cwd=self.root,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, errors="replace", timeout=30,
        )

    def require_symlinks(self):
        target = self.root / "probe-target"
        target.write_text("probe", encoding="utf-8")
        link = self.root / "probe-link"
        try:
            link.symlink_to(target.name)
        except OSError as exc:
            if REQUIRE_SYMLINKS:
                self.fail("symlink creation required: " + str(exc))
            self.skipTest("symlink creation unavailable: " + str(exc))
        link.unlink()
        target.unlink()

    def archive(self, entries):
        path = self.root / "input.zip"
        with zipfile.ZipFile(path, "w") as archive:
            for name, data, is_link in entries:
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                mode = (stat.S_IFLNK | 0o777) if is_link else (stat.S_IFREG | 0o644)
                info.external_attr = mode << 16
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    archive.writestr(info, data)
        return path

    def extract(self, entries, *options, output="out", expected=0):
        archive = self.archive(entries)
        result = self.run7z("x", archive, "-y", "-o" + str(output), *options)
        self.assertEqual(result.returncode, expected, result.stdout)
        return result

    def assert_link_content(self, relative, content="contents"):
        path = self.output / relative
        self.assertTrue(path.is_symlink(), str(path))
        self.assertEqual(path.read_text(encoding="utf-8"), content)

    def test_regular_file_roundtrip(self):
        self.extract([("root/nested/file.txt", "contents", False)])
        self.assertEqual((self.output / "root/nested/file.txt").read_text(), "contents")

    def test_safe_relative_link(self):
        self.require_symlinks()
        self.extract([
            ("root/README.md", "contents", False),
            ("root/manual/README.md", "../README.md", True),
        ])
        self.assert_link_content("root/manual/README.md")

    def test_deep_relative_link(self):
        self.require_symlinks()
        self.extract([
            ("root/scripts/common.py", "contents", False),
            ("root/examples/libxml2/common.py", "../../scripts/common.py", True),
        ])
        self.assert_link_content("root/examples/libxml2/common.py")

    def check_chain(self, output):
        self.require_symlinks()
        self.extract([
            ("root/real.txt", "contents", False),
            ("root/a.txt", "real.txt", True),
            ("root/b.txt", "a.txt", True),
            ("root/manual/c.txt", "../b.txt", True),
        ], output=output)
        for name in ("root/a.txt", "root/b.txt", "root/manual/c.txt"):
            self.assert_link_content(name)

    def test_chain_relative_output(self):
        self.check_chain("out")

    def test_chain_absolute_output(self):
        self.check_chain(self.output)

    def test_chain_dotted_output(self):
        self.check_chain("./out")

    def test_forward_link(self):
        self.require_symlinks()
        self.extract([
            ("root/b.txt", "a.txt", True),
            ("root/a.txt", "real.txt", True),
            ("root/real.txt", "contents", False),
        ])
        self.assert_link_content("root/b.txt")

    def test_rejected_in_tree_link_leaves_no_placeholder(self):
        # This target stays inside the tree, but deliberately uses a syntax
        # that the existing dir-then-parent policy does not permit.
        self.extract([
            ("root/real.txt", "contents", False),
            ("root/sub/keep.txt", "keep", False),
            ("root/link.txt", "sub/../real.txt", True),
        ], expected=2)
        self.assertFalse(os.path.lexists(self.output / "root/link.txt"))
        self.assertEqual((self.output / "root/real.txt").read_text(), "contents")

    def test_later_regular_file_supersedes_pending_link(self):
        self.extract([
            ("root/real.txt", "contents", False),
            ("root/link.txt", "real.txt", True),
            ("root/link.txt", "replacement", False),
        ])
        path = self.output / "root/link.txt"
        self.assertFalse(path.is_symlink())
        self.assertEqual(path.read_text(), "replacement")

    def test_later_empty_file_is_not_a_stale_placeholder(self):
        self.extract([
            ("root/real.txt", "contents", False),
            ("root/link.txt", "sub/../real.txt", True),
            ("root/link.txt", "", False),
        ])
        path = self.output / "root/link.txt"
        self.assertTrue(path.is_file())
        self.assertFalse(path.is_symlink())
        self.assertEqual(path.stat().st_size, 0)

    def test_skip_existing_preserves_pending_link(self):
        self.require_symlinks()
        self.extract([
            ("root/real.txt", "contents", False),
            ("root/link.txt", "real.txt", True),
            ("root/link.txt", "replacement", False),
        ], "-aos")
        self.assert_link_content("root/link.txt")

    def test_rename_existing_preserves_pending_link(self):
        self.require_symlinks()
        self.extract([
            ("root/real.txt", "contents", False),
            ("root/link.txt", "real.txt", True),
            ("root/link.txt", "replacement", False),
        ], "-aot")
        self.assertEqual((self.output / "root/link.txt").read_text(), "replacement")
        self.assert_link_content("root/link_1.txt")

    def test_rename_new_preserves_pending_link(self):
        self.require_symlinks()
        self.extract([
            ("root/real.txt", "contents", False),
            ("root/link.txt", "real.txt", True),
            ("root/link.txt", "replacement", False),
        ], "-aou")
        self.assert_link_content("root/link.txt")
        self.assertEqual((self.output / "root/link_1.txt").read_text(), "replacement")

    def test_duplicate_links_auto_rename_new(self):
        self.require_symlinks()
        self.extract([
            ("root/real.txt", "contents", False),
            ("root/link.txt", "real.txt", True),
            ("root/link.txt", "real.txt", True),
        ], "-aou")
        self.assert_link_content("root/link.txt")
        self.assert_link_content("root/link_1.txt")

    def test_duplicate_links_auto_rename_existing(self):
        self.require_symlinks()
        self.extract([
            ("root/real.txt", "contents", False),
            ("root/link.txt", "real.txt", True),
            ("root/link.txt", "real.txt", True),
        ], "-aot")
        self.assert_link_content("root/link.txt")
        self.assert_link_content("root/link_1.txt")

    def test_regular_hardlink(self):
        archive = self.root / "input.tar"
        with tarfile.open(archive, "w") as tar:
            item = tarfile.TarInfo("root/real.txt")
            item.size = len(b"contents")
            tar.addfile(item, io.BytesIO(b"contents"))
            link = tarfile.TarInfo("root/hard.txt")
            link.type = tarfile.LNKTYPE
            link.linkname = "root/real.txt"
            tar.addfile(link)
        result = self.run7z("x", archive, "-y", "-oout")
        self.assertEqual(result.returncode, 0, result.stdout)
        real = self.output / "root/real.txt"
        hard = self.output / "root/hard.txt"
        self.assertEqual(hard.read_text(), "contents")
        self.assertTrue(os.path.samefile(real, hard))

    def make_anti_archive(self):
        source = self.root / "source"
        source.mkdir()
        (source / "gone.txt").write_text("old")
        archive = self.root / "original.7z"
        result = self.run7z("a", archive, "source")
        self.assertEqual(result.returncode, 0, result.stdout)
        (source / "gone.txt").unlink()
        delta = self.root / "delta.7z"
        result = self.run7z("u", archive, "source", "-u-", "-up0q3r0x0y0z0w0!" + str(delta))
        self.assertEqual(result.returncode, 0, result.stdout)
        result = self.run7z("l", delta, "-slt")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Anti = +", result.stdout)
        return delta

    def test_anti_item_deletes_regular_file(self):
        archive = self.make_anti_archive()
        destination = self.output / "source"
        destination.mkdir(parents=True)
        (destination / "gone.txt").write_text("old")
        (destination / "keep.txt").write_text("keep")
        result = self.run7z("x", archive, "-y", "-oout")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((destination / "gone.txt").exists())
        self.assertEqual((destination / "keep.txt").read_text(), "keep")

    def test_anti_item_does_not_create_missing_parent(self):
        archive = self.make_anti_archive()
        result = self.run7z("x", archive, "-y", "-oout")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.output / "source").exists())

    def test_existing_in_tree_file_link_is_rejected(self):
        self.require_symlinks()
        self.output.mkdir()
        (self.output / "original.txt").write_text("original")
        (self.output / "file.txt").symlink_to("original.txt")
        self.extract([("file.txt", "replacement", False)], expected=2)
        self.assertEqual((self.output / "original.txt").read_text(), "original")
        self.assertTrue((self.output / "file.txt").is_symlink())

    def make_directory_link(self, kind, name="nested/link"):
        # Both ends remain within the output tree. These checks exercise the
        # rejection policy without an external destination or a write-through.
        target = self.output / "actual"
        target.mkdir(parents=True)
        (target / "original.txt").write_text("original")
        link = self.output / name
        link.parent.mkdir(parents=True, exist_ok=True)
        if kind == "symlink":
            self.require_symlinks()
            link.symlink_to(os.path.relpath(target, link.parent), target_is_directory=True)
        else:
            self.assertEqual(os.name, "nt", "junctions require Windows")
            env = dict(os.environ, Z7_TEST_JUNCTION_PATH=str(link),
                       Z7_TEST_JUNCTION_TARGET=str(target))
            result = subprocess.run([
                "powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command",
                "$ErrorActionPreference = 'Stop'; "
                "New-Item -ItemType Junction -Path $env:Z7_TEST_JUNCTION_PATH "
                "-Target $env:Z7_TEST_JUNCTION_TARGET | Out-Null",
            ], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, errors="replace", timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(link.lstat().st_reparse_tag, stat.IO_REPARSE_TAG_MOUNT_POINT)
        self.assertTrue(os.path.samefile(link, target))
        return link, target

    def check_directory_link_regular_file(self, kind):
        link, target = self.make_directory_link(kind)
        result = self.extract([
            ("nested/link/original.txt", "replacement", False),
            ("nested/link/new.txt", "new", False),
        ], expected=2)
        self.assertIn("Cannot extract through symbolic link or reparse point", result.stdout)
        self.assertEqual((target / "original.txt").read_text(), "original")
        self.assertFalse((target / "new.txt").exists())
        self.assertTrue(os.path.samefile(link, target))

    def check_directory_link_archive_target(self, kind):
        link, target = self.make_directory_link(kind)
        result = self.extract([
            ("archive-link.txt", "nested/link/original.txt", True),
        ], expected=2)
        self.assertIn("Dangerous link via another link was ignored", result.stdout)
        self.assertFalse(os.path.lexists(self.output / "archive-link.txt"))
        self.assertEqual((target / "original.txt").read_text(), "original")
        self.assertTrue(os.path.samefile(link, target))

    def check_directory_link_anti_item(self, kind):
        archive = self.make_anti_archive()
        link, target = self.make_directory_link(kind, name="source")
        (target / "gone.txt").write_text("keep")
        result = self.run7z("x", archive, "-y", "-oout")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("Cannot extract through symbolic link or reparse point", result.stdout)
        self.assertEqual((target / "gone.txt").read_text(), "keep")
        self.assertEqual((target / "original.txt").read_text(), "original")
        self.assertTrue(os.path.samefile(link, target))

    def test_existing_directory_symlink_rejects_regular_file(self):
        self.check_directory_link_regular_file("symlink")

    def test_existing_directory_symlink_rejects_archive_link_target(self):
        self.check_directory_link_archive_target("symlink")

    def test_existing_directory_symlink_rejects_anti_item(self):
        self.check_directory_link_anti_item("symlink")

    # Do not register Windows-only cases as skipped tests on POSIX.
    if os.name == "nt":
        def test_existing_junction_rejects_regular_file(self):
            self.check_directory_link_regular_file("junction")

        def test_existing_junction_rejects_archive_link_target(self):
            self.check_directory_link_archive_target("junction")

        def test_existing_junction_rejects_anti_item(self):
            self.check_directory_link_anti_item("junction")

    def test_sfx_regular_file_roundtrip(self):
        if SFX_MODULE is None:
            self.skipTest("pass --sfx-module to exercise the SFX build")
        (self.root / "file.txt").write_text("contents")
        archive = self.root / "sfx-input.7z"
        result = self.run7z("a", archive, "file.txt")
        self.assertEqual(result.returncode, 0, result.stdout)
        sfx = self.root / ("sample.exe" if os.name == "nt" else "sample-sfx")
        sfx.write_bytes(SFX_MODULE.read_bytes() + archive.read_bytes())
        sfx.chmod(0o700)
        result = subprocess.run(
            [str(sfx), "-y", "-oout"], cwd=self.root,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, errors="replace", timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((self.output / "file.txt").read_text(), "contents")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--sfx-module", type=Path)
    parser.add_argument("--require-symlinks", action="store_true")
    args, remaining = parser.parse_known_args()
    BINARY = args.binary.resolve()
    WORK_DIR = args.work_dir.resolve()
    SFX_MODULE = args.sfx_module.resolve() if args.sfx_module else None
    REQUIRE_SYMLINKS = args.require_symlinks
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if not BINARY.is_file():
        parser.error("binary does not exist: " + str(BINARY))
    unittest.main(argv=[__file__, *remaining], verbosity=2)
