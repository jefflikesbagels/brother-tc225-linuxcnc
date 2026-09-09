# Stock ATC backend tests

These fixtures never load a Mesa driver, LinuxCNC motion controller, spindle,
or physical output pin. Runtime checks use private IPC, PID, network, and
temporary filesystem namespaces.

Offline generator/model checks:

```sh
python3 tests/atc_stock/check_cycle_ladder.py
python3 tests/check_atc_profile.py
```

`run_numeric.py` loads only stock HAL numeric components and checks all raw
codes, exact/nonfinite targets, Z/speed boundaries, the frozen target, and the
independent direction authority for all 100 pocket pairs:

```sh
python3 tests/atc_stock/run_numeric.py
```

`direction_profile.hal` loads the installed ClassicLadder runtime without
the rest of the machine. It checks all 100 direction pairs, CCW ties,
same-pocket behavior, invalid numeric input, permission loss, settling faults,
and verification.

`runtime_profile.hal` sources `atc/startup.hal` using
`stock-selector.ini`, loads mock machine pins, and checks a successful cycle,
target/decel hard stop and bounce latch, coolant restore, tool-change
acknowledgment, target-change output inhibition, and fault reset. The fixture
uses a 1.5 ms servo period and reports the observed upper-bound stop latency.
Run both real-ClassicLadder profiles, including the explicit selector INI, with:

```sh
sh tests/atc_stock/run_profiles.sh
```

The mock realtime component is built by:

```sh
python3 tests/atc_hal_profile/build_mock.py \
  --dev-root /tmp/tc225-atc-dev \
  --output /tmp/tc225-atc-hal-profile-modules
```

See `tests/atc_hal_profile/README.md` for the private module-overlay pattern
used to run the profile fixtures. These tests support code review; they do not
establish electrical polarity, mechanical stopping distance, or powered-machine
safety.
