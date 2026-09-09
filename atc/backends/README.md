# Selectable ATC backends

The ATC has two startup-selectable implementations behind the same public
`atc-*` HAL signals. The Python M6 remap and motion sequence are shared.
Neither backend places motion or machine sequencing in the QtVCP GUI.

Choose one path in `Brother_TC225.ini` while LinuxCNC is stopped:

```ini
[ATC]
BACKEND = atc/backends/modules.hal
```

Use `atc/backends/modules.hal` for the original three project realtime
components, or `atc/backends/stock.hal` for stock LinuxCNC HAL components
plus `atc/stock/carousel.clp`. Restarting LinuxCNC is required for a selection
change. The startup wrapper sources only the selected file, so both output
writers cannot be loaded together.

## Responsibility split

| Responsibility | Module backend | Stock backend |
| --- | --- | --- |
| Aggregate permission | `tc225_atc_permissive` | stock `logic` gates |
| Target validation and cycle state | `tc225_atc_cycle` | stock adapters and ClassicLadder |
| Encoder lookup | `tc225_atc_rotation` | stock `mux16` generated from `pockets.csv` |
| Shortest direction | `tc225_atc_rotation` | ladder arithmetic, independently checked by HAL windows |
| Target/decel stop latch | `tc225_atc_rotation` | stock `flipflop` and hard gates |
| Rotation timeout and 0.3 s settling | ClassicLadder | ClassicLadder |
| Coolant, probe, orientation, completion | `tc225_atc_cycle` | ClassicLadder |
| Final CW/CCW connection | module guard before Mesa write | stock hard gates before Mesa write |

The stock path freezes the validated target while P0 is high and freezes the
starting carousel position while P2 is high. ClassicLadder computes the same
ten-pocket shortest path: positions increase CCW and a five-pocket tie chooses
CCW. A separate stock-HAL calculation checks the requested ladder direction
before either Mesa direction signal can be true. Target plus decel sets a
HAL-level stop latch; encoder bounce after that point cannot restart rotation.

The stock encoder table is immutable for a running HAL session. Its ten codes
are validated for range and uniqueness when `prepare_profile.py` reads
`pockets.csv`, then emitted as fixed `mux16` settings. The module backend
also revalidates its writable map parameters at each request. This is a known
implementation difference: after changing `pockets.csv`, always regenerate
and review both generated backend artifacts before starting LinuxCNC.

## Generated and editable files

`modules.hal` is hand-maintained. `stock.hal` and
`atc/stock/carousel.clp` are generated; edit these sources instead:

- `atc/stock/numeric.py` — target, encoder, frozen values, and direction adapters
- `atc/stock/permissions.py` — named pre-ladder gates
- `atc/stock/cycle_ladder.py` — readable rung and I/O contract
- `atc/stock/build_hal.py` — stock wiring and servo order
- `atc/prepare_profile.py` — validation and artifact generation

Run the generator with LinuxCNC stopped:

```sh
python3 atc/prepare_profile.py
```

The repository default remains `modules.hal`. The tests use private
namespaces and mock machine pins; they do not load a Mesa driver or command
motion. Measured software stop latency is a test observation, not a mechanical
stopping guarantee.

## Review before a powered comparison

Compare one backend at a time. Before any powered carousel test, review the INI
selection, generated diff, direction convention, current pocket display,
target/decel behavior, and both physical output polarities. Do not switch a
backend in a running HAL session.
