#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
MODULES=${ATC_PROFILE_MODULES:-/tmp/tc225-atc-hal-profile-modules}
export PATH="$ROOT/tests/atc_hal_profile/mock-bin:$PATH"
export HAL_RTMOD_DIR="$MODULES"

if [ ! -f "$MODULES/tc225_atc_permissive.so" ]; then
    echo "missing $MODULES/*.so; compile with atc/build_components.py first" >&2
    exit 2
fi

cd "$ROOT"
exec halrun -i Brother_TC225.ini -f tests/atc_hal_profile/check_profile.hal
