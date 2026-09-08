"""Check rendered precision, inch/mm editing and lossless unit switching offline."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from decimal import Decimal
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'qtvcp/screens/brother_tc225'))
sys.path.insert(0, str(ROOT / 'qtvcp/screens/brother_tc225'))
from PyQt5 import QtWidgets, QtCore, QtTest
from gui_storage import UIStorage
from tool_panel import ToolPanel
from tool_offsets import parse_table

app = QtWidgets.QApplication([])

def rendered(panel, column):
    option = QtWidgets.QStyleOptionViewItem()
    panel.table.itemDelegate().initStyleOption(option, panel.table.model().index(0, column))
    return option.text

def open_editor(panel, column):
    item = panel.table.item(0, column)
    panel.table.setCurrentItem(item)
    panel.table.editItem(item)
    app.processEvents()
    editor = app.focusWidget()
    assert isinstance(editor, QtWidgets.QLineEdit)
    assert editor.text() == rendered(panel, column)
    return editor

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    source = root / 'tools.tbl'
    original = 'T1 P1 Z25.4 D6.35 ;tool\nT10001 P2 Z0.0127 D-0.00254 ;wear\n'
    source.write_text(original)
    panel = ToolPanel(source, root/'saved.tbl', UIStorage(root/'state'), lambda: False)
    panel.resize(1000, 700)
    panel.show()
    app.processEvents()
    assert [rendered(panel, c) for c in range(3, 7)] == ['25.400', '0.013', '6.350', '-0.003']
    panel.set_metric_mode(False)
    assert [rendered(panel, c) for c in range(3, 7)] == ['1.0000', '0.0005', '0.2500', '-0.0001']
    assert not panel.dirty
    # Focus/commit of a rounded value must not overwrite the full native value.
    open_editor(panel, 4)
    QtTest.QTest.keyClick(app.focusWidget(), QtCore.Qt.Key_Return)
    app.processEvents()
    assert panel.table.item(0, 4).text() == '0.0127' and not panel.dirty
    for _ in range(3):
        panel.set_metric_mode(True)
        panel.set_metric_mode(False)
    assert panel.table.item(0, 6).text() == '-0.00254' and not panel.dirty
    editor = open_editor(panel, 4)
    editor.selectAll()
    QtTest.QTest.keyClicks(editor, '-0.001')
    # Switching mode while editing commits using the editor's original units.
    panel.set_metric_mode(True)
    app.processEvents()
    assert Decimal(panel.table.item(0, 4).text()) == Decimal('-0.0254')
    assert rendered(panel, 4) == '-0.025'
    assert panel.save_draft(), panel.message.text()
    rows = parse_table((root/'saved.tbl').read_text())
    assert Decimal(rows[1]['Z']) == Decimal('-0.0254')
    assert rows[1]['D'] == '-0.00254'
    assert source.read_text() == original
    assert panel.offset_text('-0.00001') == '0.000'
    panel.close()

    # Support native-inch tables as well: metric input converts back to inches.
    inch_source = root / 'inch.tbl'
    inch_source.write_text('T1 P1 Z1 D0.25 ;inch tool\n')
    inch = ToolPanel(inch_source, root/'inch-saved.tbl', UIStorage(root/'inch-state'),
                     lambda: False, native_metric=False)
    inch.resize(1000, 700)
    inch.show()
    app.processEvents()
    assert rendered(inch, 3) == '1.0000' and rendered(inch, 4) == '0.0000'
    inch.set_metric_mode(True)
    assert rendered(inch, 3) == '25.400'
    editor = open_editor(inch, 3)
    editor.selectAll()
    QtTest.QTest.keyClicks(editor, '12.7')
    QtTest.QTest.keyClick(editor, QtCore.Qt.Key_Return)
    app.processEvents()
    assert Decimal(inch.table.item(0, 3).text()) == Decimal('0.5')
    assert rendered(inch, 3) == '12.700'
    assert inch.save_draft()
    inch.close()
print('PASS: fixed decimal display, metric/inch conversion, pending edits and precision-preserving saves')
