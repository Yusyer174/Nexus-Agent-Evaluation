"""Synthetic wheel-read regressions for the build comparison CLI."""
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile


class ArchiveReadErrorsTests(unittest.TestCase):
    def test_unreadable_wheel_members_are_input_errors(self):
        tool = Path(__file__).resolve().parents[1] / 'tools/build_reproducible.py'
        with tempfile.TemporaryDirectory() as temporary:
            first, second = (Path(temporary) / name for name in ('first', 'second'))
            first.mkdir()
            with zipfile.ZipFile(first / 'pkg.whl', 'w') as archive:
                archive.writestr('pkg.py', 'value = 1')
            with tarfile.open(first / 'pkg.tar.gz', 'w:gz'):
                pass
            shutil.copytree(first, second)
            artifact = second / 'pkg.whl'
            original = artifact.read_bytes()
            central = original.index(b'PK\x01\x02')
            self.assertEqual(original[:4], b'PK\x03\x04')
            for case in ('encrypted_flag', 'unknown_compression'):
                with self.subTest(case=case):
                    modified = bytearray(original)
                    # Change both local and central header fields so the error
                    # comes from attempting to read the unsupported member.
                    if case == 'encrypted_flag':
                        for offset in (6, central + 8):
                            flags = struct.unpack_from('<H', modified, offset)[0]
                            struct.pack_into('<H', modified, offset, flags | 1)
                    else:
                        for offset in (8, central + 10):
                            struct.pack_into('<H', modified, offset, 99)
                    artifact.write_bytes(modified)
                    result = subprocess.run(
                        [sys.executable, str(tool), 'compare', str(first), str(second)],
                        capture_output=True, text=True, timeout=10,
                    )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stdout, '')
                    self.assertIn('Build verification error:', result.stderr)
                    self.assertNotIn('Traceback', result.stderr)
                    self.assertEqual(artifact.read_bytes(), modified)
            artifact.write_bytes(original)
            result = subprocess.run(
                [sys.executable, str(tool), 'compare', str(first), str(second)],
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_corrupt_lzma_member_is_input_error(self):
        tool = Path(__file__).resolve().parents[1] / 'tools/build_reproducible.py'
        with tempfile.TemporaryDirectory() as temporary:
            first, second = (Path(temporary) / name for name in ('first', 'second'))
            first.mkdir()
            try:
                with zipfile.ZipFile(first / 'pkg.whl', 'w', compression=zipfile.ZIP_LZMA) as archive:
                    archive.writestr('pkg.py', 'value=1' * 100)
            except RuntimeError as error:
                self.skipTest(f'LZMA support unavailable: {error}')
            with tarfile.open(first / 'pkg.tar.gz', 'w:gz'):
                pass
            shutil.copytree(first, second)
            artifact = second / 'pkg.whl'
            modified = bytearray(artifact.read_bytes())
            # Skip the local ZIP header and the LZMA properties header.
            filename_length, extra_length = struct.unpack_from('<HH', modified, 26)
            payload = 30 + filename_length + extra_length
            properties_length = struct.unpack_from('<H', modified, payload + 2)[0]
            modified[payload + 4 + properties_length] = 255
            artifact.write_bytes(modified)
            result = subprocess.run(
                [sys.executable, str(tool), 'compare', str(first), str(second)],
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(result.stdout, '')
            self.assertIn('Build verification error:', result.stderr)
            self.assertNotIn('Traceback', result.stderr)
            self.assertEqual(artifact.read_bytes(), modified)
