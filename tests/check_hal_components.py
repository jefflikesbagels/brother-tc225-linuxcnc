"""Offline component-load/function coverage; does not load HAL or hardware."""
from pathlib import Path
import re
ROOT = Path(__file__).resolve().parents[1]
modules = {}
instances = {}
functions = []
nets = []
for filename in ('tc225-hardware.hal', 'tc225-io.hal', 'tc225-motion.hal',
                 'tc225-hmi.hal', 'atc/startup.hal',
                 'atc/backends/modules.hal'):
    for line in (ROOT / filename).read_text().splitlines():
        words = line.split('#')[0].split()
        if not words:
            continue
        if words[0] == 'loadrt':
            module = words[1]
            assert module not in modules, f'Duplicate loadrt: {module}'
            modules[module] = filename
            for arg in words[2:]:
                if arg.startswith('names='):
                    for name in arg[6:].split(','):
                        assert name not in instances, name
                        instances[name] = module
        elif words[0] == 'addf':
            functions.append(words[1])
        elif words[0] == 'net':
            nets.append(words[1:])
for name, module in instances.items():
    if module in ('and2', 'or2', 'not', 'flipflop', 'edge', 'timedelay', 'oneshot', 'toggle2nist', 'siggen'):
        expected = name + ('.update' if module == 'siggen' else '')
        assert functions.count(expected) == 1, f'Missing/duplicate function: {expected}'
for net in nets:
    assert not any(net[0].startswith(name + '.') for name in instances), f'Pin used as net name: {net[0]}'
print('PASS: unique module loads, scheduled logic functions, signal/pin naming')
