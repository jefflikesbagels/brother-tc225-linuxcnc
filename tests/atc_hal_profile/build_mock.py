"""Build the hardware-free profile mock with LinuxCNC's module rules."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).with_name('mock_base.comp')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dev-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prefix = args.dev_root.resolve() / 'usr'
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    halcompile = prefix / 'bin/halcompile'
    modinc = prefix / 'share/linuxcnc/Makefile.modinc'
    env = os.environ.copy()
    env['PYTHONPATH'] = (str(prefix / 'lib/python3/dist-packages') + os.pathsep
                         + env.get('PYTHONPATH', ''))
    generated = output / 'tc225_atc_hal_profile_mock.c'
    subprocess.run([sys.executable, str(halcompile), '--preprocess', '-o',
                    str(generated), str(SOURCE)], env=env, check=True)
    text = generated.read_text()
    # halcompile normalizes underscores in declared pin names, while HostMot's
    # dynamically created watchdog pin is literally watchdog.has_bit.
    needle = '"%s.watchdog.has-bit"'
    if text.count(needle) != 1:
        raise RuntimeError('Expected one normalized mock watchdog pin')
    generated.write_text(text.replace(needle, '"%s.watchdog.has_bit"'))
    (output / 'Makefile').write_text(
        'obj-m += tc225_atc_hal_profile_mock.o\n'
        + f'include {modinc}\n'
        + f'EXTRA_CFLAGS += -I{prefix}/include/linuxcnc -I{ROOT / "atc"}\n')
    subprocess.run(['make', '-C', str(output), 'modules'], env=env, check=True)
    for name in ('hal_lib.so', 'threads.so'):
        shutil.copy2(Path('/usr/lib/linuxcnc/modules') / name, output / name)
    print('Built hardware-free ATC profile mock in ' + str(output))


if __name__ == '__main__':
    main()
