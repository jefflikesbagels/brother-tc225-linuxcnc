"""Native LinuxCNC tool-table parsing and serialization helpers."""
import math
import re

# LinuxCNC v2.9.10 emctool.h: CANON_POCKETS_MAX=1001, including spindle slot 0.
MAX_TOOLS = 1000
PAGE_SIZE = 8
FIELDS = ('T', 'P', 'description', 'Z', 'D')
NATIVE_FIELDS = 'TPXYZABCUVWDIJQ'
NUMBER = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
TOKEN = re.compile(r'([A-Z])\s*('+NUMBER+r')')


def parse_table(text):
    rows=[]
    for line in text.splitlines():
        code, _, comment=line.partition(';')
        if not code.strip():continue
        data={}
        pos=0
        for token in TOKEN.finditer(code):
            if code[pos:token.start()].strip():raise ValueError('Unrecognized tool-table text')
            key,value=token.groups()
            if key not in NATIVE_FIELDS or key in data:raise ValueError('Invalid or duplicate tool-table field')
            data[key]=value;pos=token.end()
        if code[pos:].strip():raise ValueError('Unrecognized tool-table text')
        data['description']=comment.strip()
        validate_row(data)
        rows.append(data)
    if len(rows)>MAX_TOOLS:raise ValueError('Table exceeds 1000 entries')
    validate_unique(rows)
    return rows


def validate_row(row):
    for key in ('T','P'):
        value=row.get(key,'')
        if not value.isdigit():raise ValueError(f'{key} must be a nonnegative integer')
    if not 0<=int(row['T'])<=2147483647:raise ValueError('Tool number out of range')
    if not 0<=int(row['P'])<=1000:raise ValueError('Pocket must be 0–1000')
    for key,value in row.items():
        if key in ('T','P','description') or not value:continue
        if key not in NATIVE_FIELDS or not re.fullmatch(NUMBER,value) or not math.isfinite(float(value)):
            raise ValueError(f'{key} must be a finite number')
    if '\n' in row.get('description','') or '\r' in row.get('description',''):
        raise ValueError('Description must be one line')


def validate_unique(rows):
    for field in ('T','P'):
        values=[int(row[field]) for row in rows]
        if len(values)!=len(set(values)):
            label = 'T/tool' if field == 'T' else 'P/pocket'
            duplicate = next(value for value in set(values) if values.count(value) > 1)
            raise ValueError(f'Duplicate {label} number: {field}{duplicate} is assigned more than once')


def serialize_table(rows):
    validate_unique(rows)
    lines=['; Brother TC-225 tool table — dimensions in machine units (mm)']
    for row in rows:
        validate_row(row)
        parts=[key+row[key] for key in NATIVE_FIELDS if row.get(key,'')]
        lines.append(' '.join(parts)+' ;'+row.get('description',''))
    return '\n'.join(lines)+'\n'
