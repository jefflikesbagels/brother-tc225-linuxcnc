"""Generate the stock-HAL ClassicLadder ATC program.

The generated program is deliberately boring: numeric and map validation are
performed by stock HAL adapters, while this ladder owns the retained cycle
state, the rotation timeout/settling sequence, and the named public outputs.
It has no HAL imports and has no side effects until a caller writes the
returned text to a file.

The first six inputs, first three outputs, first two bits, and first two IEC
timers are the established carousel interface.  Cycle inputs start at I6 and
cycle outputs at Q3 so the rotation contract remains stable for both backend
implementations.  The stock ladder also reads two signed integer inputs:
``%IW0`` is the decoded current pocket and ``%IW1`` is the frozen cycle
target.  On the rising P2 request edge it assigns the wrapped distance to
``%W0``.  Compare cells then expose the latched CCW/CW choice on Q18/Q19.

ClassicLadder serializes integer compare cells as ``20-0-0/N`` and variable
assignment (operate) cells as ``60-0-0/N``.  The generated
``arithmetic_expressions.csv`` documents those expressions instead of hiding
the direction arithmetic in opaque Boolean wiring.
"""

from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
from typing import Iterable, Mapping


EMPTY = "0-0-0/0"
WIRE = "9-0-0/0"
ARITHMETIC_GEOMETRY = "99-0-0/0"

# ClassicLadder cell kind numbers used by the saved CSV format.
_CONTACT_KIND = {"%I": 50, "%Q": 60, "%B": 0, "%T": 15, "%TM": 15}
_COMPARE_KIND = 20
_OPERATE_KIND = 60


def _address(prefix: str, index: int) -> str:
    if prefix not in {"%I", "%Q", "%B", "%T", "%TM"}:
        raise ValueError(f"unsupported ladder address prefix: {prefix}")
    if index < 0:
        raise ValueError("ladder addresses cannot have a negative index")
    return f"{prefix}{index}"


def _split_address(address: str) -> tuple[str, int]:
    for prefix in ("%TM", "%I", "%Q", "%B", "%T"):
        if address.startswith(prefix) and address[len(prefix):].isdigit():
            return prefix, int(address[len(prefix):])
    raise ValueError(f"not a ladder address: {address!r}")


def contact(address: str, inverted: bool = False, edge: str | None = None) -> str:
    """Encode one normally-open or normally-closed contact."""
    prefix, index = _split_address(address)
    try:
        kind = _CONTACT_KIND[prefix]
    except KeyError as error:
        raise ValueError(f"cannot use {prefix} as a contact") from error
    if edge is not None:
        if inverted or edge not in {"rising", "falling"}:
            raise ValueError("edge contacts cannot be inverted")
        contact_kind = 3 if edge == "rising" else 4
    else:
        contact_kind = 2 if inverted else 1
    return f"{contact_kind}-0-{kind}/{index}"


def _encode_contact(address: str) -> str:
    """Encode a contact token, including ``^``/``v`` edge prefixes."""
    if address.startswith("^"):
        return contact(address[1:], edge="rising")
    if address.startswith("v"):
        return contact(address[1:], edge="falling")
    inverted = address.startswith("!")
    return contact(address[1:] if inverted else address, inverted)


def _compare_cell(expression: int) -> str:
    return f"{_COMPARE_KIND}-0-0/{expression}"


def _operate_cell(expression: int) -> str:
    return f"{_OPERATE_KIND}-0-0/{expression}"


def _coil(address: str, operation: str = "coil") -> str:
    """Encode a direct, set, or reset coil."""
    prefix, index = _split_address(address)
    if operation == "coil":
        if prefix == "%Q":
            return f"50-0-60/{index}"
        if prefix == "%B":
            return f"50-0-0/{index}"
        raise ValueError(f"a direct coil cannot target {address}")
    if operation not in {"set", "reset"}:
        raise ValueError(f"unknown coil operation: {operation}")
    if prefix not in {"%Q", "%B"}:
        raise ValueError(f"a latch coil cannot target {address}")
    kind = 52 if operation == "set" else 53
    return f"{kind}-0-{60 if prefix == '%Q' else 0}/{index}"


def _grid(contacts: Iterable[str], output: str,
          middle: str | None = None, arithmetic: bool = False) -> list[list[str]]:
    """Build the simple serial-contact, six-row ladder layout."""
    contacts = list(contacts)
    if len(contacts) > (6 if middle is not None else 7 if arithmetic else 8):
        raise ValueError("a simple rung supports at most eight contacts")
    if middle is None and not arithmetic:
        first_row = contacts + [WIRE] * (9 - len(contacts)) + [output]
    elif middle is None:
        # ClassicLadder's operate cell occupies the final column and needs
        # two adjacent 99 cells immediately before it.  Without those cells
        # the editor/runtime treats the serialized cell as malformed.
        first_row = (contacts + [WIRE] * (7 - len(contacts))
                     + [ARITHMETIC_GEOMETRY, ARITHMETIC_GEOMETRY, output])
    else:
        # Compare cells use the same two-cell arithmetic geometry immediately
        # before the compare cell, followed by the Boolean coil.
        first_row = (contacts + [WIRE] * (6 - len(contacts))
                     + [ARITHMETIC_GEOMETRY, ARITHMETIC_GEOMETRY,
                        middle, output])
    return [first_row] + [[EMPTY] * 10 for _ in range(5)]


def rung(
    label: str,
    contacts: Iterable[str],
    output: str,
    *,
    operation: str = "coil",
    condition: Iterable[str] | None = None,
) -> dict[str, object]:
    """Create a named rung and retain its semantic condition for review.

    ``condition`` is intentionally kept beside the encoded grid.  The CSV
    format is what ClassicLadder executes; the semantic list lets offline
    validation compare the human-readable contract with the actual addresses.
    """
    contacts = list(contacts)
    condition = list(condition if condition is not None else contacts)
    encoded_contacts = [_encode_contact(address) for address in contacts]
    return {
        "label": label,
        "comment": label,
        "contacts": contacts,
        "condition": condition,
        "output": output,
        "operation": operation,
        "grid": _grid(encoded_contacts, _coil(output, operation)),
    }


def compare_rung(
    label: str,
    contacts: Iterable[str],
    expression: int,
    output: str,
    *,
    operation: str = "coil",
    condition: Iterable[str] | None = None,
    arithmetic: str | None = None,
) -> dict[str, object]:
    """Create a Boolean rung with a serialized integer compare cell."""
    contacts = list(contacts)
    condition = list(condition if condition is not None else contacts)
    encoded_contacts = [_encode_contact(address) for address in contacts]
    return {
        "label": label,
        "comment": label,
        "contacts": contacts,
        "condition": condition,
        "output": output,
        "operation": operation,
        "compare_expression": expression,
        "arithmetic": arithmetic,
        "grid": _grid(encoded_contacts, _coil(output, operation),
                       middle=_compare_cell(expression)),
    }


def operate_rung(
    label: str,
    contacts: Iterable[str],
    expression: int,
    *,
    condition: Iterable[str] | None = None,
    arithmetic: str | None = None,
) -> dict[str, object]:
    """Create a rung whose rightmost cell assigns a signed integer."""
    contacts = list(contacts)
    condition = list(condition if condition is not None else contacts)
    encoded_contacts = [_encode_contact(address) for address in contacts]
    return {
        "label": label,
        "comment": label,
        "contacts": contacts,
        "condition": condition,
        "output": None,
        "operation": "operate",
        "operate_expression": expression,
        "arithmetic": arithmetic,
        "grid": _grid(encoded_contacts, _operate_cell(expression), arithmetic=True),
    }


def _timer_rung(label: str, contacts: Iterable[str], timer: str,
                condition: Iterable[str] | None = None) -> dict[str, object]:
    """Create an IEC TON rung occupying the final two grid columns."""
    contacts = list(contacts)
    if len(contacts) > 8:
        raise ValueError("a timer rung supports at most eight contacts")
    grid = _grid([_encode_contact(address) for address in contacts], EMPTY)
    _, index = _split_address(timer)
    grid[0][8] = grid[1][8] = grid[1][9] = "99-0-0/0"
    grid[0][9] = f"13-0-0/{index}"
    return {
        "label": label,
        "comment": label,
        "contacts": contacts,
        "condition": list(condition if condition is not None else contacts),
        "output": timer,
        "operation": "timer",
        "grid": grid,
    }


def _i(index: int) -> str:
    return _address("%I", index)


def _q(index: int) -> str:
    return _address("%Q", index)


def _b(index: int) -> str:
    return _address("%B", index)


def _tm(index: int) -> str:
    return _address("%TM", index)


def _iw(index: int) -> str:
    if index < 0:
        raise ValueError("ladder s32 inputs cannot have a negative index")
    return f"%IW{index}"


def _w(index: int) -> str:
    if index < 0:
        raise ValueError("ladder words cannot have a negative index")
    return f"%W{index}"


def _rotation_contract() -> dict[str, object]:
    inputs = OrderedDict((name, _i(index)) for index, name in enumerate((
        "request", "permitted", "stopped", "match", "guard_fault", "decel",
    )))
    outputs = OrderedDict((name, _q(index)) for index, name in enumerate((
        "rotate", "verified", "fault",
    )))
    outputs.update(OrderedDict((name, _q(index)) for name, index in (
        ("desired_ccw", 18), ("desired_cw", 19),
    )))
    retained = OrderedDict((name, _b(index)) for index, name in enumerate((
        "latched_fault", "latched_completion",
    )))
    retained["direction_valid"] = _b(8)
    timers = OrderedDict((name, _tm(index)) for index, name in enumerate((
        "overall_timeout", "settling",
    )))
    return {
        "inputs": inputs,
        "outputs": outputs,
        "retained": retained,
        "timers": timers,
        "s32_inputs": OrderedDict((
            ("decoded_position", _iw(0)),
            ("frozen_cycle_target", _iw(1)),
        )),
        "s32_outputs": OrderedDict(),
        "words": OrderedDict((("direction_delta", _w(0)),)),
    }


def _cycle_contract() -> dict[str, object]:
    input_names = (
        "cycle_request", "approach_request", "rotation_request", "restore_request",
        "base_permitted", "machine_enabled", "interpreter_idle", "manual_stop",
        "pump_request", "program_coolant", "pump_button", "stopped_spindle",
        "orient_feedback", "atc_home", "normal_home", "change_position",
        "valid_target", "target_unchanged", "current_matches_cycle_target",
        "rotation_verified", "rotation_fault", "probe_input", "tool_change_request",
        "start_position_safe", "atc_area", "spindle_on",
    )
    output_names = (
        "cycle_ready", "cycle_fault", "cycle_finished", "at_normal_home",
        "at_change_position", "oriented", "orient_command", "rotation_permitted",
        "return_permitted", "probe_selected", "selected_probe", "coolant_output",
        "pump_button_permitted", "program_stop", "tool_change_ack",
    )
    inputs = OrderedDict((name, _i(index + 6))
                         for index, name in enumerate(input_names))
    outputs = OrderedDict((name, _q(index + 3))
                          for index, name in enumerate(output_names))
    retained = OrderedDict((name, _b(index + 2)) for index, name in enumerate((
        "prior_cycle", "saved_pump", "completed_rotation", "completed_cycle",
        "fault", "cycle_start",
    )))
    # The cycle ladder consumes validated booleans.  The raw float target and
    # decoded s32 position remain owned by stock HAL; no ClassicLadder float
    # or s32 conversion is used here.
    return {
        "inputs": inputs,
        "outputs": outputs,
        "retained": retained,
        "s32_inputs": OrderedDict(),
        "s32_outputs": OrderedDict(),
        "words": OrderedDict(),
    }


def _make_contract() -> dict[str, object]:
    rotation = _rotation_contract()
    cycle = _cycle_contract()
    inputs = OrderedDict(rotation["inputs"])
    inputs.update(cycle["inputs"])
    outputs = OrderedDict(rotation["outputs"])
    outputs.update(cycle["outputs"])
    s32_inputs = OrderedDict(rotation["s32_inputs"])
    s32_inputs.update(cycle["s32_inputs"])
    s32_outputs = OrderedDict(rotation["s32_outputs"])
    s32_outputs.update(cycle["s32_outputs"])
    words = OrderedDict(rotation["words"])
    words.update(cycle["words"])
    retained = OrderedDict(rotation["retained"])
    retained.update(cycle["retained"])
    timers = OrderedDict(rotation["timers"])
    aliases = OrderedDict((
        ("rotation_sequence_request", inputs["request"]),
        ("rotation_sequence_permitted", inputs["permitted"]),
        ("rotation_sequence_stopped", inputs["stopped"]),
        ("rotation_sequence_match", inputs["match"]),
        ("rotation_sequence_guard_fault", inputs["guard_fault"]),
        ("rotation_sequence_decel", inputs["decel"]),
        ("rotation_sequence_command", outputs["rotate"]),
        ("rotation_sequence_verified", outputs["verified"]),
        ("rotation_sequence_fault", outputs["fault"]),
        ("position_match", inputs["current_matches_cycle_target"]),
    ))
    stock_adapter_signals = OrderedDict((
        ("valid_target", "atc-stock-valid-target"),
        ("target_unchanged", "atc-stock-target-unchanged"),
        ("current_matches_cycle_target", "atc-target-match"),
        ("normal_home", "atc-stock-normal-home"),
        ("change_position", "atc-stock-change-position"),
        ("start_position_safe", "atc-stock-start-position-safe"),
        ("stopped_spindle", "atc-stock-spindle-speed-zero"),
    ))
    hal_inputs = OrderedDict((
        ("request", "atc-rotation-request"),
        ("permitted", "atc-rotation-permitted"),
        ("stopped", "atc-rotation-hit"),
        ("match", "atc-target-match"),
        ("guard_fault", "atc-rotation-guard-fault"),
        ("decel", "atc-tool-decel"),
        ("cycle_request", "atc-cycle-request"),
        ("approach_request", "atc-approach-request"),
        ("rotation_request", "atc-rotation-request"),
        ("restore_request", "atc-restore-request"),
        ("base_permitted", "atc-base-permitted"),
        ("machine_enabled", "machine-is-enabled"),
        ("interpreter_idle", "cycle-idle"),
        ("manual_stop", "cycle-stop-pressed"),
        ("pump_request", "atc-pump-request"),
        ("program_coolant", "coolant-flood"),
        ("pump_button", "hmi-button-8-pressed"),
        ("stopped_spindle", "atc-stock-spindle-speed-zero"),
        ("orient_feedback", "spindle-accurate-stop-in-place"),
        ("atc_home", "atc-zero-switch"),
        ("normal_home", "atc-stock-normal-home"),
        ("change_position", "atc-stock-change-position"),
        ("valid_target", "atc-stock-valid-target"),
        ("target_unchanged", "atc-stock-target-unchanged"),
        ("current_matches_cycle_target", "atc-target-match"),
        ("rotation_verified", "atc-rotation-verified"),
        ("rotation_fault", "atc-rotation-fault"),
        ("probe_input", "probe-in"),
        ("tool_change_request", "tool-change-request"),
        ("start_position_safe", "atc-stock-start-position-safe"),
        ("atc_area", "atc-area-switch"),
        ("spindle_on", "spindle-enable"),
    ))
    hal_outputs = OrderedDict((
        ("rotate", "atc-ladder-rotate"),
        ("verified", "atc-rotation-verified"),
        ("fault", "atc-rotation-fault"),
        ("desired_ccw", "atc-stock-want-ccw"),
        ("desired_cw", "atc-stock-want-cw"),
        ("cycle_ready", "atc-cycle-ready"),
        ("cycle_fault", "atc-cycle-fault"),
        ("cycle_finished", "atc-cycle-finished"),
        ("at_normal_home", "atc-at-normal-home"),
        ("at_change_position", "atc-at-change-position"),
        ("oriented", "atc-oriented"),
        ("orient_command", "spindle-orient"),
        ("rotation_permitted", "atc-rotation-permitted"),
        ("return_permitted", "atc-return-permitted"),
        ("probe_selected", "atc-probe-selected"),
        ("selected_probe", "atc-selected-probe"),
        ("coolant_output", "coolant-pump-on"),
        ("pump_button_permitted", "atc-pump-button"),
        ("program_stop", "atc-program-stop"),
        ("tool_change_ack", "tool-change-confirmed"),
    ))
    signals = OrderedDict()
    signals.update(inputs)
    signals.update(outputs)
    signals.update(s32_inputs)
    signals.update(s32_outputs)
    signals.update(words)
    signals.update(retained)
    return {
        "inputs": inputs,
        "outputs": outputs,
        "s32_inputs": s32_inputs,
        "s32_outputs": s32_outputs,
        "words": words,
        "retained": retained,
        "timers": timers,
        "hal_inputs": hal_inputs,
        "hal_outputs": hal_outputs,
        "hal_s32_inputs": OrderedDict((
            ("decoded_position", "atc-current-position"),
            ("frozen_cycle_target", "atc-stock-cycle-target"),
        )),
        "stock_numeric_signals": OrderedDict((
            ("requested_target", "atc-target-position"),
            ("decoded_position", "atc-current-position"),
            ("frozen_cycle_target", "atc-stock-cycle-target"),
        )),
        "aliases": aliases,
        "stock_adapter_signals": stock_adapter_signals,
        "signals": signals,
        "required_sizes": {
            "physical_inputs": 32,
            "physical_outputs": 20,
            "retained_bits": 9,
            "s32_inputs": 2,
            "s32_outputs": 0,
            "words": 1,
            "iec_timers": 2,
        },
        "notes": {
            "target": "Stock HAL freezes the exact target at P0 and supplies it as %IW1; this ladder never casts the raw float.",
            "position": "Stock HAL supplies the decoded current pocket as %IW0, with zero meaning invalid.",
            "direction": "On the rising P2 edge, %W0 receives (target-current+10)%10. Delta 1..5 selects CCW; delta 6..9 selects CW; delta 0 selects neither. B8 validates both integer inputs and remains latched until P2 falls. A same-position start faults immediately when decel is absent.",
            "arithmetic": "Integer compare cells use 20-0-0/N and assignment cells use 60-0-0/N; arithmetic_expressions.csv records the serialized expressions.",
            "execution": "This module only generates ClassicLadder text; it never loads HAL or writes hardware outputs.",
        },
    }


# Public, immutable-by-convention wiring contract.  ``build`` returns a deep
# copy so callers may annotate it without changing the module-level contract.
CONTRACT = _make_contract()


def contract() -> dict[str, object]:
    """Return a copy of the complete ClassicLadder wiring contract."""
    return deepcopy(CONTRACT)


def _address_for(contract_map: Mapping[str, object], group: str, name: str,
                 inverted: bool = False) -> str:
    address = contract_map[group][name]
    return f"!{address}" if inverted else address


def _append(
    rungs: list[dict[str, object]],
    label: str,
    contacts: Iterable[str],
    output: str,
    *,
    operation: str = "coil",
    condition: Iterable[str] | None = None,
) -> None:
    rungs.append(rung(label, contacts, output, operation=operation,
                      condition=condition))


def _build_rotation(rungs: list[dict[str, object]], c: Mapping[str, object]) -> None:
    """Build the established six-input carousel sequence."""
    I = lambda name, inv=False: _address_for(c, "inputs", name, inv)
    Q = lambda name, inv=False: _address_for(c, "outputs", name, inv)
    B = lambda name, inv=False: _address_for(c, "retained", name, inv)
    TM = lambda name, inv=False: _address_for(c, "timers", name, inv)

    _append(rungs, "reset rotation fault when request is low", [I("request", True)],
            B("latched_fault"), operation="reset")
    _append(rungs, "reset rotation completion when request is low", [I("request", True)],
            B("latched_completion"), operation="reset")
    _append(rungs, "rotation permission loss latches fault",
            [I("request"), I("permitted", True)], B("latched_fault"), operation="set")
    _append(rungs, "realtime rotation guard fault latches fault",
            [I("request"), I("guard_fault")], B("latched_fault"), operation="set")
    rungs.append(_timer_rung(
        "ten second overall rotation deadline",
        [I("request"), B("latched_completion", True), B("latched_fault", True)],
        TM("overall_timeout"),
        condition=["request", "!latched_completion", "!latched_fault"],
    ))
    _append(rungs, "rotation timeout latches fault",
            [I("request"), TM("overall_timeout")], B("latched_fault"), operation="set")
    rungs.append(_timer_rung(
        "0.3 second settling interval after guard stop",
        [I("request"), I("stopped"), B("latched_fault", True)],
        TM("settling"),
        condition=["request", "stopped", "!latched_fault"],
    ))
    _append(rungs, "settled target mismatch latches fault",
            [I("request"), TM("settling"), I("match", True)],
            B("latched_fault"), operation="set")
    _append(rungs, "settled decel loss latches fault",
            [I("request"), TM("settling"), I("decel", True)],
            B("latched_fault"), operation="set")
    _append(rungs, "settled target and decel latch completion",
            [I("request"), I("permitted"), TM("settling"), I("match"), I("decel"),
             B("latched_fault", True)], B("latched_completion"), operation="set",
            condition=["request", "permitted", "settling", "match", "decel",
                       "!latched_fault"])
    _append(rungs, "ladder authorizes motion until guard stop",
            [I("request"), I("permitted"), I("stopped", True),
             B("latched_fault", True), B("latched_completion", True),
             TM("overall_timeout", True)], Q("rotate"),
            condition=["request", "permitted", "!stopped", "!latched_fault",
                       "!latched_completion", "!overall_timeout"])
    _append(rungs, "rotation verified output",
            [I("request"), I("permitted"), B("latched_completion"),
             B("latched_fault", True), I("match"), I("decel")], Q("verified"),
            condition=["request", "permitted", "latched_completion", "!latched_fault",
                       "match", "decel"])
    _append(rungs, "rotation fault output",
            [I("request"), B("latched_fault")], Q("fault"),
            condition=["request", "latched_fault"])


def direction_delta(current_position: int, target_position: int) -> int:
    """Return the wrapped CCW distance for a ten-pocket carousel.

    Pocket numbers increase in the CCW direction.  A result of five is kept
    as CCW, which makes the five-pocket tie deterministic.  Zero is returned
    for an invalid input so the ladder's separate validity latch can suppress
    both direction outputs.
    """
    if not all(isinstance(value, int) and not isinstance(value, bool)
               and 1 <= value <= 10
               for value in (current_position, target_position)):
        return 0
    return (target_position - current_position) % 10


def _build_direction(
    rungs: list[dict[str, object]],
    c: Mapping[str, object],
    expressions: OrderedDict[int, str],
) -> None:
    """Latch a shortest-path direction at the rising P2 request edge.

    The compare/operate cells are deliberately kept as separate serialized
    arithmetic expressions.  This gives ClassicLadder a numeric authority
    that is stable while P2 remains high even if the live HAL integers change.
    The physical guard still owns the hard direction gates and can suppress
    these desired outputs immediately on a hit, fault, or permission loss.
    """
    I = lambda name, inv=False: _address_for(c, "inputs", name, inv)
    Q = lambda name, inv=False: _address_for(c, "outputs", name, inv)
    B = lambda name, inv=False: _address_for(c, "retained", name, inv)
    R = lambda inv=False: _address_for(c, "inputs", "rotation_request", inv)
    IW = lambda name: c["s32_inputs"][name]
    W = lambda name: c["words"][name]

    # CSV expressions use ClassicLadder's serialized variable references:
    # 270 is %IW, 200 is %W.  The rung metadata retains the readable form.
    expressions.update(OrderedDict((
        (0, "@200/0@:=0"),
        (1, "@200/0@:=(@270/1@-@270/0@+10)%10"),
        # The installed parser accepts one comparison cleanly.  Adapter values
        # are restricted to 0..10, so a positive product validates both.
        (2, "@270/0@*@270/1@>0"),
        # These products are positive only for deltas 1..5 and 6..9.
        (3, "@200/0@*(6-@200/0@)>0"),
        (4, "(@200/0@-5)*(10-@200/0@)>0"),
        (5, "@200/0@=0"),
    )))

    rungs.append(operate_rung(
        "reset latched direction distance when P2 is low",
        [R(True)], 0,
        arithmetic=f"{W('direction_delta')}=0",
    ))
    _append(rungs, "reset numeric direction validity when P2 is low",
            [R(True)], B("direction_valid"), operation="reset")
    rungs.append(operate_rung(
        "latch wrapped shortest direction on rising P2",
        [f"^{R()}"], 1,
        arithmetic=(f"{W('direction_delta')}="
                    f"({IW('frozen_cycle_target')}-{IW('decoded_position')}+10)%10"),
    ))
    rungs.append(compare_rung(
        "accept valid numeric authority on rising P2",
        [f"^{R()}"], 2, B("direction_valid"), operation="set",
        arithmetic=(f"{IW('decoded_position')}>=1&{IW('decoded_position')}<=10&"
                    f"{IW('frozen_cycle_target')}>=1&{IW('frozen_cycle_target')}<=10"),
    ))
    _append(rungs, "invalid numeric authority on rising P2 latches rotation fault",
            [f"^{R()}", B("direction_valid", True)],
            B("latched_fault"), operation="set",
            condition=["^rotation_request", "!direction_valid"])
    rungs.append(compare_rung(
        "same-position start without decel latches rotation fault",
        [f"^{R()}", I("decel", True)], 5, B("latched_fault"), operation="set",
        arithmetic=f"{W('direction_delta')}=0",
    ))
    rungs.append(compare_rung(
        "latched CCW direction request",
        [R(), B("direction_valid"), B("latched_fault", True)], 3,
        Q("desired_ccw"),
        arithmetic=f"{W('direction_delta')}>0&{W('direction_delta')}<=5",
    ))
    rungs.append(compare_rung(
        "latched CW direction request",
        [R(), B("direction_valid"), B("latched_fault", True)], 4,
        Q("desired_cw"),
        arithmetic=f"{W('direction_delta')}>5&{W('direction_delta')}<=9",
    ))


def _build_cycle(rungs: list[dict[str, object]], c: Mapping[str, object]) -> None:
    """Build cycle state, safety faults, and public output rungs."""
    I = lambda name, inv=False: _address_for(c, "inputs", name, inv)
    Q = lambda name, inv=False: _address_for(c, "outputs", name, inv)
    B = lambda name, inv=False: _address_for(c, "retained", name, inv)

    active = [I("cycle_request"), B("fault", True), I("base_permitted"),
              I("interpreter_idle", True)]

    # The C backend faults an aborted incomplete cycle, then resets that fault
    # only after P0 is low and the machine is disabled.  Rung order preserves
    # that reset priority when both conditions occur in one scan.
    _append(rungs, "aborted incomplete cycle latches fault",
            [I("cycle_request", True), B("prior_cycle"), B("completed_cycle", True)],
            B("fault"), operation="set")
    _append(rungs, "falling cycle request clears completed rotation",
            [I("cycle_request", True)], B("completed_rotation"), operation="reset")
    _append(rungs, "falling cycle request clears completed cycle",
            [I("cycle_request", True)], B("completed_cycle"), operation="reset")
    _append(rungs, "disabled idle state clears cycle fault",
            [I("cycle_request", True), I("machine_enabled", True)],
            B("fault"), operation="reset")
    _append(rungs, "rising cycle request marks one scan cycle start",
            [I("cycle_request"), B("prior_cycle", True)], B("cycle_start"),
            operation="set")
    _append(rungs, "held cycle request clears cycle start marker",
            [I("cycle_request"), B("prior_cycle")], B("cycle_start"),
            operation="reset")
    _append(rungs, "falling cycle request clears cycle start marker",
            [I("cycle_request", True)], B("cycle_start"), operation="reset")

    # Save the boolean pump state only at the request edge.  M7/program coolant
    # is intentionally a separate input and is included in the same snapshot.
    _append(rungs, "cycle start saves manual pump request",
            [B("cycle_start"), I("pump_request")], B("saved_pump"), operation="set")
    _append(rungs, "cycle start saves program coolant request",
            [B("cycle_start"), I("program_coolant")], B("saved_pump"), operation="set")
    _append(rungs, "cycle start clears saved pump when both requests are off",
            [B("cycle_start"), I("pump_request", True), I("program_coolant", True)],
            B("saved_pump"), operation="reset")

    for label, contacts, condition in (
        ("cycle start without base permission", [B("cycle_start"), I("base_permitted", True)],
         ["cycle_start", "!base_permitted"]),
        ("cycle start with invalid target", [B("cycle_start"), I("valid_target", True)],
         ["cycle_start", "!valid_target"]),
        ("cycle start outside normal Z position", [B("cycle_start"), I("start_position_safe", True)],
         ["cycle_start", "!start_position_safe"]),
        ("cycle start already in ATC area", [B("cycle_start"), I("atc_area")],
         ["cycle_start", "atc_area"]),
        ("cycle start already at ATC home", [B("cycle_start"), I("atc_home")],
         ["cycle_start", "atc_home"]),
    ):
        _append(rungs, label, contacts, B("fault"), operation="set", condition=condition)

    for label, contacts, condition in (
        ("base permission lost during cycle", [I("cycle_request"), I("base_permitted", True)],
         ["cycle_request", "!base_permitted"]),
        ("interpreter left idle state", [I("cycle_request"), I("interpreter_idle")],
         ["cycle_request", "interpreter_idle"]),
        ("manual stop asserted during cycle", [I("cycle_request"), I("manual_stop")],
         ["cycle_request", "manual_stop"]),
        ("target became invalid during cycle", [I("cycle_request"), I("valid_target", True)],
         ["cycle_request", "!valid_target"]),
        ("requested target changed during cycle", [I("cycle_request"), I("target_unchanged", True)],
         ["cycle_request", "!target_unchanged"]),
        ("rotation backend fault during cycle", [I("cycle_request"), I("rotation_fault")],
         ["cycle_request", "rotation_fault"]),
    ):
        _append(rungs, label, contacts, B("fault"), operation="set", condition=condition)

    # Provisional orientation is written before the orientation-loss checks so
    # those checks see the current scan's state.  It is recomputed after all
    # fault latches, matching the module backend's second active calculation.
    _append(rungs, "provisional spindle orient command",
            active + [I("stopped_spindle"), I("spindle_on", True)], Q("orient_command"),
            condition=["active", "stopped_spindle", "!spindle_on"])
    _append(rungs, "provisional oriented feedback",
            [Q("orient_command"), I("orient_feedback")], Q("oriented"),
            condition=["orient_command", "orient_feedback"])
    for phase in ("approach_request", "rotation_request", "restore_request"):
        _append(rungs, f"orientation loss during {phase} faults",
                [I("cycle_request"), I(phase), Q("oriented", True)], B("fault"),
                operation="set", condition=["cycle_request", phase, "!oriented"])

    _append(rungs, "verified rotation latches completed rotation",
            active + [I("rotation_request"), I("rotation_verified"), Q("oriented"),
                      I("change_position")], B("completed_rotation"), operation="set",
            condition=["active", "rotation_request", "rotation_verified", "oriented",
                       "change_position"])
    _append(rungs, "post-rotation target mismatch faults",
            [I("cycle_request"), B("completed_rotation"), I("rotation_request", True),
             I("current_matches_cycle_target", True)], B("fault"), operation="set",
            condition=["cycle_request", "completed_rotation", "!rotation_request",
                       "!current_matches_cycle_target"])

    # Store the previous request after the edge-sensitive rungs above.
    _append(rungs, "update prior cycle state high", [I("cycle_request")],
            B("prior_cycle"), operation="set")
    _append(rungs, "update prior cycle state low", [I("cycle_request", True)],
            B("prior_cycle"), operation="reset")

    _append(rungs, "final spindle orient command",
            [I("cycle_request"), B("fault", True), I("base_permitted"),
             I("interpreter_idle", True), I("stopped_spindle"), I("spindle_on", True)],
            Q("orient_command"), condition=["active", "stopped_spindle", "!spindle_on"])
    _append(rungs, "final oriented feedback",
            [Q("orient_command"), I("orient_feedback")], Q("oriented"),
            condition=["orient_command", "orient_feedback"])

    # Public feedback and barriers.
    _append(rungs, "cycle fault output follows retained fault", [B("fault")], Q("cycle_fault"),
            condition=["fault"])
    _append(rungs, "cycle ready requires permission and no request or fault",
            [I("base_permitted"), I("cycle_request", True), B("fault", True)], Q("cycle_ready"),
            condition=["base_permitted", "!cycle_request", "!fault"])
    _append(rungs, "normal home feedback", [I("normal_home")], Q("at_normal_home"),
            condition=["normal_home"])
    _append(rungs, "ATC change position feedback", [I("change_position")], Q("at_change_position"),
            condition=["change_position"])
    _append(rungs, "rotation permission requires oriented change position",
            active + [Q("oriented"), I("change_position"), I("approach_request", True)],
            Q("rotation_permitted"),
            condition=["active", "oriented", "change_position", "!approach_request"])
    _append(rungs, "return permission requires verified rotation",
            active + [Q("oriented"), B("completed_rotation"), I("rotation_request", True)],
            Q("return_permitted"),
            condition=["active", "oriented", "completed_rotation", "!rotation_request"])
    _append(rungs, "ATC probe selection requires oriented approach",
            active + [I("approach_request"), Q("oriented"), I("rotation_request", True)],
            Q("probe_selected"),
            condition=["active", "approach_request", "oriented", "!rotation_request"])

    _append(rungs, "selected probe defaults low", [], Q("selected_probe"), operation="reset",
            condition=["default"])
    _append(rungs, "selected probe uses ATC home switch",
            [Q("probe_selected"), I("atc_home")], Q("selected_probe"),
            operation="set", condition=["probe_selected", "atc_home"])
    _append(rungs, "selected probe uses ordinary probe outside approach",
            [Q("probe_selected", True), I("probe_input")], Q("selected_probe"),
            operation="set", condition=["!probe_selected", "probe_input"])

    _append(rungs, "cycle finished requires verified return and normal home",
            [Q("return_permitted"), I("restore_request"), I("normal_home"), I("atc_area", True)],
            Q("cycle_finished"),
            condition=["return_permitted", "restore_request", "normal_home", "!atc_area"])
    _append(rungs, "completed cycle latches after cycle finished",
            [Q("cycle_finished")], B("completed_cycle"), operation="set",
            condition=["cycle_finished"])
    _append(rungs, "tool change acknowledgement follows cycle completion",
            [Q("cycle_finished"), I("tool_change_request")], Q("tool_change_ack"),
            condition=["cycle_finished", "tool_change_request"])

    # Coolant and stop outputs are reset before their conditional set rungs.
    _append(rungs, "coolant output defaults low", [], Q("coolant_output"), operation="reset",
            condition=["default"])
    _append(rungs, "coolant restores saved request after verified return",
            [B("fault", True), I("cycle_request"), Q("return_permitted"),
             I("restore_request"), B("saved_pump")], Q("coolant_output"), operation="set",
            condition=["!fault", "cycle_request", "return_permitted", "restore_request",
                       "saved_pump"])
    _append(rungs, "idle coolant follows manual pump request",
            [B("fault", True), I("cycle_request", True), I("pump_request")],
            Q("coolant_output"), operation="set",
            condition=["!fault", "!cycle_request", "pump_request"])
    _append(rungs, "idle coolant follows program coolant request",
            [B("fault", True), I("cycle_request", True), I("program_coolant")],
            Q("coolant_output"), operation="set",
            condition=["!fault", "!cycle_request", "program_coolant"])

    _append(rungs, "pump button permit is idle and fault free",
            [I("cycle_request", True), B("fault", True), I("pump_button")],
            Q("pump_button_permitted"),
            condition=["!cycle_request", "!fault", "pump_button"])
    _append(rungs, "program stop output defaults low", [], Q("program_stop"), operation="reset",
            condition=["default"])
    _append(rungs, "manual stop drives program stop", [I("manual_stop")], Q("program_stop"),
            operation="set", condition=["manual_stop"])
    _append(rungs, "cycle fault drives program stop", [B("fault")], Q("program_stop"),
            operation="set", condition=["fault"])


def _symbols(c: Mapping[str, object]) -> OrderedDict[str, str]:
    symbols: OrderedDict[str, str] = OrderedDict()
    labels = {
        "request": "rotation request", "permitted": "rotation permitted",
        "stopped": "rotation hit latch", "match": "target match",
        "guard_fault": "rotation guard fault", "decel": "tool decel",
        "rotate": "ladder rotate authorization", "verified": "rotation verified",
        "fault": "rotation fault", "latched_fault": "rotation fault latch",
        "latched_completion": "rotation completion latch",
    }
    for group in ("inputs", "outputs", "retained", "s32_inputs", "s32_outputs", "words"):
        for name, address in c[group].items():
            symbols[address] = labels.get(name, name.replace("_", " "))
    for name, address in c["timers"].items():
        symbols[address] = name.replace("_", " ")
    return symbols


def _symbols_csv(symbols: Mapping[str, str]) -> str:
    return "#VER=1.0\n" + "".join(
        f"{address},{label},\n" for address, label in symbols.items())


def _files(
    rungs: list[dict[str, object]],
    symbols: Mapping[str, str],
    expressions: Mapping[int, str],
) -> dict[str, str]:
    last = len(rungs) - 1
    files: OrderedDict[str, str] = OrderedDict()
    files["sections.csv"] = (
        "#VER=1.0\n#NAME000=ATC_STOCK\n"
        f"000,0,-1,0,{last},0\n")
    # IEC base 1 is seconds and base 2 is 100 ms on the installed runtime.
    files["timers_iec.csv"] = "1,10,0\n2,3,0\n" + "1,0,0\n" * 8
    files["timers.csv"] = "1,0\n" * 10
    files["monostables.csv"] = "1,0\n" * 10
    files["counters.csv"] = "0\n" * 10
    files["arithmetic_expressions.csv"] = (
        "#VER=2.0\n" + "".join(
            f"{index:04d},{expression}\n"
            for index, expression in expressions.items()))
    files["symbols.csv"] = _symbols_csv(symbols)
    files["ioconf.csv"] = "#VER=1.0\n"
    files["modbusioconf.csv"] = "#VER=1.0\n"
    files["sequential.csv"] = "#VER=1.0\n"
    files["general.txt"] = (
        "PERIODIC_REFRESH=50\n"
        f"SIZE_NBR_RUNGS={max(100, len(rungs))}\n"
        "SIZE_NBR_BITS=50\nSIZE_NBR_WORDS=20\nSIZE_NBR_TIMERS=10\n"
        "SIZE_NBR_MONOSTABLES=10\nSIZE_NBR_COUNTERS=10\n"
        "SIZE_NBR_TIMERS_IEC=10\nSIZE_NBR_PHYS_INPUTS=32\n"
        "SIZE_NBR_PHYS_OUTPUTS=20\nSIZE_NBR_ARITHM_EXPR=100\n"
        "SIZE_NBR_SECTIONS=10\nSIZE_NBR_SYMBOLS=100\n")
    for index, item in enumerate(rungs):
        grid = item["grid"]
        files[f"rung_{index}.csv"] = (
            f"#VER=2.0\n#LABEL=ATC_STOCK_{index:03d}\n"
            f"#COMMENT={item['comment']}\n#PREVRUNG={max(0, index - 1)}\n"
            f"#NEXTRUNG={min(last, index + 1)}\n"
            + "\n".join(" , ".join(str(cell) for cell in row) for row in grid)
            + "\n")
    return files


def build() -> dict[str, object]:
    """Build rungs, files, and the wiring contract without side effects."""
    c = contract()
    rungs: list[dict[str, object]] = []
    expressions: OrderedDict[int, str] = OrderedDict()
    _build_rotation(rungs, c)
    _build_direction(rungs, c, expressions)
    _build_cycle(rungs, c)
    symbols = _symbols(c)
    files = _files(rungs, symbols, expressions)
    symbols_by_name: OrderedDict[str, str] = OrderedDict()
    for group in (
        "inputs", "outputs", "s32_inputs", "s32_outputs", "words",
        "retained", "timers",
    ):
        symbols_by_name.update(c[group])
    return {
        "rungs": rungs,
        "rung_grids": [item["grid"] for item in rungs],
        "symbols": symbols,
        "symbol_table": symbols,
        "symbols_by_name": symbols_by_name,
        "contract": c,
        "contracts": {"rotation": _rotation_contract(), "cycle": _cycle_contract()},
        "arithmetic_expressions": expressions,
        "files": files,
    }


def generate() -> str:
    """Return a standalone ClassicLadder file bundle as text."""
    files = build()["files"]
    return "_FILES_CLASSICLADDER\n" + "".join(
        f"_FILE-{name}\n{body}_/FILE-{name}\n"
        for name, body in files.items()) + "_/FILES_CLASSICLADDER\n"


if __name__ == "__main__":
    print(generate(), end="")
