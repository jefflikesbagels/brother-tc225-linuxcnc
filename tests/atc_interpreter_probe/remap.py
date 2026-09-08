"""Standalone interpreter experiment only. No machine/HAL imports or calls."""
from interpreter import INTERP_OK


def consume_axes(self, **words):
    block = self.blocks[self.remap_level]
    print('ATC_PROBE_WORDS', sorted(words.items()))
    print('ATC_PROBE_METRIC', self.params['_metric'])
    print('ATC_PROBE_MOTION_BEFORE', block.motion_to_be)
    block.motion_to_be = -1
    block.x_flag = False
    block.y_flag = False
    print('ATC_PROBE_MOTION_AFTER', block.motion_to_be)
    return INTERP_OK
