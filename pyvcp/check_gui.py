import sys,math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from portrait import Portrait,tk
app=Portrait(tk.Tk());app.root.update()
for name in app.pages:
 app.show(name);app.root.update()
 assert app.pages[name].winfo_height()>=app.pages[name].winfo_reqheight(),(name,app.pages[name].winfo_height(),app.pages[name].winfo_reqheight())
 if name=='ATC':
  assert not app.keyboard_space.winfo_viewable()
 else:
  assert app.keyboard_space.winfo_rooty()+450==1920
 assert bool(app.keyboard.winfo_viewable())==(name in ('Edit','MDI','Tools','Setup'))
 print(name,'fits',flush=True)
app.dro.set_work_offset('G55');assert app.dro.work_offset.cget('text')=='W  (G55)'
app.dro.set_work_offset()
app.status.set_state(estop=True,power=False,homed=False,mode='MDI')
for key in ['estop','power','homed']:
 assert app.status.indicators[key].cget('bg')=='#ba3030'
 assert app.status.indicators[key].cget('highlightbackground')=='#f6c65b'
app.status.set_state(estop=False,power=True,homed=True)
assert all(app.status.indicators[k].cget('bg')=='#237b45' for k in ['estop','power','homed'])
app.status.set_state()
app.show('MDI');app.root.update();app.keyboard.keys['g'].invoke();app.keyboard.keys['0'].invoke()
app.keyboard.keys['Enter'].invoke();assert app.mdi_history.get('1.0','end').strip()==''
app.mdi_execute.invoke();assert 'SIMULATED  > g0' in app.mdi_history.get('1.0','end')
assert app.entry.get('1.0','end-1c')==''
app.show('ATC');app.root.update();t=app.turret
assert t.pocket_center(2)[0]>t.pocket_center(1)[0] # CCW from bottom moves right
assert t.call_button.cget('state')=='disabled'
t.select(4);t.call_button.invoke()
app.root.after(2200,app.root.quit);app.root.mainloop()
assert t.loaded==4 and not t.animating
x,y=t.pocket_center(4)
assert abs(x-t.canvas.winfo_width()/2)<.01
assert y==max(t.pocket_center(i)[1] for i in range(1,11))
for button in t.z_buttons:button.invoke();assert 'requested' in t.message.cget('text')
assert len(t.canvas.find_withtag('pocket'))==10
app.root.after(1500,app.root.quit);app.root.mainloop()
app.close();print('Status colors, work offset, MDI isolation, CCW selection and animated indexing passed')
