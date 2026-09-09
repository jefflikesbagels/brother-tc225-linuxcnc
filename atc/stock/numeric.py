"""Build-time stock HAL adapters for the ladder backend.

Returns text fragments; never loads HAL or writes machine state. Keep floating
point comparisons in HAL: ClassicLadder's float inputs truncate to integers.
The integration generator owns loadrt/addf ordering and consumes these lists.
"""
import sys


def build(settings, mapping):
    """Return named stock components, connections, and pre-ladder functions.

    Exact comparisons to the ten legal target ordinals reject fractional,
    nonfinite, and out-of-range targets without converting an invalid float
    to a signed integer. Weighted sum encodes the one valid comparison.
    """
    target_nears = [f'atc-stock-target-{position:02}' for position in range(1, 11)]
    state_nears = ['atc-stock-z-finite', 'atc-stock-home', 'atc-stock-spindle-stopped']
    latch_nears = ['atc-stock-target-unchanged-compare',
                   'atc-stock-cycle-position-match']
    near_names = target_nears + state_nears + latch_nears
    components = {
        'near': near_names,
        'mux16': ['atc-stock-encoder'],
        'wcomp': [
            'atc-stock-start-height',
            'atc-stock-start-pocket-valid',
            'atc-stock-diff-ccw-direct', 'atc-stock-diff-ccw-wrap',
            'atc-stock-diff-cw-direct', 'atc-stock-diff-cw-wrap',
        ],
        'conv_s32_float': [
            'atc-stock-cycle-target-convert',
            'atc-stock-start-position-convert',
        ],
        'sample_hold': ['atc-stock-rotation-start-position'],
        'scaled_s32_sums': ['atc-stock-direction-difference'],
    }
    special_loads = ['loadrt weighted_sum wsum_sizes=10,10']
    wiring = [
        '# Raw encoder lookup: select bits are raw, never Gray-decoded twice.',
        'setp atc-stock-encoder.use-graycode false',
        'setp atc-stock-encoder.suppress-no-input false',
        'setp atc-stock-encoder.debounce-time 0',
    ]
    positions = {row.raw_code: row.position for row in mapping.rows}
    for raw in range(16):
        wiring.append(f'setp atc-stock-encoder.in{raw:02} {positions.get(raw, 0)}')
    for index, weight in enumerate((1, 2, 4, 8)):
        wiring.append(f'net atc-tool-bcd{weight} => atc-stock-encoder.sel{index}')
    wiring += [
        'net atc-current-position <= atc-stock-encoder.out-s',
        '',
        '# Each comparison is exact, including rejecting NaN and infinity.',
    ]
    for position in range(1, 11):
        name = f'atc-stock-target-{position:02}'
        wiring += [
            f'setp {name}.in1 {position}',
            f'setp {name}.scale 1',
            f'setp {name}.difference 0',
            f'net atc-requested-position => {name}.in2',
            f'net atc-stock-target-is-{position:02} <= {name}.out => wsum.0.bit.{position-1}.in',
            f'setp wsum.0.bit.{position-1}.weight {position}',
            f'net atc-stock-target-is-{position:02} => wsum.1.bit.{position-1}.in',
            f'setp wsum.1.bit.{position-1}.weight {position}',
        ]
    wiring += [
        'net atc-target-position <= wsum.0.sum',
        '# wsum.1 tracks while P0 is low and freezes the validated target for the cycle.',
        'net atc-cycle-request => wsum.1.hold',
        'net atc-stock-cycle-target <= wsum.1.sum => atc-stock-cycle-target-convert.in',
        'net atc-stock-cycle-target-float <= atc-stock-cycle-target-convert.out',
        'setp atc-stock-target-unchanged-compare.scale 1',
        'setp atc-stock-target-unchanged-compare.difference 0',
        'net atc-stock-cycle-target-float => atc-stock-target-unchanged-compare.in1',
        'net atc-requested-position => atc-stock-target-unchanged-compare.in2',
        'net atc-stock-target-equal-latch <= atc-stock-target-unchanged-compare.out',
        '# Exact decoded-position comparison drives the independent stop latch.',
        'setp atc-stock-cycle-position-match.scale 1',
        'setp atc-stock-cycle-position-match.difference 0',
        'net atc-stock-cycle-target-float => atc-stock-cycle-position-match.in1',
        'net atc-stock-decoded-position <= atc-stock-encoder.out-f => atc-stock-cycle-position-match.in2',
        'net atc-stock-position-equal-latch <= atc-stock-cycle-position-match.out',
        '',
        '# Independent direction authority: freeze the start pocket while P2 is high.',
        'net atc-current-position => atc-stock-rotation-start-position.in',
        'net atc-rotation-request => atc-stock-rotation-start-position.hold',
        'net atc-stock-rotation-start-pocket <= atc-stock-rotation-start-position.out => atc-stock-start-position-convert.in',
        'net atc-stock-rotation-start-pocket-float <= atc-stock-start-position-convert.out',
        'setp atc-stock-start-pocket-valid.min 0.5',
        'setp atc-stock-start-pocket-valid.max 10.5',
        'net atc-stock-rotation-start-pocket-float => atc-stock-start-pocket-valid.in',
        'net atc-stock-start-pocket-is-valid <= atc-stock-start-pocket-valid.out',
        'net atc-stock-cycle-target => atc-stock-direction-difference.in0',
        'net atc-stock-rotation-start-pocket => atc-stock-direction-difference.in1',
        'setp atc-stock-direction-difference.scale0 1',
        'setp atc-stock-direction-difference.scale1 -1',
        'setp atc-stock-direction-difference.scale2 0',
        'setp atc-stock-direction-difference.scale3 0',
        'net atc-stock-direction-difference-float <= atc-stock-direction-difference.out-f',
        '# For target-start difference: CCW is +1..+5 or -9..-5.',
        'setp atc-stock-diff-ccw-direct.min 0.5',
        'setp atc-stock-diff-ccw-direct.max 5.5',
        'setp atc-stock-diff-ccw-wrap.min -9.5',
        'setp atc-stock-diff-ccw-wrap.max -4.5',
        '# CW is +6..+9 or -4..-1.',
        'setp atc-stock-diff-cw-direct.min 5.5',
        'setp atc-stock-diff-cw-direct.max 9.5',
        'setp atc-stock-diff-cw-wrap.min -4.5',
        'setp atc-stock-diff-cw-wrap.max -0.5',
        'net atc-stock-direction-difference-float => atc-stock-diff-ccw-direct.in atc-stock-diff-ccw-wrap.in',
        'net atc-stock-direction-difference-float => atc-stock-diff-cw-direct.in atc-stock-diff-cw-wrap.in',
        'net atc-stock-ccw-direct <= atc-stock-diff-ccw-direct.out',
        'net atc-stock-ccw-wrap <= atc-stock-diff-ccw-wrap.out',
        'net atc-stock-cw-direct <= atc-stock-diff-cw-direct.out',
        'net atc-stock-cw-wrap <= atc-stock-diff-cw-wrap.out',
        '',
        '# Z must be finite before a cycle can begin.',
        'setp atc-stock-z-finite.in1 0',
        f'setp atc-stock-z-finite.difference {sys.float_info.max}',
        'net atc-z-position => atc-stock-z-finite.in2',
        'net atc-stock-z-finite <= atc-stock-z-finite.out',
        '# Normal-home comparison includes the +/-0.05 mm boundary.',
        f'setp atc-stock-home.in1 {settings.z_home}',
        'setp atc-stock-home.scale 1',
        'setp atc-stock-home.difference 0.05',
        'net atc-z-position => atc-stock-home.in2',
        'net atc-stock-home-height <= atc-stock-home.out',
        '# The under output is <= min; finite qualification is separate.',
        f'setp atc-stock-start-height.min {settings.z_home + 0.05}',
        f'setp atc-stock-start-height.max {settings.z_home + 1.05}',
        'net atc-z-position => atc-stock-start-height.in',
        'net atc-stock-start-height-ok <= atc-stock-start-height.under',
        '# 0.05 rev/s speed tolerance; spindle-on is checked by ladder.',
        'setp atc-stock-spindle-stopped.in1 0',
        'setp atc-stock-spindle-stopped.difference 0.05',
        'net spindle-vel-fb-rps => atc-stock-spindle-stopped.in2',
        'net atc-stock-spindle-speed-zero <= atc-stock-spindle-stopped.out',
    ]
    functions = [
        'atc-stock-encoder', *target_nears, *state_nears,
        'atc-stock-start-height', 'process_wsums',
        'atc-stock-cycle-target-convert', *latch_nears,
        'atc-stock-rotation-start-position', 'atc-stock-start-position-convert',
        'atc-stock-direction-difference',
        'atc-stock-start-pocket-valid',
        'atc-stock-diff-ccw-direct', 'atc-stock-diff-ccw-wrap',
        'atc-stock-diff-cw-direct', 'atc-stock-diff-cw-wrap',
    ]
    return dict(components=components, special_loads=special_loads,
                wiring=wiring, functions=functions)
