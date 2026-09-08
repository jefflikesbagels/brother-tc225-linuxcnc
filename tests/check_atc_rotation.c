/* Hardware-free checks of the exact core used by the realtime component. */
#include <assert.h>
#include <stdio.h>
#include "../atc/rotation_guard.h"

int main(void) {
    const int codes[10] = {8,3,15,0,7,12,2,9,4,1};
    int from, to, k;
    struct tc225_rotation s;
    struct tc225_rotation_result r;
    for (from = 1; from <= 10; ++from) {
        for (to = 1; to <= 10; ++to) {
            s = (struct tc225_rotation){0};
            r = tc225_rotation_step(&s,1,1,1,0,codes[from-1],1,to,codes);
            assert(!r.fault && !(r.cw && r.ccw));
            if (from == to) {
                assert(r.hit && !r.cw && !r.ccw);
            } else {
                int step = r.ccw ? 1 : -1;
                int position = from;
                for (k = 1; k <= 5; ++k) {
                    position = (position-1+step+10)%10+1;
                    if (position == to) break;
                }
                assert(k <= 5);
                /* Invalid code between pockets may not select a new direction. */
                r = tc225_rotation_step(&s,1,1,1,0,14,0,to,codes);
                assert(!r.fault && (r.ccw ? 1 : -1) == step);
                /* Decel alone must not stop at a wrong pocket. */
                r = tc225_rotation_step(&s,1,1,1,0,codes[from-1],1,to,codes);
                assert(!r.hit && (r.cw || r.ccw));
                /* Target alone must not stop before decel. */
                r = tc225_rotation_step(&s,1,1,1,0,codes[to-1],0,to,codes);
                assert(!r.hit && (r.cw || r.ccw));
                r = tc225_rotation_step(&s,1,1,1,0,codes[to-1],1,to,codes);
                assert(r.hit && !r.cw && !r.ccw);
                r = tc225_rotation_step(&s,1,1,1,0,14,0,to,codes);
                assert(r.hit && !r.cw && !r.ccw);
            }
        }
    }
    s = (struct tc225_rotation){0};
    r = tc225_rotation_step(&s,1,1,1,0,8,1,2,codes);
    assert(r.ccw);
    r = tc225_rotation_step(&s,1,0,1,0,8,1,2,codes);
    assert(r.fault && !r.cw && !r.ccw);
    r = tc225_rotation_step(&s,1,1,1,0,8,1,2,codes);
    assert(r.fault && !r.cw && !r.ccw);
    tc225_rotation_step(&s,0,1,0,0,8,1,2,codes);
    r = tc225_rotation_step(&s,1,1,1,0,8,1,2,codes);
    assert(!r.fault && r.ccw);
    r = tc225_rotation_step(&s,1,1,1,0,8,1,3,codes);
    assert(r.fault && !r.cw && !r.ccw);
    s = (struct tc225_rotation){0};
    r = tc225_rotation_step(&s,1,1,1,0,14,1,2,codes);
    assert(r.fault && !r.cw && !r.ccw);
    s = (struct tc225_rotation){0};
    r = tc225_rotation_step(&s,1,1,1,1,8,1,2,codes);
    assert(r.fault && !r.cw && !r.ccw);

    /* Reject a map with a code outside the four-bit encoder range. */
    {
        const int invalid_map[10] = {8,3,15,0,7,12,2,9,4,16};
        s = (struct tc225_rotation){0};
        r = tc225_rotation_step(&s,1,1,1,0,8,1,2,invalid_map);
        assert(r.fault && !r.cw && !r.ccw && !r.hit);
    }

    /* Reject duplicate codes even when the raw sample identifies one entry. */
    {
        const int duplicate_map[10] = {8,3,15,0,7,12,2,9,4,4};
        s = (struct tc225_rotation){0};
        r = tc225_rotation_step(&s,1,1,1,0,8,1,2,duplicate_map);
        assert(r.fault && !r.cw && !r.ccw && !r.hit);
    }

    /* An unconfigured map must not be accepted as a position. */
    {
        const int unconfigured_map[10] = {-1,-1,-1,-1,-1,-1,-1,-1,-1,-1};
        s = (struct tc225_rotation){0};
        r = tc225_rotation_step(&s,1,1,1,0,0,1,2,unconfigured_map);
        assert(r.fault && !r.cw && !r.ccw && !r.hit);
    }

    /* Target positions are physical pockets and must stay within 1..10. */
    s = (struct tc225_rotation){0};
    r = tc225_rotation_step(&s,1,1,1,0,8,1,0,codes);
    assert(r.fault && !r.cw && !r.ccw && !r.hit);
    s = (struct tc225_rotation){0};
    r = tc225_rotation_step(&s,1,1,1,0,8,1,11,codes);
    assert(r.fault && !r.cw && !r.ccw && !r.hit);

    /* A request may not establish motion while the permission is absent. */
    s = (struct tc225_rotation){0};
    r = tc225_rotation_step(&s,1,0,1,0,8,1,2,codes);
    assert(r.fault && !r.cw && !r.ccw && !r.hit);

    /* Ladder rotation is an independent output gate. */
    s = (struct tc225_rotation){0};
    r = tc225_rotation_step(&s,1,1,0,0,8,1,2,codes);
    assert(!r.fault && !r.cw && !r.ccw && !r.hit);
    r = tc225_rotation_step(&s,1,1,1,0,8,1,2,codes);
    assert(!r.fault && r.ccw);

    /* Same target requires decel before it can latch stopped. */
    s = (struct tc225_rotation){0};
    r = tc225_rotation_step(&s,1,1,1,0,8,0,1,codes);
    assert(r.fault && !r.cw && !r.ccw && !r.hit);

    /* Dropping request clears both motion outputs and the latched state. */
    s = (struct tc225_rotation){0};
    r = tc225_rotation_step(&s,1,1,1,0,8,1,2,codes);
    assert(!r.fault && r.ccw);
    r = tc225_rotation_step(&s,0,1,1,0,8,1,2,codes);
    assert(!r.fault && !r.cw && !r.ccw && !r.hit);
    r = tc225_rotation_step(&s,1,1,1,0,8,1,2,codes);
    assert(!r.fault && r.ccw);
    /* Editing the target code during a request cannot redirect the stop. */
    {
        int changed_map[10] = {8,3,15,0,7,12,2,9,4,1};
        s = (struct tc225_rotation){0};
        r = tc225_rotation_step(&s,1,1,1,0,8,1,2,changed_map);
        assert(r.ccw);
        changed_map[1] = 14;
        r = tc225_rotation_step(&s,1,1,1,0,14,1,2,changed_map);
        assert(r.fault && !r.cw && !r.ccw);
    }
    puts("PASS: 100 pocket pairs, shortest path, stop latch, decel, permissive loss, target mutation");
}
