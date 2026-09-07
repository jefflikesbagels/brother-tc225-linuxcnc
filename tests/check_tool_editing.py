"""Offline regression for touch numeric editing and hidden native tool fields."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'qtvcp/screens/brother_tc225'))
sys.path.insert(0, str(ROOT / 'qtvcp/screens/brother_tc225'))
from PyQt5 import QtCore, QtWidgets, QtTest
from gui_storage import UIStorage
from tool_panel import ToolPanel
from tool_offsets import parse_table

app = QtWidgets.QApplication([])
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    source = root / 'tool.tbl'
    original = 'T9 P4 X7 Z1.5 D2 ;Existing tool\nT10009 P7 X0.2 Z-0.1 D0.01 ;Existing wear\n'
    source.write_text(original)
    draft = root / 'draft.tbl'
    panel = ToolPanel(source, draft, UIStorage(root / 'state'), lambda: False)
    panel.resize(1000, 700)
    panel.show()
    app.processEvents()
    table = panel.table
    assert table.columnCount() == 6 and table.rowCount() == 1
    assert [table.horizontalHeaderItem(i).text() for i in range(6)] == [
        'Tool\n(T)', 'Description', 'Length\n(Geom)', 'Length\n(Wear)',
        'Diameter\n(Geom)', 'Diameter\n(Wear)']
    assert table.columnWidth(0) == 64
    assert all(table.columnWidth(column) == 115 for column in range(2, 6))
    assert table.columnWidth(1) > table.columnWidth(2)
    assert table.item(0, 3).text() == '-0.1' and table.item(0, 5).text() == '0.01'
    alignments = (QtCore.Qt.AlignHCenter, QtCore.Qt.AlignLeft,
                  QtCore.Qt.AlignRight, QtCore.Qt.AlignRight,
                  QtCore.Qt.AlignRight, QtCore.Qt.AlignRight)
    for column, alignment in enumerate(alignments):
        assert table.horizontalHeaderItem(column).textAlignment() & alignment
        assert table.item(0, column).textAlignment() & alignment
    buttons = [button.text() for button in panel.findChildren(QtWidgets.QPushButton)]
    assert 'Save tool table' in buttons and 'Reload from machine' in buttons

    def edit(row, column, text):
        item = table.item(row, column)
        table.setCurrentItem(item)
        table.editItem(item)
        app.processEvents()
        editor = app.focusWidget()
        assert isinstance(editor, QtWidgets.QLineEdit), editor
        assert editor.alignment() & alignments[column]
        editor.selectAll()
        QtTest.QTest.keyClicks(editor, text)
        QtTest.QTest.keyClick(editor, QtCore.Qt.Key_Return)
        app.processEvents()
        assert item.text() == text
        assert item.textAlignment() & alignments[column]

    edit(0, 0, '17')
    edit(0, 1, 'Changed description')
    edit(0, 2, '12.75')
    edit(0, 3, '-0.025')
    edit(0, 5, '0.015')
    panel.add_row()
    edit(1, 0, '18')
    edit(1, 2, '3.25')
    edit(1, 4, '6')
    assert panel.save_draft(), panel.message.text()
    assert panel.message.text() == 'Tool table saved · Apply to machine to activate changes'
    rows = {row['T']: row for row in parse_table(draft.read_text())}
    assert set(rows) == {'17', '10017', '18', '10018'}
    assert rows['17']['Z'] == '12.75' and rows['17']['D'] == '2'
    assert rows['17']['P'] == '4' and rows['17']['X'] == '7'
    assert rows['10017']['Z'] == '-0.025' and rows['10017']['D'] == '0.015'
    assert rows['10017']['P'] == '7' and rows['10017']['X'] == '0.2'
    assert rows['10017']['description'] == 'Existing wear'
    assert rows['18']['Z'] == '3.25' and rows['18']['D'] == '6'
    assert rows['10018']['Z'] == '0' and rows['10018']['D'] == '0'
    assert len({row['P'] for row in rows.values()}) == 4
    assert source.read_text() == original
    saved = draft.read_text()
    assert panel.save_draft() and draft.read_text() == saved
    panel.allowed_apply = lambda: True
    panel.set_apply_enabled(True)
    with patch.object(QtWidgets.QMessageBox, 'exec_', return_value=QtWidgets.QMessageBox.Apply):
        assert panel.apply(), panel.message.text()
    assert source.read_text() == saved
    # Removing the geometry row also removes its paired wear record.
    table.setCurrentCell(0, 0)
    panel.remove_row()
    assert panel.save_draft(), panel.message.text()
    assert {row['T'] for row in parse_table(draft.read_text())} == {'18', '10018'}
    panel.close()
print('PASS: six-column editing, geometry/wear pairing, renumber/remove, native metadata, temporary save/apply')
