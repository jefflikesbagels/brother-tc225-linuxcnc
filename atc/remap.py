"""Production M6 executor.

Requires the complete ATC HAL interface; missing status pins fail the request.
Do not load this remap independently of the reviewed HAL/ladder integration.
"""
from configparser import ConfigParser
from pathlib import Path
import math
import os

import hal
import emccanon
from interpreter import INTERP_OK, INTERP_ERROR, INTERP_EXECUTE_FINISH

from settings import Settings
from pocket_map import PocketMap
from sequence import motion_stages, work_z

DIRECTORY = Path(__file__).resolve().parent


def require_signal(name):
    value = hal.get_value(name)
    if value is not True:
        raise ValueError(f'{name}: required feedback is not ON')


def m6(self, **words):
    block = self.blocks[self.remap_level]
    # Confirmed with the installed standalone interpreter in an isolated
    # namespace: suppress the implicit modal move belonging to these words.
    block.motion_to_be = -1
    block.x_flag = False
    block.y_flag = False
    if not self.task:
        yield INTERP_OK
        return
    active = False
    try:
        # Additional same-block G codes run in a later interpreter phase than
        # M6. Reject them instead of mixing old and new coordinate semantics.
        if any(code >= 0 for code in block.g_modes):
            raise ValueError('Put G codes on a separate line before M6')
        if any(axis in words for axis in ('z', 'a', 'b', 'c', 'u', 'v', 'w')):
            raise ValueError('M6 accepts optional X and Y only')
        if self.cutter_comp_side:
            raise ValueError('Cancel cutter compensation before M6')
        if self.selected_pocket < 0 or self.selected_tool <= 0:
            raise ValueError('M6 requires a prepared positive tool number')
        if self.selected_tool >= 10000:
            raise ValueError('Wear-offset records are not physical ATC tools')
        selected_index = self.selected_pocket
        # The interpreter index and physical P number are distinct.
        physical_pocket = self.tool_table[selected_index].pocketno
        settings = Settings.load(DIRECTORY / 'settings.ini')
        mapping = PocketMap.load(DIRECTORY / 'pockets.csv')
        target = mapping.by_pocket[physical_pocket].position
        if settings.increasing_direction != 'ccw' or settings.tie_direction != 'ccw':
            raise ValueError('Rotation guard requires the reviewed CCW order and tie direction')
        ini = ConfigParser(interpolation=None, strict=False)
        ini_filename = os.environ.get('INI_FILE_NAME')
        if not ini_filename:
            raise ValueError('Active INI_FILE_NAME is unavailable')
        ini.read(ini_filename)
        for section in ('AXIS_Z', 'JOINT_2'):
            settings.validate_motion_envelope(
                minimum=ini.getfloat(section, 'MIN_LIMIT'),
                maximum=ini.getfloat(section, 'MAX_LIMIT'),
                maximum_velocity=ini.getfloat(section, 'MAX_VELOCITY'))
        require_signal('atc-cycle-ready')
        for name in ('x-is-homed', 'y-is-homed', 'z-is-homed'):
            require_signal(name)
        metric = bool(self.params['_metric'])
        factor = 1.0 if metric else 25.4
        original_absolute = bool(self.params['_absolute'])
        original_feed = self.feed_rate
        original_motion = self.motion_mode
        feed_mode = 94 if self.params['_units_per_minute'] else (
            95 if self.params['_units_per_rev'] else 93)
        destination = {axis: float(words[axis]) * factor if axis in words else None
                       for axis in ('x', 'y')}
        # X/Y always denote absolute active-WCS destinations, including when
        # the caller is in G91. Restore the caller's distance mode afterward.
        z_endpoint = work_z(settings.z_search_end,
                            self.origin_offset_z * factor,
                            self.axis_offset_z * factor,
                            self.tool_offset.tran.z * factor)
        if not math.isfinite(original_feed):
            raise ValueError('Invalid caller feed rate')
        stages = motion_stages(settings, target, work_z_at_search_end=z_endpoint,
                               **destination)
        for stage in stages:
            for command in stage.commands:
                self.execute(command)
                if command == 'M64 P0':
                    active = True
                yield INTERP_EXECUTE_FINISH
                if command.startswith('M66') and self.params[5399] < 0:
                    raise ValueError(f'{stage.name}: feedback wait timed out')
                if active and hal.get_value('atc-cycle-fault') is not False:
                    raise ValueError(f'{stage.name}: ATC fault or unavailable fault status')
            for signal in stage.require:
                require_signal(signal)
        # Commit only after the verified tool is back at normal Z home.
        # iocontrol tool-changed must be gated by atc-cycle-finished in HAL.
        emccanon.CHANGE_TOOL(selected_index)
        self.current_pocket = selected_index
        self.selected_pocket = -1
        self.selected_tool = -1
        self.set_tool_parameters()
        self.toolchange_flag = True
        yield INTERP_EXECUTE_FINISH
        for command in ('M65 P0', 'M65 P3'):
            self.execute(command)
            yield INTERP_EXECUTE_FINISH
        active = False
        self.execute(f'G{21 if metric else 20} G{90 if original_absolute else 91} '
                     f'G{feed_mode} F{original_feed:.9f}')
        yield INTERP_EXECUTE_FINISH
        # Internal G38.2/G1 commands must not change the caller's modal motion.
        self.motion_mode = original_motion
        yield INTERP_OK
    except Exception as error:
        # Realtime HAL must independently remove output permission on abort.
        # This cleanup is best effort; no automatic Z recovery is attempted.
        if active:
            try:
                for command in ('M65 P2', 'M65 P1', 'M65 P3', 'M65 P0'):
                    self.execute(command)
                    yield INTERP_EXECUTE_FINISH
            except Exception:
                pass
        if 'original_motion' in locals():
            self.motion_mode = original_motion
        self.set_errormsg(f'ATC M6: {error}')
        yield INTERP_ERROR
