import os
from PyQt5 import QtCore, QtWidgets

try:
    import hal
except ImportError:
    hal = None

try:
    from qtvcp.core import Action, Info, Status
except ImportError:
    class Status:
        def __init__(self):
            self.stat = type(
                "Stat",
                (),
                {
                    "feedrate": 1.0,
                    "rapidrate": 0.25,
                    "spindle": [{"override": 1.0}],
                },
            )()
            self._callbacks = {}
            self._position = ([0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0])

        def connect(self, signal_name, callback):
            self._callbacks.setdefault(signal_name, []).append(callback)

        def emit(self, signal_name, *args):
            for callback in self._callbacks.get(signal_name, []):
                callback(None, *args)

        def is_man_mode(self):
            return True

        def get_position(self):
            return self._position

        def set_position(self, x, y, z):
            self._position = ([x, y, z], [x, y, z], [x, y, z])

    class Action:
        pass

    class Info:
        pass

STATUS = Status()
ACTION = Action()
INFO = Info()

BROTHER_BLUE = "#0E5AA7"
BG_MAIN = "#0B0F14"
BG_PANEL = "#121821"
BG_CARD = "#1A2230"
BORDER = "#2A3547"
TEXT = "#E8EEF5"
TEXT_DIM = "#A9B4C2"
OK = "#2E9E5B"
WARN = "#D9A441"
ALARM = "#C73A3A"


class HandlerClass(QtCore.QObject):
    def __init__(self, halcomp, widgets, paths):
        super().__init__(widgets)
        self.hal = halcomp
        self.w = widgets
        self.PATHS = paths
        self._keyboard_visible = False
        self._current_mode = "MANUAL"
        self._active_tab = "run"

    def initialized__(self):
        self._load_stylesheet()
        self._build_runtime_layout()
        self._connect_status_signals()
        self._connect_ui_signals()
        self._init_defaults()

    def _load_stylesheet(self):
        qss_path = os.path.join(self.PATHS.CONFIGPATH, "brother_tc225_dark.qss")
        if os.path.exists(qss_path):
            with open(qss_path, "r", encoding="utf-8") as f:
                self.w.setStyleSheet(f.read())

    def _build_runtime_layout(self):
        self._cache_widgets()
        self._set_top_margin_for_xfce_dock()
        self._apply_page_heights(keyboard=False)
        self._decorate_cards()
        self._set_status_pills()
        self._set_nav_active("run")

    def _cache_widgets(self):
        self.page_run = self.w.page_run
        self.page_setup = self.w.page_setup
        self.page_offsets = self.w.page_offsets
        self.page_atc = self.w.page_atc
        self.page_diag = self.w.page_diag
        self.page_alarms = self.w.page_alarms

        self.stack_main = self.w.stack_main
        self.frame_status = self.w.frame_status
        self.frame_dro = self.w.frame_dro
        self.frame_preview = self.w.frame_preview
        self.frame_override = self.w.frame_override
        self.frame_context = self.w.frame_context
        self.frame_keyboard_zone = self.w.frame_keyboard_zone
        self.frame_nav = self.w.frame_nav

        self.lbl_estop = self.w.lbl_estop
        self.lbl_motors = self.w.lbl_motors
        self.lbl_homed = self.w.lbl_homed
        self.lbl_mode = self.w.lbl_mode
        self.lbl_tool = self.w.lbl_tool
        self.lbl_rpm = self.w.lbl_rpm
        self.lbl_program = self.w.lbl_program
        self.lbl_alarm = self.w.lbl_alarm

        self.lbl_x = self.w.lbl_x
        self.lbl_y = self.w.lbl_y
        self.lbl_z = self.w.lbl_z
        self.lbl_wcs = self.w.lbl_wcs

        self.bar_feed = self.w.bar_feed
        self.bar_rapid = self.w.bar_rapid
        self.bar_spindle = self.w.bar_spindle
        self.lbl_feed_pct = self.w.lbl_feed_pct
        self.lbl_rapid_pct = self.w.lbl_rapid_pct
        self.lbl_spindle_pct = self.w.lbl_spindle_pct

        self.ind_coolant = self.w.ind_coolant
        self.ind_washdown = self.w.ind_washdown
        self.ind_light = self.w.ind_light
        self.ind_single_block = self.w.ind_single_block
        self.ind_optional_stop = self.w.ind_optional_stop

        self.lbl_context_title = self.w.lbl_context_title
        self.txt_context = self.w.txt_context
        self.edit_mdi = self.w.edit_mdi
        self.diag_view = self.w.plainTextEdit_diag
        self.atc_view = self.w.plainTextEdit_atc

        self.btn_nav_run = self.w.btn_nav_run
        self.btn_nav_setup = self.w.btn_nav_setup
        self.btn_nav_offsets = self.w.btn_nav_offsets
        self.btn_nav_atc = self.w.btn_nav_atc
        self.btn_nav_diag = self.w.btn_nav_diag
        self.btn_nav_alarms = self.w.btn_nav_alarms

    def _set_top_margin_for_xfce_dock(self):
        if hasattr(self.w, "verticalLayout_root"):
            self.w.verticalLayout_root.setContentsMargins(0, 0, 0, 0)

    def _apply_page_heights(self, keyboard=False):
        if keyboard:
            self.frame_status.setMinimumHeight(90)
            self.frame_status.setMaximumHeight(90)
            self.frame_dro.setMinimumHeight(240)
            self.frame_dro.setMaximumHeight(240)
            self.frame_preview.setMinimumHeight(250)
            self.frame_preview.setMaximumHeight(250)
            self.frame_override.setMinimumHeight(120)
            self.frame_override.setMaximumHeight(120)
            self.frame_context.setMinimumHeight(180)
            self.frame_context.setMaximumHeight(180)
            self.frame_nav.setMinimumHeight(120)
            self.frame_nav.setMaximumHeight(120)
            self.frame_keyboard_zone.setMinimumHeight(856)
            self.frame_keyboard_zone.setMaximumHeight(856)
            self.frame_keyboard_zone.show()
        else:
            self.frame_status.setMinimumHeight(110)
            self.frame_status.setMaximumHeight(110)
            self.frame_dro.setMinimumHeight(300)
            self.frame_dro.setMaximumHeight(300)
            self.frame_preview.setMinimumHeight(650)
            self.frame_preview.setMaximumHeight(650)
            self.frame_override.setMinimumHeight(180)
            self.frame_override.setMaximumHeight(180)
            self.frame_context.setMinimumHeight(420)
            self.frame_context.setMaximumHeight(420)
            self.frame_nav.setMinimumHeight(196)
            self.frame_nav.setMaximumHeight(196)
            self.frame_keyboard_zone.hide()

    def _decorate_cards(self):
        for frame in (
            self.frame_status,
            self.frame_dro,
            self.frame_preview,
            self.frame_override,
            self.frame_context,
            self.frame_nav,
        ):
            frame.setProperty("card", True)
            frame.style().unpolish(frame)
            frame.style().polish(frame)

    def _set_status_pills(self):
        self._set_pill(self.lbl_estop, "ESTOP", ALARM)
        self._set_pill(self.lbl_motors, "MOTORS OFF", BORDER)
        self._set_pill(self.lbl_homed, "NOT HOMED", WARN)
        self._set_pill(self.lbl_mode, "MANUAL", BROTHER_BLUE)
        self._set_pill(self.lbl_alarm, "NO ACTIVE ALARM", OK)

    def _set_pill(self, widget, text, color):
        widget.setText(text)
        widget.setStyleSheet(
            f"background:{color}; color:{TEXT}; border-radius:14px; padding:8px 14px; font-weight:600;"
        )

    def _connect_status_signals(self):
        STATUS.connect("state-estop", lambda w=None: self._on_estop(True))
        STATUS.connect("state-estop-reset", lambda w=None: self._on_estop(False))
        STATUS.connect("all-homed", lambda w=None: self._on_all_homed(True))
        STATUS.connect("not-all-homed", lambda w=None, axis=None: self._on_all_homed(False))
        STATUS.connect(
            "interp-idle",
            lambda w=None: self._set_mode_label(
                "MANUAL" if STATUS.is_man_mode() else self._current_mode
            ),
        )
        STATUS.connect("mode-manual", lambda w=None: self._on_mode("MANUAL"))
        STATUS.connect("mode-mdi", lambda w=None: self._on_mode("MDI"))
        STATUS.connect("mode-auto", lambda w=None: self._on_mode("AUTO"))
        STATUS.connect("file-loaded", self._on_file_loaded)
        STATUS.connect("tool-in-spindle-changed", self._on_tool_changed)
        STATUS.connect("spindle-control-changed", self._on_spindle_changed)
        STATUS.connect("override-limits-changed", lambda *args: None)

        timer = QtCore.QTimer(self.w)
        timer.timeout.connect(self._poll_runtime_values)
        timer.start(200)
        self._runtime_timer = timer

    def _connect_ui_signals(self):
        self.btn_nav_run.clicked.connect(lambda: self._navigate("run"))
        self.btn_nav_setup.clicked.connect(lambda: self._navigate("setup"))
        self.btn_nav_offsets.clicked.connect(lambda: self._navigate("offsets"))
        self.btn_nav_atc.clicked.connect(lambda: self._navigate("atc"))
        self.btn_nav_diag.clicked.connect(lambda: self._navigate("diag"))
        self.btn_nav_alarms.clicked.connect(lambda: self._navigate("alarms"))

        self.edit_mdi.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj == self.edit_mdi:
            if event.type() == QtCore.QEvent.FocusIn:
                self._set_keyboard_visible(True)
            elif event.type() == QtCore.QEvent.FocusOut:
                QtCore.QTimer.singleShot(150, self._hide_keyboard_if_focus_left)
        return False

    def _hide_keyboard_if_focus_left(self):
        fw = QtWidgets.QApplication.focusWidget()
        if fw is not self.edit_mdi:
            self._set_keyboard_visible(False)

    def _set_keyboard_visible(self, visible):
        if self._keyboard_visible == visible:
            return
        self._keyboard_visible = visible
        self._apply_page_heights(keyboard=visible)
        self.frame_preview.setVisible(True)
        if visible:
            self.lbl_context_title.setText("ACTIVE ENTRY")
        else:
            self.lbl_context_title.setText("RUN INFO / ACTIVE CONTEXT")

    def _init_defaults(self):
        self.lbl_x.setText("+0.0000")
        self.lbl_y.setText("+0.0000")
        self.lbl_z.setText("+0.0000")
        self.lbl_wcs.setText("G54")
        self._set_override_values(100, 25, 100)
        self._set_indicator(self.ind_coolant, False)
        self._set_indicator(self.ind_washdown, False)
        self._set_indicator(self.ind_light, False)
        self._set_indicator(self.ind_single_block, False)
        self._set_indicator(self.ind_optional_stop, False)
        self.txt_context.setPlainText(
            "Machine ready\nLubrication timer normal\nAir pressure OK"
        )

    def _navigate(self, page_name):
        pages = {
            "run": self.page_run,
            "setup": self.page_setup,
            "offsets": self.page_offsets,
            "atc": self.page_atc,
            "diag": self.page_diag,
            "alarms": self.page_alarms,
        }
        self._active_tab = page_name
        self.stack_main.setCurrentWidget(pages[page_name])
        self._set_nav_active(page_name)

    def _set_nav_active(self, active_name):
        buttons = {
            "run": self.btn_nav_run,
            "setup": self.btn_nav_setup,
            "offsets": self.btn_nav_offsets,
            "atc": self.btn_nav_atc,
            "diag": self.btn_nav_diag,
            "alarms": self.btn_nav_alarms,
        }
        for name, btn in buttons.items():
            btn.setProperty("active", name == active_name)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _on_estop(self, active):
        self._set_pill(
            self.lbl_estop,
            "ESTOP ACTIVE" if active else "ESTOP RESET",
            ALARM if active else OK,
        )

    def _on_all_homed(self, homed):
        self._set_pill(
            self.lbl_homed,
            "HOMED" if homed else "NOT HOMED",
            OK if homed else WARN,
        )

    def _on_mode(self, mode_name):
        self._current_mode = mode_name
        self._set_mode_label(mode_name)
        if mode_name == "AUTO":
            self._set_keyboard_visible(False)

    def _set_mode_label(self, mode_name):
        self._set_pill(self.lbl_mode, mode_name, BROTHER_BLUE)

    def _on_file_loaded(self, w, filename):
        base = os.path.basename(filename) if filename else "No Program"
        self.lbl_program.setText(base)

    def _on_tool_changed(self, w, tool_number):
        self.lbl_tool.setText(f"T{tool_number}")

    def _on_spindle_changed(self, w, num, state, speed, up):
        self.lbl_rpm.setText(f"{int(abs(speed))} RPM")

    def _hal_value(self, name, default=False):
        """Read a HAL pin/signal without allowing a missing signal to break UI."""
        if hal is None:
            return default
        try:
            return hal.get_value(name)
        except Exception:
            return default

    def _poll_hal_signals(self):
        """Reflect the reviewed machine I/O nets in the status widgets."""
        estop = bool(self._hal_value("estop-ext"))
        mcc_ok = bool(self._hal_value("mcc-power-ok"))
        spindle_ready = bool(self._hal_value("spindle-drive-ready"))
        fault_1 = bool(self._hal_value("spindle-drive-fault-1"))
        fault_2 = bool(self._hal_value("spindle-drive-fault-2"))

        self._set_pill(
            self.lbl_estop,
            "ESTOP RESET" if estop else "ESTOP ACTIVE",
            OK if estop else ALARM,
        )
        self._set_pill(
            self.lbl_motors,
            "MCC ON" if mcc_ok else "MOTORS OFF",
            OK if mcc_ok else BORDER,
        )

        alarm = fault_1 or fault_2
        alarm_text = "SPINDLE DRIVE FAULT" if alarm else (
            "SPINDLE READY" if spindle_ready else "SPINDLE NOT READY"
        )
        self._set_pill(self.lbl_alarm, alarm_text, ALARM if alarm else (OK if spindle_ready else WARN))

        actual_rpm = float(self._hal_value("spindle.0.speed-in", 0.0)) * 60.0
        self.lbl_rpm.setText(f"{int(abs(actual_rpm))} RPM")
        self._set_indicator(self.ind_coolant, self._hal_value("coolant-pump-on"))
        self._set_indicator(self.ind_washdown, self._hal_value("coolant-valve-flood-gun-switch"))
        self._set_indicator(self.ind_light, self._hal_value("work-light-enable"))
        self._set_indicator(self.ind_single_block, self._hal_value("single-block-selected"))
        self._set_indicator(self.ind_optional_stop, self._hal_value("hmi-button-4-led"))

        # Keep the diagnostics and ATC pages tied to the actual reviewed HAL
        # nets.  These pages are read-only, so displaying missing pins as OFF
        # is safe during simulation or before the hardware component loads.
        signals = (
            ("E-stop status", "estop-ext"),
            ("MCC status", "mcc-status"),
            ("MCC power permitted", "mcc-power-ok"),
            ("Spindle drive ready", "spindle-drive-ready"),
            ("Spindle at speed", "spindle-speed-reached"),
            ("Spindle accurate stop", "spindle-accurate-stop-in-place"),
            ("Spindle fault 1", "spindle-drive-fault-1"),
            ("Spindle fault 2", "spindle-drive-fault-2"),
            ("Z home", "home-z"),
            ("Z tool-change position", "z-atc-tool-change-position"),
            ("ATC zero/zone", "atc-carousel-zero-zone-switch"),
            ("ATC decel", "atc-tool-decel"),
            ("Z brake release command", "z-brake-release"),
            ("ATC CCW command", "atc-rotate-ccw"),
            ("ATC CW command", "atc-rotate-cw"),
            ("ATC free command", "atc-free"),
        )
        diag_lines = [f"{label}: {'ON' if bool(self._hal_value(name)) else 'OFF'}" for label, name in signals]
        diag_text = "\n".join(diag_lines)
        if getattr(self, "_last_diag_text", None) != diag_text:
            self.diag_view.setPlainText(diag_text)
            self._last_diag_text = diag_text

        bcd = sum((1 << bit) * int(bool(self._hal_value(name))) for bit, name in enumerate(
            ("atc-tool-bcd1", "atc-tool-bcd2", "atc-tool-bcd3", "atc-tool-bcd4")
        ))
        atc_text = (
            f"Displayed tool code: {bcd}\n"
            f"Z tool-change position: {'ON' if self._hal_value('z-atc-tool-change-position') else 'OFF'}\n"
            f"Carousel zero/zone: {'ON' if self._hal_value('atc-carousel-zero-zone-switch') else 'OFF'}\n"
            f"Decel: {'ON' if self._hal_value('atc-tool-decel') else 'OFF'}\n"
            f"CCW: {'ON' if self._hal_value('atc-rotate-ccw') else 'OFF'}  "
            f"CW: {'ON' if self._hal_value('atc-rotate-cw') else 'OFF'}  "
            f"Free: {'ON' if self._hal_value('atc-free') else 'OFF'}"
        )
        if getattr(self, "_last_atc_text", None) != atc_text:
            self.atc_view.setPlainText(atc_text)
            self._last_atc_text = atc_text

    def _poll_runtime_values(self):
        self._poll_hal_signals()
        try:
            pos = STATUS.get_position()
            if pos:
                rel = pos[0]
                self.lbl_x.setText(f"{rel[0]:+0.4f}")
                self.lbl_y.setText(f"{rel[1]:+0.4f}")
                self.lbl_z.setText(f"{rel[2]:+0.4f}")
        except Exception:
            pass

        feed = int(STATUS.stat.feedrate * 100) if hasattr(STATUS, "stat") else 100
        rapid = (
            int(getattr(STATUS.stat, "rapidrate", 0.25) * 100)
            if hasattr(STATUS, "stat")
            else 25
        )
        spindle = (
            int(
                getattr(STATUS.stat, "spindle", [{"override": 1.0}])[0].get(
                    "override", 1.0
                )
                * 100
            )
            if hasattr(STATUS, "stat")
            else 100
        )
        self._set_override_values(feed, rapid, spindle)

    def _set_override_values(self, feed, rapid, spindle):
        self.bar_feed.setValue(max(0, min(feed, 200)))
        self.bar_rapid.setValue(max(0, min(rapid, 100)))
        self.bar_spindle.setValue(max(0, min(spindle, 200)))
        self.lbl_feed_pct.setText(f"{feed}%")
        self.lbl_rapid_pct.setText(f"{rapid}%")
        self.lbl_spindle_pct.setText(f"{spindle}%")

    def _set_indicator(self, widget, state):
        widget.setProperty("state", "on" if state else "off")
        widget.style().unpolish(widget)
        widget.style().polish(widget)
