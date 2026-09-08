"""Offline Qt integration: actual UI/handler, fake status and HAL, no machine calls."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'qtvcp/screens/brother_tc225'))
sys.path.insert(0, str(ROOT / 'qtvcp/screens/brother_tc225'))
from qtvcp import logger
logger.initBaseLogger('portrait-test', log_file='/tmp/tc225-portrait-test.log')
from PyQt5 import QtWidgets, QtCore, uic
from qtvcp.qt_makegui import VCPWindow
from qtvcp.core import Path as QtPath
import brother_tc225_handler as module
import linuxcnc
from signal_map import inventory, WATCHDOG
from gui_storage import UIStorage

app = QtWidgets.QApplication([])

class FakePin:
    def __init__(self): self.value = None
    def set(self, value): self.value = value

class FakeHAL:
    def __init__(self): self.pins = {}
    def newpin(self, name, *args):
        self.pins[name] = FakePin()
        return self.pins[name]

class Backend:
    def __init__(self):
        self.values = {item.name: False for item in inventory(ROOT)}
        self.values.update({'spindle-vel-fb-rps': 0., 'mcc-status': False, 'mcc-power-ok': False})
        self.values[WATCHDOG] = False
        self.values.update({'servo-timing.current-error': 47700, 'servo-timing.jitter': 55000})
    def get_value(self, key):
        if key not in self.values: raise RuntimeError(key)
        return self.values[key]
    def get_info_pins(self): return []

class FakeStatus:
    def __init__(self):
        self.metric = True
        self.stat = SimpleNamespace(poll=lambda: None, interp_state=linuxcnc.INTERP_IDLE,
            task_state=linuxcnc.STATE_ESTOP, task_mode=linuxcnc.MODE_MANUAL,
            estop=True, homed=[False]*3, actual_position=[10.,20.,30.],
            g5x_index=1, g5x_offset=[1.,2.,3.], current_vel=0., paused=False,
            tool_in_spindle=-1, file='', distance_to_go=0., feedrate=1.,rapidrate=1.,
            spindle=[{'override':1.}],motion_line=0, parameters=[0.0] * 600,
            gcodes=[0, 17, 21, 90, 94, 40, 49, 64])
    def get_position(self): return ([10.,20.,30.], [9.,18.,27.], [0.,0.,0.])
    def connect(self,*args): pass
    def is_all_homed(self): return all(self.stat.homed)
    def is_metric_mode(self): return self.metric

class ForbiddenActions:
    def __getattr__(self, name):
        if name == 'RELOAD_TOOLTABLE': return lambda: None
        def fail(*args): raise AssertionError('Unexpected machine action: '+name)
        return fail

class FakeGraphics(QtWidgets.QWidget):
    def __init__(self,parent=None):
        super().__init__(parent); self.colors={}
    def hal_init(self,*args): pass

with tempfile.TemporaryDirectory() as temp:
    comp, backend, status = FakeHAL(), Backend(), FakeStatus()
    with patch.object(module, 'STATUS', status), patch.object(module, 'ACTION', ForbiddenActions()), \
         patch.object(module, 'INFO', SimpleNamespace(MACHINE_IS_METRIC=True, INI=SimpleNamespace(find=lambda *args: os.environ.get('TEST_OPENGL', '0')))), \
         patch.object(module, 'UIStorage', lambda: UIStorage(Path(temp))), \
         patch('qtvcp.widgets.gcode_graphics.GCodeGraphics', FakeGraphics):
        path = QtPath()
        path.CONFIGPATH = str(ROOT)
        path.BASENAME = 'brother_tc225'
        path.WORKINGDIR = str(ROOT)
        # Actual installed QtVCP loader is what previously failed without factory.
        window = VCPWindow(comp, path)
        methods, loaded_module, handler = window._load_handlers(
            [str(ROOT/'qtvcp/screens/brother_tc225/brother_tc225_handler.py')], comp, window)
        assert isinstance(handler, module.HandlerClass)
        assert callable(handler.call_user_command_)
        uic.loadUi(str(ROOT/'qtvcp/screens/brother_tc225/brother_tc225.ui'), window)
        handler.reader.backend = backend
        handler.initialized__()
        assert handler.opengl_enabled == (os.environ.get('TEST_OPENGL', '0') == '1')
        if not handler.opengl_enabled:
            assert isinstance(handler.graphics, QtWidgets.QLabel)
        handler.timer.stop()
        window.resize(1080,1856)
        window.show()
        app.processEvents()
        assert all(pin.value is False for pin in comp.pins.values())
        assert not handler.execute.isEnabled() and not handler.start.isEnabled()
        assert handler.pills['estop'].text() == 'E-STOP'
        assert handler.dro.values[0,2].text() == '+9.000'
        assert 'Plane G17' in handler.dro.modal_readout.text()
        assert 'Units G21' in handler.dro.modal_readout.text()
        macro_numbers = [int(handler.macros.item(row, column).text().lstrip('#'))
                         for row in range(handler.macros.rowCount())
                         for column in (0, 2, 4) if handler.macros.item(row, column)]
        assert macro_numbers == list(range(1, 31)) + list(range(100, 200)) + list(range(500, 1000))
        assert handler.macros.columnCount() == 6
        assert all(handler.macros.item(row, column + 1).text() == '0'
                   for row in range(handler.macros.rowCount())
                   for column in (0, 2, 4) if handler.macros.item(row, column))
        handler._set_macro_filter('persistent')
        filtered = [int(handler.macros.item(row, column).text().lstrip('#'))
                    for row in range(handler.macros.rowCount())
                    for column in (0, 2, 4) if handler.macros.item(row, column)]
        assert filtered == list(range(500, 1000))
        handler._set_macro_filter('all')
        status.metric = False
        handler._poll()
        assert not handler.tools.metric and handler.tools.units_label.text() == 'Offsets: inch'
        status.metric = True
        handler._poll()
        assert handler.tools.metric and handler.tools.units_label.text() == 'Offsets: mm'
        assert handler.latency.text() == 'Servo jitter +47.7 µs\nPeak |jitter| 55.0 µs'
        backend.values['servo-timing.current-error'] = -45000
        handler._poll()
        assert handler.latency.text() == 'Servo jitter -45.0 µs\nPeak |jitter| 55.0 µs'
        del backend.values['servo-timing.current-error']
        handler._poll()
        assert handler.latency.text() == 'Servo jitter — µs\nPeak |jitter| — µs'
        backend.values['servo-timing.current-error'] = 1800
        handler._poll()
        for page in handler.pages:
            handler.navigate(page)
            app.processEvents()
            assert handler.stack.currentWidget() is handler.pages[page]
            assert window.minimumSizeHint().width() <= 1080, (page, window.minimumSizeHint())
            assert window.minimumSizeHint().height() <= 1856, (page, window.minimumSizeHint())
            assert handler.bottom.isVisible() == (page not in ('ATC', 'Diagnostics'))
            if page in ('MDI','Edit','Macros','Tools'): assert handler.keyboard.isVisible()
            window.grab().save('/tmp/portrait-test-'+page.lower()+'.png')
        backend.values.update({'coolant-pump-on':True, 'coolant-washdown-selected':True,
                               'atc-tool-bcd1':True, 'atc-area-switch':True,
                               'spindle-vel-fb-rps':25.})
        handler._poll()
        assert handler.hmi_buttons[5].property('signalState') == 'on'
        assert handler.hmi_buttons[5].text() == '6 · Gun selected'
        assert handler.hmi_buttons[7].property('signalState') == 'on'
        assert handler.turret.spindle_height.zone_reached is True
        assert handler.turret.canvas.code == 1
        assert handler.turret.canvas.position == 1
        assert handler.dro.rate_readouts['S'].text() == 'S  1500 RPM'
        handler._error(None, None, 'synthetic interpreter message')
        assert handler.notice.text() == 'LinuxCNC: synthetic interpreter message'
        assert set(handler.dro.rate_readouts) == {'S', 'F', 'W'}
        # Boolean state colors follow live changes; unknown/numeric stay neutral.
        row = next(i for i, item in enumerate(handler.diag_rows) if item.name == 'mcc-status')
        cell = handler.diag.item(row, 3)
        for state, color in ((True, '#238636'), (False, '#b83232')):
            backend.values['mcc-status'] = state
            handler._poll()
            assert cell.background().color().name() == color
        backend.values['mcc-status'] = None
        handler._poll()
        assert cell.text() == 'Unavailable'
        assert cell.background().style() == QtCore.Qt.NoBrush
        del backend.values['mcc-status']
        handler._poll()
        assert handler.pills['power'].text() == 'MCC —'
        assert not handler.start.isEnabled()
        assert not handler.tools.apply_button.isEnabled()
        # All pins still false after navigation/status rendering.
        assert all(pin.value is False for pin in comp.pins.values())
        # Exercise request pulse on fake pins only, never hardware.
        handler._request('hmi-request-1')
        assert comp.pins['hmi-request-1'].value is True
        loop=QtCore.QEventLoop(); QtCore.QTimer.singleShot(250,loop.quit);loop.exec_()
        assert comp.pins['hmi-request-1'].value is False
        # A readable HAL net may be stale after a Mesa watchdog fault.
        backend.values[WATCHDOG] = True
        handler._poll()
        assert handler.pills['power'].text() == 'MCC —'
        assert handler.dro.rate_readouts['S'].text() == 'S  — RPM'
        assert 'watchdog fault' in handler.notice.text()
        assert handler.latency.text() == 'Servo jitter +1.8 µs\nPeak |jitter| 55.0 µs'
        assert not handler.start.isEnabled() and not handler.tools.apply_button.isEnabled()
        assert not any(button.isEnabled() for button in handler.hmi_buttons)
        assert handler.stop.isEnabled()
        assert all(pin.value is False for pin in comp.pins.values())
        backend.values[WATCHDOG] = False
        handler._poll()
        handler.navigate('MDI')
        handler.keyboard.set_target(handler.mdi)
        handler.keyboard.press('g')
        handler.keyboard.press('Enter')
        assert handler.mdi.text() == 'g'
        # Program snapshot stays independent and requires explicit reload
        # after disk changes; local edits remain available without commands.
        program_path = Path(temp) / 'part.ngc'
        program_path.write_text('G21\nG0 X1\nM2\n')
        handler.program.confirm_loaded(str(program_path))
        handler.program.set_running_program(str(program_path), 2)
        assert handler.program.active_line == 2
        handler.program.editor.insertPlainText('; draft\n')
        assert handler.program.run_text.toPlainText() == 'G21\nG0 X1\nM2\n'
        handler.program.save_recovery()
        assert (Path(temp)/'recovery.json').exists()
        before = program_path.stat()
        program_path.write_text('G21\nG0 X2\nM2\n')
        # Same-length edits with preserved mtime must still invalidate the view.
        os.utime(program_path, ns=(before.st_atime_ns, before.st_mtime_ns))
        handler.program._next_disk_check = 0
        handler.program.set_running_program(str(program_path), 2)
        assert handler.program.active_line is None
        assert 'reload' in handler.program.run_caption.text()
        handler.program.set_running_program(str(program_path), 2)
        assert handler.program.active_line is None
        assert 'reload' in handler.program.run_caption.text()
        handler.program.confirm_loaded(str(program_path))
        assert 'X2' in handler.program.run_text.toPlainText()
        assert '; draft' in handler.program.editor.toPlainText()
        # A modal file picker receives the existing keyboard, then returns it.
        dialog = QtWidgets.QFileDialog(window)
        dialog.setOption(QtWidgets.QFileDialog.DontUseNativeDialog, True)
        handler._dialog_opened(dialog)
        assert handler.keyboard.parent() is dialog
        handler._dialog_closed(dialog)
        assert handler.keyboard.parent() is handler.bottom
        assert handler.bottom.indexOf(handler.keyboard) == 0
        dialog.deleteLater()
        handler.closing_cleanup__()
        window.hide()
print('PASS: QtVCP loader, portrait pages, mapped states, unknown feedback, keyboard, and request startup/release')
