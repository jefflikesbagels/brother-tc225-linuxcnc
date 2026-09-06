"""Embedded touch file picker sharing the main onscreen keyboard."""
from pathlib import Path
import tkinter as tk
from display_widgets import BG,CARD,FG,DIM,BLUE

class TouchFileBrowser(tk.Frame):
    def __init__(self,parent,set_target,chosen,cancel):
        super().__init__(parent,bg=BG,padx=12,pady=8)
        self.set_target,self.chosen,self.cancel=set_target,chosen,cancel
        self.directory=Path.home()
        self.items=[];self.recent=[];self.saving=False
        bar=tk.Frame(self,bg=BG);bar.pack(fill='x')
        for name,command in [('Up',self.up),('Recent',self.show_recent),('Cancel',self.dismiss)]:
            tk.Button(bar,text=name,command=command,bg=BLUE,fg=FG,relief='flat',pady=12).pack(side='left',padx=4)
        self.title=tk.Label(bar,bg=BG,fg=FG);self.title.pack(side='right')
        pathbar=tk.Frame(self,bg=BG);pathbar.pack(fill='x',pady=8)
        self.path_entry=tk.Entry(pathbar,bg=CARD,fg=FG,insertbackground=FG,font=('DejaVu Sans',-15))
        self.path_entry.pack(side='left',fill='x',expand=True,ipady=10)
        self.path_entry.bind('<FocusIn>',lambda e:set_target(self.path_entry))
        tk.Button(pathbar,text='Go',command=self.go,bg=BLUE,fg=FG,relief='flat',pady=10).pack(side='right',padx=4)
        box=tk.Frame(self,bg=BG);box.pack(fill='both',expand=True)
        self.listbox=tk.Listbox(box,bg=CARD,fg=FG,selectbackground=BLUE,font=('DejaVu Sans',-24),
            height=5,exportselection=False,activestyle='none')
        self.listbox.pack(side='left',fill='both',expand=True)
        scroll=tk.Scrollbar(box,command=self.listbox.yview,width=32);scroll.pack(side='right',fill='y')
        self.listbox.configure(yscrollcommand=scroll.set)
        self.listbox.bind('<<ListboxSelect>>',self.select)
        self.listbox.bind('<Double-Button-1>',lambda e:self.accept())
        tk.Label(self,text='File name',bg=BG,fg=DIM,anchor='w').pack(fill='x',pady=(8,0))
        self.filename=tk.Entry(self,bg=CARD,fg=FG,insertbackground=FG,font=('DejaVu Sans',-15))
        self.filename.pack(fill='x',ipady=12,pady=6)
        self.filename.bind('<FocusIn>',lambda e:set_target(self.filename))
        self.action=tk.Button(self,text='Open',command=self.accept,bg=BLUE,fg=FG,relief='flat',pady=12)
        self.action.pack(fill='x')
        self.status=tk.Label(self,text='',bg=BG,fg=DIM,anchor='w');self.status.pack(fill='x',pady=6)

    def show(self,directory,recent,saving=False,name=''):
        self.recent=recent;self.saving=saving
        self.title.configure(text='Save program as' if saving else 'Open program')
        self.action.configure(text='Save here' if saving else 'Open selected')
        self.filename.delete(0,'end');self.filename.insert(0,name)
        self.list_directory(directory)
        self.place(x=0,y=0,relwidth=1,relheight=1);self.lift()
        self.filename.focus_set();self.set_target(self.filename)

    def list_directory(self,path):
        try:
            path=Path(path).expanduser().resolve()
            items=sorted(path.iterdir(),key=lambda p:(not p.is_dir(),p.name.lower()))
            self.items=[p for p in items if p.is_dir() or p.suffix.lower() in ('.ngc','.nc','.tap','.gcode','.txt')]
        except OSError as error:
            self.status.configure(text=str(error));return
        self.directory=path
        self.path_entry.delete(0,'end');self.path_entry.insert(0,str(path))
        self.listbox.delete(0,'end')
        for item in self.items:self.listbox.insert('end',('[DIR] ' if item.is_dir() else '')+item.name)
        self.status.configure(text=f'{len(self.items)} items • Select a folder, then Open to enter it')

    def go(self):self.list_directory(self.path_entry.get())
    def up(self):self.list_directory(self.directory.parent)

    def show_recent(self):
        self.items=[Path(p) for p in self.recent]
        self.listbox.delete(0,'end')
        for item in self.items:self.listbox.insert('end',str(item))
        self.status.configure(text='Recent programs')

    def select(self,event=None):
        selection=self.listbox.curselection()
        if selection:
            self.filename.delete(0,'end');self.filename.insert(0,str(self.items[selection[0]]))

    def accept(self):
        name=self.filename.get().strip()
        if not name:self.status.configure(text='Select a file or enter its name');return
        path=Path(name).expanduser()
        if not path.is_absolute():path=self.directory/path
        if path.is_dir():
            self.list_directory(path);self.filename.delete(0,'end');return
        if self.saving and not path.suffix:path=path.with_suffix('.ngc')
        if self.chosen(path,self.saving):self.dismiss()

    def dismiss(self):
        self.place_forget();self.cancel()
