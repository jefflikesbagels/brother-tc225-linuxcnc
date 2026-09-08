"""Run the exact cycle component function with local C variables, never HAL."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
declarations, body = (ROOT / 'atc/tc225_atc_cycle.comp').read_text().split(';;\n', 1)
variables = []
names = []
for line in declarations.splitlines():
    match = re.match(r'(?:pin (?:in|out)|param rw|variable) (bit|float|s32|int) (\w+)(?: = ([^ ;]+))?', line)
    if match:
        kind, name, default = match.groups()
        ctype = 'double' if kind == 'float' else 'int'
        variables.append(f'static {ctype} {name} = {default or "0"};')
        names.append((name, default or '0'))

checks = r'''
static void setup(int pump) {
    reset_all();
    machine_enabled = base_permitted = 1;
    pump_request = pump;
    requested_position = 6;
    z_position = -10;
    cycle_request = 1;
    tick();
    assert(!cycle_fault && orient_command && !coolant_output);
    orient_feedback = 1;
    z_position = 0;
    in_position = 1;
    tick();
    assert(oriented && at_normal_home);
}
int main(void) {
    int pump;
    for (pump=0; pump<2; ++pump) {
        setup(pump);
        approach_request = 1;
        tick();
        assert(probe_selected && !selected_probe);
        z_position = 50;
        atc_area = atc_home = 1;
        tick();
        assert(selected_probe && at_change_position);
        approach_request = 0;
        rotation_request = 1;
        tick();
        assert(rotation_permitted && !return_permitted && !coolant_output);
        current_position = 6;
        rotation_verified = 1;
        tick();
        rotation_request = 0;
        restore_request = 1;
        tick();
        assert(return_permitted && coolant_output == pump);
        z_position = 0;
        atc_area = atc_home = 0;
        tick();
        assert(cycle_finished);
        cycle_request = 0;
        tick();
        assert(coolant_output == pump && !cycle_fault && !orient_command);
    }
    /* Program M8 is also a physical coolant request and is restored after a
     * successful cycle even when the manual pump latch was off. */
    reset_all();
    machine_enabled = base_permitted = 1;
    program_coolant = 1;
    tick();
    assert(coolant_output);
    requested_position = 6;
    z_position = -10;
    cycle_request = 1;
    tick();
    assert(!coolant_output);
    orient_feedback = 1; z_position = 50; atc_area = atc_home = in_position = 1;
    rotation_request = 1; current_position = 6; rotation_verified = 1;
    tick();
    rotation_request = 0; restore_request = 1;
    tick();
    assert(coolant_output);
    setup(1);
    approach_request = 1;
    orient_feedback = 0;
    tick();
    assert(cycle_fault && program_stop && !rotation_permitted && !coolant_output);
    cycle_request = 0;
    tick();
    assert(cycle_fault && !coolant_output);
    machine_enabled = 0;
    pump_request = 0; /* Existing HMI latch resets on machine disable. */
    tick();
    assert(!cycle_fault && !coolant_output);
    /* An interpreter timeout clears the request without reaching completion.
     * That transition must latch a cycle fault and keep saved coolant off. */
    setup(1);
    cycle_request = 0;
    tick();
    assert(cycle_fault && !coolant_output && program_stop);
    setup(1);
    interpreter_idle = 1;
    tick();
    assert(cycle_fault && program_stop && !coolant_output);
    setup(1);
    base_permitted = 0;
    tick();
    assert(cycle_fault && !orient_command && !rotation_permitted);
    setup(1);
    restore_request = 1;
    tick();
    assert(!coolant_output && !cycle_finished);
    setup(1);
    pump_button = 1;
    tick();
    assert(!pump_button_permitted);
    setup(1);
    requested_position = NAN;
    tick();
    assert(cycle_fault && target_position == 0);
    puts("PASS: cycle starts below home; orientation, probing, coolant restore, abort and fault gates");
    return 0;
}
'''
source = ('#include <math.h>\n#include <assert.h>\n#include <stdio.h>\n'
          '#define FUNCTION(_) static void tick(void)\n'
          + '\n'.join(variables) + '\n' + body
          + '\nstatic void reset_all(void) {\n'
          + '\n'.join(f'{name} = {default};' for name, default in names) + '\n}\n' + checks)
with tempfile.TemporaryDirectory(prefix='tc225-cycle-test-') as directory:
    path = Path(directory)
    (path / 'check.c').write_text(source)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                    str(path / 'check.c'), '-lm', '-o', str(path / 'check')], check=True)
    subprocess.run([str(path / 'check')], check=True)
