#!/usr/bin/env python3
"""Print PNGs on the installed Brother QL-800, using 62 mm continuous tape and uncompressed Brother raster commands."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from PIL import Image, ImageOps
from brother_ql.raster import BrotherQLRaster
from brother_ql.conversion import convert
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

PRINTER = 'Brother_QL_800'
# Brother markets 62 mm stock as 2.4 inches. Use the actual roll width.
WIDTH = 175.68  # Brother PPD nominal 62 mm width
HEIGHT = 3.7 * 72
# Installed Brother PPD CustomPageSize HWMargins, in points.
LEFT, BOTTOM, RIGHT, TOP = 4.32, 8.4, 4.32, 8.4

def natural_key(path):
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r'(\d+)', path.name)]

def collect(source):
    if source.is_dir():
        files = sorted((p for p in source.iterdir()
                        if p.is_file() and p.suffix.lower() == '.png'), key=natural_key)
    elif source.is_file() and source.suffix.lower() == '.png':
        files = [source]
    else:
        raise ValueError(f'Expected a PNG file or directory: {source}')
    if not files:
        raise ValueError(f'No PNG files found in {source}')
    return files

def prepare(files, output):
    """Fill the printable rectangle; preserve all source content without cropping."""
    width, height = WIDTH - LEFT - RIGHT, HEIGHT - BOTTOM - TOP
    pixels = (round(width / 72 * 300), round(height / 72 * 300))
    pdf = canvas.Canvas(str(output), pagesize=(WIDTH, HEIGHT), pageCompression=1)
    pdf.setTitle('Brother 62 mm x 3.7 inch labels')
    for source in files:
        with Image.open(source) as opened:
            if opened.format != 'PNG':
                raise ValueError(f'Not a valid PNG: {source}')
            rgba = ImageOps.exif_transpose(opened).convert('RGBA')
            background = Image.new('RGBA', rgba.size, 'white')
            background.alpha_composite(rgba)
            # Stretch both dimensions to fill, without cutting off barcode/text edges.
            gray = background.convert('L').resize(pixels, Image.Resampling.LANCZOS)
            binary = gray.point(lambda value: 255 if value >= 128 else 0, mode='1')
            pdf.drawImage(ImageReader(binary.convert('RGB')), LEFT, BOTTOM,
                          width=width, height=height, preserveAspectRatio=False)
        pdf.showPage()
    pdf.save()

def validate_raster(payload, images):
    """Confirm the transport contains exactly the intended 720-dot raster rows."""
    pos = 0
    for image in images:
        # Library pads 12 dots on each side and mirrors for the print head.
        ink = ImageOps.invert(image).point(lambda value: 255 if value >= 127 else 0, mode='1')
        head = Image.new('1', (720, 1040), 0)
        head.paste(ink, (12, 0))
        expected = head.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes()
        start = payload.find(b'\x67\x00\x5a', pos)
        if start < 0:
            raise ValueError('Missing raster image; job not sent.')
        for row in range(1040):
            packet = payload[start + row * 93:start + (row + 1) * 93]
            if packet[:3] != b'\x67\x00\x5a' or packet[3:] != expected[row*90:(row+1)*90]:
                raise ValueError(f'Raster row {row} differs from input; job not sent.')
        pos = start + 1040 * 93

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', nargs='?', default='.', type=Path,
                        help='PNG file or directory; default: current directory (not recursive)')
    parser.add_argument('--preview', type=Path, metavar='PDF',
                        help='write prepared PDF and print command without printing')
    args = parser.parse_args(argv)
    try:
        files = collect(args.source.expanduser().resolve())
        print(f'{len(files)} label(s): 62 mm wide x 3.7 inches long; black/white; one cut per label.')
        for file in files:
            print(f'  {file.name}')
        if args.preview:
            output = args.preview.expanduser().resolve()
            if output.exists():
                raise ValueError(f'Preview already exists: {output}; choose another filename.')
            if output.suffix.lower() != '.pdf':
                raise ValueError('--preview output must end in .pdf')
            prepare(files, output)
            print(f'Preview saved: {output}\nNo print job submitted.')
        else:
            subprocess.run(['/usr/bin/lpstat', '-p', PRINTER], check=True)
            images = []
            for source in files:
                with Image.open(source) as opened:
                    rgba = ImageOps.exif_transpose(opened).convert('RGBA')
                    background = Image.new('RGBA', rgba.size, 'white')
                    background.alpha_composite(rgba)
                    images.append(background.convert('L').resize((696, 1040), Image.Resampling.LANCZOS))
            raster = BrotherQLRaster('QL-800')
            payload = convert(raster, images, '62', rotate=0, threshold=50,
                              dither=False, compress=False, red=False,
                              dpi_600=False, hq=True, cut=True)
            # Validate every uncompressed scanline against its input bitmap.
            validate_raster(payload, images)
            with tempfile.TemporaryDirectory(prefix='brother-labels-') as temp:
                data = Path(temp) / 'labels.bin'
                data.write_bytes(payload)
                subprocess.run(['/usr/bin/lp', '-d', PRINTER, '-n', '1', '-o', 'raw',
                                '-t', 'PNG labels - 62mm x 3.7in', str(data)], check=True)
            print('Submitted to Brother. Check the print queue for completion.')
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
