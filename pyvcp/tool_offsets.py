"""Native LinuxCNC tool-table draft editor. Does not write the live tool.tbl."""
import math
import os
import pathlib
import re
import tkinter as tk
from display_widgets import BG, CARD, FG, DIM, BLUE

# LinuxCNC v2.9.10 emctool.h: CANON_POCKETS_MAX=1001, including spindle slot 0.
MAX_TOOLS = 1000
PAGE_SIZE = 8
FIELDS = ('T', 'P', 'description', 'Z', 'D')
NATIVE_FIELDS = 'TPXYZABCUVWDIJQ'
NUMBER = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
TOKEN = re.compile(r'([A-Z])\s*('+NUMBER+r')')


def parse_table(text):
    rows=[]
    for line in text.splitlines():
        code, _, comment=line.partition(';')
        if not code.strip():continue
        data={}
        pos=0
        for token in TOKEN.finditer(code):
            if code[pos:token.start()].strip():raise ValueError('Unrecognized tool-table text')
            key,value=token.groups()
            if key not in NATIVE_FIELDS or key in data:raise ValueError('Invalid or duplicate tool-table field')
            data[key]=value;pos=token.end()
        if code[pos:].strip():raise ValueError('Unrecognized tool-table text')
        data['description']=comment.strip()
        validate_row(data)
        rows.append(data)
    if len(rows)>MAX_TOOLS:raise ValueError('Table exceeds 1000 entries')
    validate_unique(rows)
    return rows


def validate_row(row):
    for key in ('T','P'):
        value=row.get(key,'')
        if not value.isdigit():raise ValueError(f'{key} must be a nonnegative integer')
    if not 0<=int(row['T'])<=2147483647:raise ValueError('Tool number out of range')
    if not 0<=int(row['P'])<=1000:raise ValueError('Pocket must be 0–1000')
    for key,value in row.items():
        if key in ('T','P','description') or not value:continue
        if key not in NATIVE_FIELDS or not re.fullmatch(NUMBER,value) or not math.isfinite(float(value)):
            raise ValueError(f'{key} must be a finite number')
    if '\n' in row.get('description','') or '\r' in row.get('description',''):
        raise ValueError('Description must be one line')


def validate_unique(rows):
    for field in ('T','P'):
        values=[int(row[field]) for row in rows]
        if len(values)!=len(set(values)):raise ValueError(f'Duplicate {field} number')


def serialize_table(rows):
    validate_unique(rows)
    lines=['; Brother TC-225 tool table — dimensions in machine units (mm)']
    for row in rows:
        validate_row(row)
        parts=[key+row[key] for key in NATIVE_FIELDS if row.get(key,'')]
        lines.append(' '.join(parts)+' ;'+row.get('description',''))
    return '\n'.join(lines)+'\n'


class ToolOffsets(tk.Frame):
    def __init__(self,parent,set_target,path=None,source=None):
        super().__init__(parent,bg=BG)
        self.path=path or pathlib.Path(__file__).with_name('tool_table.draft.tbl')
        self.source=source or pathlib.Path(__file__).resolve().parent.parent/'tool.tbl'
        self.set_target=set_target
        self.rows={}
        self.start=0
        self.load_error=None
        try:
            selected=self.path if self.path.exists() else self.source
            if selected.exists():self.rows=dict(enumerate(parse_table(selected.read_text())))
        except (OSError,ValueError) as error:
            self.load_error=str(error)
        toolbar=tk.Frame(self,bg=BG);toolbar.pack(fill='x',pady=8)
        for text,command in [('◀',lambda:self.page(-1)),('▶',lambda:self.page(1))]:
            tk.Button(toolbar,text=text,command=command,bg=BLUE,fg=FG,relief='flat',width=4,pady=10).pack(side='left',padx=3)
        self.range_label=tk.Label(toolbar,bg=BG,fg=FG);self.range_label.pack(side='left',padx=10)
        self.jump=tk.Entry(toolbar,width=5,bg=CARD,fg=FG,font=('DejaVu Sans',-14))
        self.jump.pack(side='left',ipady=10)
        self.jump.bind('<FocusIn>',lambda e:self.set_target(self.jump))
        tk.Button(toolbar,text='Go to row',command=self.go,bg=BLUE,fg=FG,relief='flat',pady=10).pack(side='left',padx=5)
        tk.Button(toolbar,text='Save Draft',command=self.save,bg=BLUE,fg=FG,relief='flat',pady=10).pack(side='right',padx=3)
        self.grid_frame=tk.Frame(self,bg=BG);self.grid_frame.pack(fill='both',expand=True)
        for col,title in enumerate(['Tool # (T)','Pocket (P)','Description','Z Offset','Diameter (D)']):
            self.grid_frame.columnconfigure(col,weight=[2,2,5,3,3][col],uniform='columns')
            tk.Label(self.grid_frame,text=title,bg=BLUE,fg=FG,font=('DejaVu Sans',-12),pady=7).grid(row=0,column=col,sticky='nsew',padx=5,pady=4)
        self.entries=[]
        for row in range(PAGE_SIZE):
            self.grid_frame.rowconfigure(row+1,weight=1)
            cells=[]
            for col in range(5):
                entry=tk.Entry(self.grid_frame,bg=CARD,fg=FG,relief='flat',width=1,
                    font=('DejaVu Sans',-13),justify='left' if col==2 else 'right',
                    selectbackground=BLUE,insertbackground=FG)
                entry.grid(row=row+1,column=col,sticky='nsew',padx=5,pady=5)
                entry.bind('<FocusIn>',lambda e:self.set_target(e.widget))
                cells.append(entry)
            self.entries.append(cells)
        self.message=tk.Label(self,text='',bg=BG,fg=DIM,anchor='w',pady=8,font=('DejaVu Sans',-12))
        self.message.pack(fill='x')
        self.render()
        self.message.configure(text='Cannot load table: '+self.load_error if self.load_error else 'mm • Native tool table • Edits saved to draft')

    def commit(self):
        pending=dict(self.rows)
        for index,cells in enumerate(self.entries):
            slot=self.start+index
            visible={key:cell.get().strip() for key,cell in zip(FIELDS,cells)}
            if not any(visible.values()):
                pending.pop(slot,None);continue
            row={**self.rows.get(slot,{}),**visible}
            try:validate_row(row)
            except ValueError as error:
                self.message.configure(text=f'Row {slot+1}: {error}',fg='#f6c65b');return False
            pending[slot]=row
        try:validate_unique(list(pending.values()))
        except ValueError as error:
            self.message.configure(text=str(error),fg='#f6c65b');return False
        self.rows=pending
        self.message.configure(text='Edits ready • Save Draft to keep changes',fg=DIM)
        return True

    def render(self):
        self.range_label.configure(text=f'Rows {self.start+1}–{self.start+PAGE_SIZE} / {MAX_TOOLS}')
        for index,cells in enumerate(self.entries):
            data=self.rows.get(self.start+index,{})
            for key,cell in zip(FIELDS,cells):
                cell.delete(0,'end');cell.insert(0,data.get(key,''))

    def page(self,delta):
        if self.commit():
            self.start=max(0,min(MAX_TOOLS-PAGE_SIZE,self.start+delta*PAGE_SIZE))
            self.render()

    def go(self):
        try:
            target=int(self.jump.get())
            if not 1<=target<=MAX_TOOLS:raise ValueError()
        except ValueError:
            self.message.configure(text='Enter a row number from 1 to 1000',fg='#f6c65b');return
        if self.commit():
            self.start=((target-1)//PAGE_SIZE)*PAGE_SIZE
            self.render()
            self.entries[target-1-self.start][0].focus_set()

    def save(self):
        if self.load_error:
            self.message.configure(text='Existing table could not be read; file preserved',fg='#f6c65b');return
        if not self.commit():return
        temporary=self.path.with_suffix('.tbl.tmp')
        try:
            temporary.write_text(serialize_table([self.rows[n] for n in sorted(self.rows)]))
            os.replace(temporary,self.path)
        except OSError as error:
            self.message.configure(text='Save failed: '+str(error),fg='#f6c65b');return
        self.message.configure(text='Draft saved',fg=DIM)
