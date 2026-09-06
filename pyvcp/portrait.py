#!/usr/bin/python3
"""Offline portrait pyVCP design preview. No HAL component or commands."""
import pathlib
import tkinter as tk
import xml.etree.ElementTree as ET
import vcpparse
from tool_offsets import ToolOffsets
from program_editor import ProgramEditor
from gui_storage import UIStorage
from display_widgets import PositionTable, Viewer3D, Turret, MachineStatus

HERE = pathlib.Path(__file__).resolve().parent
BG, CARD, FG, DIM, BLUE = '#232629', '#31363b', '#eff0f1', '#bdc3c7', '#0E5AA7'

class OfflineComponent:
    # Static pyVCP widgets need a component identity, but never allocate HAL pins.
    def newpin(self, *args):
        raise RuntimeError('This offline prototype does not allow HAL pins')

class TouchKeyboard(tk.Frame):
    """Local text editing only: no global key injection or command execution."""
    def __init__(self, master, target):
        super().__init__(master, bg=BG, height=450, padx=12, pady=8)
        self.pack_propagate(False)
        self.target = target
        self.shift = False
        self.numeric = False
        self.keys = {}
        self.draw()

    def draw(self):
        for child in self.winfo_children():
            child.destroy()
        self.keys.clear()
        self.configure(height=450)
        if self.numeric:
            rows = [list('789') + ['Backspace'], list('456') + ['Left'],
                    list('123') + ['Right'], ['-', '0', '.', '+'],
                    ['ABC', 'Space', 'Enter', 'End']]
        else:
            rows = [list('1234567890') + ['Backspace'], list('qwertyuiop'),
                    list('asdfghjkl') + ['Enter'], ['Shift'] + list('zxcvbnm') + [',', '.', '/', chr(39)],
                    ['123', '-', '_', 'Left', 'Space', 'Right', 'End']]
        shifted = dict(zip('1234567890', '!@#$%^&*()'))
        shifted.update({',': '<', '.': '>', '/': '?', chr(39): chr(34), '-': '_'})
        for values in rows:
            row = tk.Frame(self, bg=BG)
            row.pack(fill='both', expand=True)
            for col, key in enumerate(values):
                row.columnconfigure(col, weight=3 if key == 'Space' else 1, uniform='keys')
                label = {'Backspace': '⌫', 'Left': '←', 'Right': '→', 'Shift': '⇧', 'Enter': '↵'}.get(key, key)
                if self.shift and not self.numeric and len(key) == 1:
                    label = shifted.get(key, key.upper())
                button = tk.Button(row, text=label, font=('DejaVu Sans', -16),
                    bg=BLUE if key in ('Enter', '123', 'ABC') or (key == 'Shift' and self.shift) else CARD,
                    fg=FG, activebackground=BLUE, activeforeground=FG,
                    relief='flat', takefocus=False, width=1,
                    command=lambda k=key, value=label: self.press(k, value))
                button.grid(row=0, column=col, sticky='nsew', padx=3, pady=3)
                row.rowconfigure(0, weight=1)
                self.keys[key] = button

    def press(self, key, value=None):
        if key in ('123', 'ABC', 'Shift'):
            if key == 'Shift':
                self.shift = not self.shift
            else:
                self.numeric = key == '123'
                self.shift = False
            self.draw()
            return
        target = self.target
        if target is None or not target.winfo_viewable():
            return
        if isinstance(target, tk.Text):
            self.press_text(key, value)
            return
        if key == 'Enter':
            target.focus_set()  # Execution requires the separate page button.
            return
        if key == 'End':
            target.icursor(tk.END)
            target.xview(tk.END)
            return
        target.focus_set()
        if key in ('Left', 'Right'):
            pos = target.index(tk.INSERT) + (-1 if key == 'Left' else 1)
            target.selection_clear()
            target.icursor(max(0, min(pos, len(target.get()))))
        else:
            selected = target.selection_present()
            if selected:
                start = target.index(tk.SEL_FIRST)
                target.delete(tk.SEL_FIRST, tk.SEL_LAST)
                target.icursor(start)
            if key == 'Backspace':
                pos = target.index(tk.INSERT)
                if not selected and pos:
                    target.delete(pos - 1)
            else:
                target.insert(tk.INSERT, ' ' if key == 'Space' else (value or key))
                if self.shift:
                    self.shift = False
                    self.draw()
        target.xview(tk.INSERT)

    def press_text(self, key, value):
        target = self.target
        target.focus_set()
        if key in ('Left', 'Right', 'End'):
            position = 'end-1c' if key == 'End' else 'insert' + ('-1c' if key == 'Left' else '+1c')
            target.mark_set('insert', position)
            target.tag_remove('sel', '1.0', 'end')
        else:
            selected = target.tag_ranges('sel')
            if selected:
                start = target.index('sel.first')
                target.delete('sel.first', 'sel.last')
                target.mark_set('insert', start)
            if key == 'Backspace':
                if not selected and target.compare('insert', '>', '1.0'):
                    target.delete('insert-1c', 'insert')
            else:
                text = '\n' if key == 'Enter' else (' ' if key == 'Space' else (value or key))
                target.insert('insert', text)
                if self.shift:
                    self.shift = False
                    self.draw()
        target.see('insert')

class Portrait:
    def __init__(self, root):
        self.root = root
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.storage = UIStorage()
        self.notes_timer = None
        self.notes_dirty = False
        self.notes_load_error = None
        root.title('Brother TC-225 • pyVCP preview')
        root.configure(bg=BG)
        root.tk.call('tk', 'scaling', 1.0)
        for pattern, value in [('*Background', BG), ('*Foreground', FG),
                               ('*Font', 'DejaVuSans -14'), ('*Button.activeBackground', BLUE),
                               ('*Button.activeForeground', FG), ('*Entry.insertBackground', FG)]:
            root.option_add(pattern, value)
        self.panel_height = self.read_panel_height()
        self.width, self.height = 1080, 1920 - self.panel_height
        root.geometry(f'{self.width}x{self.height}+0+{self.panel_height}')
        root.overrideredirect(True)
        self.header = tk.Frame(root, bg=BLUE, padx=24, pady=16)
        self.header.pack(fill='x')
        tk.Label(self.header, text='BROTHER  TC-225', bg=BLUE, font=('DejaVu Sans', -20, 'bold')).pack(side='left')
        tk.Button(self.header, text='×', command=self.close, bg=BLUE, relief='flat', font=('DejaVu Sans', -24), width=3).pack(side='right')
        self.status = MachineStatus(root)
        self.status.pack(fill='x')
        self.dro = PositionTable(root)
        self.dro.pack(fill='x', padx=18)
        self.nav = tk.Frame(root, pady=12)
        self.nav.pack(fill='x', padx=18)
        self.buttons = {}
        for name in ['Run', 'Edit', 'MDI', 'Setup', 'ATC', 'Tools', 'Diagnostics']:
            button = tk.Button(self.nav, text=name, command=lambda n=name: self.show(n), relief='flat', pady=12, font=('DejaVu Sans',-13))
            button.pack(side='left', expand=True, fill='x', padx=4)
            self.buttons[name] = button
        self.body = tk.Frame(root, height=620)
        self.body.pack_propagate(False)
        self.body.pack(fill='both', expand=True, padx=24)
        self.pages = {}
        for name in ['Run', 'Edit', 'MDI', 'Setup', 'ATC', 'Tools', 'Diagnostics']:
            frame = tk.Frame(self.body)
            self.pages[name] = frame
            if name == 'Run':
                self.viewer = Viewer3D(frame)
                self.viewer.pack(fill='both', expand=True, pady=(0, 12))
                self.static_panel(frame, 'run.xml')
            elif name == 'Edit':
                self.program = ProgramEditor(frame, self.set_keyboard_target, self.storage)
            elif name == 'MDI':
                self.build_mdi(frame)
            elif name == 'Tools':
                self.tool_offsets = ToolOffsets(frame, self.set_keyboard_target)
                self.tool_offsets.pack(fill='both', expand=True)
            elif name == 'ATC':
                self.turret = Turret(frame)
                self.turret.pack(fill='both', expand=True)
            else:
                self.static_panel(frame, 'setup.xml' if name == 'Setup' else 'diagnostics.xml')
        self.entry_area = tk.Frame(self.pages['Setup'], padx=12, pady=12)
        self.entry_area.pack(fill='x')
        self.notes_caption=tk.Label(self.entry_area, text='Operator notes', anchor='w', fg=DIM)
        self.notes_caption.pack(fill='x')
        notes_frame = tk.Frame(self.entry_area, bg=CARD)
        notes_frame.pack(fill='x', pady=10)
        self.entry = tk.Text(notes_frame, height=8, wrap='word', undo=True,
            font=('DejaVu Sans', -16), bg=CARD, fg=FG, insertbackground=FG,
            selectbackground=BLUE, relief='flat', padx=8, pady=8)
        self.entry.pack(side='left', fill='x', expand=True)
        notes_scroll = tk.Scrollbar(notes_frame, command=self.entry.yview, width=24)
        notes_scroll.pack(side='right', fill='y')
        self.entry.configure(yscrollcommand=notes_scroll.set)
        self.entry.bind('<FocusIn>', lambda e: self.set_keyboard_target(self.entry))
        try:self.entry.insert('1.0',self.storage.read('operator-notes.txt'))
        except (OSError,UnicodeError) as error:
            self.notes_load_error=str(error)
            self.notes_caption.configure(text='Operator notes • Load failed: '+str(error))
        self.entry.edit_modified(False)
        self.entry.bind('<<Modified>>',self.notes_changed)
        self.keyboard_space = tk.Frame(root, height=450, bg=BG)
        self.keyboard_space.pack(side='bottom', fill='x')
        self.keyboard_space.pack_propagate(False)
        self.keyboard = TouchKeyboard(self.keyboard_space, self.entry)
        self.program.build_run_view(self.keyboard_space)
        root.bind('<Escape>', lambda e: self.root.focus_set())
        self.show('Run')

    @staticmethod
    def read_panel_height():
        path = pathlib.Path.home()/'.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml'
        try:
            tree = ET.parse(path)
            panel = tree.find(".//property[@name='panel-1']")
            return int(panel.find("property[@name='size']").get('value')) * int(panel.find("property[@name='nrows']").get('value'))
        except (OSError, ET.ParseError, AttributeError, ValueError):
            return 64

    def static_panel(self, master, filename):
        vcpparse.filename = str(HERE/filename)
        vcpparse.create_vcp(master=master, comp=OfflineComponent())

    def show(self, name):
        for key, page in self.pages.items():
            page.pack_forget()
            self.buttons[key].configure(bg=BLUE if key == name else CARD)
        self.pages[name].pack(fill='both', expand=True)
        if hasattr(self, 'keyboard'):
            if name == 'ATC':
                self.keyboard_space.pack_forget()
            else:
                self.keyboard_space.pack(side='bottom', fill='x')
            if name == 'Run':
                self.program.run_frame.pack(fill='both',expand=True)
            else:
                self.program.run_frame.pack_forget()
            if name in ('Edit', 'MDI', 'Tools', 'Setup'):
                self.keyboard.pack(fill='both', expand=True)
            else:
                self.keyboard.pack_forget()
            target={'Edit':self.program.focus_target(), 'MDI':self.mdi_entry, 'Tools':self.tool_offsets.entries[0][0], 'Setup':self.entry}.get(name)
            self.set_keyboard_target(target)
            if target is not None:
                target.focus_set()
            else:
                self.root.focus_set()

    def set_rates(self, spindle_rpm=None, feed_mm_min=None, spindle_load_pct=None):
        self.dro.set_rates(spindle_rpm, feed_mm_min, spindle_load_pct)

    def set_keyboard_target(self, entry):
        self.keyboard.target = entry

    def build_mdi(self, frame):
        tk.Label(frame,text='MDI',font=('DejaVu Sans',-20,'bold'),anchor='w').pack(fill='x',pady=12)
        tk.Label(frame,text='Command',anchor='w').pack(fill='x')
        self.mdi_entry=tk.Entry(frame,font=('DejaVu Sans',-18),bg=CARD,relief='flat')
        self.mdi_entry.pack(fill='x',ipady=14,pady=12)
        self.mdi_entry.bind('<FocusIn>',lambda e:self.set_keyboard_target(self.mdi_entry))
        self.mdi_execute=tk.Button(frame,text='Execute (Simulate)',command=self.simulate_mdi,
            bg=BLUE,fg=FG,relief='flat',pady=15)
        self.mdi_execute.pack(fill='x',pady=8)
        self.mdi_history=tk.Text(frame,height=9,bg=CARD,fg=DIM,relief='flat',state='disabled',font=('DejaVu Sans',-14))
        self.mdi_history.pack(fill='both',expand=True,pady=12)

    def simulate_mdi(self):
        command=self.mdi_entry.get().strip()
        if not command:return
        self.mdi_history.configure(state='normal')
        self.mdi_history.insert('end', 'SIMULATED  > '+command+'\n')
        self.mdi_history.see('end')
        self.mdi_history.configure(state='disabled')
        self.mdi_entry.delete(0,'end')
        self.mdi_entry.focus_set()

    def notes_changed(self,event=None):
        if not self.entry.edit_modified():return
        self.entry.edit_modified(False);self.notes_dirty=True
        if self.notes_timer is not None:self.root.after_cancel(self.notes_timer)
        self.notes_timer=self.root.after(750,self.save_notes)

    def save_notes(self):
        if self.notes_timer is not None:self.root.after_cancel(self.notes_timer);self.notes_timer=None
        if not self.notes_dirty:return True
        try:
            if self.notes_load_error:raise OSError(self.notes_load_error)
            self.storage.write('operator-notes.txt',self.entry.get('1.0','end-1c'))
        except (OSError,UnicodeError) as error:
            self.notes_caption.configure(text='Operator notes • Save failed: '+str(error));return False
        self.notes_dirty=False;self.notes_caption.configure(text='Operator notes • Saved')
        return True

    def close(self):
        from tkinter import messagebox
        if not self.save_notes():
            messagebox.showerror('Operator notes','Notes could not be saved. The window will remain open.');return
        if self.program.dirty:
            keep=messagebox.askyesnocancel('Exit','Keep unsaved program changes for recovery next time?')
            if keep is None:return
            if keep:
                if not self.program.save_recovery():return
            else:
                self.program.cancel_recovery_timer()
                try:self.storage.clear_recovery()
                except OSError as error:
                    messagebox.showerror('Exit',str(error));return
        self.root.destroy()

if __name__ == '__main__':
    Portrait(tk.Tk()).root.mainloop()
