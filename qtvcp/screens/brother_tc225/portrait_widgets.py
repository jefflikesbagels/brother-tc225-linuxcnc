"""Portrait presentation widgets; no HAL access or machine commands.

Values are supplied by the QtVCP handler. Unknown feedback stays unknown.
The keyboard edits the focused field without generating command key events.
"""
import math

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5 import sip

BG, CARD, FG, DIM, BLUE = '#232629', '#31363b', '#eff0f1', '#bdc3c7', '#0e5aa7'
GREEN = '#8bd49c'


def _number(value, precision=3, signed=False):
    try:
        if value is None or not math.isfinite(float(value)):
            return '—'
        return format(float(value), ('+' if signed else '') + f'.{precision}f')
    except (ValueError, TypeError):
        return '—'


class PositionTable(QtWidgets.QFrame):
    """Live DRO with local relative baselines; zero never changes offsets."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('positionTable')
        self.machine = None
        self.baseline = [0.0] * 3
        self.values, self.resets, self.rate_readouts = {}, [], {}
        self.modal_readout = None
        grid = QtWidgets.QGridLayout(self)
        grid.setContentsMargins(12, 8, 12, 8)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        for col, title in enumerate(('Axis', 'Machine', 'Absolute', 'Relative', 'To go', '')):
            label = QtWidgets.QLabel(title)
            label.setAlignment(QtCore.Qt.AlignCenter)
            grid.addWidget(label, 0, col)
            grid.setColumnStretch(col, 1 if col else 0)
        for row, axis in enumerate('XYZ', 1):
            title = QtWidgets.QLabel(axis)
            title.setAlignment(QtCore.Qt.AlignCenter)
            title.setStyleSheet('font-size: 24px; font-weight: bold;')
            grid.addWidget(title, row, 0)
            for col in range(1, 5):
                label = QtWidgets.QLabel('—')
                label.setAlignment(QtCore.Qt.AlignCenter)
                label.setStyleSheet('font-size: 24px;')
                grid.addWidget(label, row, col)
                self.values[row - 1, col] = label
            button = QtWidgets.QPushButton('Zero rel.')
            button.setMinimumHeight(44)
            button.setFocusPolicy(QtCore.Qt.NoFocus)
            button.setToolTip('Zero this display only; machine and work offsets are unchanged.')
            button.setEnabled(False)
            button.clicked.connect(lambda checked=False, index=row - 1: self.zero_relative(index))
            grid.addWidget(button, row, 5)
            self.resets.append(button)
        readouts = QtWidgets.QHBoxLayout()
        readouts.setContentsMargins(0, 8, 0, 0)
        for key in ('S', 'F', 'W'):
            label = QtWidgets.QLabel()
            label.setAlignment(QtCore.Qt.AlignCenter)
            label.setStyleSheet('font-size: 18px;')
            self.rate_readouts[key] = label
            readouts.addWidget(label, 1)
        grid.addLayout(readouts, 4, 0, 1, 6)
        self.modal_readout = QtWidgets.QLabel('Modal: —')
        self.modal_readout.setAlignment(QtCore.Qt.AlignCenter)
        self.modal_readout.setStyleSheet('font-size: 14px;')
        self.modal_readout.setWordWrap(True)
        grid.addWidget(self.modal_readout, 5, 0, 1, 6)
        self.set_rates()
        self.set_work_offset()
        self.set_modals()

    def set_positions(self, machine=None, absolute=None, distance=None):
        self.machine = None if machine is None else tuple(machine)
        for axis in range(3):
            def at(values):
                return values[axis] if values is not None and len(values) > axis else None
            actual = at(self.machine)
            relative = None if actual is None else actual - self.baseline[axis]
            for column, value in enumerate((actual, at(absolute), relative, at(distance)), 1):
                self.values[axis, column].setText(_number(value, signed=True))
            self.resets[axis].setEnabled(_number(actual) != '—')

    def zero_relative(self, axis):
        if self.machine is not None and self.resets[axis].isEnabled():
            self.baseline[axis] = self.machine[axis]
            self.values[axis, 3].setText('+0.000')

    def set_work_offset(self, name=None):
        self.rate_readouts['W'].setText(f'W  ({name or "—"})')

    def set_rates(self, spindle_rpm=None, feed_mm_min=None):
        for key, value, units, precision in (
                ('S', spindle_rpm, 'RPM', 0),
                ('F', feed_mm_min, 'mm/min', 1)):
            self.rate_readouts[key].setText(f'{key}  {_number(value, precision)} {units}')

    def set_modals(self, gcodes=None, wcs=None):
        codes = set()
        for code in gcodes or ():
            try:
                value = int(code)
            except (TypeError, ValueError):
                continue
            codes.add(value)

        def active(*values):
            for value in values:
                if value in codes or value * 10 in codes:
                    return value
            return None

        fields = (
            ('G', active(0, 1, 2, 3, 38, 80)),
            ('Plane', active(17, 18, 19)),
            ('Units', active(20, 21)),
            ('Dist', active(90, 91)),
            ('Feed', active(93, 94, 95)),
            ('Comp', active(40, 41, 42)),
            ('Len', active(43, 49)),
            ('Path', active(61, 64)),
        )
        text = '  '.join(f'{name} G{value}' for name, value in fields if value is not None)
        if wcs:
            text += ('  ' if text else '') + wcs
        self.modal_readout.setText('Modal: ' + (text or '—'))


class TouchKeyboard(QtWidgets.QFrame):
    """Touch text entry. Enter never submits a line edit or runs MDI."""

    def __init__(self, parent=None, target=None):
        super().__init__(parent)
        self.target = target
        self.shift = False
        self.numeric = False
        self.keys = {}
        self.setObjectName('touchKeyboard')
        self.setFixedHeight(430)
        self._layout = QtWidgets.QVBoxLayout(self)
        self._layout.setContentsMargins(8, 6, 8, 6)
        self._layout.setSpacing(6)
        QtWidgets.QApplication.instance().focusChanged.connect(self._focus_changed)
        self.draw()

    def _focus_changed(self, old, new):
        if isinstance(new, (QtWidgets.QLineEdit, QtWidgets.QPlainTextEdit, QtWidgets.QTextEdit)):
            self.set_target(new)

    def set_target(self, widget):
        self.target = widget

    def draw(self):
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.keys.clear()
        if self.numeric:
            rows = [list('789') + ['Backspace'], list('456') + ['Left'],
                    list('123') + ['Right'], ['-', '0', '.', '+'],
                    ['ABC', 'Space', 'Enter', 'End']]
        else:
            rows = [list('1234567890') + ['Backspace'], list('qwertyuiop'),
                    list('asdfghjkl') + ['Enter'],
                    ['Shift'] + list('zxcvbnm') + [',', '.', '/', "'"],
                    ['123', '-', '_', 'Left', 'Space', 'Right', 'End']]
        shifted = dict(zip('1234567890', '!@#$%^&*()'))
        shifted.update({',': '<', '.': '>', '/': '?', "'": '"', '-': '_'})
        for keys in rows:
            row = QtWidgets.QWidget(self)
            layout = QtWidgets.QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(6)
            for key in keys:
                text = {'Backspace': '⌫', 'Left': '←', 'Right': '→',
                        'Shift': '⇧', 'Enter': '↵'}.get(key, key)
                if self.shift and not self.numeric and len(key) == 1:
                    text = shifted.get(key, key.upper())
                button = QtWidgets.QPushButton(text, row)
                button.setFocusPolicy(QtCore.Qt.NoFocus)
                button.setAutoDefault(False)
                button.setMinimumWidth(0)
                button.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Expanding)
                color = BLUE if key in ('Enter', '123', 'ABC') or (key == 'Shift' and self.shift) else CARD
                button.setStyleSheet(f'QPushButton {{background: {color}; color: {FG}; font-size: 21px; border: none; border-radius: 4px;}} QPushButton:pressed {{background: {BLUE};}}')
                button.clicked.connect(lambda checked=False, k=key, value=text: self.press(k, value))
                layout.addWidget(button, 3 if key == 'Space' else 1)
                self.keys[key] = button
            self._layout.addWidget(row, 1)

    def press(self, key, value=None):
        if key in ('123', 'ABC', 'Shift'):
            if key == 'Shift':
                self.shift = not self.shift
            else:
                self.numeric, self.shift = key == '123', False
            self.draw()
            return
        target = self.target
        if target is None or sip.isdeleted(target) or not target.isVisible() or not target.isEnabled():
            return
        if isinstance(target, QtWidgets.QTableWidget):
            item = target.currentItem()
            if item is None or not item.flags() & QtCore.Qt.ItemIsEditable:
                return
            target.editItem(item)
            editor = QtWidgets.QApplication.focusWidget()
            if isinstance(editor, QtWidgets.QLineEdit):
                target = editor
                self.target = editor
        if not isinstance(target, (QtWidgets.QLineEdit, QtWidgets.QPlainTextEdit, QtWidgets.QTextEdit)) or target.isReadOnly():
            return
        target.setFocus(QtCore.Qt.OtherFocusReason)
        if isinstance(target, QtWidgets.QLineEdit):
            if key == 'Enter':
                return
            if key == 'Backspace':
                target.backspace()
            elif key == 'Left':
                target.cursorBackward(False)
            elif key == 'Right':
                target.cursorForward(False)
            elif key == 'End':
                target.end(False)
            else:
                target.insert(' ' if key == 'Space' else (value or key))
        else:
            cursor = target.textCursor()
            if key == 'Backspace':
                cursor.deletePreviousChar()
            elif key in ('Left', 'Right', 'End'):
                cursor.movePosition({'Left': QtGui.QTextCursor.Left, 'Right': QtGui.QTextCursor.Right,
                                     'End': QtGui.QTextCursor.End}[key])
            else:
                cursor.insertText('\n' if key == 'Enter' else (' ' if key == 'Space' else (value or key)))
            target.setTextCursor(cursor)
            target.ensureCursorVisible()
        if self.shift and key not in ('Backspace', 'Left', 'Right', 'End'):
            self.shift = False
            self.draw()


class _CarouselDrawing(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.code = self.position = self.tool = None
        self.setMinimumHeight(340)
        self.setMaximumHeight(570)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

    def code_angle(self, code):
        """Observed BCD position at the spindle; no tool-table interpretation."""
        rotation = 2 * math.pi * (self.position - 1) / 10 if self.position in range(1, 11) else 0
        return math.pi / 2 - 2 * math.pi * (code - 1) / 10 + rotation

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        radius = min(self.width() * .31, (self.height() - 36) / 2.56)
        size = min(48.0, radius * .26)
        cx, cy = self.width() / 2, radius + size + 8
        painter.setPen(QtGui.QPen(QtGui.QColor('#657078'), 3))
        painter.drawEllipse(QtCore.QPointF(cx, cy), radius, radius)
        painter.setFont(QtGui.QFont('DejaVu Sans', 14))
        for pocket in range(1, 11):
            angle = self.code_angle(pocket)
            x, y = cx + radius * math.cos(angle), cy + radius * math.sin(angle)
            painter.setPen(QtGui.QPen(QtGui.QColor(BLUE), 3))
            painter.setBrush(QtGui.QColor(BLUE if pocket == self.position else BG))
            painter.drawEllipse(QtCore.QPointF(x, y), size, size)
            painter.setPen(QtGui.QColor(FG))
            painter.drawText(QtCore.QRectF(x-size, y-size, size*2, size*2), QtCore.Qt.AlignCenter, f'{pocket:02}')
        painter.setPen(QtGui.QColor(FG))
        position = '—' if self.position is None else f'{self.position:02}'
        painter.drawText(QtCore.QRectF(cx-radius, cy-70, radius*2, 28), QtCore.Qt.AlignCenter,
                         'CAROUSEL POSITION')
        painter.drawText(QtCore.QRectF(cx-radius, cy-42, radius*2, 28), QtCore.Qt.AlignCenter,
                         position)
        painter.setFont(QtGui.QFont('DejaVu Sans', 10))
        painter.setPen(QtGui.QColor(DIM))
        painter.drawText(QtCore.QRectF(cx-radius, cy-10, radius*2, 42), QtCore.Qt.AlignCenter,
                         ('Position map unavailable' if self.position is None
                          else '—' if self.code is None else f'Raw BCD code {self.code}'))
        painter.drawText(QtCore.QRectF(0, cy+radius+size+4, self.width(), 24), QtCore.Qt.AlignCenter, '▼ SPINDLE')


class _SpindleHeight(QtWidgets.QWidget):
    """Switch-based schematic, with no invented machine-coordinate mapping."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.z = self.home_reached = self.change_reached = self.zone_reached = None
        self.z_min = self.z_max = self.z_home = self.z_change = None
        self.setMinimumHeight(240)

    def geometry_fractions(self):
        """Return actual fractions only when all coordinate references agree.

        Fractions increase downward; Z+ remains at the top. Physical reference
        switches color their own lines independently of the coordinate readout.
        """
        calibrated = all(_number(value) != '—' for value in
                         (self.z, self.z_min, self.z_max, self.z_home, self.z_change))
        calibrated = calibrated and self.z_min <= self.z_home < self.z_change <= self.z_max
        if calibrated:
            def mapped(value):
                return max(0, min(1, (self.z_max - value) / (self.z_max - self.z_min)))
            return mapped(self.z), mapped(self.z_home), mapped(self.z_change), True
        valid = bool(self.home_reached) != bool(self.change_reached)
        marker = .15 if self.change_reached and valid else .32 if valid else .64
        return marker, .32, .15, False

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        center, top, bottom = self.width()/2, 64, self.height()-44
        span = max(80, bottom-top)
        painter.setFont(QtGui.QFont('DejaVu Sans', 12))
        painter.setPen(QtGui.QPen(QtGui.QColor('#657078'), 3))
        painter.drawLine(QtCore.QPointF(center, top), QtCore.QPointF(center, bottom))
        painter.setPen(QtGui.QColor(DIM))
        for text, y in [('Z+', top-30), ('Z−', bottom+8)]:
            painter.drawText(QtCore.QRectF(center-30, y, 60, 25), QtCore.Qt.AlignCenter, text)
        marker_f, home_f, change_f, calibrated = self.geometry_fractions()
        change_y, home_y = top+span*change_f, top+span*home_f
        zone_y = top + span * ((change_f + .08) if not calibrated else min(1, change_f + .08))
        painter.setPen(QtGui.QPen(QtGui.QColor('#f6c65b' if self.zone_reached else DIM), 2))
        painter.drawLine(QtCore.QPointF(center+34, zone_y), QtCore.QPointF(self.width()-20, zone_y))
        zone_suffix = ' ✓' if self.zone_reached else (' —' if self.zone_reached is None else '')
        label_x = center + 82
        label_width = self.width() - label_x - 18
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(QtGui.QColor(BG))
        painter.drawRect(QtCore.QRectF(label_x - 4, zone_y - 31, label_width + 8, 29))
        painter.setPen(QtGui.QColor(DIM))
        painter.setBrush(QtCore.Qt.NoBrush)
        painter.drawText(QtCore.QRectF(label_x, zone_y-29, label_width, 25),
                         QtCore.Qt.AlignLeft, 'ATC    Area' + zone_suffix)
        for label, y, state in [('ATC    Home', change_y, self.change_reached),
                                ('Z-Axis Home', home_y, self.home_reached)]:
            painter.setPen(QtGui.QPen(QtGui.QColor(GREEN if state else DIM), 2))
            painter.drawLine(QtCore.QPointF(center+34, y), QtCore.QPointF(self.width()-20, y))
            state_suffix = ' ✓' if state else (' —' if state is None else '')
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(QtGui.QColor(BG))
            painter.drawRect(QtCore.QRectF(label_x - 4, y - 31, label_width + 8, 29))
            painter.setBrush(QtCore.Qt.NoBrush)
            painter.setPen(QtGui.QColor(GREEN if state else DIM))
            painter.drawText(QtCore.QRectF(label_x, y-29, label_width, 25), QtCore.Qt.AlignLeft,
                             label + state_suffix)
        valid = calibrated or bool(self.home_reached) != bool(self.change_reached)
        y = top+span*marker_f
        color = BLUE if valid else '#657078'
        painter.setPen(QtGui.QPen(QtGui.QColor(FG), 1))
        painter.setBrush(QtGui.QColor(color))
        painter.drawRect(QtCore.QRectF(center-22, y-28, 44, 22))
        painter.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(center-16, y-6), QtCore.QPointF(center+16, y-6),
                                            QtCore.QPointF(center+9, y+5), QtCore.QPointF(center-9, y+5)]))
        painter.setBrush(QtGui.QColor(DIM))
        painter.drawRect(QtCore.QRectF(center-5, y+5, 10, 20))
        painter.setPen(QtGui.QColor(FG))
        painter.setFont(QtGui.QFont('DejaVu Sans', 12))
        painter.drawText(QtCore.QRectF(8, y-18, center-38, 28), QtCore.Qt.AlignRight,
                         f'{_number(self.z, signed=True)} mm')
        painter.setPen(QtGui.QColor(DIM))
        painter.setFont(QtGui.QFont('DejaVu Sans', 10))
        if self.home_reached and self.change_reached:
            text = 'Conflicting reference switches'
        elif calibrated:
            text = 'Machine coordinate position'
        elif valid:
            text = 'Switch schematic • not to scale'
        else:
            text = 'Position between references / unknown'
        painter.drawText(QtCore.QRectF(12, bottom-36, center-40, 40), QtCore.Qt.AlignLeft | QtCore.Qt.TextWordWrap, text)


class Turret(QtWidgets.QFrame):
    """Read-only physical feedback; physical ATC commissioning is still required."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('atcGraphic')
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 12)
        layout.setSpacing(3)
        controls = QtWidgets.QHBoxLayout()
        self.z_buttons = []
        for index, text in enumerate(('Call Tool', 'Z - Home Pos', 'Z - Tool Chg. Pos')):
            button = QtWidgets.QPushButton(text)
            button.setMinimumHeight(52)
            button.setEnabled(False)
            button.setToolTip('Unavailable until physical ATC commissioning is completed.')
            controls.addWidget(button)
            if index == 0:
                self.call_button = button
            else:
                self.z_buttons.append(button)
        layout.addLayout(controls)
        note = QtWidgets.QLabel('ATC controls unavailable • physical commissioning required')
        note.setAlignment(QtCore.Qt.AlignCenter)
        note.setStyleSheet(f'color: {DIM}; font-size: 14px;')
        layout.addWidget(note)
        self.canvas = _CarouselDrawing(self)
        layout.addWidget(self.canvas, 5)
        self.message = QtWidgets.QLabel('LinuxCNC tool in spindle: —')
        self.message.setAlignment(QtCore.Qt.AlignCenter)
        self.message.setStyleSheet('font-size: 18px;')
        layout.addWidget(self.message)
        self.spindle_height = _SpindleHeight(self)
        layout.addWidget(self.spindle_height, 4)
        self.feedback = QtWidgets.QLabel()
        self.feedback.setWordWrap(True)
        self.feedback.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(self.feedback)
        self.set_feedback()

    def set_feedback(self, code=None, position=None, z=None, home_reached=None, change_reached=None,
                     zone_reached=None,
                     ccw=None, cw=None, free=None, tool=None,
                     z_min=None, z_max=None, z_home=None, z_change=None):
        if tool is not None and tool < 0:
            tool = None
        self.canvas.code, self.canvas.position, self.canvas.tool = code, position, tool
        self.canvas.update()
        self.spindle_height.z = z
        self.spindle_height.home_reached = home_reached
        self.spindle_height.change_reached = change_reached
        self.spindle_height.zone_reached = zone_reached
        self.spindle_height.z_min, self.spindle_height.z_max = z_min, z_max
        self.spindle_height.z_home, self.spindle_height.z_change = z_home, z_change
        self.spindle_height.update()
        self.message.setText('LinuxCNC tool in spindle: ' + ('—' if tool is None else str(tool)))
        def state(value):
            return '—' if value is None else 'ON' if value else 'OFF'
        self.feedback.setText('   •   '.join(f'{name}: {state(value)}' for name, value in
                                           [('CCW command', ccw), ('CW command', cw), ('Free command', free)]))
