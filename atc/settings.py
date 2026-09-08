"""Read production ATC configuration; never changes INI limits or hardware pins."""
from configparser import ConfigParser, Error as ConfigError
from dataclasses import dataclass
import math


class SettingsError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    z_home: float
    z_atc_switch: float
    z_search_end: float
    z_safe_max: float
    z_atc_feed: float
    increasing_direction: str
    tie_direction: str
    xy_coordinates: str

    @classmethod
    def load(cls, filename):
        parser = ConfigParser(interpolation=None)
        try:
            with open(filename, encoding='utf-8') as stream:
                parser.read_file(stream)
            section = parser['ATC']
            numbers = {}
            for key in ('Z_HOME', 'Z_ATC_SWITCH', 'Z_SEARCH_END', 'Z_SAFE_MAX', 'Z_ATC_FEED'):
                value = section.get(key, '').strip()
                if not value:
                    raise SettingsError(f'{key} requires a confirmed value')
                try:
                    numbers[key.lower()] = float(value)
                except ValueError as error:
                    raise SettingsError(f'{key} must be a finite number') from error
                if not math.isfinite(numbers[key.lower()]):
                    raise SettingsError(f'{key} must be a finite number')
            choices = {}
            for key, allowed in (
                    ('INCREASING_DIRECTION', ('cw', 'ccw')),
                    ('TIE_DIRECTION', ('cw', 'ccw')),
                    ('XY_COORDINATES', ('work', 'machine'))):
                value = section.get(key, '').strip().lower()
                if value not in allowed:
                    raise SettingsError(f'{key} must be one of: {", ".join(allowed)}')
                choices[key.lower()] = value
            if not section.getboolean('FREE_SEQUENCE_REVIEWED', fallback=False):
                raise SettingsError('ATC FREE output behavior still requires review')
        except (ConfigError, KeyError, ValueError) as error:
            if isinstance(error, SettingsError):
                raise
            raise SettingsError(f'Invalid ATC settings: {error}') from error
        result = cls(**numbers, **choices)
        if not result.z_home < result.z_atc_switch <= result.z_search_end <= result.z_safe_max:
            raise SettingsError('Require Z_HOME < Z_ATC_SWITCH <= Z_SEARCH_END <= Z_SAFE_MAX')
        if result.z_atc_feed <= 0:
            raise SettingsError('Z_ATC_FEED must be positive')
        return result

    def validate_motion_envelope(self, *, minimum, maximum, maximum_velocity):
        """Reject incompatible configured motion limits; never override them.

        Call with the actual axis AND joint envelopes before requesting motion.
        This only checks configuration consistency, not physical stopping room.
        """
        if any(not math.isfinite(value) for value in (minimum, maximum, maximum_velocity)):
            raise SettingsError('Motion envelope values must be finite')
        if not minimum <= self.z_home < self.z_search_end <= maximum <= self.z_safe_max:
            raise SettingsError('Configured Z motion limits are incompatible with ATC travel')
        if maximum_velocity <= 0 or self.z_atc_feed / 60 > maximum_velocity:
            raise SettingsError('ATC feed exceeds configured Z velocity limit')
