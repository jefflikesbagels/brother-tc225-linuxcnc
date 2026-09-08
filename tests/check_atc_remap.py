"""Hardware-free checks for the production ATC M6 remap.

This file deliberately installs fake ``hal``, ``emccanon`` and ``interpreter``
modules before importing the remap.  It must remain runnable on a workstation
without LinuxCNC or a configured HAL session.
"""
from pathlib import Path
from types import ModuleType, SimpleNamespace
import sys
import os


ROOT = Path(__file__).resolve().parents[1]
ATC = ROOT / 'atc'
os.environ['INI_FILE_NAME'] = '/synthetic/atc-test.ini'
sys.path.insert(0, str(ATC))


class FakeHAL(ModuleType):
    def __init__(self):
        super().__init__('hal')
        self.values = {
            'atc-cycle-ready': True,
            'x-is-homed': True,
            'y-is-homed': True,
            'z-is-homed': True,
            'atc-at-normal-home': True,
            'atc-oriented': False,
            'atc-probe-selected': True,
            'atc-at-change-position': True,
            'atc-rotation-verified': False,
            'atc-return-permitted': True,
            'atc-cycle-finished': False,
            'atc-cycle-fault': False,
        }

    def get_value(self, name):
        return self.values.get(name, False)


class FakeEmccanon(ModuleType):
    def __init__(self):
        super().__init__('emccanon')
        self.changed = []
        self.require_finished_feedback = False

    def CHANGE_TOOL(self, pocket):
        if self.require_finished_feedback:
            assert hal.get_value('atc-cycle-finished') is True
        self.changed.append(pocket)


interpreter = ModuleType('interpreter')
interpreter.INTERP_OK = 'OK'
interpreter.INTERP_ERROR = 'ERROR'
interpreter.INTERP_EXECUTE_FINISH = 'FINISH'
hal = FakeHAL()
emccanon = FakeEmccanon()
sys.modules['hal'] = hal
sys.modules['emccanon'] = emccanon
sys.modules['interpreter'] = interpreter

import remap  # noqa: E402  (the stubs above are part of this test's contract)
from settings import Settings  # noqa: E402
from pocket_map import Pocket, PocketMap  # noqa: E402


TEST_SETTINGS = Settings(0, 50, 100, 120, 60, 'ccw', 'ccw', 'work')
TEST_MAP = PocketMap([Pocket(position, position, position - 1)
                      for position in range(1, 11)])


class FakeINI:
    def __init__(self, **_kwargs):
        pass

    def read(self, _filename):
        return []

    def getfloat(self, section, key):
        values = {
            ('AXIS_Z', 'MIN_LIMIT'): -10.0,
            ('AXIS_Z', 'MAX_LIMIT'): 120.0,
            ('AXIS_Z', 'MAX_VELOCITY'): 2.0,
            ('JOINT_2', 'MIN_LIMIT'): -10.0,
            ('JOINT_2', 'MAX_LIMIT'): 120.0,
            ('JOINT_2', 'MAX_VELOCITY'): 2.0,
        }
        return values[(section, key)]


remap.Settings.load = staticmethod(lambda _filename: TEST_SETTINGS)
remap.PocketMap.load = staticmethod(lambda _filename: TEST_MAP)
remap.ConfigParser = FakeINI


class Block:
    motion_to_be = 7
    x_flag = True
    y_flag = True
    g_modes = [-1]


class FakeInterpreter:
    def __init__(self, *, x=None, y=None, selected_tool=12):
        self.blocks = [Block()]
        self.remap_level = 0
        self.task = True
        self.cutter_comp_side = 0
        self.selected_pocket = 2
        self.selected_tool = selected_tool
        self.tool_table = [SimpleNamespace(pocketno=3)] * 3
        self.current_pocket = 0
        self.toolchange_flag = False
        self.feed_rate = 123.0
        self.motion_mode = 0
        self.params = {
            '_metric': 1,
            '_absolute': 0,
            '_units_per_minute': 1,
            '_units_per_rev': 0,
            5399: 1,
        }
        self.origin_offset_z = 0.0
        self.axis_offset_z = 0.0
        self.tool_offset = SimpleNamespace(tran=SimpleNamespace(z=0.0))
        self.executed = []
        self.errors = []
        self.x = x
        self.y = y

    def execute(self, command):
        self.executed.append(command)
        if command.startswith('G38.2'):
            self.motion_mode = 382
        elif command.startswith('G1') or command.startswith('G53 G1'):
            self.motion_mode = 10
        if command == 'M66 P0 L3 Q10':
            # The normal test reaches orientation only when this feedback is
            # made true.  Individual cases override this transition.
            hal.values['atc-oriented'] = True
        elif command == 'M66 P1 L3 Q12':
            hal.values['atc-rotation-verified'] = True
        elif command.startswith('G53 G1 Z'):
            hal.values['atc-cycle-finished'] = True

    def set_tool_parameters(self):
        self.tool_parameters_called = True

    def set_errormsg(self, message):
        self.errors.append(message)


def run(machine, **words):
    return list(remap.m6(machine, **words))


def reset_feedback():
    hal.values.update({
        'atc-oriented': False,
        'atc-rotation-verified': False,
        'atc-cycle-finished': False,
        'atc-cycle-fault': False,
    })
    emccanon.changed.clear()
    emccanon.require_finished_feedback = False


def succeeds(*, x=None, y=None):
    reset_feedback()
    machine = FakeInterpreter(x=x, y=y)
    result = run(machine, **{key: value for key, value in (('x', x), ('y', y))
                             if value is not None})
    assert result[-1] == interpreter.INTERP_OK, machine.errors
    assert emccanon.changed == [2]
    return machine


def check_success_and_words():
    machine = succeeds()
    assert machine.blocks[0].motion_to_be == -1
    assert machine.blocks[0].x_flag is False
    assert machine.blocks[0].y_flag is False
    assert machine.motion_mode == 0
    assert not any(' X' in command or ' Y' in command for command in machine.executed)
    assert all('G38.2' not in command or ' Z' in command
               for command in machine.executed)

    machine = succeeds(x=0.0, y=0.0)
    assert any(' X0.000000000 Y0.000000000' in command
               for command in machine.executed if command.startswith('G38.2'))
    assert any(' X0.000000000 Y0.000000000' in command
               for command in machine.executed if command.startswith('G1'))


def check_change_tool_waits_for_final_feedback():
    reset_feedback()
    emccanon.require_finished_feedback = True
    machine = FakeInterpreter()
    result = run(machine)
    assert result[-1] == interpreter.INTERP_OK
    return_index = next(i for i, command in enumerate(machine.executed)
                        if command.startswith('G53 G1 Z'))
    assert emccanon.changed == [2]
    assert return_index < len(machine.executed)
    # CHANGE_TOOL is recorded separately; the final required feedback is
    # asserted immediately after the return-home command in m6.
    assert hal.get_value('atc-cycle-finished') is True


def check_orientation_failure_stops_approach():
    reset_feedback()
    machine = FakeInterpreter()
    machine.execute = lambda command: machine.executed.append(command)
    result = run(machine)
    assert result[-1] == interpreter.INTERP_ERROR
    assert not any(command.startswith('G38.2') for command in machine.executed)
    assert emccanon.changed == []


def check_rotation_failure_stops_restore_and_return():
    reset_feedback()
    machine = FakeInterpreter()

    def execute(command):
        machine.executed.append(command)
        if command == 'M66 P0 L3 Q10':
            hal.values['atc-oriented'] = True
        # Leave atc-rotation-verified false after the rotation wait.

    machine.execute = execute
    result = run(machine)
    assert result[-1] == interpreter.INTERP_ERROR
    assert not any(command.startswith('G53 G1 Z') for command in machine.executed)
    assert 'M64 P3' not in machine.executed
    assert emccanon.changed == []


def check_wear_records_rejected():
    for tool in (10000, 10001, 12345):
        reset_feedback()
        machine = FakeInterpreter(selected_tool=tool)
        result = run(machine)
        assert result[-1] == interpreter.INTERP_ERROR
        assert any('Wear-offset records' in error for error in machine.errors)
        assert machine.executed == []
        assert emccanon.changed == []


check_success_and_words()
check_change_tool_waits_for_final_feedback()
check_orientation_failure_stops_approach()
check_rotation_failure_stops_restore_and_return()
check_wear_records_rejected()
print('PASS: remap flags, X/Y words, modal restore, feedback barriers, and wear records')
