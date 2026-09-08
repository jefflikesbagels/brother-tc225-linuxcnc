"""Validated physical carousel map. Pure data processing; no HAL or motion calls."""
import csv
from dataclasses import dataclass
from pathlib import Path


class MapError(ValueError):
    pass


@dataclass(frozen=True)
class Pocket:
    position: int
    pocket: int
    raw_code: int


class PocketMap:
    def __init__(self, rows):
        self.rows = tuple(sorted(rows, key=lambda row: row.position))
        if len(self.rows) != 10:
            raise MapError('The TC-225 map must contain exactly 10 positions')
        if [row.position for row in self.rows] != list(range(1, 11)):
            raise MapError('Physical positions must be unique and cover 1 through 10')
        if any(row.pocket <= 0 for row in self.rows):
            raise MapError('Carousel pocket numbers must be positive; pocket 0 is the spindle')
        if len({row.pocket for row in self.rows}) != 10:
            raise MapError('Carousel pocket numbers must be unique')
        if any(not 0 <= row.raw_code <= 15 for row in self.rows):
            raise MapError('Encoder codes must be in the four-bit range 0 through 15')
        if len({row.raw_code for row in self.rows}) != 10:
            raise MapError('Encoder codes must be unique')
        self.by_code = {row.raw_code: row for row in self.rows}
        self.by_pocket = {row.pocket: row for row in self.rows}

    @classmethod
    def load(cls, filename):
        def parse_raw_code(value):
            if len(value) == 4:
                if not set(value) <= {'0', '1'}:
                    raise ValueError('invalid four-bit input pattern')
                # Preserve the observed electrical bit pattern. The sequence
                # is Gray code, but the realtime guard compares BCD1/2/4/8 as
                # a raw four-bit value and must not Gray-decode it again.
                return int(value, 2)
            return int(value, 10)

        rows = []
        with Path(filename).open(newline='', encoding='utf-8') as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != ['position', 'pocket', 'raw_code']:
                raise MapError('Expected CSV columns: position,pocket,raw_code')
            for line, row in enumerate(reader, 2):
                if None in row or any(value is None or not value.strip() for value in row.values()):
                    raise MapError(f'Line {line}: incomplete encoder map; commissioning required')
                try:
                    rows.append(Pocket(int(row['position'], 10), int(row['pocket'], 10),
                                      parse_raw_code(row['raw_code'])))
                except ValueError as error:
                    raise MapError(f'Line {line}: raw_code must be decimal or a four-bit 0/1 pattern') from error
        return cls(rows)

    def decode(self, raw_code):
        """Return physical position information, or None between valid codes."""
        return self.by_code.get(raw_code)

    def direction(self, raw_code, target_pocket, *, increasing_direction, tie_direction):
        """Choose the shortest path in physical order, never numeric code order."""
        if increasing_direction not in ('cw', 'ccw') or tie_direction not in ('cw', 'ccw'):
            raise MapError('Physical increasing direction and tie direction must be cw or ccw')
        current = self.decode(raw_code)
        if current is None:
            raise MapError('Current encoder code is not mapped')
        try:
            target = self.by_pocket[target_pocket]
        except KeyError as error:
            raise MapError('Requested pocket is not in the carousel map') from error
        forward = (target.position - current.position) % 10
        reverse = (current.position - target.position) % 10
        if forward == 0:
            return 'none'
        if forward == reverse:
            return tie_direction
        if forward < reverse:
            return increasing_direction
        return 'ccw' if increasing_direction == 'cw' else 'cw'
