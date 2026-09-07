"""Pair native geometry/wear records without issuing LinuxCNC commands."""
from tool_offsets import MAX_TOOLS, validate_row, validate_unique

WEAR_BASE = 10000


def paired_rows(native):
    geometry, wear = {}, {}
    for record in native:
        number = int(record['T'])
        if number >= 2 * WEAR_BASE:
            raise ValueError(f'T{number}: this editor supports geometry T0–9999 and wear T10000–19999')
        target = geometry if number < WEAR_BASE else wear
        target[number % WEAR_BASE] = dict(record)
    orphans = set(wear) - set(geometry)
    if orphans:
        number = min(orphans)
        raise ValueError(f'Wear T{number + WEAR_BASE} has no geometry T{number}; correct the source table before editing')
    return [dict(record, _wear=wear.get(number, {})) for number, record in geometry.items()]


def native_rows(pairs):
    if len(pairs) * 2 > MAX_TOOLS:
        raise ValueError(f'Geometry and wear pairs allow at most {MAX_TOOLS // 2} tools')
    records = []
    for pair in pairs:
        geometry = dict(pair)
        wear = dict(geometry.pop('_wear', {}))
        number = geometry.get('T', '')
        if not number.isdigit() or not 0 <= int(number) < WEAR_BASE:
            raise ValueError('Tool (T) must be an integer from 0 to 9999; wear uses T + 10000')
        wear['T'] = str(int(number) + WEAR_BASE)
        wear.setdefault('description', f'Wear for T{int(number)}')
        wear.setdefault('Z', '0')
        wear.setdefault('D', '0')
        records.extend((geometry, wear))
    # Retain every existing native pocket assignment. New geometry/wear records
    # receive distinct unused table slots, never a pocket number of 10000+.
    used = {int(row['P']) for row in records if row.get('P', '').isdigit()}
    free = iter(number for number in range(1, MAX_TOOLS + 1) if number not in used)
    for record in records:
        if not record.get('P'):
            record['P'] = str(next(free))
        validate_row(record)
    validate_unique(records)
    return records
