"""Generate the production carousel ladder. Does not load ClassicLadder or HAL.

I0 request; I1 rotation permissives; I2 guard hit latch; I3 target match;
I4 guard fault; I5 decel. Q0 rotation request; Q1 verified; Q2 fault.
B0 latched fault; B1 latched completion. TM0 overall timeout; TM1 settling.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EMPTY = '0-0-0/0'
WIRE = '9-0-0/0'


def contact(kind, index, inverted=False):
    return f'{2 if inverted else 1}-0-{kind}/{index}'


def rung(label, contacts, output):
    assert len(contacts) <= 8
    grid = [[EMPTY] * 10 for _ in range(6)]
    grid[0] = contacts + [WIRE] * (9-len(contacts)) + [output]
    return label, grid


def timer(label, contacts, number):
    label, grid = rung(label, contacts, f'13-0-0/{number}')
    grid[0][8] = grid[1][8] = grid[1][9] = '99-0-0/0'
    return label, grid


def generate():
    I = lambda n: contact(50, n)
    NI = lambda n: contact(50, n, True)
    B = lambda n: contact(0, n)
    NB = lambda n: contact(0, n, True)
    T = lambda n: contact(15, n)
    rungs = [
        rung('Reset fault when request removed', [NI(0)], '53-0-0/0'),
        rung('Reset completed when request removed', [NI(0)], '53-0-0/1'),
        rung('Loss of permission faults', [I(0), NI(1)], '52-0-0/0'),
        rung('Realtime guard fault latches', [I(0), I(4)], '52-0-0/0'),
        timer('Ten second overall rotation deadline', [I(0), NB(1), NB(0)], 0),
        rung('Timeout faults', [I(0), T(0)], '52-0-0/0'),
        timer('Settle after latched realtime stop', [I(0), I(2), NB(0)], 1),
        rung('Settled code mismatch faults', [I(0), T(1), NI(3)], '52-0-0/0'),
        rung('Settled decel absent faults', [I(0), T(1), NI(5)], '52-0-0/0'),
        rung('Verified final position', [I(0), T(1), I(3), I(5), NB(0)], '52-0-0/1'),
        rung('Rotate only until guard stop', [I(0), I(1), NI(2), NB(0), NB(1)], '50-0-60/0'),
        rung('Verified output', [I(0), I(1), B(1), NB(0), I(3), I(5)], '50-0-60/1'),
        rung('Fault output', [I(0), B(0)], '50-0-60/2'),
    ]
    files = {
        'sections.csv': '#VER=1.0\n#NAME000=ATC_ROTATION\n000,0,-1,0,12,0\n',
        'timers_iec.csv': '1,10,0\n2,3,0\n' + '1,0,0\n'*8,
        'timers.csv': '1,0\n'*10,
        'monostables.csv': '1,0\n'*10,
        'counters.csv': '0\n'*10,
        'arithmetic_expressions.csv': '#VER=2.0\n',
        'symbols.csv': '#VER=1.0\n%I0,request,\n%I1,permitted,\n%I2,stopped,\n'
                       '%I3,match,\n%I4,guard_fault,\n%I5,decel,\n'
                       '%Q0,rotate,\n%Q1,verified,\n%Q2,fault,\n',
        'ioconf.csv': '#VER=1.0\n',
        'modbusioconf.csv': '#VER=1.0\n',
        'sequential.csv': '#VER=1.0\n',
    }
    for index, (label, grid) in enumerate(rungs):
        files[f'rung_{index}.csv'] = (
            f'#VER=2.0\n#LABEL=ATC{index}\n#COMMENT={label}\n'
            f'#PREVRUNG={max(0,index-1)}\n#NEXTRUNG={min(len(rungs)-1,index+1)}\n'
            + '\n'.join(' , '.join(row) for row in grid) + '\n')
    return '_FILES_CLASSICLADDER\n' + ''.join(
        f'_FILE-{name}\n{body}_/FILE-{name}\n' for name, body in files.items()
    ) + '_/FILES_CLASSICLADDER\n'


if __name__ == '__main__':
    (ROOT / 'carousel.clp').write_text(generate(), encoding='utf-8')
    print('Generated production carousel.clp; no HAL or live ladder accessed')
