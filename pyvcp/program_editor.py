"""Shared offline program text and editor. Never interprets or executes G-code."""
import pathlib
import tkinter as tk
from tkinter import filedialog, messagebox
from display_widgets import BG, CARD, FG, DIM, BLUE

class ProgramEditor:
    def __init__(self,parent,set_target):
        self.path=None
        self.dirty=False
        self.active_line=None
        self.run_frame=None
        self.set_target=set_target
        bar=tk.Frame(parent,bg=BG);bar.pack(fill='x',pady=8)
        for name,callback in [('Open',self.open_dialog),('Save',self.save),('Save As',self.save_as),('Undo',self.undo),('Redo',self.redo)]:
            tk.Button(bar,text=name,command=callback,bg=BLUE,fg=FG,relief='flat',pady=10).pack(side='left',padx=4)
        self.caption=tk.Label(parent,text='No program selected',bg=BG,fg=DIM,anchor='w')
        self.caption.pack(fill='x',pady=6)
        self.editor=self.text_box(parent,editable=True)
        self.editor.bind('<FocusIn>',lambda e:self.set_target(self.editor))
        self.editor.bind('<<Modified>>',self.changed)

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

    def open_dialog(self):
        if self.dirty and not messagebox.askyesno('Open program','Discard unsaved program changes?'):return
        path=filedialog.askopenfilename(title='Open program',filetypes=[('G-code','*.ngc *.nc *.tap'),('All files','*')])
        if path:self.load(path)

    def load(self,path):
        path=pathlib.Path(path)
        try:text=path.read_text()
        except (OSError,UnicodeError) as error:
            messagebox.showerror('Open program',str(error));return False
        self.editor.delete('1.0','end');self.editor.insert('1.0',text)
        self.editor.edit_reset();self.editor.edit_modified(False)
        self.path=path;self.dirty=False;self.active_line=None;self.refresh()
        return True

    def save(self):
        if self.path is None:return self.save_as()
        try:self.path.write_text(self.editor.get('1.0','end-1c'))
        except OSError as error:
            messagebox.showerror('Save program',str(error));return False
        self.dirty=False;self.refresh();return True

    def save_as(self):
        path=filedialog.asksaveasfilename(title='Save program',defaultextension='.ngc',filetypes=[('G-code','*.ngc')])
        if path:
            old=self.path;self.path=pathlib.Path(path)
            if not self.save():self.path=old;self.refresh()

    def undo(self):
        try:self.editor.edit_undo()
        except tk.TclError:pass

    def redo(self):
        try:self.editor.edit_redo()
        except tk.TclError:pass
