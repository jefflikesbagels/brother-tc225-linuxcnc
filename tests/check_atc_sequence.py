"""Offline motion-plan checks. No interpreter, HAL, or machine commands run."""
from pathlib import Path
from types import SimpleNamespace
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'atc'))
from sequence import motion_stages, work_z

settings = SimpleNamespace(z_home=0, z_atc_feed=60, xy_coordinates='work')
assert work_z(50, 100, -20, 30) == -60
for x, y in ((None, None), (0, None), (None, 0), (35, 78)):
    stages = motion_stages(settings, 6, work_z_at_search_end=-60, x=x, y=y)
    by_name = {stage.name: stage for stage in stages}
    approach = by_name['approach'].commands[0]
    assert approach.startswith('G38.2 Z-60.000000000')
    assert (' X' in approach) == (x is not None)
    assert (' Y' in approach) == (y is not None)
    assert ('finish_xy' in by_name) == (x is not None or y is not None)
    if 'finish_xy' in by_name:
        assert ' Z' not in by_name['finish_xy'].commands[0]
    names = [stage.name for stage in stages]
    assert names.index('wait_orientation') < names.index('approach') < names.index('rotate')
    assert names.index('rotate') < names.index('restore_coolant') < names.index('return_home')
    assert by_name['rotate'].require == ('atc-rotation-verified',)
    assert 'atc-cycle-finished' in by_name['return_home'].require
    assert all('M3' not in command and 'M4' not in command
               for stage in stages for command in stage.commands)
for target in (0, 11, 1.5, True):
    try:
        motion_stages(settings, target, work_z_at_search_end=50)
    except ValueError:
        pass
    else:
        raise AssertionError('Invalid target accepted')
print('PASS: omitted/zero X/Y, work-Z conversion, orientation/rotation/return barriers')
