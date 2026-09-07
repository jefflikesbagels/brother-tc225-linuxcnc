"""Touch program editor and independent execution view; no machine commands."""
import hashlib
import time
from pathlib import Path

from PyQt5 import QtCore, QtGui, QtWidgets

from gui_storage import UIStorage, atomic_write


class ProgramPanel(QtWidgets.QWidget):
    loadRequested = QtCore.pyqtSignal(str)
    dialogOpened = QtCore.pyqtSignal(object)
    dialogClosed = QtCore.pyqtSignal(object)

    def __init__(self, parent=None, storage=None):
        super().__init__(parent)
        self.storage = storage or UIStorage()
        self.path = None
        self.disk_hash = None
        self.running_path = None
        self.running_version = None
        self.running_digest = None
        self._running_stale = False
        self._next_disk_check = 0
        self.execution_path = None
        self.execution_busy = False
        self.can_replace = lambda path: not (self.execution_busy and path == self.execution_path)
        self.active_line = None
        self._running_error = None
        self._setting_text = False
        try:
            recent = self.storage.json_read('recent.json', [])
            self.recent = [p for p in recent if isinstance(p, str)][:12] if isinstance(recent, list) else []
        except (OSError, ValueError):
            self.recent = []
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        bar = QtWidgets.QHBoxLayout()
        layout.addLayout(bar)
        for label, callback in [('Open', self.open_dialog), ('Close', self.close_file),
                                ('Save', self.save), ('Save As', self.save_as),
                                ('Undo', self.undo), ('Redo', self.redo),
                                ('Recover', self.recover)]:
            button = QtWidgets.QPushButton(label)
            button.setMinimumHeight(48)
            button.setFocusPolicy(QtCore.Qt.NoFocus)
            button.clicked.connect(callback)
            bar.addWidget(button)
        second = QtWidgets.QHBoxLayout()
        layout.addLayout(second)
        active = QtWidgets.QPushButton('Open active program')
        active.clicked.connect(self.open_active)
        second.addWidget(active)
        self.load_button = QtWidgets.QPushButton('Load into LinuxCNC')
        self.load_button.clicked.connect(self.request_load)
        second.addWidget(self.load_button)
        self.recent_combo = QtWidgets.QComboBox()
        self.recent_combo.activated.connect(self.open_recent)
        second.addWidget(self.recent_combo, 1)
        self.caption = QtWidgets.QLabel()
        self.caption.setWordWrap(True)
        layout.addWidget(self.caption)
        self.editor = self._text_box()
        self.editor.setObjectName('program_editor')
        self.editor.textChanged.connect(self._changed)
        self.editor.document().modificationChanged.connect(self.refresh)
        layout.addWidget(self.editor, 1)
        self.recovery_timer = QtCore.QTimer(self)
        self.recovery_timer.setSingleShot(True)
        self.recovery_timer.setInterval(750)
        self.recovery_timer.timeout.connect(self.save_recovery)

        self.run_view = QtWidgets.QWidget()
        run_layout = QtWidgets.QVBoxLayout(self.run_view)
        run_layout.setContentsMargins(0, 0, 0, 0)
        self.run_caption = QtWidgets.QLabel('AUTO PROGRAM · No program loaded')
        self.run_caption.setWordWrap(True)
        run_layout.addWidget(self.run_caption)
        self.run_text = self._text_box()
        self.run_text.setReadOnly(True)
        self.run_text.setObjectName('running_program')
        run_layout.addWidget(self.run_text, 1)
        self._refresh_recent()
        self.refresh()

    @staticmethod
    def _text_box():
        widget = QtWidgets.QPlainTextEdit()
        widget.setLineWrapMode(QtWidgets.QPlainTextEdit.NoWrap)
        widget.setFont(QtGui.QFont('DejaVu Sans Mono', 12))
        return widget

    @property
    def dirty(self):
        return self.editor.document().isModified()

    @staticmethod
    def _path(filename):
        return Path(filename).expanduser().resolve() if filename else None

    def refresh(self, *_):
        name = str(self.path) if self.path else 'Untitled'
        self.caption.setText(name + (' · Unsaved changes' if self.dirty else ''))
        self.load_button.setEnabled(self.path is not None and not self.execution_busy)

    def _changed(self):
        if not self._setting_text:
            self.refresh()
            self.recovery_timer.start()

    def _replace_text(self, text, modified=False):
        self.recovery_timer.stop()
        self._setting_text = True
        try:
            self.editor.setPlainText(text)
            self.editor.document().setModified(modified)
        finally:
            self._setting_text = False
        self.refresh()

    def _error(self, title, error):
        QtWidgets.QMessageBox.warning(self, title, str(error))
        return False

    def _discard_or_save(self):
        if not self.dirty:
            return True
        choice = QtWidgets.QMessageBox.question(
            self, 'Unsaved program', 'Save changes before closing this editor buffer?',
            QtWidgets.QMessageBox.Save | QtWidgets.QMessageBox.Discard | QtWidgets.QMessageBox.Cancel,
            QtWidgets.QMessageBox.Cancel)
        if choice == QtWidgets.QMessageBox.Cancel:
            return False
        if choice == QtWidgets.QMessageBox.Save:
            return self.save()
        self.recovery_timer.stop()
        try:
            self.storage.clear_recovery()
        except OSError as error:
            return self._error('Discard changes', error)
        return True

    def _refresh_recent(self):
        self.recent_combo.clear()
        self.recent_combo.addItem('Recent programs…', None)
        for path in self.recent:
            self.recent_combo.addItem(Path(path).name, path)
            self.recent_combo.setItemData(self.recent_combo.count() - 1, path, QtCore.Qt.ToolTipRole)

    def remember(self, path):
        path = str(path)
        self.recent = ([path] + [p for p in self.recent if p != path])[:12]
        self._refresh_recent()
        try:
            self.storage.json_write('recent.json', self.recent)
        except OSError as error:
            self.caption.setText('Recent programs could not be saved: ' + str(error))

    def _dialog(self, saving=False):
        folder = self.path.parent if self.path else Path.home() / 'linuxcnc/nc_files'
        if not folder.exists():
            folder = Path.home()
        dialog = QtWidgets.QFileDialog(self, 'Save program' if saving else 'Open program', str(folder))
        dialog.setOption(QtWidgets.QFileDialog.DontUseNativeDialog, True)
        dialog.setNameFilter('NC programs (*.ngc *.nc *.tap);;All files (*)')
        dialog.setAcceptMode(QtWidgets.QFileDialog.AcceptSave if saving else QtWidgets.QFileDialog.AcceptOpen)
        dialog.setFileMode(QtWidgets.QFileDialog.AnyFile if saving else QtWidgets.QFileDialog.ExistingFile)
        dialog.resize(850, 650)
        if saving:
            dialog.selectFile(self.path.name if self.path else 'program.ngc')
        self.dialogOpened.emit(dialog)
        try:
            return dialog.selectedFiles()[0] if dialog.exec_() and dialog.selectedFiles() else None
        finally:
            self.dialogClosed.emit(dialog)
            dialog.deleteLater()

    def open_dialog(self):
        filename = self._dialog()
        return self.load(filename) if filename else False

    def open_recent(self, index):
        filename = self.recent_combo.itemData(index)
        if filename:
            self.load(filename)
        self.recent_combo.setCurrentIndex(0)

    def open_active(self):
        return self.load(self.running_path) if self.running_path else False

    def load(self, filename):
        path = self._path(filename)
        if path is None:
            return False
        try:
            raw = path.read_bytes()
            text = raw.decode('utf-8')
        except (OSError, UnicodeError) as error:
            return self._error('Open program', error)
        if not self._discard_or_save():
            return False
        self.path = path
        self.disk_hash = hashlib.sha256(raw).hexdigest()
        self._replace_text(text)
        self.remember(path)
        return True

    def save(self):
        return self.save_to(self.path) if self.path else self.save_as()

    def save_as(self):
        filename = self._dialog(saving=True)
        return self.save_to(filename) if filename else False

    def save_to(self, filename):
        path = self._path(filename)
        if path is None:
            return False
        if not self.can_replace(path):
            return self._error('Program is active', 'Stop program execution before replacing the active file. Save As may be used for a different file.')
        try:
            if path == self.path and self.disk_hash is not None:
                current = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
                if current != self.disk_hash:
                    choice = QtWidgets.QMessageBox.question(
                        self, 'Program changed on disk',
                        'This file was changed or removed outside the editor. Back up and replace it?',
                        QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
                    if choice != QtWidgets.QMessageBox.Yes:
                        return False
            if not self.can_replace(path):
                return self._error('Program is active', 'The machine started using this file; save to a different file.')
            self.storage.backup(path)
            text = self.editor.toPlainText()
            atomic_write(path, text)
        except (OSError, UnicodeError) as error:
            return self._error('Save program', error)
        self.path = path
        self.disk_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()
        self.editor.document().setModified(False)
        self.recovery_timer.stop()
        self.refresh()
        self.remember(path)
        try:
            self.storage.clear_recovery()
        except OSError as error:
            self.caption.setText('Program saved; recovery could not be cleared: ' + str(error))
        return True

    def request_load(self):
        if self.execution_busy or self.path is None:
            return False
        if self.dirty and not self.save():
            return False
        self.loadRequested.emit(str(self.path))
        return True

    def close_file(self):
        if not self._discard_or_save():
            return False
        self.path = None
        self.disk_hash = None
        self._replace_text('')
        return True

    def save_recovery(self):
        self.recovery_timer.stop()
        if not self.dirty:
            return True
        try:
            self.storage.json_write('recovery.json', {
                'version': 1, 'path': str(self.path) if self.path else None,
                'text': self.editor.toPlainText(), 'disk_hash': self.disk_hash})
            return True
        except OSError as error:
            self.caption.setText('Recovery could not be saved: ' + str(error))
            return False

    def recover(self):
        try:
            data = self.storage.json_read('recovery.json', None)
            if data is None:
                QtWidgets.QMessageBox.information(self, 'Recover program', 'No unsaved program to recover.')
                return False
            if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('text'), str):
                raise ValueError('Invalid recovery file')
            if data.get('path') is not None and not isinstance(data['path'], str):
                raise ValueError('Invalid recovery path')
            if not self._discard_or_save():
                return False
            self.path = self._path(data.get('path'))
            self.disk_hash = data.get('disk_hash')
            self._replace_text(data['text'], modified=True)
            self.recovery_timer.start()
            return True
        except (OSError, ValueError) as error:
            return self._error('Recover program', error)

    def ask_close(self):
        """Close the application, retaining draft recovery if requested."""
        if not self.dirty:
            self.recovery_timer.stop()
            return True
        choice = QtWidgets.QMessageBox.question(
            self, 'Exit', 'Keep unsaved program changes for recovery next time?',
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No | QtWidgets.QMessageBox.Cancel,
            QtWidgets.QMessageBox.Cancel)
        if choice == QtWidgets.QMessageBox.Cancel:
            return False
        if choice == QtWidgets.QMessageBox.Yes:
            return self.save_recovery()
        self.recovery_timer.stop()
        try:
            self.storage.clear_recovery()
            return True
        except OSError as error:
            return self._error('Exit', error)

    def undo(self):
        self.editor.undo()

    def redo(self):
        self.editor.redo()

    def set_execution_state(self, filename, busy):
        self.execution_path = self._path(filename)
        self.execution_busy = bool(busy)
        self.refresh()

    def confirm_loaded(self, filename):
        """Called on LinuxCNC file-loaded, including explicit reload of same path."""
        self.running_path = None
        self.running_version = None
        self.running_digest = None
        self._running_stale = False
        self.set_running_program(filename)

    def set_running_program(self, filename, line=None):
        path = self._path(filename)
        changed_path = path != self.running_path
        if changed_path:
            self.running_path = path
            self.running_version = None
            self.running_digest = None
            self._running_stale = False
            self._running_error = None
        if path is None:
            if self.run_text.toPlainText():
                self.run_text.clear()
            self.run_caption.setText('AUTO PROGRAM · No program loaded')
            self.run_text.setExtraSelections([])
            self.active_line = None
            return
        try:
            stat = path.stat()
            version = (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)
            raw = None
            now = time.monotonic()
            # Metadata may be unchanged after a same-size edit on filesystems
            # with coarse timestamps. Check content at most once per second.
            if self.running_version is None or now >= self._next_disk_check:
                raw = path.read_bytes()
                self._next_disk_check = now + 1
            digest = hashlib.sha256(raw).digest() if raw is not None else self.running_digest
            if self._running_stale or (self.running_version is not None and (
                    version != self.running_version or digest != self.running_digest)):
                self._running_stale = True
                self.run_caption.setText('AUTO PROGRAM · File changed on disk; reload into LinuxCNC to match lines')
                self.run_text.setExtraSelections([])
                self.active_line = None
                return
            if changed_path or version != self.running_version:
                text = raw.decode('utf-8')
                self.run_text.setPlainText(text)
                self.running_version = version
                self.running_digest = digest
                self.active_line = None
                self._running_error = None
                if changed_path and not self.dirty:
                    self.load(path)
        except (OSError, UnicodeError) as error:
            self._running_error = str(error)
            self.run_caption.setText('AUTO PROGRAM · Cannot read ' + str(path) + ': ' + str(error))
            self.run_text.clear()
            self.run_text.setExtraSelections([])
            self.active_line = None
            self.running_version = None
            return
        valid_line = line if isinstance(line, int) and 1 <= line <= self.run_text.blockCount() else None
        self.run_caption.setText('AUTO PROGRAM · ' + path.name + (f' · Line {valid_line}' if valid_line else ''))
        if valid_line == self.active_line:
            return
        self.active_line = valid_line
        selections = []
        if valid_line is not None:
            selection = QtWidgets.QTextEdit.ExtraSelection()
            cursor = QtGui.QTextCursor(self.run_text.document().findBlockByLineNumber(valid_line - 1))
            selection.cursor = cursor
            selection.format.setBackground(QtGui.QColor('#245b88'))
            selection.format.setProperty(QtGui.QTextFormat.FullWidthSelection, True)
            selections.append(selection)
            self.run_text.setTextCursor(cursor)
            self.run_text.ensureCursorVisible()
        self.run_text.setExtraSelections(selections)
