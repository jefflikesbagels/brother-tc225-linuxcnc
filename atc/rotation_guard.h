/* Realtime carousel output guard, also exercised by the offline C harness.
 * No allocation, I/O, or sleeps. Codes are raw four-bit samples, not tool IDs.
 */
#ifndef TC225_ROTATION_GUARD_H
#define TC225_ROTATION_GUARD_H

struct tc225_rotation {
    int previous_request, target, direction, hit, fault;
    int target_code;
};

struct tc225_rotation_result {
    int cw, ccw, hit, fault, match, current_position;
};

static struct tc225_rotation_result tc225_rotation_step(
    struct tc225_rotation *state, int request, int permitted,
    int ladder_rotate, int ladder_fault, int raw, int decel,
    int target, const int codes[10])
{
    struct tc225_rotation_result out = {0};
    int current = 0, valid = 1, i, j;
    for (i = 0; i < 10; ++i) {
        if (codes[i] < 0 || codes[i] > 15) valid = 0;
        for (j = 0; j < i; ++j)
            if (codes[i] == codes[j]) valid = 0;
        if (codes[i] == raw) current = i + 1;
    }
    out.current_position = valid ? current : 0;
    if (!request) {
        state->previous_request = 0;
        state->target = state->direction = state->hit = state->fault = 0;
        state->target_code = -1;
        return out;
    }
    if (!state->previous_request) {
        state->target = target;
        state->target_code = target >= 1 && target <= 10 ? codes[target-1] : -1;
        if (!valid || !current || target < 1 || target > 10 || !permitted) {
            state->fault = 1;
        } else {
            int ccw = (target - current + 10) % 10;
            int cw = (current - target + 10) % 10;
            /* Operator confirmed physical position numbers increase CCW.
             * Deterministic tie-break: CCW. Zero-distance needs decel too.
             */
            state->direction = ccw == 0 ? 0 : ccw <= cw ? 1 : -1;
            if (ccw == 0 && !decel) state->fault = 1;
        }
    }
    state->previous_request = 1;
    if (!permitted || !valid || target != state->target || ladder_fault)
        state->fault = 1;
    if (state->target >= 1 && state->target <= 10 &&
            codes[state->target-1] != state->target_code)
        state->fault = 1;
    out.match = valid && current == state->target;
    if (out.match && decel) state->hit = 1;
    /* Latched hit stops within this update, independent of ladder scan.
     * A bouncing encoder/decel cannot restart the direction outputs.
     */
    if (!state->fault && !state->hit && ladder_rotate) {
        out.ccw = state->direction == 1;
        out.cw = state->direction == -1;
    }
    out.hit = state->hit;
    out.fault = state->fault;
    return out;
}
#endif
