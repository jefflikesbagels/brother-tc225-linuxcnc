"""Touch tool-table editor; the owning QtVCP handler authorizes table reloads.

This widget never imports LinuxCNC or HAL. Applying writes the configured tool
table and emits ``applied``; the handler owns the LinuxCNC reload operation.
"""
import hashlib
import json
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

from PyQt5 import QtCore, QtWidgets

from gui_storage import atomic_write
from tool_offsets import MAX_TOOLS, parse_table, serialize_table
from tool_wear import paired_rows, native_rows

FIELDS = ('T', 'P', 'description', 'Z', 'Z_wear', 'D', 'D_wear')


def _alignment(field):
    horizontal = (QtCore.Qt.AlignHCenter if field in ('T', 'P') else
                  QtCore.Qt.AlignLeft if field == 'description' else QtCore.Qt.AlignRight)
    return horizontal | QtCore.Qt.AlignVCenter


class ColumnAlignmentDelegate(QtWidgets.QStyledItemDelegate):
    def __init__(self, panel):
        super().__init__(panel.table)
        self.panel = panel

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if FIELDS[index.column()] in ('Z', 'Z_wear', 'D', 'D_wear'):
            option.text = self.panel.offset_text(index.data(QtCore.Qt.EditRole))

    def createEditor(self, parent, option, index):
        editor = super().createEditor(parent, option, index)
        if isinstance(editor, QtWidgets.QLineEdit):
            editor.setAlignment(_alignment(FIELDS[index.column()]))
        return editor

    def setEditorData(self, editor, index):
        super().setEditorData(editor, index)
        if FIELDS[index.column()] in ('Z', 'Z_wear', 'D', 'D_wear') and isinstance(editor, QtWidgets.QLineEdit):
            text = self.panel.offset_text(index.data(QtCore.Qt.EditRole))
            editor.setText(text)
            editor.setProperty('originalOffsetText', text)
            editor.setProperty('offsetMetric', self.panel.metric)

    def setModelData(self, editor, model, index):
        if FIELDS[index.column()] not in ('Z', 'Z_wear', 'D', 'D_wear') or not isinstance(editor, QtWidgets.QLineEdit):
            return super().setModelData(editor, model, index)
        text = editor.text().strip()
        # Merely entering/leaving a rounded field must preserve its native value.
        if text == editor.property('originalOffsetText'):
            return
        try:
            value = Decimal(text or '0')
            if value.is_finite() and editor.property('offsetMetric') != self.panel.native_metric:
                with localcontext() as context:
                    context.prec = 50
                    value = value * Decimal('25.4') if self.panel.native_metric else value / Decimal('25.4')
                    text = format(value, 'f')
        except InvalidOperation:
            pass  # Keep invalid text visible; native-table validation rejects it.
        model.setData(index, text, QtCore.Qt.EditRole)


def _item(field, text=''):
    item = QtWidgets.QTableWidgetItem(text)
    item.setTextAlignment(_alignment(field))
    return item


def _digest(data):
    return hashlib.sha256(data).hexdigest()


class ToolPanel(QtWidgets.QWidget):
    applied = QtCore.pyqtSignal()

    def __init__(self, source, draft, storage, allowed_apply, parent=None, native_metric=True):
        super().__init__(parent)
        self.native_metric = bool(native_metric)
        self.metric = self.native_metric
        self.source = Path(source)
        self.draft = Path(draft)
        self.storage = storage
        self.allowed_apply = allowed_apply
        self._metadata = self.draft.with_suffix(self.draft.suffix + '.json')
        self._source_bytes = None
        self._rows = []
        self._dirty = False
        self._trusted_origin = False
        self._loaded_ok = False
        self._apply_enabled = False

        layout = QtWidgets.QVBoxLayout(self)
        toolbar = QtWidgets.QHBoxLayout()
        for title, callback in [('Add row', self.add_row), ('Remove row', self.remove_row),
                                ('Save tool table', self.save_draft), ('Reload from machine', self.reload_source)]:
            button = QtWidgets.QPushButton(title)
            button.setMinimumHeight(54)
            button.setFocusPolicy(QtCore.Qt.NoFocus)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
        layout.addLayout(toolbar)
        self.table = QtWidgets.QTableWidget(0, len(FIELDS))
        self.table.setHorizontalHeaderLabels(['Tool\n(T)', 'Pocket\n(P)', 'Description', 'Length\n(Geom)',
                                             'Length\n(Wear)', 'Diameter\n(Geom)', 'Diameter\n(Wear)'])
        for column, field in enumerate(FIELDS):
            self.table.horizontalHeaderItem(column).setTextAlignment(_alignment(field))
        self.table.horizontalHeaderItem(1).setToolTip('Unique carousel pocket number, 0–1000')
        self.table.horizontalHeaderItem(4).setToolTip('Z offset in the companion tool record: T + 10000')
        self.table.horizontalHeaderItem(6).setToolTip('D offset in the companion tool record: T + 10000')
        self.table.horizontalHeaderItem(0).setToolTip('Geometry tool number 0–9999; wear follows at T + 10000')
        self.table.verticalHeader().setDefaultSectionSize(64)
        self.table.verticalHeader().setMinimumSectionSize(64)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QtWidgets.QHeaderView.Fixed)
        header.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.table.setColumnWidth(0, 64)
        self.table.setColumnWidth(1, 72)
        for column in range(3, 7):
            self.table.setColumnWidth(column, 115)
        self.table.setItemDelegate(ColumnAlignmentDelegate(self))
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setStyleSheet('QTableWidget::item { padding: 8px; }')
        self.table.setMinimumHeight(250)
        self.table.itemChanged.connect(self._edited)
        layout.addWidget(self.table, 1)
        footer = QtWidgets.QHBoxLayout()
        self.message = QtWidgets.QLabel()
        self.message.setWordWrap(True)
        footer.addWidget(self.message, 1)
        self.units_label = QtWidgets.QLabel('Offsets: mm' if self.metric else 'Offsets: inch')
        footer.addWidget(self.units_label)
        self.apply_button = QtWidgets.QPushButton('Apply to machine')
        self.apply_button.setMinimumHeight(54)
        self.apply_button.setFocusPolicy(QtCore.Qt.NoFocus)
        self.apply_button.clicked.connect(self.apply)
        footer.addWidget(self.apply_button)
        layout.addLayout(footer)
        self._initial_load()

    @property
    def dirty(self):
        return self._dirty

    def offset_text(self, raw):
        try:
            value = Decimal(str(raw or '0'))
            if not value.is_finite():
                return str(raw)
            with localcontext() as context:
                context.prec = 50
                if self.metric != self.native_metric:
                    value = value / Decimal('25.4') if self.native_metric else value * Decimal('25.4')
                text = format(value, '.3f' if self.metric else '.4f')
                return text.lstrip('-') if Decimal(text) == 0 else text
        except InvalidOperation:
            return str(raw or '')

    def set_metric_mode(self, metric):
        if bool(metric) == self.metric:
            return
        self._finish_edit()
        self.metric = bool(metric)
        self.units_label.setText('Offsets: mm' if self.metric else 'Offsets: inch')
        self.table.viewport().update()

    def _initial_load(self):
        try:
            self._source_bytes = self.source.read_bytes()
            source_rows = parse_table(self._source_bytes.decode('utf-8'))
            if self.draft.exists():
                draft_bytes = self.draft.read_bytes()
                rows = parse_table(draft_bytes.decode('utf-8'))
                try:
                    metadata = json.loads(self._metadata.read_text(encoding='utf-8'))
                    self._trusted_origin = (
                        metadata.get('source') == str(self.source.resolve()) and
                        metadata.get('source_sha256') == _digest(self._source_bytes) and
                        metadata.get('draft_sha256') == _digest(draft_bytes))
                except (OSError, ValueError, TypeError, AttributeError):
                    self._trusted_origin = False
                # A legacy draft identical to the current table is safe to edit.
                if rows == source_rows:
                    self._trusted_origin = True
                text = ('Saved tool table loaded' if self._trusted_origin else
                        'Saved tool table loaded, but its machine source cannot be verified. Save any edits, then Reload from machine before applying.')
            else:
                rows = source_rows
                self._trusted_origin = True
                text = 'Machine table loaded'
            self._render(rows)
            self._loaded_ok = True
            self.message.setText(text)
        except (OSError, ValueError, UnicodeError) as error:
            self.message.setText('Cannot load tool table: ' + str(error))
        self._update_apply_button()

    def _render(self, rows):
        self._rows = paired_rows(rows)
        blocker = QtCore.QSignalBlocker(self.table)
        self.table.setRowCount(len(self._rows))
        for row_index, row in enumerate(self._rows):
            for col, field in enumerate(FIELDS):
                value = row['_wear'].get(field[0], '0') if field.endswith('_wear') else row.get(field, '')
                self.table.setItem(row_index, col, _item(field, value))
        del blocker
        self._dirty = False

    def _edited(self, *_args):
        self._dirty = True
        self.message.setText('Unsaved edits · Save tool table, then Apply to machine to activate changes')

    def _finish_edit(self):
        focused = QtWidgets.QApplication.focusWidget()
        if focused and self.table.isAncestorOf(focused):
            focused.clearFocus()

    def _collect(self):
        self._finish_edit()
        rows = []
        if self.table.rowCount() > MAX_TOOLS:
            raise ValueError('Table exceeds 1000 entries')
        for index in range(self.table.rowCount()):
            row = dict(self._rows[index])
            row['_wear'] = dict(row.get('_wear', {}))
            for col, field in enumerate(FIELDS):
                item = self.table.item(index, col)
                value = item.text().strip() if item else ''
                if field.endswith('_wear'):
                    row['_wear'][field[0]] = value or '0'
                else:
                    row[field] = value
            rows.append(row)
        return native_rows(rows)

    def add_row(self):
        if not self._loaded_ok or self.table.rowCount() >= MAX_TOOLS // 2:
            return
        index = self.table.rowCount()
        self._rows.append({'_wear': {}})
        self.table.insertRow(index)
        for col, field in enumerate(FIELDS):
            self.table.setItem(index, col, _item(field, '0' if field.endswith('_wear') else ''))
        self.table.setCurrentCell(index, 0)
        self.table.scrollToItem(self.table.item(index, 0))
        self._edited()

    def remove_row(self):
        index = self.table.currentRow()
        if index < 0:
            return
        self.table.removeRow(index)
        self._rows.pop(index)
        self._edited()

    def save_draft(self):
        if not self._loaded_ok:
            return False
        try:
            rows = self._collect()
            text = serialize_table(rows)
            atomic_write(self.draft, text)
            # An unverified legacy draft stays unverified after saving.
            metadata = {'source': str(self.source.resolve()),
                        'source_sha256': _digest(self._source_bytes) if self._trusted_origin else None,
                        'draft_sha256': _digest(text.encode('utf-8'))}
            atomic_write(self._metadata, json.dumps(metadata, indent=2) + '\n')
        except (OSError, ValueError) as error:
            self.message.setText('Tool table save failed: ' + str(error))
            return False
        self._rows = paired_rows(rows)
        self._dirty = False
        self.message.setText('Tool table saved · Apply to machine to activate changes')
        return True

    def ask_close(self):
        self._finish_edit()
        if not self.dirty:
            return True
        answer = QtWidgets.QMessageBox.question(
            self, 'Unsaved tool edits', 'Save tool table before continuing?',
            QtWidgets.QMessageBox.Save | QtWidgets.QMessageBox.Discard | QtWidgets.QMessageBox.Cancel,
            QtWidgets.QMessageBox.Cancel)
        if answer == QtWidgets.QMessageBox.Save:
            return self.save_draft()
        return answer == QtWidgets.QMessageBox.Discard

    def reload_source(self):
        if not self.ask_close():
            return False
        try:
            data = self.source.read_bytes()
            rows = parse_table(data.decode('utf-8'))
            paired_rows(rows)
        except (OSError, ValueError, UnicodeError) as error:
            self.message.setText('Reload failed: ' + str(error))
            return False
        self._source_bytes = data
        self._trusted_origin = True
        self._loaded_ok = True
        self._render(rows)
        self._update_apply_button()
        self.message.setText('Machine table reloaded · previously saved edits remain on disk')
        return True

    def set_apply_enabled(self, enabled):
        self._apply_enabled = bool(enabled)
        self._update_apply_button()

    def _update_apply_button(self):
        self.apply_button.setEnabled(self._apply_enabled and self._loaded_ok and self._trusted_origin)

    def apply(self):
        # Authorize only in direct response to an operator click, and again after
        # the modal confirmation because machine state may change while it is open.
        if not (self._apply_enabled and self._loaded_ok and self._trusted_origin and self.allowed_apply()):
            self.message.setText('Applying the tool table is unavailable in the current machine state')
            return False
        try:
            rows = self._collect()
            current = self.source.read_bytes()
            if current != self._source_bytes:
                raise ValueError('Machine table changed externally. Save tool table and Reload from machine before applying.')
            old_rows = parse_table(current.decode('utf-8'))
            old = {row['T']: row for row in old_rows}
            new = {row['T']: row for row in rows}
            changes = []
            for number in sorted(set(old) | set(new), key=int):
                if old.get(number) == new.get(number):
                    continue
                if number not in new:
                    changes.append(f'T{number}: remove')
                elif number not in old:
                    changes.append(f'T{number}: add ' + ' '.join(f'{k}={v}' for k, v in new[number].items()))
                else:
                    detail = ', '.join(f'{key}: {old[number].get(key, "—")} → {new[number].get(key, "—")}'
                                       for key in sorted(set(old[number]) | set(new[number]))
                                       if old[number].get(key) != new[number].get(key))
                    changes.append(f'T{number}: {detail}')
            if not changes:
                self.message.setText('No changes to apply')
                return True
            dialog = QtWidgets.QMessageBox(self)
            dialog.setWindowTitle('Apply tool table')
            dialog.setText(f'Apply changes to {len(changes)} tools?')
            dialog.setInformativeText('\n'.join(changes[:8]) + ('\nOpen details to review every change.' if len(changes) > 8 else ''))
            dialog.setDetailedText('\n'.join(changes))
            dialog.setStandardButtons(QtWidgets.QMessageBox.Apply | QtWidgets.QMessageBox.Cancel)
            dialog.setDefaultButton(QtWidgets.QMessageBox.Cancel)
            if dialog.exec_() != QtWidgets.QMessageBox.Apply:
                return False
            if not self._apply_enabled or not self.allowed_apply():
                raise ValueError('Machine state changed; apply cancelled')
            if self.source.read_bytes() != current:
                raise ValueError('Machine table changed during review; Reload from machine before applying')
            text = serialize_table(rows)
            backup = self.storage.backup(self.source)
            if backup is None or Path(backup).read_bytes() != current or self.source.read_bytes() != current:
                raise ValueError('Machine table changed during backup; apply cancelled')
            atomic_write(self.source, text)
            self._source_bytes = text.encode('utf-8')
            self._rows = paired_rows(rows)
            self._trusted_origin = True
            self.applied.emit()
            if self.save_draft():
                self.message.setText('Tool table applied · original saved in backups')
        except (OSError, ValueError, UnicodeError) as error:
            self.message.setText('Apply failed: ' + str(error))
            return False
        return True
