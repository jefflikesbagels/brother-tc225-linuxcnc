"""Read-only enable-chain display. No HAL writes or machine commands."""
from PyQt5 import QtCore, QtGui, QtWidgets

HOME_SIGNALS = ('x-is-homed', 'y-is-homed', 'z-is-homed')

SIGNALS = ('estop-ext', 'servo-enable-button', 'servo-enabled-led',
           'mcc-enable-command', 'mcc-status', 'servo-enable-command',
           'spindle-drive-enable-output', 'servo-drive-alarm-reset',
           'alarm-monitor-enable', 'alarm-fault', 'machine-is-enabled',
           'x-axis-drive-healthy', 'y-axis-drive-healthy',
           'z-axis-drive-healthy', 'spindle-drive-healthy')


def all_on(values):
    if any(value is False for value in values):
        return False
    return True if all(value is True for value in values) else None


class RunChain(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.values = dict.fromkeys(SIGNALS + HOME_SIGNALS)
        self.setFixedHeight(258)
        self.setToolTip('Read-only status. ON/OFF shows the command or status; borders show feedback. Neutral borders mean no dedicated feedback. '
                        'Safety reset is confirmed only by E-stop Status. '
                        'Machine Ready is a display summary, not a motion permissive.')

    def set_feedback(self, reader):
        values = {name: reader.get(name) for name in SIGNALS + HOME_SIGNALS}
        if values != self.values:
            self.values = values
            self.update()

    @property
    def ready(self):
        v = self.values
        return all_on([v[k] for k in ('estop-ext', 'mcc-enable-command', 'mcc-status',
                      'servo-enable-command', 'spindle-drive-enable-output',
                      'alarm-monitor-enable', 'machine-is-enabled', *SIGNALS[-4:])]
                      + [all_on([v[k] for k in HOME_SIGNALS]),
                         None if v['alarm-fault'] is None else not v['alarm-fault'],
                         None if v['servo-drive-alarm-reset'] is None else not v['servo-drive-alarm-reset']])

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.fillRect(self.rect(), QtGui.QColor('#232629'))
        # Scale one diagram uniformly to the available portrait width.
        p.scale(self.width() / 1000.0, self.height() / 258.0)
        v = self.values
        def box(x, y, w, title, value, feedback=None, neutral_off=False):
            def color_for(state):
                return '#238636' if state is True else '#b83232' if state is False and not neutral_off else '#596168'
            color = color_for(value)
            p.setPen(QtGui.QPen(QtGui.QColor(color_for(feedback)), 2))
            p.setBrush(QtGui.QColor('#31363b'))
            p.drawRoundedRect(QtCore.QRectF(x, y, w, 70), 6, 6)
            p.setPen(QtGui.QColor('#eff0f1'))
            p.setFont(QtGui.QFont('Sans', 10))
            p.drawText(QtCore.QRectF(x+3, y+3, w-6, 43), QtCore.Qt.AlignCenter, title)
            p.setPen(QtGui.QColor(color if value is not None else '#bdc3c7'))
            p.drawText(QtCore.QRectF(x, y+46, w, 20), QtCore.Qt.AlignCenter,
                       'ON' if value is True else 'OFF' if value is False else 'Unavailable')
        p.setPen(QtGui.QColor('#eff0f1'))
        p.setFont(QtGui.QFont('Sans', 13, QtGui.QFont.Bold))
        p.drawText(8, 22, 'Machine enable chain')
        healthy = all_on([v[k] for k in SIGNALS[-4:]])
        homed = all_on([v[k] for k in HOME_SIGNALS])
        stages = [('E-Stop\nOK', v['estop-ext'], v['estop-ext']),
                  ('Safety\nReset', v['estop-ext'], v['estop-ext']),
                  ('MCC\nEnable', v['mcc-enable-command'], v['mcc-status']),
                  ('Servo\nEnable', v['servo-enable-command'], None),
                  ('Spindle\nEnable', v['spindle-drive-enable-output'], None),
                  ('Alarm\nReset', v['servo-drive-alarm-reset'], v['servo-drive-alarm-reset']),
                  ('Drives\nHealthy', healthy, healthy),
                  ('Machine\nHomed', homed, homed),
                  ('Machine\nReady', self.ready, self.ready)]
        for i, (label, state, feedback) in enumerate(stages):
            x = 8 + i*110
            box(x, 40, 102, label, state, feedback, neutral_off=(i == 5))
            if i < len(stages)-1:
                p.setPen(QtGui.QColor('#bdc3c7'))
                p.drawText(QtCore.QRectF(x+102, 60, 8, 30), QtCore.Qt.AlignCenter, '→')
        # Branch all four drive inputs from the aggregate Drives Healthy stage.
        p.setPen(QtGui.QPen(QtGui.QColor('#bdc3c7'), 2))
        p.drawLine(719, 110, 719, 159)
        p.drawLine(129, 159, 870, 159)
        for i, (label, signal) in enumerate(zip(('X-Axis Servo', 'Y-Axis Servo', 'Z-Axis Servo', 'Spindle Servo'), SIGNALS[-4:])):
            x = 8 + i*247
            p.setPen(QtGui.QPen(QtGui.QColor('#bdc3c7'), 2))
            p.drawLine(x+121, 159, x+121, 177)
            box(x, 177, 240, label+' Healthy', v[signal], v[signal])
        led = v['servo-enabled-led']
        p.setFont(QtGui.QFont('Sans', 10))
        # Reserve the widest button state so the LED stays put while blinking.
        button_width = max(p.fontMetrics().horizontalAdvance('Button: '+state)
                           for state in ('ON', 'OFF', '—'))
        led_x = max(140, 8 + button_width + 24)
        p.setBrush(QtGui.QColor('#3da5ff' if led is True else '#182b40' if led is False else '#747b82'))
        p.setPen(QtGui.QColor('#bdc3c7'))
        p.drawEllipse(QtCore.QRectF(led_x, 123, 20, 20))
        def state(key):
            return 'ON' if v[key] is True else 'OFF' if v[key] is False else '—'
        p.drawText(8, 139, 'Button: '+state('servo-enable-button'))
        p.drawText(led_x+28, 139, 'Servo Enable LED')
        p.drawText(732, 139, 'Alarm monitoring: '+state('alarm-monitor-enable'))
        p.end()
