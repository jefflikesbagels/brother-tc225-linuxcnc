# ATC ladder example

**Superseded design outline:** active implementation notes and the editable
encoder table are in [atc/README.md](../atc/README.md). In particular, the
HOME_CAROUSEL step below must not be implemented: `atc-zero-switch` senses Z at
the ATC position, not carousel home. The description of `atc-free` as a
brake/clamp release is unverified and must not be used to choose output timing.

This is a reviewable state-machine outline for the Brother TC-225's 10-pocket
carousel. It is deliberately not loaded by `Brother_TC225.hal` and does not
energize any toolchanger output.

The current physical signals available to a future ClassicLadder instance are:

| Ladder point | HAL signal | Function |
| --- | --- | --- |
| Input 0 | `atc-zero-switch` | Z at ATC tool-change position |
| Input 1 | `atc-area-switch` | Z inside ATC area; use to slow motion |
| Inputs 2–5 | `atc-tool-bcd1`, `atc-tool-bcd2`, `atc-tool-bcd4`, `atc-tool-bcd8` | Present tool BCD |
| Input 6 | `atc-tool-decel` | Carousel deceleration sensor |
| Input 7 | `mcc-status` | Confirmed cabinet power |
| Input 8 | `spindle-accurate-stop-in-place` | Spindle orientation complete |
| Input 9 | `spindle-drive-ready` | Spindle drive ready |
| Input 10 | `estop-ext` | External E-stop status |
| Input 11 | `machine-is-enabled` | LinuxCNC machine enable |
| Input 12 | `tool-change-request` | LinuxCNC tool-change request |
| Input 13 | **required** | Carousel fault/timeout reset or permissive |
| Input 14 | **available for future use** | Spare ladder input |
| Output 0 | `atc-rotate-ccw` | Carousel CCW command |
| Output 1 | `atc-free` | Carousel brake/clamp release |
| Output 2 | `atc-rotate-cw` | Carousel CW command |

The BCD inputs must be decoded into the requested tool number. The active level
and bit order must be verified at the machine before using them.

## Suggested states

1. **IDLE** — all carousel outputs off. On `tool-change-request`, latch the
   request and go to `CHECK_PERMISSIVES`.
2. **CHECK_PERMISSIVES** — require machine enabled, MCC status, E-stop healthy,
   spindle drive ready, spindle accurate-stop complete, and Z at the tool-change
   position. Any failed permissive aborts with both rotation outputs off.
3. **HOME_CAROUSEL** — release the carousel with `atc-free`, command one chosen
   direction, and rotate until `atc-zero-switch` is seen. Stop rotation, remove
   `atc-free`, and transition to `MOVE_TO_TOOL_POSITION`.
4. **MOVE_TO_TOOL_POSITION** — the Z move must be performed by the reviewed
   LinuxCNC motion/remap layer. Ladder waits for the Z-at-tool-change input.
5. **SELECT_TOOL** — decode the requested and present BCD values as positions
   1–10. If they match, skip rotation and go to `COMPLETE`. Otherwise compute
   `ccw_steps = (target - current + 10) mod 10` and
   `cw_steps = (current - target + 10) mod 10`. Select the smaller count; on a
   tie, use the configured default CCW direction.
6. **ROTATE_TO_TOOL** — release the carousel and command exactly one direction.
   Keep CW and CCW mutually exclusive. Continue reading BCD while rotating.
7. **DECELERATE** — when `atc-tool-decel` asserts near the target, remove the
   active rotation command and let the carousel stop. Do not use decel alone as
   proof of final position.
8. **VERIFY_TOOL** — wait for the BCD value to equal the requested tool and for
   the carousel zone/settled input to assert. On mismatch or timeout, abort.
9. **COMPLETE** — remove `atc-free`, clear the request latch, and assert the
   LinuxCNC tool-change-complete output only after verification.

Every state needs a timeout and an abort path that drops both rotation outputs.
The CW and CCW outputs must be interlocked in hardware or an independently
reviewed logic path so they cannot be active together. A missing BCD, decel,
zone, zero, or Z-position signal must stop the sequence rather than advance it.

Before converting this outline into `custom.clp`, confirm the two required
inputs, the BCD polarity/bit order, the carousel direction convention, and the
tool-change position sensor. Then review each physical output mapping with the
machine disconnected from pneumatic and motor power.
