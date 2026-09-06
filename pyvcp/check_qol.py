"""Offline GUI regression checks. Requires DISPLAY; uses only temporary files."""
import os
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from portrait import Portrait


class QualityOfLifeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.env = patch.dict(os.environ, BROTHER_GUI_STATE_DIR=str(self.folder/'state'))
        self.env.start()
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = Portrait(self.root)
        self.root.withdraw()
        self.root.update()
        self.editor = self.app.program

    def tearDown(self):
        self.app.program.cancel_recovery_timer()
        if self.app.notes_timer is not None:
            self.root.after_cancel(self.app.notes_timer)
        for timer in self.root.tk.call('after', 'info'):
            self.root.tk.call('after', 'cancel', timer)
        self.root.destroy()
        self.env.stop()
        self.temp.cleanup()

    def edit(self, text):
        self.editor.editor.delete('1.0', 'end')
        self.editor.editor.insert('1.0', text)
        self.root.update()

    def test_notes_reload(self):
        notes = 'Setup notes\nSecond line\nThird line'
        self.app.entry.insert('1.0', notes)
        self.root.update()
        self.assertTrue(self.app.save_notes())
        other = tk.Toplevel(self.root)
        restored = Portrait(other)
        other.withdraw()
        self.assertEqual(restored.entry.get('1.0', 'end-1c'), notes)
        for timer in self.root.tk.call('after', 'info'):
            self.root.tk.call('after', 'cancel', timer)
        other.destroy()

    def test_backup_recovery_and_external_change(self):
        path = self.folder/'part.ngc'
        original = b'G90\r\nM2\r\n'
        path.write_bytes(original)
        self.assertTrue(self.editor.load(path))
        self.edit('G90\nG0 X1\nM2\n')
        self.assertTrue(self.editor.save_recovery())
        self.assertTrue(self.editor.load(path))
        self.assertTrue(self.editor.recover())
        self.assertIn('X1', self.editor.editor.get('1.0', 'end'))
        self.assertTrue(self.editor.save())
        backups = list((self.folder/'state/backups').iterdir())
        self.assertEqual(backups[0].read_bytes(), original)
        self.assertFalse((self.folder/'state/recovery.json').exists())
        path.write_text('external edit')
        self.edit('my edit')
        with patch('program_editor.messagebox.askyesno', return_value=False):
            self.assertFalse(self.editor.save())
        self.assertEqual(path.read_text(), 'external edit')
        self.assertTrue(self.editor.dirty)
        with patch.object(self.editor.storage, 'backup', side_effect=OSError('disk full')), \
             patch('program_editor.messagebox.showerror'):
            self.assertFalse(self.editor.save_to(self.folder/'other.ngc'))
        self.assertTrue(self.editor.dirty)

    def test_browser_open_recent_save_as(self):
        path = self.folder/'part.ngc'
        path.write_text('M2\n')
        browser = self.editor.browser
        browser.show(self.folder, [])
        self.assertIn(path, browser.items)
        browser.listbox.selection_set(browser.items.index(path))
        browser.select()
        browser.accept()
        self.assertEqual(self.editor.path, path)
        self.assertEqual(self.editor.storage.json_read('recent.json', []), [str(path)])
        browser.show(self.folder, self.editor.recent, saving=True, name='copy')
        browser.show_recent()
        self.assertEqual(browser.items, [path])
        self.assertIs(self.editor.focus_target(), browser.filename)
        browser.accept()
        self.assertEqual((self.folder/'copy.ngc').read_text(), 'M2\n')
        self.assertIs(self.editor.focus_target(), self.editor.editor)

    def test_close_clears_active_buffer_and_prompts_for_dirty_text(self):
        path = self.folder/'close.ngc'
        path.write_text('G0 X1\nM2\n')
        self.assertTrue(self.editor.load(path))
        self.assertTrue(self.editor.close_file())
        self.assertIsNone(self.editor.path)
        self.assertEqual(self.editor.editor.get('1.0', 'end-1c'), '')
        self.assertEqual(path.read_text(), 'G0 X1\nM2\n')

        self.assertTrue(self.editor.load(path))
        self.edit('changed\n')
        with patch('program_editor.messagebox.askyesnocancel', return_value=None):
            self.assertFalse(self.editor.close_file())
        self.assertTrue(self.editor.dirty)
        with patch('program_editor.messagebox.askyesnocancel', return_value=False):
            self.assertTrue(self.editor.close_file())
        self.assertFalse(self.editor.dirty)
        self.assertEqual(path.read_text(), 'G0 X1\nM2\n')


if __name__ == '__main__':
    unittest.main()
