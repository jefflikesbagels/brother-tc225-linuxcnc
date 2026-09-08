"""Compile ATC modules with LinuxCNC's build rules. Does not install or load."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

DIRECTORY = Path(__file__).resolve().parent
COMPONENTS = ('tc225_atc_permissive', 'tc225_atc_cycle', 'tc225_atc_rotation')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dev-root', type=Path,
                        help='Optional root containing extracted matching development packages')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if args.dev_root:
        prefix = args.dev_root.resolve() / 'usr'
        halcompile = prefix / 'bin/halcompile'
        env['PYTHONPATH'] = str(prefix / 'lib/python3/dist-packages') + os.pathsep + env.get('PYTHONPATH', '')
    else:
        prefix = Path('/usr')
        halcompile = Path(shutil.which('halcompile') or '/usr/bin/halcompile')
    modinc = prefix / 'share/linuxcnc/Makefile.modinc'
    if not halcompile.is_file() or not modinc.is_file():
        parser.error('Matching linuxcnc-uspace-dev and Python yapps are required')
    for name in COMPONENTS:
        subprocess.run([sys.executable, str(halcompile), '--preprocess', '-o',
                        str(output / (name + '.c')), str(DIRECTORY / (name + '.comp'))],
                       env=env, check=True)
        if not (output / (name + '.c')).is_file():
            raise RuntimeError(f'halcompile did not produce {name}.c')
    # Use the official flags and symbol visibility rules, including -Bsymbolic.
    # A plain gcc -shared compile check is not an installation-ready HAL module.
    for path in (modinc, prefix, DIRECTORY):
        if any(character.isspace() or character in '#$' for character in str(path)):
            parser.error('Build paths containing whitespace, # or $ are unsupported')
    (output / 'Makefile').write_text(
        'obj-m += ' + ' '.join(name + '.o' for name in COMPONENTS) + '\n'
        + f'include {modinc}\nEXTRA_CFLAGS += -I{prefix}/include/linuxcnc -I{DIRECTORY}\n')
    subprocess.run(['make', '-C', str(output), 'modules'], env=env, check=True)
    print('Built ATC modules in ' + str(output) + '; not installed or loaded')


if __name__ == '__main__':
    main()
