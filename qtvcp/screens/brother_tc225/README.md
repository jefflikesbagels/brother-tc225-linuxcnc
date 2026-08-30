# Widget naming plan

Match these Qt Designer object names in the `.ui` file:

- stack_main
- page_run
- page_setup
- page_offsets
- page_atc
- page_diag
- page_alarms
- frame_status
- frame_dro
- frame_preview
- frame_override
- frame_context
- frame_keyboard_zone
- frame_nav
- lbl_estop
- lbl_motors
- lbl_homed
- lbl_mode
- lbl_tool
- lbl_rpm
- lbl_program
- lbl_alarm
- lbl_x
- lbl_y
- lbl_z
- lbl_wcs
- bar_feed
- bar_rapid
- bar_spindle
- lbl_feed_pct
- lbl_rapid_pct
- lbl_spindle_pct
- ind_coolant
- ind_washdown
- ind_light
- ind_single_block
- ind_optional_stop
- lbl_context_title
- txt_context
- edit_mdi
- btn_nav_run
- btn_nav_setup
- btn_nav_offsets
- btn_nav_atc
- btn_nav_diag
- btn_nav_alarms

This starter assumes Qt Virtual Keyboard is used in desktop mode.

Files expected in this screen folder:

- `brother_tc225.ui`
- `brother_tc225_handler.py`

LinuxCNC should be pointed at this screen with:

- `DISPLAY = qtvcp brother_tc225`
