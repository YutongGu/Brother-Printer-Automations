# Brother Printer Automations

An installable command-line tool for printing PNG labels on a Brother QL-800
with continuous 62 mm tape. Requires Python 3.11 or later. Printing requires
macOS with the Brother printer queue installed as `Brother_QL_800`.
PDF previews do not require a connected printer or a print queue.

## Install

For a command available from any directory, install with pipx:

```sh
pipx install 'git+https://github.com/YutongGu/Brother-Printer-Automations.git'
```

Ensure pipx's application directory is on your PATH (`pipx ensurepath`, then
restart your shell if needed). Git must be installed for installation from GitHub.

Or install a local checkout in a virtual environment:

```sh
git clone https://github.com/YutongGu/Brother-Printer-Automations.git
cd Brother-Printer-Automations
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

Keep that environment active to use `print-labels` from any directory, or invoke
its absolute path (`/path/to/Brother-Printer-Automations/.venv/bin/print-labels`).
For development, use `python -m pip install -e .` instead.

## Use

```sh
print-labels shipping_labels_thermal_p002.png  # one PNG
print-labels                                 # all PNGs in the current directory
print-labels "/path/to/labels"                # all PNGs in another directory
print-labels --preview /tmp/labels.pdf        # preview only; no printing
print-labels "/path/to/labels" --preview /tmp/batch.pdf
python -m brother_printer_automations --help  # equivalent module entry point
```

All relative paths, including the preview output, are resolved from your current
working directory. Directory scans are nonrecursive, accept `.png` in any letter
case, and use natural filename order. Quote paths containing spaces. Existing
preview files are never overwritten. Errors return a nonzero exit status.

The original `print_labels.py` and `print_labels.sh` launchers remain available
for existing workflows. To use the shell launcher, create `.print-venv` in the
checkout and install the package there with `.print-venv/bin/pip install .`.

## Printing behavior

Generates uncompressed Brother QL-800 raster commands using brother-ql, then sends them through the installed macOS Brother USB queue with `lp -o raw`. This bypasses the legacy Brother image filter, which produced corrupted output. It does not automate P-touch Editor. Jobs explicitly target `Brother_QL_800`, regardless of your system default printer. Turn on and connect the printer before printing; offline jobs may remain queued. Inspect jobs with `lpstat -o Brother_QL_800`; cancel a job with `cancel JOB-ID`.

Load continuous 62 mm tape. Brother calls this width 2.4 inches; its actual width is approximately 2.44 inches. Each label is cut at 3.7 inches (93.98 mm). Black/white mode, 300 dpi, quality priority, and cutting after each label are requested. Do not use this configuration for pre-cut labels.

The script scales the whole PNG independently in each direction to fill the maximum printable rectangle, preserving all content without cropping. This slightly changes the original aspect ratio. The installed driver's mandatory margins are 4.32 points at each side and 8.4 points at top/bottom (about 1.52 mm and 2.96 mm). The image fills the resulting approximately 58.95 x 88.05 mm area. The printer cannot print ink to the physical edges. Embedded white space in the PNG remains part of the image. Source PNGs are unchanged. Transparent areas become white; grayscale is thresholded to pure black/white.

The raster conversion and row validation are retained from the original script.
The source image is resized to 696 x 1040 pixels, thresholded to black/white, and
padded for the 720-dot print head. Each uncompressed row is checked against its
input bitmap before submission. No raster compression is used. The existing
configuration was physically verified before packaging; packaging tests do not
submit real print jobs.

## Development checks

After installing the package in your development environment:

```sh
python -m unittest discover -s tests -v
python -m pip wheel --no-deps . --wheel-dir dist
```

Tests exercise the installed command from a separate working directory, generate
PDF previews, check errors and label ordering, and verify raster validation without
sending a job to a printer.
