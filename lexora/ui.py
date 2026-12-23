"""Tk desktop shell. All data changes pass through the transactional store."""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import queue, time, sys, os, copy, threading
from pathlib import Path
from .core import Trigger, uid, group_path, hotkey, fields, fill, search, normalize
from .store import Store, decode, imported, encode
from .platforms import backend, autostart
from .activation import consume_search

class App:
    def __init__(self, directory, portable=False, background=False):
        self.root=tk.Tk(); self.root.title('Lexora'); self.root.geometry('1080x690'); self.root.minsize(760,480)
        self.directory=Path(directory); self.context_token=0; self.context_job=None; self.next_signal=0
        self.store=Store(Path(directory)/'lexora.sqlite3'); self.portable=portable
        self.events=queue.Queue(); self.os=backend(self.events); self.undo=[]; self.tray=None
        self.popup=None; self.popup_job=None; self.popup_items=[]; self.popup_target=None; self.popup_candidate=None; self.dialog=None; self.confirmations=set(); self.running=True; self.tray_ready=False; self.background=background
        self.items=self.store.items(); self.groups=self.store.groups(); self.cfg=self.store.settings(); self.store.validate(self.items,self.groups,self.cfg)
        self.root.protocol('WM_DELETE_WINDOW',self.close_window); self.build(); self.configure_engine(); self.start_tray()
        self.store.log('INFO','Application started: '+self.os.status)
        self.poll_job=self.root.after(25,self.poll)
        # Do not hide until a usable tray has actually initialized.
    def tr(self,es,en): return es if self.cfg['language']=='es' else en
    def run(self): self.root.mainloop()
    def notify(self,es,en): self.status.set(self.tr(es,en))
    def error(self,exc): messagebox.showerror('Lexora',str(exc),parent=self.root); self.store.log('WARN','Operation rejected')
    def guarded(self,fn):
        try: return fn()
        except Exception as exc: self.error(exc)
    def colors(self):
        dark=self.cfg['theme']=='dark'
        if self.cfg['theme']=='auto':
            if sys.platform=='win32':
                try:
                    import winreg
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k: dark=not winreg.QueryValueEx(k,'AppsUseLightTheme')[0]
                except OSError: pass
            else: dark='dark' in os.getenv('GTK_THEME','').lower() or 'dark' in os.getenv('QT_STYLE_OVERRIDE','').lower()
        self.bg,self.fg,self.surface,self.accent=('#171b24','#e7edf5','#242c39','#5da5ff') if dark else ('#FFF8C6','#323375','#ffffff','#323375')
        self.selection_fg='#171b24' if dark else '#ffffff'
        self.root.configure(bg=self.bg); s=ttk.Style(self.root); s.theme_use('clam')
        s.configure('.',background=self.bg,foreground=self.fg,fieldbackground=self.surface,font=('TkDefaultFont',10))
        s.configure('Treeview',background=self.surface,fieldbackground=self.surface,foreground=self.fg,rowheight=28)
        s.map('Treeview',background=[('selected',self.accent)],foreground=[('selected',self.selection_fg)]); s.map('TButton',background=[('active',self.surface)])
        s.configure('Brand.TFrame',background='#6AACE3' if not dark else self.bg)
        s.configure('Title.TLabel',font=('TkDefaultFont',19,'bold')); s.configure('Muted.TLabel',foreground=self.accent)
        self.root.option_add('*Text.background',self.surface); self.root.option_add('*Text.foreground',self.fg); self.root.option_add('*Text.insertBackground',self.fg)
    def commands(self):
        t=self.tr
        return [(t('Cómo usar','How To Use'),self.help),(t('Desactivar' if self.cfg['enabled'] else 'Activar','Disable' if self.cfg['enabled'] else 'Enable'),self.toggle),(t('Abrir buscador','Open Search Bar'),self.search_dialog),(t('Recargar configuración','Reload Config'),self.reload),(t('Ver registros','Show Logs'),self.logs),(t('Configurar atajos','Config Shortkeys'),self.show),(t('Agregar trigger','Add Trigger'),self.add),(t('Configuración','Settings'),self.settings),(t('Salir','Exit'),self.exit)]
    def build(self):
        for w in self.root.winfo_children(): w.destroy()
        self.colors(); t=self.tr
        bar=ttk.Frame(self.root,padding=12); ttk.Frame(bar,style='Brand.TFrame',width=8,height=24).pack(side='left',padx=(0,8)); bar.pack(fill='x'); ttk.Label(bar,text='Lexora',style='Title.TLabel').pack(side='left'); ttk.Label(bar,text='  /  '+t('Biblioteca de texto','Text library'),style='Muted.TLabel').pack(side='left')
        menu=tk.Menu(self.root,tearoff=False); self.root.config(menu=menu); m=tk.Menu(menu,tearoff=False); menu.add_cascade(label='Lexora',menu=m)
        for label,fn in self.commands(): m.add_command(label=label,command=fn)
        transfer=tk.Menu(menu,tearoff=False); menu.add_cascade(label=t('Datos','Data'),menu=transfer)
        for es,en,fn in [('Importar','Import',self.import_file),('Exportar','Export',self.export_file),('Copia de seguridad','Backup',self.backup),('Estadísticas','Statistics',self.stats)]: transfer.add_command(label=t(es,en),command=fn)
        actions=ttk.Frame(self.root,padding=(12,0,12,8)); actions.pack(fill='x')
        for es,en,fn in [('＋ Nuevo','＋ New',self.add),('Editar','Edit',self.edit_selected),('Duplicar','Duplicate',self.duplicate),('Activar/desactivar','Toggle',self.bulk_toggle),('Mover','Move',self.move_triggers),('Eliminar','Delete',self.delete),('Deshacer','Undo',self.undo_change),('Buscar','Search',self.search_dialog)]: ttk.Button(actions,text=t(es,en),command=fn).pack(side='left',padx=2)
        panes=ttk.Panedwindow(self.root,orient='horizontal'); panes.pack(fill='both',expand=True,padx=12,pady=5)
        left=ttk.Frame(panes,padding=5); center=ttk.Frame(panes,padding=5); right=ttk.Frame(panes,padding=5); panes.add(left,weight=1); panes.add(center,weight=3); panes.add(right,weight=2)
        ttk.Label(left,text=t('GRUPOS','GROUPS'),style='Muted.TLabel').pack(anchor='w'); self.group_tree=ttk.Treeview(left,show='tree',selectmode='browse',height=16); self.group_tree.pack(fill='both',expand=True,pady=5); self.group_tree.bind('<<TreeviewSelect>>',lambda e:self.refresh_table())
        for es,en,fn in [('Nuevo grupo','New group',self.add_group),('Renombrar / mover','Rename / move',self.rename_group),('Atajo de grupo','Group shortcut',self.group_shortcut),('Eliminar grupo','Delete group',self.delete_group)]: ttk.Button(left,text=t(es,en),command=fn).pack(fill='x',pady=2)
        self.query=tk.StringVar(); ttk.Entry(center,textvariable=self.query).pack(fill='x',pady=(0,5)); self.query.trace_add('write',lambda *_:self.refresh_table())
        self.table=ttk.Treeview(center,columns=('name','command','group','key','state'),show='headings',selectmode='extended'); self.table.pack(fill='both',expand=True)
        self.sort_col=None; self.sort_reverse=False
        for col,es,en,w in [('name','Nombre','Name',140),('command','Comando','Command',90),('group','Grupo','Group',90),('key','Atajo','Shortcut',85),('state','Estado','State',55)]: self.table.heading(col,text=t(es,en),command=lambda c=col:self.sort(c)); self.table.column(col,width=w,minwidth=45)
        self.table.bind('<<TreeviewSelect>>',lambda e:self.preview()); self.table.bind('<Double-1>',lambda e:self.edit_selected())
        ttk.Label(right,text=t('VISTA PREVIA','PREVIEW'),style='Muted.TLabel').pack(anchor='w'); self.preview_name=ttk.Label(right,text='',wraplength=250); self.preview_name.pack(fill='x',pady=6); self.preview_text=tk.Text(right,wrap='word',width=28,height=15,relief='flat'); self.preview_text.pack(fill='both',expand=True); self.preview_text.configure(state='disabled')
        ttk.Button(right,text=t('Usar texto…','Use text…'),command=lambda:self.use_selected()).pack(fill='x',pady=5)
        self.status=tk.StringVar(value=self.os.status); ttk.Label(self.root,textvariable=self.status,padding=10).pack(fill='x'); self.refresh_groups(); self.refresh_table()
    def refresh_groups(self):
        previous=self.selected_group()
        self.group_tree.delete(*self.group_tree.get_children()); self.group_tree.insert('','end',iid='ALL',text=self.tr('Todos','All'),open=True)
        for p in sorted(self.groups,key=lambda x:(x.count('/'),normalize(x))): self.group_tree.insert('g:'+p.rpartition('/')[0] if '/' in p else 'ALL','end',iid='g:'+p,text=p.rsplit('/',1)[-1],open=True)
        self.group_tree.selection_set('g:'+previous if previous in self.groups else 'ALL')
    def selected_group(self):
        selected=self.group_tree.selection(); return selected[0][2:] if selected and selected[0].startswith('g:') else None
    def refresh_table(self):
        if not hasattr(self,'table') or not self.table.winfo_exists(): return
        sel=self.table.selection(); self.table.delete(*self.table.get_children())
        rows=search(self.items,self.query.get(),group=self.selected_group(),usage=self.cfg['usage'],include_disabled=True)
        if self.sort_col: rows.sort(key=lambda x:normalize(str(getattr(x,{'key':'shortcut','state':'enabled'}.get(self.sort_col,self.sort_col)))),reverse=self.sort_reverse)
        for a in rows: self.table.insert('','end',iid=a.id,values=(a.name,a.command,a.group,a.shortcut,'●' if a.enabled else '○'))
        self.table.selection_set([i for i in sel if self.table.exists(i)]); self.preview(); self.status.set(f'{len(rows)} / {len(self.items)}  ·  {self.os.status}')
    def sort(self,c): self.sort_reverse=not self.sort_reverse if self.sort_col==c else False; self.sort_col=c; self.refresh_table()
    def selected(self): return [a for a in self.items if a.id in self.table.selection()]
    def preview(self):
        rows=self.selected(); a=rows[0] if len(rows)==1 else None; self.preview_name.config(text=f'{a.name}  ·  {a.command}' if a else ''); self.preview_text.config(state='normal'); self.preview_text.delete('1.0','end'); self.preview_text.insert('1.0',a.text if a else ''); self.preview_text.config(state='disabled')
    def commit(self,items,groups,cfg=None):
        self.store.validate(items,groups,cfg or self.cfg); old=self.store.snapshot(); self.store.replace(items,groups,cfg or self.cfg); self.undo.append(old); self.undo=self.undo[-20:]; self.reload()
    def reload(self):
        try:
            items,groups,cfg=self.store.items(),self.store.groups(),self.store.settings(); self.store.validate(items,groups,cfg)
        except Exception as exc: self.error(exc); return
        rebuild=any(cfg[k]!=self.cfg[k] for k in ('language','theme','enabled')); self.items,self.groups,self.cfg=items,groups,cfg; self.hide_popup(); self.configure_engine()
        if rebuild: self.build()
        else: self.refresh_groups(); self.refresh_table()
        self.cancel_context(); self.cancel_confirmations(); self.store.log('INFO','Configuration reloaded')
    def undo_change(self):
        if not self.undo: return
        def restore():
            s=self.undo[-1]; rows=[Trigger(**x) for x in s['triggers']]; current={a.id:a for a in self.items}
            for a in rows:
                if a.id in current:a.uses=current[a.id].uses; a.last_used=current[a.id].last_used
            self.store.validate(rows,s['groups'],s['settings'])
            if s['settings']['autostart']!=self.cfg['autostart']:autostart(s['settings']['autostart'],self.portable)
            self.store.replace(rows,s['groups'],s['settings']);self.undo.pop();self.reload()
        self.guarded(restore)
    def toggle(self): self.guarded(lambda:self.commit(self.items,self.groups,{**self.cfg,'enabled':not self.cfg['enabled']}))
    def show(self): self.root.deiconify(); self.root.lift()
    def close_window(self):
        if self.tray_ready: self.root.withdraw()
        else: self.exit()
    def configure_engine(self):
        keys={}; k=hotkey(self.cfg['search_shortcut']);
        if k: keys[k]=('search',None)
        keys.update({hotkey(v):('group',p) for p,v in self.groups.items() if v}); keys.update({a.shortcut:('trigger',a.id) for a in self.items if a.shortcut and a.enabled}); self.os.configure(self.cfg,keys)
        if self.tray:
            try: self.tray.icon=self.tray_image(); self.tray.update_menu()
            except Exception: pass
    def tray_image(self):
        from PIL import Image,ImageDraw
        im=Image.new('RGBA',(64,64),(0,0,0,0)); d=ImageDraw.Draw(im); d.rounded_rectangle((3,3,61,61),radius=13,fill='#323375' if self.cfg['enabled'] else '#707580'); d.line((20,14,20,47,45,47),fill='white',width=7); d.ellipse((40,14,49,23),fill='#EE6B49' if self.cfg['enabled'] else 'white'); return im
    def start_tray(self):
        try:
            import pystray
            self.tray=pystray.Icon('Lexora',self.tray_image(),'Lexora',pystray.Menu(*(pystray.MenuItem(lambda item,i=i:self.commands()[i][0],lambda icon,item,i=i:self.events.put(('menu',i))) for i in range(len(self.commands())))))
            if not getattr(self.tray,'HAS_MENU',False):
                self.tray=None
                self.store.log('WARN','Tray backend has no menu; main window stays accessible')
                return
            def setup(icon):
                try:
                    icon.visible=True
                    self.events.put(('tray-ready',None))
                except Exception:
                    self.events.put(('tray-failed',None))
            self.tray.run_detached(setup=setup)
        except Exception: self.tray=None; self.store.log('WARN','Tray unavailable; main window stays accessible')
    def window(self,title,geometry=None):
        w=tk.Toplevel(self.root); w.title(title); w.configure(bg=self.bg); w.transient(self.root) if self.root.state()!='withdrawn' else None
        if geometry: w.geometry(geometry)
        w.bind('<Escape>',lambda e:w.destroy()); return w
    def add(self): self.editor()
    def edit_selected(self):
        a=self.selected();
        if len(a)==1: self.editor(a[0])
    def editor(self,a=None):
        t=self.tr; w=self.window(t('Editar trigger','Edit trigger') if a else t('Agregar trigger','Add Trigger'),'530x610'); w.attributes('-topmost',True); w.update_idletasks()
        if not a: w.geometry(f'530x610+{max(0,w.winfo_screenwidth()-550)}+{max(0,w.winfo_screenheight()-670)}')
        f=ttk.Frame(w,padding=16); f.pack(fill='both',expand=True); vars={k:tk.StringVar(value=v) for k,v in {'name':a.name if a else '', 'command':a.command if a else self.cfg['prefix'],'group':a.group if a else self.selected_group() or '', 'new':'','shortcut':a.shortcut if a else '','gkey':''}.items()}; new=t('Nuevo…','New…')
        for key,es,en in [('name','Nombre','Name'),('command','Comando','Command'),('group','Grupo / subgrupo (ruta)','Group / subgroup (path)'),('new','Ruta nueva (si seleccionás Nuevo)','New path (if New selected)'),('shortcut','Atajo individual','Individual shortcut'),('gkey','Atajo de grupo (opcional)','Group shortcut (optional)')]:
            ttk.Label(f,text=t(es,en)).pack(anchor='w'); ent=ttk.Combobox(f,textvariable=vars[key],values=['',*self.groups,new],state='readonly') if key=='group' else ttk.Entry(f,textvariable=vars[key]); ent.pack(fill='x',pady=(1,5));
            if key=='name': ent.focus_set()
            if key=='new':
                ent.configure(state='disabled'); vars['group'].trace_add('write',lambda *_,e=ent:e.configure(state='normal' if vars['group'].get()==new else 'disabled'))
        ttk.Label(f,text=t('Texto · [edit] para campos','Text · [edit] for fields')).pack(anchor='w'); txt=tk.Text(f,wrap='word',height=8,relief='flat'); txt.pack(fill='both',expand=True); txt.insert('1.0',a.text if a else '')
        enabled=tk.BooleanVar(value=a.enabled if a else True); ttk.Checkbutton(f,text=t('Activo','Enabled'),variable=enabled).pack(anchor='w')
        def save():
            try:
                g=group_path(vars['new'].get() if vars['group'].get()==new else vars['group'].get()); groups=self.store.with_parents(dict(self.groups),g); gkey=vars['gkey'].get().strip()
                if vars['group'].get()==new and not g: raise ValueError(t('Ingresá un grupo','Enter a group'))
                if gkey:
                    if not g: raise ValueError(t('Seleccioná un grupo','Select a group'))
                    if groups.get(g) and groups[g]!=hotkey(gkey):raise ValueError(t('El grupo ya tiene un atajo. Cambialo desde el panel de grupos.','Group already has a shortcut. Change it in the groups panel.'))
                    groups[g]=hotkey(gkey)
                row=Trigger(a.id if a else uid(),vars['name'].get(),vars['command'].get(),txt.get('1.0','end-1c'),g,vars['shortcut'].get(),enabled.get(),a.uses if a else 0,a.last_used if a else 0).checked(); self.commit([x for x in self.items if x.id!=row.id]+[row],groups); w.destroy()
            except Exception as exc: messagebox.showerror('Lexora',str(exc),parent=w)
        ttk.Button(f,text=t('Guardar' if a else 'Agregar','Save' if a else 'Add'),command=save).pack(side='right',pady=8); ttk.Button(f,text=t('Cancelar','Cancel'),command=w.destroy).pack(side='right',padx=5)
    def duplicate(self):
        rows=self.selected()
        if len(rows)!=1:return
        a=copy.copy(rows[0]); a.id=uid(); a.name+=' (copy)'; a.command+='-copy'; a.shortcut=''; a.uses=0; a.last_used=0
        self.editor(a)
    def bulk_toggle(self):
        ids={a.id for a in self.selected()}; self.guarded(lambda:self.commit([Trigger(**{**a.dict(),'enabled':not a.enabled}) if a.id in ids else a for a in self.items],self.groups)) if ids else None
    def delete(self):
        ids={a.id for a in self.selected()};
        if ids and messagebox.askyesno('Lexora',self.tr(f'¿Eliminar {len(ids)} triggers?',f'Delete {len(ids)} triggers?')): self.guarded(lambda:self.commit([a for a in self.items if a.id not in ids],self.groups))
    def move_triggers(self):
        ids={a.id for a in self.selected()};
        if not ids:return
        p=simpledialog.askstring('Lexora',self.tr('Ruta de destino (vacía = sin grupo)','Target path (empty = ungrouped)'),parent=self.root)
        if p is not None:
            g=group_path(p); self.guarded(lambda:self.commit([Trigger(**{**a.dict(),'group':g}) if a.id in ids else a for a in self.items],self.store.with_parents(dict(self.groups),g)))
    def add_group(self):
        p=simpledialog.askstring('Lexora',self.tr('Ruta del grupo (ej. Trabajo/Fibra)','Group path (e.g. Work/Fiber)'),initialvalue=(self.selected_group()+'/' if self.selected_group() else ''),parent=self.root)
        if p and group_path(p):self.guarded(lambda:self.commit(self.items,self.store.with_parents(dict(self.groups),group_path(p))))
    def rename_group(self):
        old=self.selected_group();
        if not old:return
        new=simpledialog.askstring('Lexora',self.tr('Nueva ruta','New path'),initialvalue=old,parent=self.root)
        if not new:return
        new=group_path(new)
        if new==old:return
        if not new or new.startswith(old+'/') or new in self.groups: self.error(ValueError(self.tr('Ruta inválida o existente','Invalid or existing path')));return
        def mapped(p):return new+p[len(old):] if p==old or p.startswith(old+'/') else p
        destinations=[mapped(p) for p in self.groups]
        if len(set(destinations))!=len(destinations):self.error(ValueError(self.tr('Conflicto entre grupos de destino','Destination group conflict')));return
        g={mapped(p):k for p,k in self.groups.items()}; self.store.with_parents(g,new); self.guarded(lambda:self.commit([Trigger(**{**a.dict(),'group':mapped(a.group)}) for a in self.items],g))
    def group_shortcut(self):
        p=self.selected_group();
        if not p:return
        k=simpledialog.askstring('Lexora','Ctrl+Alt+F1',initialvalue=self.groups[p],parent=self.root)
        if k is not None:self.guarded(lambda:self.commit(self.items,{**self.groups,p:hotkey(k)}))
    def delete_group(self):
        p=self.selected_group();
        if p and messagebox.askyesno('Lexora',self.tr('¿Eliminar grupo y subgrupos? Los triggers quedarán sin grupo.','Delete group and subgroups? Triggers become ungrouped.')):
            inside=lambda q:q==p or q.startswith(p+'/'); self.guarded(lambda:self.commit([Trigger(**{**a.dict(),'group':''}) if inside(a.group) else a for a in self.items],{q:k for q,k in self.groups.items() if not inside(q)}))
    def use_selected(self):
        a=self.selected();
        if len(a)==1 and a[0].enabled:self.confirm(a[0])
    def search_dialog(self,group=None,initial=""):
        self.cancel_context()
        self.hide_popup(); t=self.tr; w=self.window(t('Búsqueda rápida','Quick search'),'820x410'); w.attributes('-topmost',True)
        f=ttk.Frame(w,padding=12); f.pack(fill='both',expand=True); q=tk.StringVar(value=initial); e=ttk.Entry(f,textvariable=q); e.pack(fill='x',pady=5); e.focus_force()
        cols=('name','command','group','text','shortcut','edit'); tree=ttk.Treeview(f,columns=cols,show='headings',selectmode='browse')
        for c,label,width in zip(cols,[t('Nombre','Name'),t('Comando','Command'),t('Grupo','Group'),t('Vista previa','Preview'),t('Atajo','Shortcut'),'✎'],[130,90,110,250,95,35]): tree.heading(c,text=label); tree.column(c,width=width,stretch=c=='text')
        tree.pack(fill='both',expand=True); rows=[]
        def refresh(*_):
            rows[:]=search(self.items,q.get(),group=group,usage=self.cfg['usage']); tree.delete(*tree.get_children())
            for a in rows[:200]:tree.insert('','end',iid=a.id,values=(a.name,a.command,a.group,a.text.replace('\n',' ↵ ')[:180],a.shortcut,'✎'))
            if rows:tree.selection_set(rows[0].id)
        def chosen(edit=False):
            sel=tree.selection(); a=next((x for x in rows if sel and x.id==sel[0]),None)
            if a:w.destroy(); self.editor(a) if edit else self.confirm(a)
            return 'break'
        def nav(delta):
            ids=tree.get_children(); sel=tree.selection()
            if ids:
                i=ids.index(sel[0]) if sel and sel[0] in ids else 0; ident=ids[max(0,min(len(ids)-1,i+delta))]; tree.selection_set(ident);tree.see(ident)
            return 'break'
        def click(event):
            ident=tree.identify_row(event.y)
            if ident and tree.identify_column(event.x)=='#6':tree.selection_set(ident);chosen(True);return 'break'
        tree.bind('<ButtonRelease-1>',click);tree.bind('<Double-1>',lambda e:chosen());w.bind('<Up>',lambda e:nav(-1));w.bind('<Down>',lambda e:nav(1));w.bind('<Return>',lambda e:chosen());w.bind('<'+{'Enter':'Return','Tab':'Tab','F8':'F8'}[self.cfg['confirm']]+'>',lambda e:chosen());q.trace_add('write',refresh);refresh()
        ttk.Button(f,text=t('Seleccionar','Select'),command=chosen).pack(side='right',pady=6);ttk.Button(f,text=t('Editar','Edit'),command=lambda:chosen(True)).pack(side='right',padx=6)
    def confirm(self,a,target=None,candidate=None):
        # Dialogs intentionally never paste into another application after taking focus.
        self.cancel_context(); self.hide_popup(); self.cancel_confirmations(); t=self.tr; w=self.window(t('Confirmar texto','Confirm text'),'620x580');w.attributes('-topmost',True)
        self.confirmations.add(w)
        w.bind('<Destroy>',lambda e:self.confirmations.discard(w) if e.widget is w else None,add='+')
        signature=(a.id,a.name,a.command,a.text,a.group,a.shortcut,a.enabled)
        f=ttk.Frame(w,padding=16);f.pack(fill='both',expand=True);ttk.Label(f,text=a.name,style='Title.TLabel').pack(anchor='w');ttk.Label(f,text=t('Revisá el texto. Se copiará al portapapeles; pegalo manualmente.','Review the text. It will be copied to the clipboard; paste manually.'),wraplength=570).pack(anchor='w',pady=6)
        field_area=ttk.Frame(f);field_area.pack(fill='x'); vals=[]; first=None; placeholders=fields(a.text)
        if placeholders:
            canvas=tk.Canvas(field_area,height=min(180,58*len(placeholders)),bg=self.bg,highlightthickness=0)
            bar=ttk.Scrollbar(field_area,orient='vertical',command=canvas.yview);bar.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=bar.set)
            entries=ttk.Frame(canvas);window_id=canvas.create_window((0,0),window=entries,anchor='nw')
            entries.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
            canvas.bind('<Configure>',lambda e:canvas.itemconfigure(window_id,width=e.width))
        else: entries=field_area
        for i,(_,_,context) in enumerate(placeholders,1):
            ttk.Label(entries,text=f"{t('Campo','Field')} {i} · {context.replace(chr(10),' ')}",wraplength=520).pack(anchor='w'); v=tk.StringVar(); vals.append(v); ent=ttk.Entry(entries,textvariable=v);ent.pack(fill='x',pady=2);first=first or ent
            if placeholders:
                def reveal(e,entry=ent):
                    canvas.update_idletasks(); total=max(1,entries.winfo_height()); canvas.yview_moveto(max(0,(entry.winfo_y()-20)/total))
                ent.bind('<FocusIn>',reveal)
        manual=tk.BooleanVar(value=not bool(vals))
        txt=tk.Text(f,wrap='word',height=8,undo=True);txt.pack(fill='both',expand=True,pady=8)
        def update(*_):
            if manual.get() and vals:return
            txt.configure(state='normal');txt.delete('1.0','end');txt.insert('1.0',fill(a.text,[v.get() for v in vals]));txt.configure(state='disabled' if vals else 'normal')
        def set_mode():
            if manual.get():txt.configure(state='normal')
            else:update()
        for v in vals:v.trace_add('write',update)
        update()
        if vals:ttk.Checkbutton(f,text=t('Editar texto final (pausa la vista previa automática)','Edit final text (pauses live preview)'),variable=manual,command=set_mode).pack(anchor='w')
        def accept():
            current=next((x for x in self.items if x.id==a.id),None)
            if not current or not current.enabled or signature!=(current.id,current.name,current.command,current.text,current.group,current.shortcut,current.enabled):
                messagebox.showwarning('Lexora',t('El trigger cambió. Volvé a seleccionarlo.','The trigger changed. Select it again.'),parent=w);w.destroy();return
            if any(not v.get().strip() for v in vals):messagebox.showwarning('Lexora',t('Completá todos los campos.','Complete all fields.'),parent=w);return
            content=txt.get('1.0','end-1c')
            if not content.strip():messagebox.showwarning('Lexora',t('El texto final está vacío.','Final text is empty.'),parent=w);return
            self.root.clipboard_clear();self.root.clipboard_append(content);self.store.used(a.id);self.items=self.store.items();w.destroy();self.notify('Texto copiado. Pegalo manualmente.','Copied. Paste manually.')
        ttk.Button(f,text=t('Confirmar y copiar','Confirm and copy'),command=accept).pack(side='right');ttk.Button(f,text=t('Cancelar','Cancel'),command=w.destroy).pack(side='right',padx=6);(first or txt).focus_set()
    def cancel_confirmations(self):
        for w in tuple(self.confirmations):
            try:w.destroy()
            except tk.TclError:pass
        self.confirmations.clear()
    def hide_popup(self):
        self.os.armed=False
        if self.popup:
            if self.popup_job is not None:
                try:self.popup.after_cancel(self.popup_job)
                except tk.TclError:pass
            self.popup_job=None
            try:self.popup.destroy()
            except tk.TclError:pass
        self.popup=None;self.popup_items=[];self.popup_target=None;self.popup_candidate=None
    def show_candidates(self,target,candidate):
        if not self.cfg['enabled'] or not self.cfg['contextual'] or not candidate or self.os.focus()!=target or getattr(getattr(self.os,'buffer',None),'candidate',None)!=candidate:self.hide_popup();return
        rows=search(self.items,candidate[len(self.cfg['prefix']):],contextual=True,prefix=self.cfg['prefix'],usage=self.cfg['usage'])[:8]
        if not rows:self.hide_popup();return
        self.hide_popup(); self.popup_target=target;self.popup_candidate=candidate;self.popup_items=rows;self.popup_index=0
        w=tk.Toplevel(self.root);self.popup=w;w.withdraw();w.overrideredirect(True);w.attributes('-topmost',True);w.configure(bg=self.surface)
        self.popup_labels=[]; self.popup_offset=0
        for i,a in enumerate(rows):
            label=tk.Label(w,anchor='w',font=('TkDefaultFont',10),padx=9,pady=5);label.pack(fill='x');label.bind('<Button-1>',lambda e,i=i:self.select_popup(i));self.popup_labels.append(label)
        self.paint_popup();w.update_idletasks(); r=self.os.rect(target);width=min(740,max(340,r[2]-r[0] if r else 500));h=w.winfo_reqheight();sw=w.winfo_screenwidth();sh=w.winfo_screenheight(); x,y=(r[0],r[1]-h) if r else (w.winfo_pointerx(),w.winfo_pointery()-h);y=r[3] if r and y<0 else y;w.geometry(f'{min(width,sw)}x{h}+{max(0,min(x,sw-width))}+{max(0,min(y,sh-h))}');self.os.popup_style(w);w.deiconify();self.os.armed=True
        if self.cfg['ticker']:self.popup_job=w.after(300,self.tick_popup)
    def paint_popup(self):
        for i,(a,label) in enumerate(zip(self.popup_items,self.popup_labels)):
            txt=a.text.replace('\n',' ↵ ');offset=self.popup_offset if i==self.popup_index else 0;txt=(txt+'     '+txt)[offset:offset+70] if len(txt)>70 else txt;label.config(text=f'{a.command}  ·  {a.group}   |   {txt}',bg=self.accent if i==self.popup_index else self.surface,fg=self.selection_fg if i==self.popup_index else self.fg)
    def tick_popup(self):
        if not self.popup:return
        a=self.popup_items[self.popup_index];self.popup_offset=(self.popup_offset+1)%max(1,len(a.text)+5) if len(a.text)>70 else 0;self.paint_popup();self.popup_job=self.popup.after(180,self.tick_popup)
    def select_popup(self,i):
        if not self.popup or not self.cfg['enabled'] or not 0<=i<len(self.popup_items):return
        a=self.popup_items[i];target=self.popup_target;candidate=self.popup_candidate
        if self.os.focus()!=target or getattr(self.os,'target',None)!=target or getattr(getattr(self.os,'buffer',None),'candidate',None)!=candidate:self.hide_popup();return
        self.hide_popup();self.os.reset()
        # Release candidate deliberately never edits an external control.
        self.confirm(a)
    def cancel_context(self):
        self.context_token+=1
        if self.context_job is not None:
            try:self.root.after_cancel(self.context_job)
            except tk.TclError:pass
            self.context_job=None
    def contextual_search(self):
        self.cancel_context();self.hide_popup();self.os.reset()
        token=self.context_token
        if self.os.request_context(token,self.cfg['prefix']):
            def fallback():
                if token==self.context_token and self.running and self.cfg['enabled']:
                    self.context_job=None;self.search_dialog()
            self.context_job=self.root.after(450,fallback)
        else:self.search_dialog()
    def poll(self):
        if not self.running:return
        if time.monotonic()>=self.next_signal:
            self.next_signal=time.monotonic()+.25
            if consume_search(self.directory) and self.cfg['enabled']:self.search_dialog()
        if self.popup and self.os.focus()!=self.popup_target:self.hide_popup();self.os.reset()
        for _ in range(100):
            try:kind,payload=self.events.get_nowait()
            except queue.Empty:break
            try:
                if kind=='tray-ready':
                    self.tray_ready=True
                    if self.background:self.root.withdraw()
                elif kind=='tray-failed':
                    self.tray_ready=False;self.show();self.store.log('WARN','Tray unavailable')
                elif kind=='menu':self.commands()[payload][1]()
                elif kind=='error':self.store.log('WARN',payload)
                elif kind=='hide':self.hide_popup()
                elif kind=='candidate' and self.cfg['enabled']:self.show_candidates(*payload)
                elif kind=='nav' and self.popup and self.cfg['enabled']:
                    action,target,candidate=payload
                    if target!=self.popup_target or candidate!=self.popup_candidate or self.os.focus()!=target:
                        self.hide_popup();self.os.reset();continue
                    if action=='cancel':self.hide_popup();self.os.reset()
                    elif action=='confirm':self.select_popup(self.popup_index)
                    else:self.popup_index=max(0,min(len(self.popup_items)-1,self.popup_index+(-1 if action=='up' else 1)));self.popup_offset=0;self.paint_popup()
                elif kind=='context-result':
                    token,target,candidate=payload
                    if token==self.context_token and self.context_job is not None and self.cfg['enabled']:
                        if self.os.focus()!=target: candidate=''
                        self.search_dialog(initial=candidate)
                elif kind=='shortcut' and self.cfg['enabled']:
                    action,arg=payload
                    if action=='search':self.contextual_search()
                    elif action=='group':self.search_dialog(arg)
                    else:
                        a=next((a for a in self.items if a.id==arg and a.enabled),None)
                        if a:self.confirm(a)
            except Exception:self.store.log('WARN','UI event failed');self.hide_popup()
        if self.running:self.poll_job=self.root.after(25,self.poll)
    def settings(self):
        t=self.tr;w=self.window(t('Configuración','Settings'),'620x650');f=ttk.Frame(w,padding=16);f.pack(fill='both',expand=True);vs={}
        for k,es,en,options in [('language','Idioma','Language',['es','en']),('theme','Tema','Theme',['auto','light','dark']),('prefix','Prefijo','Prefix',None),('confirm','Tecla de selección (buscador propio)','Selection key (Lexora search)',['Enter','Tab','F8']),('search_shortcut','Atajo de búsqueda','Search shortcut',None)]:
            ttk.Label(f,text=t(es,en)).pack(anchor='w');v=tk.StringVar(value=self.cfg[k]);vs[k]=v;(ttk.Combobox(f,textvariable=v,values=options,state='readonly') if options else ttk.Entry(f,textvariable=v)).pack(fill='x',pady=3)
        for k,es,en in [('contextual','Autocompletado experimental (Windows Edit)','Experimental autocomplete (Windows Edit)'),('modern_context','Leer prefijo al abrir buscador global (Windows, experimental)','Read prefix on global search (Windows, experimental)'),('usage','Ordenar también por uso','Rank by usage too'),('record_history','Guardar historial detallado de uso (opcional)','Keep detailed usage history (optional)'),('ticker','Desplazamiento de vista previa','Scrolling preview'),('autostart','Iniciar con mi sesión','Start at login')]:
            v=tk.BooleanVar(value=self.cfg[k]);vs[k]=v;ttk.Checkbutton(f,text=t(es,en),variable=v).pack(anchor='w',pady=3)
        def save():
            try:
                c={**self.cfg,**{k:v.get() for k,v in vs.items()}};self.store.validate(self.items,self.groups,c)
                if c['contextual'] and not self.cfg['contextual'] and not messagebox.askyesno('Lexora',t('Esta función observa el prefijo en controles Edit compatibles. No registra teclas. ¿Activar?','This feature detects the prefix in supported Edit controls. It does not log keys. Enable?'),parent=w):return
                if c['modern_context'] and not self.cfg['modern_context'] and not messagebox.askyesno('Lexora',t('Solo al pulsar el atajo de búsqueda, intenta leer hasta 81 caracteres junto al cursor en apps compatibles y no protegidas. No se guardan. ¿Activar?','Only on the search shortcut, tries to read up to 81 characters near the caret in supported non-password apps. Not stored. Enable?'),parent=w):return
                c['native_replace']=False  # Legacy flag is never activated in this release.
                if c['autostart']!=self.cfg['autostart']:autostart(c['autostart'],self.portable)
                self.commit(self.items,self.groups,c)
                try:
                    if w.winfo_exists():w.destroy()
                except tk.TclError:pass
            except Exception as exc:self.error(exc)
        ttk.Button(f,text=t('Guardar','Save'),command=save).pack(anchor='e',pady=8)
    def logs(self):
        t=self.tr;w=self.window(t('Registros','Logs'),'770x440');f=ttk.Frame(w,padding=10);f.pack(fill='both',expand=True);q=tk.StringVar();level=tk.StringVar(value='ALL');ttk.Entry(f,textvariable=q).pack(fill='x');ttk.Combobox(f,textvariable=level,values=['ALL','INFO','WARN','ERROR'],state='readonly').pack(anchor='w');txt=tk.Text(f,wrap='word');txt.pack(fill='both',expand=True)
        def refresh(*_):
            rows=self.store.db.execute('SELECT at,level,message FROM logs ORDER BY id DESC').fetchall();lines=[f'{time.strftime("%Y-%m-%d %H:%M:%S",time.localtime(at))}  {l}  {m}' for at,l,m in rows if level.get() in ('ALL',l) and normalize(q.get()) in normalize(m)];txt.config(state='normal');txt.delete('1.0','end');txt.insert('1.0','\n'.join(lines));txt.config(state='disabled')
        def clear():
            if messagebox.askyesno('Lexora',t('¿Limpiar registros?','Clear logs?'),parent=w):
                with self.store.db:self.store.db.execute('DELETE FROM logs')
                refresh()
        def export():
            p=filedialog.asksaveasfilename(parent=w,defaultextension='.txt');
            if p:self.guarded(lambda:Path(p).write_text(txt.get('1.0','end-1c'),encoding='utf-8'))
        q.trace_add('write',refresh);level.trace_add('write',refresh);refresh();ttk.Button(f,text=t('Limpiar','Clear'),command=clear).pack(side='left');ttk.Button(f,text=t('Exportar','Export'),command=export).pack(side='left');ttk.Button(f,text=t('Actualizar','Refresh'),command=refresh).pack(side='left')
    def import_file(self):
        p=filedialog.askopenfilename(filetypes=[('Data','*.json *.yaml *.yml *.csv'),('All','*')]);
        if not p:return
        def work():
            rows,groups,cfg,report=imported(decode(p));combined=dict(self.groups);existing={normalize(x.command) for x in self.items};ids={x.id for x in self.items};accepted=[]
            for g,key in groups.items():self.store.with_parents(combined,g);combined[g]=combined[g] or key
            for a in rows:
                if normalize(a.command) in existing or a.id in ids:report.append('Duplicate skipped: '+a.command);continue
                existing.add(normalize(a.command));ids.add(a.id);accepted.append(a)
            if cfg:report.append('Imported settings not applied (merge mode).')
            msg=f'{len(accepted)} '+self.tr('triggers para importar','triggers to import')+'\n'+'\n'.join(report)
            if messagebox.askyesno('Lexora',msg+'\n'+self.tr('¿Continuar?','Continue?')):self.commit(self.items+accepted,combined)
        self.guarded(work)
    def export_file(self):
        p=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('JSON','*.json'),('YAML','*.yaml')]);
        if p:self.guarded(lambda:encode(p,self.store.snapshot()))
    def backup(self):
        p=filedialog.asksaveasfilename(defaultextension='.sqlite3',filetypes=[('SQLite','*.sqlite3')]);
        if p:self.guarded(lambda:self.store.backup(p))
    def help(self):
        t=self.tr;w=self.window(t('Cómo usar','How To Use'),'720x530');txt=tk.Text(w,wrap='word',padx=18,pady=18);txt.pack(fill='both',expand=True);txt.insert('1.0',t('LEXORA\n\n1. Agregá un trigger, por ejemplo :hola.\n2. Organizá grupos mediante rutas: Trabajo/Fibra.\n3. Abrí el buscador o usá Ctrl+Alt+F9.\n4. Seleccioná un texto, completá [edit] y confirmá la copia. Pegá manualmente.\n5. Activá el autocompletado experimental en Ajustes y, en Windows Edit compatible, escribí : para ver sugerencias. F8 selecciona en el popup externo; Enter funciona solo dentro de Lexora. Para Chrome, WhatsApp, Teams, Outlook y VS Code usá Ctrl+Alt+F9; Ajustes permite intentar leer el prefijo con UI Automation al solicitar la búsqueda. Nunca se expande por escribir el comando completo.\n6. Configurá atajos Ctrl/Alt/Super + letra, número o F1–F12.\n7. Importá YAML estático de Espanso o JSON. Exportá tu biblioteca o hacé una copia SQLite.\n8. Linux X11: atajos globales si python-xlib está instalado. Wayland: modo manual o atajo del escritorio con --search.\n9. Nunca se simulan Enter ni pegado. Esta versión no edita controles externos: solo copia tras confirmar.','LEXORA\n\n1. Add a trigger, e.g. :hello.\n2. Organize groups using paths: Work/Fiber.\n3. Open search or use Ctrl+Alt+F9.\n4. Select text, fill [edit] and confirm copy. Paste manually.\n5. Enable experimental autocomplete in Settings, then type : in supported Windows Edit controls. F8 selects in the external popup; Enter works only within Lexora. For Chrome, WhatsApp, Teams, Outlook and VS Code use Ctrl+Alt+F9; Settings can enable optional UI Automation prefix lookup on search request. Full commands never auto-expand.\n6. Configure Ctrl/Alt/Super + letter, number or F1–F12 shortcuts.\n7. Import static Espanso YAML or JSON. Export or back up SQLite.\n8. Linux X11: global shortcuts with python-xlib. Wayland: manual mode or desktop shortcut using --search.\n9. No simulated Enter or paste. This version does not edit external controls: it copies only after confirmation.'));txt.config(state='disabled')
    def exit(self):
        if not self.running:return
        self.running=False
        try:self.root.after_cancel(self.poll_job)
        except tk.TclError:pass
        self.cancel_context();self.cancel_confirmations();self.hide_popup();self.os.stop()
        if self.tray:
            try:self.tray.stop()
            except Exception:pass
        self.store.log('INFO','Application closed');self.store.close();self.root.destroy()
    def stats(self):
        t=self.tr;w=self.window(t('Estadísticas','Statistics'),'660x420');f=ttk.Frame(w,padding=12);f.pack(fill='both',expand=True)
        ttk.Label(f,text=t('Usos confirmados por trigger','Confirmed uses by trigger'),style='Title.TLabel').pack(anchor='w');tree=ttk.Treeview(f,columns=('name','count','recent'),show='headings');tree.pack(fill='both',expand=True)
        for c,l in [('name',t('Nombre','Name')),('count',t('Usos','Uses')),('recent',t('Último uso','Last use'))]:tree.heading(c,text=l)
        for a in sorted(self.items,key=lambda x:-x.uses):tree.insert('','end',values=(a.name,a.uses,time.strftime('%Y-%m-%d %H:%M',time.localtime(a.last_used)) if a.last_used else '—'))
