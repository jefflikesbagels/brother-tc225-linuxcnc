"""Named stock HAL gates feeding the ladder's position/permission contacts.

Build-time text only. Instances use the stock multi-input `logic` component
so they do not reload the base machine's existing and2/or2/not modules.
"""


def build():
    gates = [
        ('watchdog-clear-gate', 'nor', ['atc-watchdog-tripped'], 'atc-stock-watchdog-clear'),
        ('base-permitted-gate', 'and', [
            'estop-ext', 'mcc-power-ok', 'servo-enable-command',
            'spindle-drive-enable-output', 'alarm-all-ok', 'alarm-monitor-enable',
            'spindle-drive-ready', 'x-is-homed', 'y-is-homed', 'z-is-homed',
            'atc-stock-watchdog-clear',
        ], 'atc-base-permitted'),
        ('valid-target-gate', 'or', [f'atc-stock-target-is-{n:02}' for n in range(1, 11)],
         'atc-stock-valid-target'),
        ('target-unchanged-gate', 'and', ['atc-stock-valid-target', 'atc-stock-target-equal-latch'],
         'atc-stock-target-unchanged'),
        ('cycle-position-match-gate', 'and', ['atc-stock-valid-target', 'atc-stock-position-equal-latch'],
         'atc-target-match'),
        ('normal-home-gate', 'and', ['atc-stock-home-height', 'atc-stock-z-finite', 'in-position'],
         'atc-stock-normal-home'),
        ('change-position-gate', 'and', ['atc-zero-switch', 'atc-area-switch', 'in-position'],
         'atc-stock-change-position'),
        ('start-position-gate', 'and', ['atc-stock-start-height-ok', 'atc-stock-z-finite'],
         'atc-stock-start-position-safe'),
    ]
    instances, personalities, wiring = [], [], []
    for suffix, operation, inputs, output in gates:
        name = 'atc-stock-' + suffix
        instances.append(name)
        personalities.append(hex({'and': 0x100, 'or': 0x200, 'nor': 0x1000}[operation] + len(inputs)))
        wiring.append(f'# {output} = {operation.upper()}({", ".join(inputs)})')
        for index, signal in enumerate(inputs):
            wiring.append(f'net {signal} => {name}.in-{index:02}')
        wiring.append(f'net {output} <= {name}.{operation}')
    return dict(instances=instances, personalities=personalities,
                wiring=wiring, functions=instances)
