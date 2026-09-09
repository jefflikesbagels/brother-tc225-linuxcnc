#!/bin/sh
set -eu

TEST_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
RUNTIME_MODULES=${ATC_RUNTIME_MODULES:-/tmp/tc225-atc-runtime-modules}

if [ ! -f "$RUNTIME_MODULES/tc225_atc_hal_profile_mock.so" ]; then
    echo "missing $RUNTIME_MODULES/tc225_atc_hal_profile_mock.so" >&2
    echo "build the mock and module overlay as documented in tests/atc_hal_profile/README.md" >&2
    exit 2
fi

bwrap --die-with-parent --ro-bind / / \
  --dev /dev --proc /proc --tmpfs /run --tmpfs /tmp \
  --unshare-ipc --unshare-pid --unshare-net --chdir "$TEST_ROOT" \
  env HOME=/tmp PYTHONDONTWRITEBYTECODE=1 \
  halrun -f tests/atc_stock/direction_profile.hal

bwrap --die-with-parent --ro-bind / / \
  --ro-bind "$RUNTIME_MODULES" /usr/lib/linuxcnc/modules \
  --dev /dev --proc /proc --tmpfs /run --tmpfs /tmp \
  --unshare-ipc --unshare-pid --unshare-net --chdir "$TEST_ROOT" \
  env HOME=/tmp PYTHONDONTWRITEBYTECODE=1 \
  halrun -i tests/atc_stock/stock-selector.ini \
  -f tests/atc_stock/runtime_profile.hal
