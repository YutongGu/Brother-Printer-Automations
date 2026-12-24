"""Exercise installed entry points without submitting print jobs."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from brother_ql.conversion import convert
from brother_ql.raster import BrotherQLRaster
from brother_printer_automations import cli


class InstalledCommandTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='label package test ')
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.command = Path(sys.executable).parent / 'print-labels'
        self.env = os.environ.copy()
        self.env.pop('PYTHONPATH', None)

    def run_cli(self, *args, module=False):
        command = ([sys.executable, '-m', 'brother_printer_automations']
                   if module else [str(self.command)])
        return subprocess.run(command + list(args), cwd=self.directory,
                              env=self.env, text=True, capture_output=True)

    def image(self, name):
        path = self.directory / name
        Image.new('RGBA', (120, 80), (0, 0, 0, 128)).save(path)
        return path

    def test_console_and_module_help_outside_checkout(self):
        for module in (False, True):
            with self.subTest(module=module):
                result = self.run_cli('--help', module=module)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('--preview', result.stdout)

    def test_default_directory_natural_order_and_pdf(self):
        for name in ('label10.png', 'label2.PNG', 'label1.png'):
            self.image(name)
        nested = self.directory / 'nested'
        nested.mkdir()
        Image.new('RGB', (10, 10)).save(nested / 'ignored.png')
        result = self.run_cli('--preview', 'my preview.pdf')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('3 label(s)', result.stdout)
        self.assertLess(result.stdout.index('label1.png'), result.stdout.index('label2.PNG'))
        self.assertLess(result.stdout.index('label2.PNG'), result.stdout.index('label10.png'))
        self.assertTrue((self.directory / 'my preview.pdf').read_bytes().startswith(b'%PDF-'))
        self.assertIn('No print job submitted.', result.stdout)

    def test_single_file_relative_to_working_directory(self):
        self.image('one label.png')
        result = self.run_cli('one label.png', '--preview', 'single.pdf')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('1 label(s)', result.stdout)

    def test_errors_and_existing_preview_preserved(self):
        self.image('label.png')
        preview = self.directory / 'existing.pdf'
        preview.write_bytes(b'keep this')
        for args, message in (
            (('missing.png',), 'Expected a PNG'),
            (('--preview', 'existing.pdf'), 'Preview already exists'),
            (('--preview', 'wrong.txt'), 'must end in .pdf'),
        ):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 1)
                self.assertIn(message, result.stderr)
        self.assertEqual(preview.read_bytes(), b'keep this')

    def test_empty_directory(self):
        result = self.run_cli('--preview', 'empty.pdf')
        self.assertEqual(result.returncode, 1)
        self.assertIn('No PNG files found', result.stderr)
        self.assertFalse((self.directory / 'empty.pdf').exists())

    def test_preview_never_calls_print_transport(self):
        source = self.image('label.png')
        with patch.object(cli.subprocess, 'run') as transport:
            self.assertEqual(cli.main([str(source), '--preview',
                                       str(self.directory / 'preview.pdf')]), 0)
        transport.assert_not_called()


class RasterTests(unittest.TestCase):
    def test_valid_batch_and_corrupt_row(self):
        images = [Image.new('L', (696, 1040), color) for color in (0, 255)]
        payload = convert(BrotherQLRaster('QL-800'), images, '62', rotate=0,
                          threshold=50, dither=False, compress=False, red=False,
                          dpi_600=False, hq=True, cut=True)
        cli.validate_raster(payload, images)
        corrupted = bytearray(payload)
        corrupted[corrupted.find(b'\x67\x00\x5a') + 3] ^= 1
        with self.assertRaisesRegex(ValueError, 'differs from input'):
            cli.validate_raster(corrupted, images)
        with self.assertRaisesRegex(ValueError, 'Missing raster image'):
            cli.validate_raster(b'', images)


if __name__ == '__main__':
    unittest.main()
