"""Shared offline program text and editor. Never interprets or executes G-code."""
import pathlib
import tkinter as tk
from tkinter import messagebox
import hashlib
from gui_storage import UIStorage, atomic_write
from file_browser import TouchFileBrowser
from display_widgets import BG, CARD, FG, DIM, BLUE

class ProgramEditor:
    def __init__(self,parent,set_target,storage=None):
        self.storage=storage or UIStorage()
        self.recovery_timer=None
        self.disk_hash=None
        self.recent=[]
        try:
            saved=self.storage.json_read("recent.json",[])
            if isinstance(saved,list):self.recent=[p for p in saved if isinstance(p,str)][:12]
        except (OSError,ValueError):pass
        self.path=None
        self.dirty=False
        self.active_line=None
        self.run_frame=None
        self.set_target=set_target
        bar=tk.Frame(parent,bg=BG);bar.pack(fill='x',pady=8)
        for name,callback in [('Open',self.open_dialog),('Close',self.close_file),('Save',self.save),('Save As',self.save_as),('Undo',self.undo),('Redo',self.redo),('Recover',self.recover)]:
            tk.Button(bar,text=name,command=callback,bg=BLUE,fg=FG,relief='flat',pady=10).pack(side='left',padx=4)
        self.caption=tk.Label(parent,text='No program selected',bg=BG,fg=DIM,anchor='w')
        self.caption.pack(fill='x',pady=6)
        self.editor=self.text_box(parent,editable=True)
        self.editor.bind('<FocusIn>',lambda e:self.set_target(self.editor))
        self.editor.bind('<<Modified>>',self.changed)
        self.browser=TouchFileBrowser(parent,set_target,self.choose_file,self.focus_editor)

    def text_box(self,parent,editable):
        frame=tk.Frame(parent,bg=BG);frame.pack(fill='both',expand=True,pady=6)
        text=tk.Text(frame,wrap='none',height=8,font=('DejaVu Sans Mono',-14),
            bg=CARD,fg=FG,insertbackground=FG,selectbackground=BLUE,undo=editable,
            padx=12,pady=8,state='normal' if editable else 'disabled')
        text.grid(row=0,column=0,sticky='nsew')
        vertical=tk.Scrollbar(frame,command=text.yview,width=24);vertical.grid(row=0,column=1,sticky='ns')
        horizontal=tk.Scrollbar(frame,command=text.xview,orient='horizontal',width=20);horizontal.grid(row=1,column=0,sticky='ew')
        text.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
        frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
        return text

    def build_run_view(self,parent):
        self.run_frame=tk.Frame(parent,bg=BG,padx=18,pady=8)
        self.run_caption=tk.Label(self.run_frame,text='AUTO PROGRAM • No program selected',bg=BG,fg=FG,anchor='w')
        self.run_caption.pack(fill='x')
        self.run_text=self.text_box(self.run_frame,editable=False)
        self.run_text.tag_configure('active',background=BLUE,foreground=FG)
        self.refresh()
        return self.run_frame

    def changed(self,event=None):
        if self.editor.edit_modified():
            self.dirty=True
            self.active_line=None  # An edit invalidates any previous execution-line mapping.
            self.editor.edit_modified(False)
            self.refresh()
            if self.recovery_timer is not None:self.editor.after_cancel(self.recovery_timer)
            self.recovery_timer=self.editor.after(750,self.save_recovery)

    def refresh(self):
        name=self.path.name if self.path else 'Untitled'
        suffix=' • Unsaved' if self.dirty else ''
        self.caption.configure(text=name+suffix)
        if self.run_frame is not None:
            self.run_caption.configure(text='AUTO PROGRAM • '+name+suffix+
                (f' • Line {self.active_line}' if self.active_line else ' • Running line: —'))
            view=self.run_text.yview()
            self.run_text.configure(state='normal')
            self.run_text.delete('1.0','end')
            self.run_text.insert('1.0',self.editor.get('1.0','end-1c'))
            self.run_text.configure(state='disabled')
            self.run_text.yview_moveto(view[0])
            self.highlight()

    def set_active_line(self,line=None):
        """Future read-only status hook: one-based source line, None if unknown."""
        count=int(self.editor.index('end-1c').split('.')[0])
        self.active_line=line if isinstance(line,int) and 1<=line<=count and not self.dirty else None
        self.refresh()

    def highlight(self):
        self.run_text.tag_remove('active','1.0','end')
        if self.active_line:
            index=f'{self.active_line}.0'
            self.run_text.tag_add('active',index,index+' lineend+1c')
            self.run_text.see(index)

    def focus_editor(self):
        self.set_target(self.editor);self.editor.focus_set()

    def focus_target(self):
        return self.browser.filename if self.browser.winfo_manager() else self.editor

    def open_dialog(self):
        folder=self.path.parent if self.path else pathlib.Path.home()/'linuxcnc/nc_files'
        if not folder.exists():folder=pathlib.Path.home()
        self.browser.show(folder,self.recent)

    def choose_file(self,path,saving):
        if saving:
            if path.exists() and not messagebox.askyesno('Save program','Replace '+str(path)+'?'):return False
            return self.save_to(path)
        if self.dirty and not messagebox.askyesno('Open program','Discard unsaved program changes?'):return False
        return self.load(path)

    def remember(self,path):
        name=str(path.resolve())
        self.recent=[name]+[p for p in self.recent if p!=name]
        self.recent=self.recent[:12]
        try:self.storage.json_write('recent.json',self.recent)
        except OSError as error:self.caption.configure(text='Recent-file list could not be saved: '+str(error))

    def cancel_recovery_timer(self):
        if self.recovery_timer is not None:
            self.editor.after_cancel(self.recovery_timer);self.recovery_timer=None

    def save_recovery(self):
        self.cancel_recovery_timer()
        if not self.dirty:return True
        try:
            self.storage.json_write('recovery.json',{'version':1,'path':str(self.path) if self.path else None,
                'text':self.editor.get('1.0','end-1c'),'disk_hash':self.disk_hash})
            return True
        except OSError as error:
            self.caption.configure(text='Recovery could not be saved: '+str(error));return False

    def recover(self):
        try:
            data=self.storage.json_read('recovery.json',None)
            if data is None:
                messagebox.showinfo('Recover program','No unsaved program to recover.');return False
            if not isinstance(data,dict) or data.get('version')!=1 or not isinstance(data.get('text'),str):
                raise ValueError('Invalid recovery file')
            if data.get('path') is not None and not isinstance(data['path'],str):raise ValueError('Invalid recovery path')
            if self.dirty and not messagebox.askyesno('Recover program','Replace the current unsaved editor text?'):return False
            self.cancel_recovery_timer()
            self.editor.delete('1.0','end');self.editor.insert('1.0',data['text'])
            self.editor.edit_reset();self.editor.edit_modified(False)
            self.path=pathlib.Path(data['path']) if data.get('path') else None
            self.disk_hash=data.get('disk_hash');self.dirty=True;self.active_line=None;self.refresh()
            return True
        except (OSError,ValueError) as error:
            messagebox.showerror('Recover program',str(error));return False

    def load(self,path):
        path=pathlib.Path(path).expanduser().resolve()
        try:
            raw=path.read_bytes();text=raw.decode('utf-8')
        except (OSError,UnicodeError) as error:
            messagebox.showerror('Open program',str(error));return False
        self.cancel_recovery_timer()
        self.editor.delete('1.0','end');self.editor.insert('1.0',text)
        self.editor.edit_reset();self.editor.edit_modified(False)
        self.path=path;self.disk_hash=hashlib.sha256(raw).hexdigest()
        self.dirty=False;self.active_line=None;self.refresh();self.remember(path)
        # A recovery from a previous session remains available until explicitly
        # recovered or superseded by a new edit. Loading alone never destroys it.
        return True

    def save(self):
        if self.path is None:return self.save_as()
        return self.save_to(self.path)

    def save_to(self,path):
        path=pathlib.Path(path).expanduser().resolve()
        try:
            if path==self.path and path.exists() and self.disk_hash is not None:
                current=hashlib.sha256(path.read_bytes()).hexdigest()
                if current!=self.disk_hash and not messagebox.askyesno('Program changed on disk',
                    'This file changed outside the editor. Back up and overwrite it?'):return False
            self.storage.backup(path)
            text=self.editor.get('1.0','end-1c')
            atomic_write(path,text)
        except (OSError,UnicodeError) as error:
            messagebox.showerror('Save program',str(error));return False
        self.path=path;self.disk_hash=hashlib.sha256(text.encode('utf-8')).hexdigest()
        self.dirty=False;self.editor.edit_modified(False);self.cancel_recovery_timer()
        self.refresh();self.remember(path)
        try:self.storage.clear_recovery()
        except OSError as error:self.caption.configure(text='Program saved; could not clear recovery: '+str(error))
        return True

    def save_as(self):
        folder=self.path.parent if self.path else pathlib.Path.home()/'linuxcnc/nc_files'
        if not folder.exists():folder=pathlib.Path.home()
        self.browser.show(folder,self.recent,saving=True,name=self.path.name if self.path else 'program.ngc')
        return False

    def close_file(self):
        """Close the editor buffer without deleting or changing the source file."""
        if self.dirty:
            name=self.path.name if self.path else 'this program'
            choice=messagebox.askyesnocancel('Close program',f'Save changes to {name} before closing?')
            if choice is None:return False
            if choice:
                if not self.save():return False
            else:
                self.cancel_recovery_timer()
                try:self.storage.clear_recovery()
                except OSError as error:
                    messagebox.showerror('Close program',str(error));return False
        self.cancel_recovery_timer()
        self.editor.delete('1.0','end')
        self.editor.edit_reset();self.editor.edit_modified(False)
        self.path=None;self.disk_hash=None;self.dirty=False;self.active_line=None
        self.refresh()
        return True

    def undo(self):
        try:self.editor.edit_undo()
        except tk.TclError:pass

    def redo(self):
        try:self.editor.edit_redo()
        except tk.TclError:pass
