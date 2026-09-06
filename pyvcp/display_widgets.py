"""Offline presentation widgets. No LinuxCNC command or HAL access."""
import math
import tkinter as tk

BG, CARD, FG, DIM, BLUE = '#232629', '#31363b', '#eff0f1', '#bdc3c7', '#0E5AA7'

def label(parent, text, size=20, **kw):
    return tk.Label(parent, text=text, font=('DejaVu Sans', -round(size*.65)), bg=CARD, fg=FG, **kw)

class PositionTable(tk.Frame):
    """Relative readings use a local baseline, independent of work offsets."""
    def __init__(self, parent):
        super().__init__(parent, bg=CARD, padx=12, pady=8)
        self.machine = None
        self.baseline = [0.0]*3
        self.values, self.resets = {}, []
        for column, title in enumerate(['Axis', 'Machine', 'Absolute', 'Relative', 'To go', '']):
            label(self, title, 19).grid(row=0, column=column, sticky='ew', pady=5)
            self.columnconfigure(column, weight=1)
        for row, axis in enumerate('XYZ',1):
            label(self, axis, 32).grid(row=row,column=0,pady=6)
            for column in range(1,5):
                value=label(self,'—',29)
                value.grid(row=row,column=column,sticky='ew')
                self.values[row-1,column] = value
            button=tk.Button(self,text='Zero rel.',font=('DejaVu Sans',-12),bg=BLUE,fg=FG,
                activebackground=BLUE,activeforeground=FG,relief='flat',state='disabled',
                command=lambda index=row-1:self.zero_relative(index))
            button.grid(row=row,column=5,pady=3,ipady=10)
            self.resets.append(button)
        readouts = tk.Frame(self, bg=CARD)
        readouts.grid(row=4, column=0, columnspan=6, sticky='ew', pady=(10, 4))
        self.rate_readouts = {}
        for column, (key, text) in enumerate([('S', 'S  — RPM'), ('SLM', 'SLM  — %'),
                                              ('F', 'F  — mm/min'), ('W', 'W  (—)')]):
            readouts.columnconfigure(column, weight=1)
            value = label(readouts, text, 23)
            value.grid(row=0, column=column, sticky='ew', padx=4)
            self.rate_readouts[key] = value
        self.work_offset = self.rate_readouts['W']

    def set_work_offset(self, name=None):
        self.work_offset.configure(text=f'W  ({name or "—"})')

    def set_rates(self, spindle_rpm=None, feed_mm_min=None, spindle_load_pct=None):
        for key, value, units, precision in [('S', spindle_rpm, 'RPM', 0),
                                              ('SLM', spindle_load_pct, '%', 1),
                                              ('F', feed_mm_min, 'mm/min', 1)]:
            reading = '—' if value is None else f'{value:.{precision}f}'
            self.rate_readouts[key].configure(text=f'{key}  {reading} {units}')

    def set_positions(self, machine=None, absolute=None, distance=None):
        # Future read-only status bridge supplies all values in one display unit.
        self.machine = None if machine is None else tuple(machine)
        for axis in range(3):
            relative = None if machine is None else machine[axis]-self.baseline[axis]
            readings=[None if machine is None else machine[axis],
                      None if absolute is None else absolute[axis],relative,
                      None if distance is None else distance[axis]]
            for column,value in enumerate(readings,1):
                self.values[axis,column].configure(text='—' if value is None else f'{value:+.3f}')
            self.resets[axis].configure(state='disabled' if machine is None else 'normal')

    def zero_relative(self, axis):
        if self.machine is not None:
            self.baseline[axis]=self.machine[axis]
            self.values[axis,3].configure(text='+0.000')

class Viewer3D(tk.Frame):
    """Interactive orthographic 3D wireframe; sample geometry, not G-code execution."""
    def __init__(self,parent):
        super().__init__(parent,bg=BG)
        self.yaw,self.pitch,self.zoom= -0.65,0.65,1.0
        self.last=None
        bar=tk.Frame(self,bg=CARD);bar.pack(fill='x')
        label(bar,'3D VIEW • Sample geometry',20).pack(side='left',padx=12)
        for text,command in [('−',lambda:self.scale(.85)),('+',lambda:self.scale(1.15)),('Top',self.top),('ISO',self.iso)]:
            tk.Button(bar,text=text,command=command,bg=BLUE,fg=FG,relief='flat',font=('DejaVu Sans',-13),width=4,pady=9).pack(side='right',padx=3)
        self.canvas=tk.Canvas(self,bg='#1b1e20',highlightthickness=0,height=300)
        self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Configure>',lambda e:self.draw())
        self.canvas.bind('<ButtonPress-1>',lambda e:setattr(self,'last',(e.x,e.y)))
        self.canvas.bind('<B1-Motion>',self.drag)
        self.canvas.bind('<Button-4>',lambda e:self.scale(1.1))
        self.canvas.bind('<Button-5>',lambda e:self.scale(.9))
    def iso(self):
        self.yaw,self.pitch,self.zoom=-.65,.65,1.;self.draw()
    def top(self):
        self.yaw,self.pitch=0,math.pi/2;self.draw()
    def scale(self,factor):
        self.zoom=max(.3,min(3,self.zoom*factor));self.draw()
    def drag(self,event):
        if self.last:
            self.yaw+=(event.x-self.last[0])*.008
            self.pitch=max(-1.5,min(1.57,self.pitch+(event.y-self.last[1])*.008))
            self.draw()
        self.last=event.x,event.y
    def project(self,p):
        x,y,z=p;c,s=math.cos(self.yaw),math.sin(self.yaw)
        x,y=c*x-s*y,s*x+c*y
        y=math.sin(self.pitch)*y+math.cos(self.pitch)*z
        scale=min(self.canvas.winfo_width()/310,self.canvas.winfo_height()/190)*self.zoom
        return self.canvas.winfo_width()/2+x*scale,self.canvas.winfo_height()/2-y*scale
    def line(self,points,color,width=1):
        xy=[v for p in points for v in self.project(p)]
        self.canvas.create_line(*xy,fill=color,width=width)
    def draw(self):
        c=self.canvas;c.delete('all')
        for n in range(-100,101,20):
            self.line([(n,-80,0),(n,80,0)],'#343b40')
        for n in range(-80,81,20):
            self.line([(-100,n,0),(100,n,0)],'#343b40')
        for z in [0,35]:
            self.line([(-60,-40,z),(60,-40,z),(60,40,z),(-60,40,z),(-60,-40,z)],'#6b7880',2)
        for x in [-60,60]:
            for y in [-40,40]:self.line([(x,y,0),(x,y,35)],'#6b7880',2)
        self.line([(-40,-20,40),(40,-20,40),(40,20,40),(-40,20,40),(-40,-20,40)],'#3daee9',3)
        for end,color,name in [((95,0,0),'#ef7777','X'),((0,75,0),'#8bd49c','Y'),((0,0,65),'#70b7f4','Z')]:
            self.line([(0,0,0),end],color,2)
            x,y=self.project(end);c.create_text(x+12,y,text=name,fill=color,font=('DejaVu Sans',-12))
        c.create_text(14,18,anchor='w',text='Drag to rotate • + / − to zoom',fill=DIM,font=('DejaVu Sans',-11))
        c.create_text(14,c.winfo_height()-16,anchor='w',text='Sample geometry • Not linked to program',fill=DIM,font=('DejaVu Sans',-11))

class MachineStatus(tk.Frame):
    def __init__(self,parent):
        super().__init__(parent,bg=BG,padx=18,pady=10)
        self.indicators={}
        for key in ['estop','power','homed','mode']:
            cell=tk.Label(self,font=('DejaVu Sans',-16,'bold'),padx=12,pady=14,
                bg=CARD,fg=FG,highlightthickness=3,highlightbackground=CARD)
            cell.pack(side='left',fill='x',expand=True,padx=4)
            self.indicators[key]=cell
        self.set_state()

    def set_state(self,estop=None,power=None,homed=None,mode=None):
        for key,value in [('estop',estop),('power',power),('homed',homed)]:
            good = value is not None and (not value if key=='estop' else value)
            bg = CARD if value is None else ('#237b45' if good else '#ba3030')
            border = '#f6c65b' if value is not None and not good else bg
            words={'estop':('E-STOP','E-STOP OK'), 'power':('POWER OFF','POWER ON'),
                   'homed':('NOT HOMED','HOMED')}
            text=('E-STOP' if key=='estop' else key.upper())+' —' if value is None else words[key][int(good)]
            self.indicators[key].configure(text=text,bg=bg,highlightbackground=border)
        self.indicators['mode'].configure(text='MODE: '+(mode or '—'),fg='#f6c65b')

class SpindleHeight(tk.Canvas):
    """Vertical Z readout with independently supplied reference positions."""
    def __init__(self,parent):
        super().__init__(parent,bg=CARD,width=600,height=360,highlightthickness=0)
        self.position=self.home=self.tool_change=None
        self.fraction=.5
        self.demo=False
        self.timer=None
        self.bind('<Configure>',lambda e:self.draw())

    def set_position(self,z=None,home=None,tool_change=None):
        # All three values must use the same verified Z coordinate system/units.
        if self.timer is not None:self.after_cancel(self.timer);self.timer=None
        self.position,self.home,self.tool_change=z,home,tool_change
        self.demo=False
        self.draw()

    def simulate(self,home,on_complete=None):
        if self.timer is not None:self.after_cancel(self.timer)
        start=self.fraction
        target=.32 if home else .15
        self.demo=True
        self.position=None
        def step(n=0):
            self.timer=None
            self.fraction=start+(target-start)*n/20
            self.draw()
            if n<20:self.timer=self.after(30,lambda:step(n+1))
            elif on_complete is not None:on_complete()
        step()

    def draw(self):
        self.delete('all');w,h=self.winfo_width(),self.winfo_height()
        top,bottom=70,h-40
        known=all(v is not None and math.isfinite(v) for v in (self.position,self.home,self.tool_change))
        def mapped(value):
            lo,hi=min(self.home,self.tool_change),max(self.home,self.tool_change)
            return .24 if hi==lo else .32-.17*(value-lo)/(hi-lo)
        home_f=mapped(self.home) if known else .32
        change_f=mapped(self.tool_change) if known else .15
        f=mapped(self.position) if known else self.fraction
        f=max(0,min(1,f))
        self.icon_y=top+(bottom-top)*f
        center=w/2
        self.create_text(center,18,text='Z POSITION',anchor='center',fill=FG,font=('DejaVu Sans',-13,'bold'))
        self.create_line(center,top-10,center,bottom+10,fill='#657078',width=3)
        for text, y in [('Z+', top-28), ('Z−', bottom+28)]:
            self.create_text(center,y,text=text,anchor='center',fill=DIM,
                font=('DejaVu Sans',-12),tags='axis-end-label')
        for name,ref,ref_f in [('Home',self.home,home_f),('Tool change',self.tool_change,change_f)]:
            y=top+(bottom-top)*ref_f
            reached=(abs(self.position-ref)<=.01) if known else (self.demo and abs(f-ref_f)<.0001)
            color='#8bd49c' if reached else DIM
            self.create_line(center+32,y,w-20,y,fill=color,width=2,tags='reference')
            self.create_text(center+38,y-12,text=name+(' ✓' if reached else ''),anchor='w',fill=color,font=('DejaVu Sans',-12))
        y=self.icon_y
        color=BLUE if known or self.demo else '#657078'
        self.create_rectangle(center-22,y-28,center+22,y-6,fill=color,outline=FG,tags='spindle')
        self.create_polygon(center-16,y-6,center+16,y-6,center+9,y+5,center-9,y+5,fill=color,outline=FG,tags='spindle')
        self.create_rectangle(center-5,y+5,center+5,y+20,fill=DIM,outline=FG,tags='spindle')

    def destroy(self):
        if self.timer is not None:self.after_cancel(self.timer)
        super().destroy()

class Turret(tk.Frame):
    """Local animation only. Pocket and tool numbers are 1:1 for this simulation."""
    def __init__(self,parent):
        super().__init__(parent,bg=CARD)
        self.loaded=1
        self.selected=None
        self.angle=0.0
        self.animating=False
        self.animation_id=None
        controls=tk.Frame(self,bg=CARD)
        controls.pack(fill='x',padx=12,pady=12)
        self.call_button=tk.Button(controls,text='Call Tool',command=self.call_tool,state='disabled',
            bg=BLUE,fg=FG,font=('DejaVu Sans',-14),relief='flat',pady=14)
        self.call_button.pack(side='left',fill='x',expand=True,padx=5)
        self.z_buttons=[]
        for name in ['Z - Home Pos','Z - Tool Chg. Pos']:
            button=tk.Button(controls,text=name,command=lambda n=name:self.simulate_z(n),
                bg=BLUE,fg=FG,font=('DejaVu Sans',-14),relief='flat',pady=14)
            button.pack(side='left',fill='x',expand=True,padx=5)
            self.z_buttons.append(button)
        carousel_column=tk.Frame(self,bg=CARD)
        carousel_column.pack(fill='both',expand=True)
        self.canvas=tk.Canvas(carousel_column,bg=CARD,height=640,width=600,highlightthickness=0)
        self.canvas.pack(fill='x')
        self.canvas.bind('<Configure>',lambda e:self.draw())
        self.message=label(carousel_column,'Tool 01 at spindle',18)
        self.message.pack(pady=2)
        self.spindle_height=SpindleHeight(carousel_column)
        self.spindle_height.pack(fill='both',expand=True,pady=(0,12))

    def simulate_z(self,name):
        if self.animating:return
        self.message.configure(text=name+' requested')
        self.spindle_height.simulate(home=name=='Z - Home Pos')

    def select(self,tool):
        if self.animating:return
        self.selected=tool
        self.call_button.configure(state='normal')
        self.message.configure(text=f'Selected tool {tool:02}')
        self.draw()

    def set_loaded_tool(self,tool):
        """Future read-only indexed-position update; no machine command."""
        if tool not in range(1,11):raise ValueError('Tool must be 1–10')
        if self.animation_id is not None:
            self.after_cancel(self.animation_id)
            self.animation_id=None
        if self.spindle_height.timer is not None:
            self.spindle_height.after_cancel(self.spindle_height.timer)
            self.spindle_height.timer=None
        self.animating=False
        for button in self.z_buttons:button.configure(state='normal')
        self.loaded=tool
        self.angle=2*math.pi*(tool-1)/10
        self.call_button.configure(state='normal' if self.selected else 'disabled')
        self.draw()

    def call_tool(self):
        if self.selected is None or self.animating:return
        target=self.selected
        start=self.angle
        delta=(2*math.pi*(target-1)/10-start+math.pi)%(2*math.pi)-math.pi
        self.animating=True
        self.call_button.configure(state='disabled')
        for button in self.z_buttons:button.configure(state='disabled')
        self.message.configure(text='Moving Z to Tool Change position')
        def step(frame=0):
            if not self.animating:return
            self.message.configure(text=f'Rotating carousel to tool {target:02}')
            self.animation_id=None
            self.angle=start+delta*frame/24
            self.draw()
            if frame<24:
                self.animation_id=self.after(30,lambda:step(frame+1))
            else:
                self.loaded=target
                self.animation_id=None
                # The carousel is indexed only while Z is at tool-change
                # height.  Once indexing completes, return to the home
                # position before releasing the controls.
                self.message.configure(text='Returning Z to Home position')
                self.spindle_height.simulate(home=True,on_complete=finish)
        def finish():
            if not self.animating:return
            self.animating=False
            self.call_button.configure(state='normal')
            for button in self.z_buttons:button.configure(state='normal')
            self.message.configure(text=f'Tool {target:02} at spindle • Z Home')
            self.draw()
        self.spindle_height.simulate(home=False,on_complete=step)

    def pocket_center(self,tool):
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        radius=min(w*.32,(h-60)/2-50)
        angle=math.pi/2-2*math.pi*(tool-1)/10+self.angle
        center_y=radius+min(50,radius*.28)+10
        return w/2+radius*math.cos(angle),center_y+radius*math.sin(angle)

    def draw(self):
        c=self.canvas;c.delete('all');w,h=c.winfo_width(),c.winfo_height()
        r=min(w*.32,(h-60)/2-50);size=min(50,r*.28)
        x,y=w/2,r+size+10
        c.create_oval(x-r,y-r,x+r,y+r,outline='#657078',width=3)
        for tool in range(1,11):
            px,py=self.pocket_center(tool)
            tag=f'tool-{tool}'
            c.create_oval(px-size,py-size,px+size,py+size,
                fill=BLUE if tool==self.selected else BG,
                outline='#f6c65b' if tool==self.selected else BLUE,width=3,tags=('pocket',tag))
            c.create_text(px,py,text=f'{tool:02}',fill=FG,font=('DejaVu Sans',-16),tags=tag)
            c.tag_bind(tag,'<Button-1>',lambda e,t=tool:self.select(t))
        c.create_text(x,y-15,text='INDEXING' if self.animating else f'TOOL {self.loaded:02}',fill=FG,font=('DejaVu Sans',-17))
        c.create_text(x,y+r+size+18,text='▼ SPINDLE',fill=DIM,font=('DejaVu Sans',-12))

    def destroy(self):
        if self.animation_id is not None:self.after_cancel(self.animation_id)
        super().destroy()
