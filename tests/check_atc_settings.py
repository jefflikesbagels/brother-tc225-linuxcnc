"""Offline configuration validation, with synthetic coordinates only."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'atc'))
from settings import Settings, SettingsError


def rejects(callback):
    try:
        callback()
    except SettingsError:
        return
    raise AssertionError('Invalid ATC settings accepted')


production = Settings.load(ROOT / 'atc/settings.ini')
assert production.z_atc_switch == production.z_search_end == production.z_safe_max == 50
assert production.z_atc_feed == 60
rejects(lambda: production.validate_motion_envelope(minimum=-250, maximum=0, maximum_velocity=25))
# Synthetic fixture values are not commissioning recommendations.
fixture = '''[ATC]
Z_HOME=0
Z_ATC_SWITCH=10
Z_SEARCH_END=12
Z_SAFE_MAX=15
Z_ATC_FEED=60
INCREASING_DIRECTION=CW
TIE_DIRECTION=CCW
XY_COORDINATES=WORK
FREE_SEQUENCE_REVIEWED=true
'''
with TemporaryDirectory(prefix='tc225-atc-settings-') as directory:
    path = Path(directory) / 'settings.ini'
    path.write_text(fixture)
    settings = Settings.load(path)
    settings.validate_motion_envelope(minimum=-250, maximum=15, maximum_velocity=25)
    # Current live Z maximum is zero: reject instead of silently extending it.
    rejects(lambda: settings.validate_motion_envelope(minimum=-250, maximum=0, maximum_velocity=25))
    rejects(lambda: settings.validate_motion_envelope(minimum=-250, maximum=16, maximum_velocity=25))
    rejects(lambda: settings.validate_motion_envelope(minimum=-250, maximum=15, maximum_velocity=0.5))
    for key, value in [('Z_ATC_FEED', '0'), ('Z_ATC_FEED', '-1'),
                       ('Z_ATC_FEED', 'nan'), ('Z_ATC_FEED', 'inf'),
                       ('Z_SEARCH_END', '9'), ('Z_SEARCH_END', '16'),
                       ('Z_ATC_SWITCH', '0'), ('Z_SAFE_MAX', '11'),
                       ('Z_HOME', ''), ('INCREASING_DIRECTION', ''),
                       ('XY_COORDINATES', 'relative'), ('FREE_SEQUENCE_REVIEWED', 'false')]:
        changed = '\n'.join(f'{key}={value}' if line.startswith(key+'=') else line
                            for line in fixture.splitlines())
        path.write_text(changed)
        rejects(lambda: Settings.load(path))
print('PASS: incomplete settings, invalid feed, travel bounds, and unreviewed FREE rejected')
