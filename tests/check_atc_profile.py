"""Offline regression checks for the production ATC integration.

The generator runs from a temporary copy so this test never changes the live
configuration or its commissioning inputs.
"""
from hashlib import sha256
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
GENERATED = {
    Path('atc/generated-values.hal'),
    Path('atc/carousel.clp'),
    Path('atc/backends/stock.hal'),
    Path('atc/stock/carousel.clp'),
}
RAW_CODES = ['1', '3', '2', '6', '7', '5', '4', '12', '13', '15']


def snapshot_tree(root):
    return {
        path.relative_to(root): sha256(path.read_bytes()).digest()
        for path in root.rglob('*')
        if path.is_file() and '__pycache__' not in path.parts
    }


def run_generator(copy_root):
    environment = os.environ.copy()
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    result = subprocess.run(
        [sys.executable, str(copy_root / 'atc' / 'prepare_profile.py')],
        cwd=copy_root / 'atc', text=True, capture_output=True, check=True,
        env=environment,
    )
    assert 'Validated production ATC integration' in result.stdout
    assert 'No LinuxCNC process' in result.stdout


def section_value(text, section, key):
    match = re.search(rf'(?ms)^\[{re.escape(section)}\]\s*$.*?(?=^\[|\Z)', text)
    assert match, f'Missing [{section}] section'
    values = re.findall(rf'(?m)^{re.escape(key)}\s*=\s*(.*?)\s*$', match.group())
    assert len(values) == 1, f'Expected one {key} in [{section}]'
    return values[0]


def main():
    source_paths = [
        ROOT / 'Brother_TC225.ini', ROOT / 'Brother_TC225.hal',
        ROOT / 'tc225-hardware.hal', ROOT / 'tc225-motion.hal',
        ROOT / 'atc' / 'settings.ini',
        ROOT / 'atc' / 'pockets.csv',
    ]
    source_before = {path: sha256(path.read_bytes()).digest() for path in source_paths}
    with TemporaryDirectory(prefix='tc225-atc-profile-') as directory:
        copy_root = Path(directory)
        shutil.copy2(ROOT / 'Brother_TC225.ini', copy_root / 'Brother_TC225.ini')
        shutil.copy2(ROOT / 'Brother_TC225.hal', copy_root / 'Brother_TC225.hal')
        shutil.copy2(ROOT / 'tc225-hardware.hal', copy_root / 'tc225-hardware.hal')
        shutil.copy2(ROOT / 'tc225-motion.hal', copy_root / 'tc225-motion.hal')
        shutil.copytree(ROOT / 'atc', copy_root / 'atc')
        # Start without generated artifacts so the test proves both outputs
        # are recreated and no source/configuration file is rewritten.
        for path in GENERATED:
            (copy_root / path).unlink()
        before = snapshot_tree(copy_root)
        run_generator(copy_root)

        after = snapshot_tree(copy_root)
        changed = {path for path in set(before) | set(after)
                   if before.get(path) != after.get(path)}
        assert changed == GENERATED, changed

        ini = (copy_root / 'Brother_TC225.ini').read_text()
        assert section_value(ini, 'RS274NGC', 'REMAP') == 'M6 modalgroup=6 argspec=xy python=m6'
        assert section_value(ini, 'EMCIO', 'TOOL_CHANGE_QUILL_UP') == '0'
        assert section_value(ini, 'EMCIO', 'RANDOM_TOOLCHANGER') == '0'
        assert section_value(ini, 'PYTHON', 'TOPLEVEL') == 'atc/toplevel.py'
        assert section_value(ini, 'PYTHON', 'PATH_PREPEND') == 'atc'
        assert section_value(ini, 'ATC', 'BACKEND') in {
            'atc/backends/modules.hal', 'atc/backends/stock.hal',
        }
        assert section_value(ini, 'AXIS_Z', 'MAX_LIMIT') == '50.0'
        assert section_value(ini, 'JOINT_2', 'MAX_LIMIT') == '50.0'

        entry = (copy_root / 'Brother_TC225.hal').read_text()
        assert entry.count('source atc/startup.hal') == 1
        motion = (copy_root / 'tc225-motion.hal').read_text()
        assert not re.search(r'(?m)^\s*loadusr\s+classicladder\b', motion)

        values = (copy_root / 'atc' / 'generated-values.hal').read_text()
        assert re.findall(r'tc225-atc-rotation\.codes-\d{2} (-?\d+)', values) == RAW_CODES
        assert 'setp tc225-atc-cycle.home-position 0.0' in values
        assert (copy_root / 'atc' / 'carousel.clp').read_text().startswith(
            '_FILES_CLASSICLADDER\n')
        assert (copy_root / 'atc' / 'stock' / 'carousel.clp').read_text().startswith(
            '_FILES_CLASSICLADDER\n')
        stock_hal = (copy_root / 'atc' / 'backends' / 'stock.hal').read_text()
        assert 'loadrt tc225_atc_' not in stock_hal
        assert 'loadusr -w classicladder --nogui atc/stock/carousel.clp' in stock_hal

    assert {path: sha256(path.read_bytes()).digest() for path in source_paths} == source_before
    print('PASS: production ATC validation preserves inputs and regenerates both backend artifacts')


if __name__ == '__main__':
    main()
