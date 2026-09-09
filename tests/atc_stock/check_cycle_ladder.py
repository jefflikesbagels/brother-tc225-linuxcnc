"""Offline checks for the generated stock ATC ClassicLadder program.

This test imports only the build-time generator.  It parses the generated
bundle and runs a small semantic ladder model against the retained rungs; it
does not import ``hal``, start LinuxCNC, or create a HAL session.
"""

from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "atc"))
from stock import cycle_ladder


def _assert_contract(contract):
    assert list(contract["inputs"].items())[:6] == [
        ("request", "%I0"), ("permitted", "%I1"), ("stopped", "%I2"),
        ("match", "%I3"), ("guard_fault", "%I4"), ("decel", "%I5"),
    ]
    assert contract["inputs"]["cycle_request"] == "%I6"
    assert contract["inputs"]["spindle_on"] == "%I31"
    assert contract["outputs"]["rotate"] == "%Q0"
    assert contract["outputs"]["fault"] == "%Q2"
    assert contract["outputs"]["desired_ccw"] == "%Q18"
    assert contract["outputs"]["desired_cw"] == "%Q19"
    assert contract["outputs"]["cycle_ready"] == "%Q3"
    assert contract["outputs"]["tool_change_ack"] == "%Q17"
    assert contract["retained"]["latched_fault"] == "%B0"
    assert contract["retained"]["cycle_start"] == "%B7"
    assert contract["retained"]["direction_valid"] == "%B8"
    assert contract["timers"] == {
        "overall_timeout": "%TM0", "settling": "%TM1",
    }
    assert contract["s32_inputs"] == {
        "decoded_position": "%IW0",
        "frozen_cycle_target": "%IW1",
    }
    assert contract["s32_outputs"] == {}
    assert contract["words"] == {"direction_delta": "%W0"}
    assert contract["required_sizes"] == {
        "physical_inputs": 32, "physical_outputs": 20,
        "retained_bits": 9, "s32_inputs": 2, "s32_outputs": 0,
        "words": 1, "iec_timers": 2,
    }
    assert set(contract["inputs"]) == set(contract["hal_inputs"])
    assert set(contract["outputs"]) == set(contract["hal_outputs"])
    assert contract["hal_s32_inputs"] == {
        "decoded_position": "atc-current-position",
        "frozen_cycle_target": "atc-stock-cycle-target",
    }
    assert contract["hal_outputs"]["desired_ccw"] == "atc-stock-want-ccw"
    assert contract["hal_outputs"]["desired_cw"] == "atc-stock-want-cw"
    assert contract["hal_inputs"]["current_matches_cycle_target"] == "atc-target-match"


def _assert_bundle(program):
    rungs = program["rungs"]
    assert len(rungs) == 74
    assert [rung["output"] for rung in rungs[:13]] == [
        "%B0", "%B1", "%B0", "%B0", "%TM0", "%B0", "%TM1",
        "%B0", "%B0", "%B1", "%Q0", "%Q1", "%Q2",
    ]
    assert rungs[4]["operation"] == "timer"
    assert rungs[6]["operation"] == "timer"
    assert [rung["operation"] for rung in rungs[13:21]] == [
        "operate", "reset", "operate", "set", "set", "set", "coil", "coil",
    ]
    assert rungs[15]["contacts"] == ["^%I8"]
    assert rungs[16]["compare_expression"] == 2
    assert rungs[17]["operation"] == "set"
    assert rungs[18]["compare_expression"] == 5
    assert rungs[19]["compare_expression"] == 3
    assert rungs[20]["compare_expression"] == 4
    for index in (13, 15):
        assert rungs[index]["grid"][0][7:9] == ["99-0-0/0", "99-0-0/0"]
        assert rungs[index]["grid"][0][9] == f"60-0-0/{rungs[index].get('operate_expression')}"
    for index in (16, 18, 19, 20):
        assert rungs[index]["grid"][0][6:8] == ["99-0-0/0", "99-0-0/0"]
        assert len(rungs[index]["grid"][0]) == 10
    assert any(rung["label"] == "cycle finished requires verified return and normal home"
               for rung in rungs)
    assert all(len(rung["grid"]) == 6 for rung in rungs)
    assert all(all(len(row) == 10 for row in rung["grid"]) for rung in rungs)
    assert max(len(rung["contacts"]) for rung in rungs) <= 8

    bundle = cycle_ladder.generate()
    assert bundle.startswith("_FILES_CLASSICLADDER\n")
    assert bundle.endswith("_/FILES_CLASSICLADDER\n")
    files = dict(re.findall(r"_FILE-([^\n]+)\n(.*?)_/FILE-\1\n", bundle, re.S))
    assert files["timers_iec.csv"].splitlines()[:2] == ["1,10,0", "2,3,0"]
    assert files["general.txt"].count("SIZE_NBR_PHYS_INPUTS=32") == 1
    assert files["general.txt"].count("SIZE_NBR_PHYS_OUTPUTS=20") == 1
    assert files["sections.csv"].splitlines()[-1] == "000,0,-1,0,73,0"
    assert len(files["symbols.csv"].splitlines()) == 1 + 32 + 20 + 9 + 2 + 2 + 1
    assert files["arithmetic_expressions.csv"].splitlines() == [
        "#VER=2.0",
        "0000,@200/0@:=0",
        "0001,@200/0@:=(@270/1@-@270/0@+10)%10",
        "0002,@270/0@*@270/1@>0",
        "0003,@200/0@*(6-@200/0@)>0",
        "0004,(@200/0@-5)*(10-@200/0@)>0",
        "0005,@200/0@=0",
    ]
    assert len(files["timers_iec.csv"].splitlines()) == 10
    for index in range(len(rungs)):
        assert f"rung_{index}.csv" in files


def _value(state, address):
    edge = None
    if address.startswith("^") or address.startswith("v"):
        edge, address = address[0], address[1:]
    inverted = address.startswith("!")
    if inverted:
        address = address[1:]
    if address.startswith("%I"):
        value = state["inputs"].get(address, False)
    elif address.startswith("%Q"):
        value = state["outputs"].get(address, False)
    elif address.startswith("%B"):
        value = state["bits"].get(address, False)
    elif address.startswith("%T"):
        value = state["timers"].get(address, False)
    else:
        raise AssertionError(f"unknown ladder address {address}")
    value = bool(value)
    if edge == "^":
        value = value and not state["previous_inputs"].get(address, False)
    elif edge == "v":
        value = state["previous_inputs"].get(address, False) and not value
    return not value if inverted else value


def _compare_value(state, expression):
    if expression == 2:
        current = state["s32"]["%IW0"]
        target = state["s32"]["%IW1"]
        return 1 <= current <= 10 and 1 <= target <= 10
    delta = state["words"]["%W0"]
    if expression == 3:
        return 1 <= delta <= 5
    if expression == 4:
        return 6 <= delta <= 9
    if expression == 5:
        return delta == 0
    raise AssertionError(f"unknown compare expression {expression}")


def _scan(program, state):
    """Evaluate one semantic scan in generated rung order."""
    for rung in program["rungs"]:
        condition = all(_value(state, contact) for contact in rung["contacts"])
        if "compare_expression" in rung:
            condition = condition and _compare_value(
                state, rung["compare_expression"])
        output = rung["output"]
        operation = rung["operation"]
        if operation == "timer":
            # A timer's done state is supplied by this isolated fixture.  The
            # generated CSV still carries the real IEC preset/base values.
            continue
        if operation == "operate":
            if condition and rung["operate_expression"] == 0:
                state["words"]["%W0"] = 0
            elif condition and rung["operate_expression"] == 1:
                state["words"]["%W0"] = cycle_ladder.direction_delta(
                    state["s32"]["%IW0"], state["s32"]["%IW1"])
        elif operation == "coil":
            state["outputs"][output] = condition
        elif operation == "set":
            if condition:
                state["bits" if output.startswith("%B") else "outputs"][output] = True
        elif operation == "reset":
            if condition:
                state["bits" if output.startswith("%B") else "outputs"][output] = False
        else:
            raise AssertionError(f"unknown operation {operation}")
    state["previous_inputs"] = dict(state["inputs"])


def _state(program):
    c = program["contract"]
    return {
        "inputs": {address: False for address in c["inputs"].values()},
        "outputs": {address: False for address in c["outputs"].values()},
        "bits": {address: False for address in c["retained"].values()},
        "timers": {address: False for address in c["timers"].values()},
        "s32": {address: 0 for address in c["s32_inputs"].values()},
        "words": {address: 0 for address in c["words"].values()},
        "previous_inputs": {address: False for address in c["inputs"].values()},
    }


def _set_inputs(state, contract, **values):
    for name, value in values.items():
        state["inputs"][contract["inputs"][name]] = bool(value)


def _set_s32(state, contract, **values):
    for name, value in values.items():
        state["s32"][contract["s32_inputs"][name]] = int(value)


def _direction_checks(program):
    """Exercise every source/target pair and the high-request latch rule."""
    c = program["contract"]
    same_position_pairs = 0
    tie_pairs = 0
    for current in range(1, 11):
        for target in range(1, 11):
            state = _state(program)
            _set_s32(state, c, decoded_position=current,
                     frozen_cycle_target=target)
            _set_inputs(state, c, request=True, rotation_request=True,
                        permitted=True, decel=current == target)
            _scan(program, state)

            delta = (target - current) % 10
            assert cycle_ladder.direction_delta(current, target) == delta
            assert state["words"][c["words"]["direction_delta"]] == delta
            assert state["outputs"][c["outputs"]["desired_ccw"]] == (1 <= delta <= 5)
            assert state["outputs"][c["outputs"]["desired_cw"]] == (6 <= delta <= 9)
            assert not (
                state["outputs"][c["outputs"]["desired_ccw"]]
                and state["outputs"][c["outputs"]["desired_cw"]]
            )

            if current == target:
                same_position_pairs += 1
                assert delta == 0
                assert not state["outputs"][c["outputs"]["desired_ccw"]]
                assert not state["outputs"][c["outputs"]["desired_cw"]]
            if delta == 5:
                tie_pairs += 1
                assert state["outputs"][c["outputs"]["desired_ccw"]]
                assert not state["outputs"][c["outputs"]["desired_cw"]]

            # Numeric inputs are deliberately changed while P2 remains high;
            # the latched word and its mutually exclusive outputs must hold.
            expected_word = state["words"][c["words"]["direction_delta"]]
            expected_ccw = state["outputs"][c["outputs"]["desired_ccw"]]
            expected_cw = state["outputs"][c["outputs"]["desired_cw"]]
            _set_s32(state, c, decoded_position=(current % 10) + 1,
                     frozen_cycle_target=(target % 10) + 1)
            _scan(program, state)
            assert state["words"][c["words"]["direction_delta"]] == expected_word
            assert state["outputs"][c["outputs"]["desired_ccw"]] == expected_ccw
            assert state["outputs"][c["outputs"]["desired_cw"]] == expected_cw

            _set_inputs(state, c, request=False, rotation_request=False)
            _scan(program, state)
            assert state["words"][c["words"]["direction_delta"]] == 0
            assert not state["bits"][c["retained"]["direction_valid"]]
            assert not state["outputs"][c["outputs"]["desired_ccw"]]
            assert not state["outputs"][c["outputs"]["desired_cw"]]

    assert same_position_pairs == 10
    assert tie_pairs == 10

    # Invalid numeric authority is refused on the P2 edge, before the
    # request-wide timeout can elapse.
    for current, target in ((0, 1), (1, 0), (11, 1), (1, 11)):
        state = _state(program)
        _set_s32(state, c, decoded_position=current,
                 frozen_cycle_target=target)
        _set_inputs(state, c, request=True, rotation_request=True,
                    permitted=True, decel=True)
        _scan(program, state)
        assert state["bits"][c["retained"]["latched_fault"]]
        assert not state["bits"][c["retained"]["direction_valid"]]

    # A valid same-position start is allowed only with the decel indication;
    # it selects no direction and proceeds to the normal hit/settling checks.
    state = _state(program)
    _set_s32(state, c, decoded_position=4, frozen_cycle_target=4)
    _set_inputs(state, c, request=True, rotation_request=True,
                permitted=True, decel=False)
    _scan(program, state)
    assert state["bits"][c["retained"]["latched_fault"]]

    state = _state(program)
    _set_s32(state, c, decoded_position=4, frozen_cycle_target=4)
    _set_inputs(state, c, request=True, rotation_request=True,
                permitted=True, decel=True)
    _scan(program, state)
    assert not state["bits"][c["retained"]["latched_fault"]]
    assert state["bits"][c["retained"]["direction_valid"]]
    assert not state["outputs"][c["outputs"]["desired_ccw"]]
    assert not state["outputs"][c["outputs"]["desired_cw"]]


def _rotation_checks(program):
    c = program["contract"]
    state = _state(program)
    _set_inputs(state, c, request=True, permitted=True, match=True, decel=True)
    _scan(program, state)
    assert state["outputs"][c["outputs"]["rotate"]]
    assert not state["outputs"][c["outputs"]["fault"]]

    state["timers"][c["timers"]["settling"]] = True
    _set_inputs(state, c, stopped=True)
    _scan(program, state)
    assert state["bits"][c["retained"]["latched_completion"]]
    assert state["outputs"][c["outputs"]["verified"]]
    assert not state["outputs"][c["outputs"]["rotate"]]

    state = _state(program)
    _set_inputs(state, c, request=True, permitted=True, match=False, decel=True)
    state["timers"][c["timers"]["settling"]] = True
    _set_inputs(state, c, stopped=True)
    _scan(program, state)
    assert state["bits"][c["retained"]["latched_fault"]]
    assert state["outputs"][c["outputs"]["fault"]]
    assert not state["outputs"][c["outputs"]["rotate"]]

    _set_inputs(state, c, request=False)
    _scan(program, state)
    assert not state["bits"][c["retained"]["latched_fault"]]
    assert not state["bits"][c["retained"]["latched_completion"]]


def _cycle_checks(program):
    c = program["contract"]
    state = _state(program)
    _set_inputs(
        state, c, cycle_request=True, base_permitted=True, machine_enabled=True,
        interpreter_idle=False, valid_target=True, target_unchanged=True,
        start_position_safe=True, atc_area=False, atc_home=False,
        stopped_spindle=True, spindle_on=False, orient_feedback=True,
        pump_request=True,
    )
    _scan(program, state)
    assert not state["bits"][c["retained"]["fault"]]
    assert state["outputs"][c["outputs"]["orient_command"]]
    assert state["outputs"][c["outputs"]["oriented"]]
    assert state["bits"][c["retained"]["saved_pump"]]

    _set_inputs(state, c, approach_request=True, atc_home=True)
    _scan(program, state)
    assert state["outputs"][c["outputs"]["probe_selected"]]
    assert state["outputs"][c["outputs"]["selected_probe"]]

    # Complete rotation.  Q1 is exposed back to the cycle as I25 on the next
    # refresh, matching the documented guard-before-ladder order.
    _set_s32(state, c, decoded_position=1, frozen_cycle_target=2)
    _set_inputs(state, c, approach_request=False, rotation_request=True,
                change_position=True, request=True, permitted=True,
                match=True, decel=True, stopped=False)
    _scan(program, state)
    assert state["outputs"][c["outputs"]["rotate"]]
    state["timers"][c["timers"]["settling"]] = True
    _set_inputs(state, c, stopped=True)
    _scan(program, state)
    assert state["outputs"][c["outputs"]["verified"]]
    _set_inputs(state, c, rotation_verified=True)
    _scan(program, state)
    assert state["bits"][c["retained"]["completed_rotation"]]

    _set_inputs(state, c, rotation_request=False, request=False,
                restore_request=True, normal_home=True, atc_area=False,
                current_matches_cycle_target=True, tool_change_request=True)
    _scan(program, state)
    assert state["outputs"][c["outputs"]["cycle_finished"]]
    assert state["outputs"][c["outputs"]["tool_change_ack"]]
    assert state["outputs"][c["outputs"]["coolant_output"]]

    # Faults persist through P0-low while enabled and clear only when disabled.
    state = _state(program)
    _set_inputs(state, c, cycle_request=True, base_permitted=False,
                machine_enabled=True, valid_target=True, start_position_safe=True)
    _scan(program, state)
    assert state["bits"][c["retained"]["fault"]]
    _set_inputs(state, c, cycle_request=False, machine_enabled=True)
    _scan(program, state)
    assert state["bits"][c["retained"]["fault"]]
    _set_inputs(state, c, machine_enabled=False)
    _scan(program, state)
    assert not state["bits"][c["retained"]["fault"]]


program = cycle_ladder.build()
_assert_contract(program["contract"])
_assert_bundle(program)
_direction_checks(program)
_rotation_checks(program)
_cycle_checks(program)
print("PASS: standalone ClassicLadder contract, timers, rotation, cycle barriers, coolant and fault reset")
