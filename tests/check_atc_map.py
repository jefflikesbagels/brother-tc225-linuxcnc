"""Offline encoder-map checks; no LinuxCNC imports, HAL session, or outputs."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'atc'))
from pocket_map import Pocket, PocketMap, MapError


def rejects(callback):
    try:
        callback()
    except MapError:
        return
    raise AssertionError('Unsafe or incomplete map was accepted')


gray_mapping = PocketMap.load(ROOT / 'atc/pockets.csv')
assert [row.raw_code for row in gray_mapping.rows] == [1, 3, 2, 6, 7, 5, 4, 12, 13, 15]
assert gray_mapping.decode(3).position == 2

def load_with_raw_code(raw_code):
    lines = ['position,pocket,raw_code']
    lines.extend(f'{position},{position},{raw_code if position == 1 else position + 1}'
                 for position in range(1, 11))
    with TemporaryDirectory() as directory:
        filename = Path(directory) / 'pockets.csv'
        filename.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return PocketMap.load(filename)


assert load_with_raw_code('12').rows[0].raw_code == 12
rejects(lambda: load_with_raw_code('0002'))
rejects(lambda: load_with_raw_code('GGGG'))

# Deliberately nonnumeric encoder order and nonsequential pocket identities.
codes = [8, 3, 15, 0, 7, 12, 2, 9, 4, 1]
pockets = [4, 2, 7, 1, 10, 8, 6, 3, 9, 5]
rows = [Pocket(i+1, pocket, code) for i, (pocket, code) in enumerate(zip(pockets, codes))]
mapping = PocketMap(rows)
for increasing in ('cw', 'ccw'):
    for tie in ('cw', 'ccw'):
        for current in rows:
            for target in rows:
                result = mapping.direction(current.raw_code, target.pocket,
                                           increasing_direction=increasing, tie_direction=tie)
                if current == target:
                    assert result == 'none'
                    continue
                step = 1 if result == increasing else -1
                distance = 1
                index = (current.position - 1 + step) % 10
                while rows[index] != target:
                    index = (index + step) % 10
                    distance += 1
                assert distance <= 5
                if distance == 5:
                    assert result == tie
assert mapping.decode(14) is None
rejects(lambda: PocketMap(rows[:-1]))
rejects(lambda: PocketMap(rows[:-1] + [rows[0]]))
rejects(lambda: PocketMap(rows[:-1] + [Pocket(10, 5, 8)]))
rejects(lambda: PocketMap(rows[:-1] + [Pocket(10, 4, 1)]))
rejects(lambda: PocketMap(rows[:-1] + [Pocket(10, 0, 1)]))
rejects(lambda: PocketMap(rows[:-1] + [Pocket(10, 5, 16)]))
rejects(lambda: mapping.direction(14, 1, increasing_direction='cw', tie_direction='cw'))
rejects(lambda: mapping.direction(8, 10001, increasing_direction='cw', tie_direction='cw'))
rejects(lambda: mapping.direction(8, 1, increasing_direction='', tie_direction='cw'))
print('PASS: undefined map rejected; 400 direction cases; invalid codes/pockets rejected')
