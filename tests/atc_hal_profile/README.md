# Hardware-free ATC HAL profile harness

This fixture checks that `atc/startup.hal` and its sourced rotation interface
can load against the expected base pin names, signal types, `unlinkp` repairs,
and function scheduling commands. It uses the real production ATC components and a
mock component whose instances are named `motion`, `joint.2`, `hmi-pump`,
`halui.program`, `iocontrol.0`, `hm2_7i76e.0`, and `classicladder.0`.

Nothing here opens Mesa hardware or commands motion, spindle, coolant, air,
tool clamping, or the changer. The `classicladder` executable in `mock-bin`
exits immediately; its pins and `refresh` function come from the mock HAL
component.

Build the production modules in the project build directory and the test-only
mock in `/tmp`:

```sh
python3 atc/build_components.py --dev-root /tmp/tc225-atc-dev \
  --output atc/build
python3 tests/atc_hal_profile/build_mock.py \
  --dev-root /tmp/tc225-atc-dev \
  --output /tmp/tc225-atc-hal-profile-modules
```

Then run the profile in a private IPC/filesystem namespace so `rtapi_app`
cannot collide with the live LinuxCNC session. Create a temporary module tree
containing the system modules and the four test modules:

```sh
mkdir -p /tmp/tc225-atc-runtime-modules
cp -a /usr/lib/linuxcnc/modules/. /tmp/tc225-atc-runtime-modules/
cp atc/build/tc225_atc_permissive.so atc/build/tc225_atc_cycle.so \
   atc/build/tc225_atc_rotation.so /tmp/tc225-atc-runtime-modules/
cp /tmp/tc225-atc-hal-profile-modules/tc225_atc_hal_profile_mock.so \
   /tmp/tc225-atc-runtime-modules/
```

Run the isolated profile with that directory overlaid on the normal module
path inside the namespace:

```sh
bwrap --die-with-parent --ro-bind / / \
  --ro-bind /tmp/tc225-atc-runtime-modules /usr/lib/linuxcnc/modules \
  --dev /dev --proc /proc --tmpfs /run --tmpfs /tmp \
  --unshare-ipc --unshare-pid \
  --ro-bind "$PWD/tests/atc_hal_profile/mock-bin/classicladder" \
            /usr/bin/classicladder \
  --chdir "$PWD" \
  env HOME=/tmp PATH="$PWD/tests/atc_hal_profile/mock-bin:$PATH" \
      halrun -i Brother_TC225.ini -f tests/atc_hal_profile/check_profile.hal
```

The final production profile passed with the coolant selector gates after the
ATC cycle function, followed by ATC rotation, ClassicLadder refresh, and the
Mesa write mock. The fixture never loads a Mesa driver or creates physical
output pins.
