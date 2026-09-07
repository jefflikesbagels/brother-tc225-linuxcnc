"""Read-only inventory of configured field I/O and diagnostic encoder pins."""
from dataclasses import dataclass
import re

WATCHDOG = 'hm2_7i76e.0.watchdog.has_bit'

@dataclass(frozen=True)
class Signal:
    group: str
    label: str
    name: str
    pin: str
    output: bool = False


HEALTH = (
    Signal('Mesa', 'Watchdog tripped', WATCHDOG, WATCHDOG),
    Signal('Mesa', 'Smart Serial port state', 'hm2_7i76e.0.sserial.port-0.port_state',
           'hm2_7i76e.0.sserial.port-0.port_state'),
    Signal('Mesa', 'Smart Serial fault count', 'hm2_7i76e.0.sserial.port-0.fault-count',
           'hm2_7i76e.0.sserial.port-0.fault-count'),
)


def inventory(config):
    """Follow the generated HAL, including polarity and HMI LED aliases."""
    rows = []
    context = None
    for line in (config / 'tc225-io.hal').read_text().splitlines():
        match = re.match(r'# (7i\w+) (input|output)_(\d+): (.*)', line)
        if match:
            board, direction, number, label = match.groups()
            context = board, direction, number, label
        elif context and line.startswith('net '):
            parts = line.split()
            board, direction, number, label = context
            rows.append(Signal(board, f'{number} · {label}', parts[1], parts[-1], direction == 'output'))
            context = None
    for axis, channel in zip(('X', 'Y', 'Z', 'Spindle'), range(4)):
        for suffix in ('rawcounts', 'position', 'velocity'):
            pin = f'hm2_7i76e.0.encoder.{channel:02}.{suffix}'
            rows.append(Signal('7i85', f'{axis} encoder {suffix}', pin, pin))
    return rows


class Reader:
    def __init__(self, backend):
        self.backend = backend
        self.values = {}
        self.watchdog = None

    def begin(self):
        self.values.clear()
        self.watchdog = self._read(WATCHDOG)

    def get(self, name):
        if name not in {item.name for item in HEALTH} and self.watchdog is not False:
            return None
        return self._read(name)

    def _read(self, name):
        if name not in self.values:
            try:
                self.values[name] = self.backend.get_value(name)
            except (RuntimeError, ValueError, TypeError, AttributeError):
                self.values[name] = None
        return self.values[name]

    def pendant(self):
        # Names differ by firmware; discover the actual input and encoder pins.
        try:
            pins = self.backend.get_info_pins()
        except (RuntimeError, AttributeError):
            return []
        prefix = 'hm2_7i76e.0.7i73.0.6.'
        return [Signal('7i73', p['NAME'][len(prefix):], p['NAME'], p['NAME'])
                for p in pins if p['NAME'].startswith(prefix)
                and ('.input-' in p['NAME'] or '.enc' in p['NAME'])]


def level(value):
    if value is None:
        return 'Unavailable'
    if isinstance(value, bool):
        return 'ON' if value else 'OFF'
    return f'{value:.4f}' if isinstance(value, float) else str(value)
