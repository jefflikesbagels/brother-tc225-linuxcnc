"""Validate production ATC integration and regenerate data artifacts only.

This script never starts LinuxCNC or changes the production INI/HAL files.
"""
from pathlib import Path
import re

from settings import Settings
from pocket_map import PocketMap
from build_ladder import generate


DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent


def section_value(text, section, key):
    match = re.search(rf'(?ms)^\[{re.escape(section)}\]\s*$.*?(?=^\[|\Z)', text)
    if not match:
        raise ValueError(f'Missing [{section}] section')
    values = re.findall(rf'(?m)^{re.escape(key)}\s*=\s*(.*?)\s*$', match.group())
    if len(values) != 1:
        raise ValueError(f'Expected exactly one {key} in [{section}]')
    return values[0]


def prepare():
    settings = Settings.load(DIRECTORY / 'settings.ini')
    mapping = PocketMap.load(DIRECTORY / 'pockets.csv')
    ini = (ROOT / 'Brother_TC225.ini').read_text()
    expected = {
        ('RS274NGC', 'REMAP'): 'M6 modalgroup=6 argspec=xy python=m6',
        ('EMCIO', 'RANDOM_TOOLCHANGER'): '0',
        ('EMCIO', 'TOOL_CHANGE_QUILL_UP'): '0',
        ('PYTHON', 'TOPLEVEL'): 'atc/toplevel.py',
        ('PYTHON', 'PATH_PREPEND'): 'atc',
    }
    for (section, key), value in expected.items():
        if section_value(ini, section, key) != value:
            raise ValueError(f'Production [{section}] {key} must be {value}')
    for section in ('AXIS_Z', 'JOINT_2'):
        if float(section_value(ini, section, 'MAX_LIMIT')) != settings.z_safe_max:
            raise ValueError(f'Production [{section}] MAX_LIMIT must match Z_SAFE_MAX')
    entry = (ROOT / 'Brother_TC225.hal').read_text()
    if entry.count('source atc/startup.hal') != 1:
        raise ValueError('Brother_TC225.hal must source atc/startup.hal exactly once')
    motion = (ROOT / 'tc225-motion.hal').read_text()
    if re.search(r'(?m)^\s*loadusr\s+classicladder\b', motion):
        raise ValueError('tc225-motion.hal still loads the obsolete ladder program')

    values = [f'setp tc225-atc-cycle.home-position {settings.z_home}']
    values.extend(f'setp tc225-atc-rotation.codes-{index:02} {row.raw_code}'
                  for index, row in enumerate(mapping.rows))
    (DIRECTORY / 'generated-values.hal').write_text(
        '# GENERATED. Encoder map validated from pockets.csv.\n'
        + '\n'.join(values) + '\n')
    (DIRECTORY / 'carousel.clp').write_text(generate(), encoding='utf-8')
    print('Validated production ATC integration and generated encoder/ladder data')
    print('No LinuxCNC process, HAL session, or machine output was changed')


if __name__ == '__main__':
    prepare()
