"""ATC motion-stage plan for the interpreter remap.

This module has no machine interface. Positions and feed are millimetres;
optional X/Y are absolute destinations in the caller's active work system.
The remap must execute each command and check its barrier before advancing.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Stage:
    name: str
    commands: tuple[str, ...]
    require: tuple[str, ...] = ()


def motion_stages(settings, target_position, *, work_z_at_search_end, x=None, y=None):
    """Four reserved digital commands: cycle, probe-select, rotate, restore.

    Analog E0 transfers the physical target ordinal. The full HAL integration
    must supply the feedback named in require; absence is an error, not ready.
    """
    if type(target_position) is not int or not 1 <= target_position <= 10:
        raise ValueError('Physical target position must be an integer from 1 to 10')
    for value in (settings.z_home, settings.z_atc_feed, work_z_at_search_end, x, y):
        if value is not None and not math.isfinite(value):
            raise ValueError('ATC motion arguments must be finite')
    if settings.z_atc_feed <= 0:
        raise ValueError('ATC feed must be positive')
    if settings.xy_coordinates != 'work':
        raise ValueError('This M6 interface uses active work coordinates')
    xy = ''.join(f' {axis}{value:.9f}' for axis, value in (('X', x), ('Y', y))
                 if value is not None)
    feed = f'{settings.z_atc_feed:.9f}'
    stages = [
        Stage('prepare', ('M65 P2', 'M65 P1', 'M65 P3', 'M65 P0',
                          f'M68 E0 Q{target_position}', 'M5', 'G21 G90 G94'),
              ('atc-cycle-ready',)),
        # Cycle starts coolant inhibition and orientation while Z returns home.
        Stage('home_and_orient', ('M64 P0', f'G53 G0 Z{settings.z_home:.9f}'),
              ('atc-at-normal-home',)),
        Stage('wait_orientation', ('M66 P0 L3 Q10',),
              ('atc-oriented', 'atc-at-normal-home')),
        Stage('arm_approach', ('M64 P1',), ('atc-probe-selected',)),
        # G38.2 stops the coordinated move on the ATC switch. A missing switch
        # fails at the finite endpoint, rather than searching without a bound.
        Stage('approach', (f'G38.2 Z{work_z_at_search_end:.9f}{xy} F{feed}',),
              ('atc-at-change-position', 'atc-oriented')),
        Stage('disarm_probe', ('M65 P1',)),
    ]
    if xy:
        # Probe trip stops X/Y too. Finish only the specified destinations at
        # the reached Z before requesting rotation; do not repeat the Z search.
        stages.append(Stage('finish_xy', (f'G1{xy} F{feed}',),
                            ('atc-at-change-position', 'atc-oriented')))
    stages.extend([
        Stage('rotate', ('M64 P2', 'M66 P1 L3 Q12'),
              ('atc-rotation-verified',)),
        # HAL must retain successful rotation verification after P2 is cleared
        # and before Z leaves the change-position switch.
        Stage('restore_coolant', ('M65 P2', 'M64 P3'),
              ('atc-return-permitted',)),
        Stage('return_home', (f'G53 G1 Z{settings.z_home:.9f} F{feed}',),
              ('atc-at-normal-home', 'atc-cycle-finished')),
    ])
    return tuple(stages)


def work_z(machine_z, origin_z, g92_z, tool_z):
    """Convert machine millimetres to active-work Z millimetres for G38.2.

    G53 is not legal on G38.2. Values must come from synchronized interpreter
    offsets. XY work rotation does not change the Z conversion.
    """
    values = (machine_z, origin_z, g92_z, tool_z)
    if not all(math.isfinite(value) for value in values):
        raise ValueError('Nonfinite coordinate offset')
    return machine_z - origin_z - g92_z - tool_z
