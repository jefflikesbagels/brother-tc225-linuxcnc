"""Portrait operator screen. Machine sequencing remains in HAL/ClassicLadder."""
from pathlib import Path
import sys
import math
import re
from PyQt5 import QtCore, QtGui, QtWidgets
import hal
import linuxcnc
from qtvcp.core import Action, Status, Info
from qtvcp import logger

CONFIG = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(CONFIG / 'qtvcp/screens/brother_tc225'))
sys.path.insert(0, str(CONFIG / 'atc'))
from gui_storage import UIStorage
from portrait_widgets import PositionTable, TouchKeyboard, Turret
from run_chain import RunChain
from program_panel import ProgramPanel
from tool_panel import ToolPanel
from signal_map import Reader, inventory, level, HEALTH, WATCHDOG
from pocket_map import PocketMap, MapError

STATUS = Status()
ACTION = Action()
INFO = Info()
LOG = logger.getLogger(__name__)
REQUESTS = tuple(f'hmi-request-{n}' for n in range(1, 9)) + ('cycle-start-request', 'cycle-stop-request')
HMI = (
    ('Auto', 'hmi-button-1-led'), ('Jog mode', 'hmi-button-2-led'),
    ('MDI', 'MDI-mode'), ('Optional stop', 'hmi-button-4-led'),
    ('Work light', 'work-light-enable'), ('Flood / gun', 'coolant-washdown-selected'),
    ('Single block', 'single-block-selected'), ('Coolant pump', 'coolant-pump-on'),
)


class HandlerClass(QtCore.QObject):
    def __init__(self, halcomp, widgets, paths):
        super().__init__(widgets)
        self.hal, self.w, self.paths = halcomp, widgets, paths
        self.config = Path(paths.CONFIGPATH)
        self.reader = Reader(hal)
        self.storage = UIStorage()
        self.page = 'Run'
        self.online = False
        self.busy = False
        self._mode = None
        self._last_diag = None
        self._last_error = ''
        self._pins = {}
        self._releases = {}
        self._macro_cache = {}
        try:
            self.atc_map = PocketMap.load(self.config / 'atc/pockets.csv')
        except (MapError, OSError):
            self.atc_map = None

    def initialized__(self):
        for name in REQUESTS:
            pin = self.hal.newpin(name, hal.HAL_BIT, hal.HAL_OUT)
            pin.set(False)
            self._pins[name] = pin
        self.w.setStyleSheet((self.config / 'brother_tc225_dark.qss').read_text())
        self.w.setWindowFlags(self.w.windowFlags() | QtCore.Qt.FramelessWindowHint)
        self.w.setWindowTitle('Brother TC-225 • Portrait')
        self.w.installEventFilter(self)
        self._build()
        STATUS.connect('error', self._error)
        STATUS.connect('file-loaded', lambda sender, filename: self.program.confirm_loaded(filename))
        QtWidgets.QApplication.instance().focusChanged.connect(self._focus_changed)
        self.timer = QtCore.QTimer(self.w)
        self.timer.timeout.connect(self._poll)
        self.timer.start(200)
        self._poll()
        LOG.info('Portrait screen loaded: ' + __file__)

    def _label(self, text, parent=None):
        label = QtWidgets.QLabel(text, parent)
        label.setWordWrap(True)
        return label

    def _button(self, text, callback=None):
        button = QtWidgets.QPushButton(text)
        button.setFocusPolicy(QtCore.Qt.NoFocus)
        if callback:
            button.clicked.connect(callback)
        return button

    def _build(self):
        root = self.w.portrait_root
        brand = QtWidgets.QHBoxLayout()
        title = self._label('BROTHER  TC-225')
        title.setObjectName('brand')
        brand.addWidget(title, 1)
        brand.addWidget(self._button('×', self.w.close))
        root.addLayout(brand)
        strip = QtWidgets.QHBoxLayout()
        strip.setContentsMargins(18, 0, 18, 0)
        self.pills = {}
        for key in ('estop', 'power', 'homed', 'mode'):
            pill = self._label('—')
            pill.setAlignment(QtCore.Qt.AlignCenter)
            pill.setFixedHeight(62)
            strip.addWidget(pill, 1)
            self.pills[key] = pill
        root.addLayout(strip)
        self.dro = PositionTable()
        root.addWidget(self.dro)
        nav = QtWidgets.QHBoxLayout()
        nav.setContentsMargins(18, 0, 18, 0)
        self.nav = {}
        for name in ('Run', 'Edit', 'MDI', 'Macros', 'Tools', 'ATC', 'Diagnostics'):
            button = self._button(name, lambda checked=False, n=name: self.navigate(n))
            button.setCheckable(True)
            nav.addWidget(button)
            self.nav[name] = button
        root.addLayout(nav)
        self.stack = QtWidgets.QStackedWidget()
        root.addWidget(self.stack, 1)
        self.pages, self.layouts = {}, {}
        for name in self.nav:
            page = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(page)
            layout.setContentsMargins(24, 0, 24, 0)
            self.stack.addWidget(page)
            self.pages[name], self.layouts[name] = page, layout
        self._run_page()
        self.program = ProgramPanel(storage=self.storage)
        self.layouts['Edit'].addWidget(self.program)
        self.program.loadRequested.connect(self._load_program)
        self.program.can_replace = self._can_replace_program
        self.program.dialogOpened.connect(self._dialog_opened)
        self.program.dialogClosed.connect(self._dialog_closed)
        self._mdi_page()
        self._macros_page()
        self.turret = Turret()
        self.layouts['ATC'].addWidget(self.turret, 1)
        self.atc_status = self._label('')
        self.layouts['ATC'].addWidget(self.atc_status)
        self.tools = ToolPanel(source=self.config / 'tool.tbl',
                              draft=self.config / 'qtvcp/screens/brother_tc225/tool_table.draft.tbl',
                              storage=self.storage, allowed_apply=self._allow_tool_apply,
                              native_metric=INFO.MACHINE_IS_METRIC)
        self.tools.applied.connect(ACTION.RELOAD_TOOLTABLE)
        self.layouts['Tools'].addWidget(self.tools)
        self._diagnostics_page()
        self.bottom = QtWidgets.QStackedWidget()
        self.bottom.setFixedHeight(440)
        self.keyboard = TouchKeyboard()
        self.bottom.addWidget(self.keyboard)
        self.bottom.addWidget(self.program.run_view)
        self.bottom.addWidget(QtWidgets.QWidget())
        root.addWidget(self.bottom)
        self.notice = self._label('')
        self.notice.setObjectName('notice')
        footer = QtWidgets.QHBoxLayout()
        footer.addWidget(self.notice, 1)
        self.latency = self._label('Servo jitter — µs\nPeak |jitter| — µs')
        self.latency.setObjectName('latency')
        self.latency.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self.latency.setMinimumWidth(265)
        self.latency.setToolTip('Servo scheduling error relative to the configured period.\n'
                               'Positive = late; negative = early. Display sampled every 200 ms.\n'
                               'Peak absolute error is captured every servo cycle since HAL startup.\n'
                               'This is not Mesa round-trip time or GUI refresh latency.')
        footer.addWidget(self.latency)
        root.addLayout(footer)
        self.navigate('Run')

    def _run_page(self):
        layout = self.layouts['Run']
        self.opengl_enabled = (INFO.INI.find('DISPLAY', 'ENABLE_OPENGL') or '1').strip().lower() not in ('0', 'false', 'no')
        if self.opengl_enabled:
            from qtvcp.widgets.gcode_graphics import GCodeGraphics
            class MachineEnvelopeGraphics(GCodeGraphics):
                """Use the measured machine envelope for the initial view."""
                def extents_info(self):
                    limits = self.soft_limits()
                    mid = tuple((low + high) / 2.0 for low, high in zip(*limits))
                    size = tuple(max(1.0, high - low) for low, high in zip(*limits))
                    return mid, size

            self.graphics = MachineEnvelopeGraphics(self.w)
            self.graphics.colors['back'] = (.106, .118, .125)
            self.graphics.hal_init('program_graphics')
            if hasattr(self.graphics, 'set_current_view'):
                self.graphics.set_current_view()
        else:
            self.graphics = self._label('Toolpath graphics temporarily disabled for latency comparison')
            self.graphics.setAlignment(QtCore.Qt.AlignCenter)
        self.graphics.setObjectName('program_graphics')
        self.graphics.setMinimumSize(200, 150)
        LOG.info('OpenGL toolpath viewer enabled: ' + str(self.opengl_enabled))
        views = QtWidgets.QHBoxLayout()
        views.addWidget(self._label('PROGRAM / TOOLPATH'), 1)
        for name, view in (('Top', 'z'), ('ISO', 'p'), ('+', 'zoom-in'), ('−', 'zoom-out')):
            button = self._button(name, lambda checked=False, v=view: ACTION.SET_GRAPHICS_VIEW(v))
            button.setEnabled(self.opengl_enabled)
            views.addWidget(button)
        layout.addLayout(views)
        layout.addWidget(self.graphics, 1)
        self.run_status = self._label('Program: —')
        layout.addWidget(self.run_status)
        self.override_status = self._label('Overrides: —')
        layout.addWidget(self.override_status)
        self.hmi_buttons = []
        hmi = QtWidgets.QGridLayout()
        for n, (text, signal) in enumerate(HMI, 1):
            button = self._button(f'{n} · {text}', lambda checked=False, i=n: self._request(f'hmi-request-{i}'))
            button.setToolTip(f'Physical HMI button {n}; status: {signal}')
            hmi.addWidget(button, (n - 1) // 4, (n - 1) % 4)
            self.hmi_buttons.append(button)
        layout.addLayout(hmi)
        cycle = QtWidgets.QHBoxLayout()
        self.start = self._button('Cycle start', lambda: self._request('cycle-start-request'))
        self.stop = self._button('Cycle stop', lambda: self._request('cycle-stop-request'))
        cycle.addWidget(self.start)
        cycle.addWidget(self.stop)
        layout.addLayout(cycle)

    def _mdi_page(self):
        layout = self.layouts['MDI']
        layout.addWidget(self._label('MDI COMMAND'))
        self.mdi = QtWidgets.QLineEdit()
        self.mdi.setMinimumHeight(60)
        layout.addWidget(self.mdi)
        self.execute = self._button('Execute', self._execute_mdi)
        layout.addWidget(self.execute)
        self.mdi_history = QtWidgets.QPlainTextEdit()
        self.mdi_history.setReadOnly(True)
        layout.addWidget(self.mdi_history, 1)
        # Enter only edits/focuses text. A separate explicit click executes MDI.

    def _macros_page(self):
        layout = self.layouts['Macros']
        layout.addWidget(self._label('MACRO VARIABLES'))
        self.macro_filter = 'all'
        filters = QtWidgets.QHBoxLayout()
        for text, key in (('All', 'all'), ('#1–#30', 'local'),
                          ('#100–#199', 'nonpersistent'), ('#500–#999', 'persistent')):
            button = self._button(text, lambda checked=False, value=key: self._set_macro_filter(value))
            button.setCheckable(True)
            button.setChecked(key == 'all')
            filters.addWidget(button)
        layout.addLayout(filters)
        self.macros = QtWidgets.QTableWidget(0, 6)
        self.macros.setHorizontalHeaderLabels(('Variable', 'Value', 'Variable', 'Value', 'Variable', 'Value'))
        self.macros.setEditTriggers(QtWidgets.QAbstractItemView.DoubleClicked |
                                    QtWidgets.QAbstractItemView.EditKeyPressed)
        self.macros.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.macros.verticalHeader().hide()
        self.macros.verticalHeader().setDefaultSectionSize(46)
        header = self.macros.horizontalHeader()
        for column in (1, 3, 5):
            header.setSectionResizeMode(column, QtWidgets.QHeaderView.Stretch)
        for column in (0, 2, 4):
            self.macros.setColumnWidth(column, 125)
        self.macros.itemChanged.connect(self._macro_changed)
        self._load_macro_file_values()
        layout.addWidget(self.macros, 1)

    @staticmethod
    def _macro_indices(length):
        return ([*range(1, min(31, length)),
                 *range(100, min(200, length)),
                 *range(500, min(1000, length))])

    def _set_macro_filter(self, selected):
        self.macro_filter = selected
        for button in self.layouts['Macros'].parentWidget().findChildren(QtWidgets.QPushButton):
            if button.text() in ('All', '#1–#30', '#100–#199', '#500–#999'):
                button.setChecked({'All': 'all', '#1–#30': 'local',
                                   '#100–#199': 'nonpersistent',
                                   '#500–#999': 'persistent'}[button.text()] == selected)
        self._update_macros()

    def _filtered_macro_indices(self, length):
        ranges = {'local': range(1, min(31, length)),
                  'nonpersistent': range(100, min(200, length)),
                  'persistent': range(500, min(1000, length))}
        if self.macro_filter == 'all':
            return self._macro_indices(length)
        return list(ranges[self.macro_filter])

    def _update_macros(self):
        if self.macros.state() == QtWidgets.QAbstractItemView.EditingState:
            return
        parameters = getattr(STATUS.stat, 'parameters', None)
        try:
            values = list(parameters) if parameters is not None else []
        except (TypeError, ValueError):
            values = []
        # linuxcnc.stat in released LinuxCNC builds does not expose the
        # interpreter parameter array. Keep the requested variables visible
        # with cached values; persistent values are seeded from PARAMETER_FILE.
        if len(values) < 1000:
            values.extend([0.0] * (1000 - len(values)))
            for index, value in self._macro_cache.items():
                values[index] = value
        indices = self._filtered_macro_indices(len(values))
        self.macros.blockSignals(True)
        columns = 3
        self.macros.setRowCount((len(indices) + columns - 1) // columns)
        self.macros.clearContents()
        try:
            for position, index in enumerate(indices):
                row, group = divmod(position, columns)
                variable_column = group * 2
                value = values[index]
                text = '—' if value is None else f'{float(value):.6f}'.rstrip('0').rstrip('.')
                variable = QtWidgets.QTableWidgetItem(f'#{index}')
                variable.setFlags(variable.flags() & ~QtCore.Qt.ItemIsEditable)
                self.macros.setItem(row, variable_column, variable)
                self.macros.setItem(row, variable_column + 1, QtWidgets.QTableWidgetItem(text))
        finally:
            self.macros.blockSignals(False)

    def _load_macro_file_values(self):
        filename = getattr(INFO, 'PARAMETER_FILE', None)
        if not filename:
            return
        path = Path(filename).expanduser()
        if not path.is_absolute():
            path = self.config / path
        try:
            for line in path.read_text().splitlines():
                match = re.match(r'\s*#?(\d+)\s*=\s*([-+0-9.eE]+)', line)
                if match:
                    index = int(match.group(1))
                    if index in self._macro_indices(1000):
                        self._macro_cache[index] = float(match.group(2))
        except (OSError, UnicodeError, ValueError):
            return

    def _macro_changed(self, item):
        if item.column() not in (1, 3, 5) or getattr(self, '_updating_macro', False):
            return
        variable = self.macros.item(item.row(), item.column() - 1)
        if variable is None:
            return
        try:
            index = int(variable.text().lstrip('#'))
            value = float(item.text().strip())
            if not math.isfinite(value) or index not in self._macro_indices(1000):
                raise ValueError
        except (TypeError, ValueError):
            self._update_macros()
            self.notice.setText('Macro value must be a finite number')
            return
        if not self._allow_mdi():
            self._update_macros()
            self.notice.setText('Macro changes require an idle, enabled, homed machine with MCC ON')
            return
        self._updating_macro = True
        try:
            ACTION.CALL_MDI(f'#{index} = {value:.12g}')
            self._macro_cache[index] = value
            item.setText(f'{value:.6f}'.rstrip('0').rstrip('.'))
            self.notice.setText(f'Macro #{index} write requested')
        except (linuxcnc.error, RuntimeError, ValueError) as error:
            self._update_macros()
            self.notice.setText('Macro write failed: ' + str(error))
        finally:
            self._updating_macro = False

    def _diagnostics_page(self):
        layout = self.layouts['Diagnostics']
        self.run_chain = RunChain()
        layout.addWidget(self.run_chain)
        self.diag_rows = inventory(self.config)
        self.diag_rows += self.reader.pendant()
        self.diag_rows += HEALTH
        self.filter = QtWidgets.QComboBox()
        self.filter.addItems(('All boards', 'Mesa', '7i76EU', '7i84', '7i84U', '7i85', '7i73'))
        self.filter.currentTextChanged.connect(self._filter_diagnostics)
        layout.addWidget(self.filter)
        self.diag = QtWidgets.QTableWidget(len(self.diag_rows), 4)
        self.diag.setHorizontalHeaderLabels(('Board', 'Connection', 'Signal', 'State'))
        self.diag.horizontalHeaderItem(3).setTextAlignment(QtCore.Qt.AlignCenter)
        self.diag.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.diag.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        self.diag.setWordWrap(False)
        self.diag.verticalHeader().hide()
        self.diag.verticalHeader().setDefaultSectionSize(48)
        self.diag.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.diag.setColumnWidth(0, 100)
        self.diag.setColumnWidth(2, 260)
        self.diag.setColumnWidth(3, 135)
        for row, item in enumerate(self.diag_rows):
            for col, value in enumerate((item.group, item.label, item.name, 'Unavailable')):
                cell = QtWidgets.QTableWidgetItem(value)
                if col == 3:
                    cell.setTextAlignment(QtCore.Qt.AlignCenter)
                cell.setToolTip(item.pin + (' · Commanded output; no load feedback' if item.output else ''))
                self.diag.setItem(row, col, cell)
        layout.addWidget(self.diag, 1)

    def _filter_diagnostics(self, group):
        for row, item in enumerate(self.diag_rows):
            self.diag.setRowHidden(row, group != 'All boards' and item.group != group)

    def navigate(self, name):
        self.page = name
        self.stack.setCurrentWidget(self.pages[name])
        for key, button in self.nav.items():
            button.setChecked(key == name)
        self.bottom.setVisible(name not in ('ATC', 'Diagnostics'))
        if name in ('MDI', 'Edit', 'Macros', 'Tools'):
            self.bottom.setCurrentWidget(self.keyboard)
            target = {'MDI': self.mdi, 'Edit': self.program.editor}.get(name)
            self.keyboard.set_target(target)
            if target:
                target.setFocus()
        elif name == 'Run':
            self.bottom.setCurrentWidget(self.program.run_view)
        else:
            self.bottom.setCurrentIndex(2)

    def _dialog_opened(self, dialog):
        # Keep touch entry available inside the modal file picker.
        self.bottom.removeWidget(self.keyboard)
        self.keyboard.setParent(dialog)
        layout = dialog.layout()
        layout.addWidget(self.keyboard, layout.rowCount(), 0, 1, layout.columnCount())
        self.keyboard.show()
        dialog.resize(1000, 1250)

    def _dialog_closed(self, dialog):
        dialog.layout().removeWidget(self.keyboard)
        self.keyboard.setParent(self.bottom)
        self.bottom.insertWidget(0, self.keyboard)
        self.navigate(self.page)

    def _focus_changed(self, old, new):
        if self.page in ('MDI', 'Edit', 'Macros', 'Tools') and isinstance(
                new, (QtWidgets.QLineEdit, QtWidgets.QPlainTextEdit, QtWidgets.QTextEdit)):
            if not new.isReadOnly():
                self.keyboard.set_target(new)

    def _pill(self, key, text, good=None):
        color = '#31363b' if good is None else '#237b45' if good else '#ba3030'
        border = color if good is not False else '#f6c65b'
        self.pills[key].setText(text)
        self.pills[key].setStyleSheet(f'background:{color}; border:2px solid {border}; padding:8px; font-weight:bold;')

    def _indicator(self, button, value):
        state = 'unknown' if value is None else 'on' if value else 'off'
        if button.property('signalState') != state:
            button.setProperty('signalState', state)
            button.style().unpolish(button)
            button.style().polish(button)

    def _poll(self):
        self.reader.begin()
        try:
            STATUS.stat.poll()
            self.online = True
            self.busy = STATUS.stat.interp_state != linuxcnc.INTERP_IDLE
            self._status_values()
        except (linuxcnc.error, RuntimeError) as error:
            self.online = False
            self.busy = True
            self.notice.setText('LinuxCNC status unavailable: ' + str(error))
            for key in self.pills:
                self._pill(key, key.upper() + ' —')
            self.dro.set_positions()
            self.dro.set_rates()
        self._field_values()
        if self.reader.watchdog is not False:
            self.notice.setText('Mesa watchdog fault · Field feedback unavailable' if self.reader.watchdog
                                else 'Mesa watchdog status unavailable · Field feedback unavailable')
        enabled = self.online and STATUS.stat.task_state == linuxcnc.STATE_ON
        for i, button in enumerate(self.hmi_buttons):
            button.setEnabled(self.online and self.reader.watchdog is False
                              and (enabled if i >= 4 else not self.busy))
        self.start.setEnabled(enabled and self.reader.get('mcc-status') is True)
        self.stop.setEnabled(self.online)
        self.execute.setEnabled(self._allow_mdi())
        self.tools.set_apply_enabled(self._allow_tool_apply())
        self._latency_values()

    def _latency_values(self):
        # CPU timing remains useful even when the Mesa watchdog has tripped.
        # timedelta exports nanoseconds; motion's clock-count pins do not.
        try:
            if not self.online:
                raise RuntimeError('LinuxCNC status unavailable')
            current = self.reader.backend.get_value('servo-timing.current-error')
            peak = self.reader.backend.get_value('servo-timing.jitter')
            self.latency.setText(f'Servo jitter {current / 1000:+.1f} µs\n'
                                 f'Peak |jitter| {peak / 1000:.1f} µs')
        except (RuntimeError, ValueError, TypeError, AttributeError):
            self.latency.setText('Servo jitter — µs\nPeak |jitter| — µs')

    def _status_values(self):
        stat = STATUS.stat
        self.tools.set_metric_mode(STATUS.is_metric_mode())
        machine, work, dtg = STATUS.get_position()
        self.dro.set_positions(machine[:3], work[:3], dtg[:3])
        wcs = {1:'G54', 2:'G55', 3:'G56', 4:'G57', 5:'G58', 6:'G59', 7:'G59.1', 8:'G59.2', 9:'G59.3'}.get(stat.g5x_index)
        self.dro.set_work_offset(wcs)
        self.dro.set_modals(stat.gcodes, wcs)
        speed = self.reader.get('spindle-vel-fb-rps')
        self.dro.set_rates(None if speed is None else abs(speed) * 60, stat.current_vel * 60)
        self._pill('estop', 'E-STOP' if stat.estop else 'E-STOP OK', not stat.estop)
        power = self.reader.get('mcc-status')
        self._pill('power', 'MCC —' if power is None else 'MCC ON' if power else 'MCC OFF', power)
        homed = all(stat.homed[n] for n in range(3))
        self._pill('homed', 'HOMED' if homed else 'NOT HOMED', homed)
        mode = {linuxcnc.MODE_MANUAL:'JOG', linuxcnc.MODE_MDI:'MDI', linuxcnc.MODE_AUTO:'AUTO'}.get(stat.task_mode, '—')
        self._pill('mode', 'MODE: ' + mode)
        # Physical mode changes update the status pill only. They do not
        # navigate the operator away from the page currently being viewed.
        self._mode = mode
        cycle = 'PAUSED' if stat.paused else 'RUNNING' if self.busy else 'IDLE'
        tool = stat.tool_in_spindle if stat.tool_in_spindle >= 0 else '—'
        self.run_status.setText(f'{Path(stat.file).name if stat.file else "No program loaded"} · {cycle} · Tool {tool} · To go {stat.distance_to_go:.3f} mm')
        self.override_status.setText(f'Overrides: Feed {stat.feedrate * 100:.0f}%   Rapid {stat.rapidrate * 100:.0f}%   Spindle {stat.spindle[0]["override"] * 100:.0f}%')
        self.program.set_execution_state(stat.file, self.busy)
        line = stat.motion_line if self.busy else None
        self.program.set_running_program(stat.file, line)
        switches = '  '.join(f'{axis}: home {level(self.reader.get("home-"+axis.lower()))}, − {level(self.reader.get("min-"+axis.lower()))}, + {level(self.reader.get("max-"+axis.lower()))}' for axis in 'XYZ')
        self._update_macros()
        self.notice.setText(self._last_error or 'LinuxCNC: no recent messages')

    def _field_values(self):
        for button, (_, signal) in zip(self.hmi_buttons, HMI):
            self._indicator(button, self.reader.get(signal))
        self._indicator(self.start, self.reader.get('cycle-start-led'))
        self._indicator(self.stop, self.reader.get('cycle-stop-led'))
        selector = self.reader.get('coolant-washdown-selected')
        self.hmi_buttons[5].setText('6 · ' + ('Flood / gun —' if selector is None else 'Gun selected' if selector else 'Flood selected'))
        bits = [self.reader.get(f'atc-tool-bcd{weight}') for weight in (1, 2, 4, 8)]
        code = None if any(v is None for v in bits) else sum(int(b) * weight for b, weight in zip(bits, (1, 2, 4, 8)))
        mapped = self.atc_map.decode(code) if self.atc_map is not None and code is not None else None
        z = STATUS.stat.actual_position[2] if self.online else None
        self.turret.set_feedback(code=code, position=None if mapped is None else mapped.position,
                                z=z, home_reached=self.reader.get('home-z'),
                                change_reached=self.reader.get('atc-zero-switch'),
                                zone_reached=self.reader.get('atc-area-switch'),
                                ccw=self.reader.get('atc-rotate-ccw'), cw=self.reader.get('atc-rotate-cw'),
                                free=self.reader.get('atc-free'), tool=STATUS.stat.tool_in_spindle if self.online else None)
        self.atc_status.setText('ATC Area: ' + level(self.reader.get('atc-area-switch')) + ' · Decel: ' + level(self.reader.get('atc-tool-decel')) + '\nDrive ready: ' + level(self.reader.get('spindle-drive-ready')) + ' · At speed: ' + level(self.reader.get('spindle-speed-reached')) + ' · Orient complete: ' + level(self.reader.get('spindle-accurate-stop-in-place')))
        self.run_chain.set_feedback(self.reader)
        for row, item in enumerate(self.diag_rows):
            value = level(self.reader.get(item.name))
            cell = self.diag.item(row, 3)
            if cell.text() != value:
                cell.setText(value)
            color = {'ON': '#238636', 'OFF': '#b83232'}.get(value)
            background = QtGui.QBrush(QtGui.QColor(color)) if color else QtGui.QBrush()
            if cell.background() != background:
                cell.setBackground(background)

    def _request(self, name):
        # Requests share the physical button debounce, toggles and cycle logic.
        # There is deliberately no MCC/servo-enable request pin or command here.
        if name not in self._pins or not self.online:
            return
        if name == 'cycle-start-request' and not self.start.isEnabled():
            return
        if name.startswith('hmi-request-') and not self.hmi_buttons[int(name.rsplit('-', 1)[1]) - 1].isEnabled():
            return
        if name in self._releases:
            return
        self._pins[name].set(True)
        timer = QtCore.QTimer(self.w)
        timer.setSingleShot(True)
        def release():
            self._pins[name].set(False)
            self._releases.pop(name, None)
            timer.deleteLater()
        timer.timeout.connect(release)
        self._releases[name] = timer
        timer.start(150)

    def _allow_mdi(self):
        return (self.online and not self.busy and STATUS.stat.task_state == linuxcnc.STATE_ON
                and self.reader.get('mcc-status') is True and STATUS.is_all_homed())

    def _execute_mdi(self):
        self._poll()
        if not self._allow_mdi():
            return
        command = self.mdi.text().strip()
        if command:
            ACTION.CALL_MDI(command)
            self.mdi_history.appendPlainText('> ' + command)
            self.mdi.clear()

    def _can_replace_program(self, path):
        try:
            STATUS.stat.poll()
        except (linuxcnc.error, RuntimeError):
            return False
        current = Path(STATUS.stat.file).resolve() if STATUS.stat.file else None
        return STATUS.stat.interp_state == linuxcnc.INTERP_IDLE or path != current

    def _load_program(self, path):
        self._poll()
        if self.online and not self.busy:
            ACTION.OPEN_PROGRAM(path)
        else:
            QtWidgets.QMessageBox.warning(self.w, 'Load program', 'Wait for the interpreter to become idle.')

    def _allow_tool_apply(self):
        # Editing drafts is always possible; applying offsets requires stopped,
        # disabled machine with confirmed MCC off and zero spindle feedback.
        try:
            STATUS.stat.poll()
        except (linuxcnc.error, RuntimeError):
            return False
        try:
            if self.reader.backend.get_value(WATCHDOG) is not False:
                return False
            mcc = self.reader.backend.get_value('mcc-status')
            speed = self.reader.backend.get_value('spindle-vel-fb-rps')
        except (RuntimeError, ValueError):
            return False
        return (self.online and STATUS.stat.interp_state == linuxcnc.INTERP_IDLE
                and STATUS.stat.task_state != linuxcnc.STATE_ON
                and mcc is False and speed == 0)

    def _error(self, sender, kind, message):
        self._last_error = 'LinuxCNC: ' + str(message)
        if hasattr(self, 'notice'):
            self.notice.setText(self._last_error)

    def eventFilter(self, obj, event):
        if obj is self.w and event.type() == QtCore.QEvent.Close:
            if hasattr(self, 'program'):
                if not self.program.ask_close() or not self.tools.ask_close():
                    event.ignore()
                    return True
        return False

    def closing_cleanup__(self):
        self.timer.stop()
        for pin in self._pins.values():
            pin.set(False)


def get_handlers(halcomp, widgets, paths):
    return [HandlerClass(halcomp, widgets, paths)]
