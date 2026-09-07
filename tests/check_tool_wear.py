"""Pure native-record conversion checks; never opens LinuxCNC or machine files."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'qtvcp/screens/brother_tc225'))
sys.path.insert(0, str(ROOT / 'qtvcp/screens/brother_tc225'))
from tool_offsets import parse_table, serialize_table
from tool_wear import paired_rows, native_rows

base = parse_table('T1 P1 Z42 D6 ;end mill\nT10001 P2 Z-0.02 D0.01 ;wear\n')
assert native_rows(paired_rows(base)) == base
plain = parse_table('T1 P1 Z42 D6 ;end mill\nT2 P4 Z10 D3 ;drill\n')
expanded = native_rows(paired_rows(plain))
assert len(expanded) == 4
assert expanded[1]['T'] == '10001' and expanded[1]['Z'] == '0'
assert expanded[3]['T'] == '10002' and expanded[3]['D'] == '0'
assert len({row['P'] for row in expanded}) == 4
assert parse_table(serialize_table(expanded)) == expanded

def fails(callback, text):
    try:
        callback()
    except ValueError as error:
        assert text in str(error), str(error)
    else:
        raise AssertionError('Expected rejection: ' + text)

fails(lambda: paired_rows(parse_table('T10001 P1 Z.1\n')), 'no geometry')
fails(lambda: paired_rows(parse_table('T20001 P1 Z.1\n')), 'supports geometry')
pairs = paired_rows(plain)
pairs[1]['T'] = '1'
fails(lambda: native_rows(pairs), 'Duplicate T')
pairs[1]['T'] = '10001'
fails(lambda: native_rows(pairs), '0 to 9999')
pairs = paired_rows(plain)
pairs[0]['_wear'] = {'Z': 'nan'}
fails(lambda: native_rows(pairs), 'finite number')
many = [{'T': str(n), 'P': str(n), '_wear': {}} for n in range(1, 502)]
fails(lambda: native_rows(many), 'at most 500')
print('PASS: wear conversion round-trip, slot allocation, missing pairs, duplicates, ranges and capacity')
