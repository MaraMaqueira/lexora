"""Transactional SQLite storage and strict, inert interchange formats."""
import sqlite3, json, time, csv, io, math, os, tempfile
from pathlib import Path
from .core import Trigger, uid, normalize, group_path, hotkey

DEFAULTS = dict(language='es', theme='auto', prefix=':', confirm='F8', usage=True, record_history=False,
                ticker=False, autostart=False, enabled=True, search_shortcut='ctrl+alt+space',
                native_replace=False, contextual=False, modern_context=False)
# Space is deliberately not a global key supported by the shortcut grammar.
DEFAULTS['search_shortcut'] = 'ctrl+alt+f9'

class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS triggers(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS groups(path TEXT PRIMARY KEY, shortcut TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS config(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, trigger_id TEXT, at REAL);
        CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, at REAL, level TEXT, message TEXT);''')
        self.db.commit()

    def items(self):
        return [Trigger(**json.loads(r[0])).checked() for r in self.db.execute('SELECT data FROM triggers')]

    def groups(self):
        return dict(self.db.execute('SELECT path,shortcut FROM groups ORDER BY path'))

    def settings(self):
        return {**DEFAULTS, **{k:json.loads(v) for k,v in self.db.execute('SELECT key,value FROM config') if k in DEFAULTS}}

    @staticmethod
    def validate(items, groups, settings):
        if settings['language'] not in ('es','en') or settings['theme'] not in ('auto','light','dark') or settings['confirm'] not in ('Enter','Tab','F8'):
            raise ValueError('Invalid settings')
        p = settings['prefix']
        if not isinstance(p,str) or not 1 <= len(p) <= 5 or any(c.isspace() or not c.isprintable() for c in p):
            raise ValueError('Prefix: 1–5 printable non-space characters')
        for k in ('usage','record_history','ticker','autostart','enabled','native_replace','contextual','modern_context'):
            if type(settings[k]) is not bool: raise ValueError('Invalid boolean setting')
        seen, ids, shortcuts = set(), set(), set()
        def claim(key):
            key = hotkey(key)
            if key and key in shortcuts: raise ValueError('Shortcut conflict: '+key)
            if key: shortcuts.add(key)
        claim(settings['search_shortcut'])
        for name, key in groups.items():
            if not name or group_path(name) != name: raise ValueError('Invalid group')
            parent = name.rpartition('/')[0]
            if parent and parent not in groups: raise ValueError('Missing parent group: '+parent)
            claim(key)
        for t in items:
            t.checked()
            if t.id in ids: raise ValueError('Duplicate ID')
            ids.add(t.id)
            if t.group and t.group not in groups: raise ValueError('Unknown group: '+t.group)
            # All commands remain unique, including disabled triggers.
            cmd = normalize(t.command)
            if cmd in seen: raise ValueError('Duplicate command: '+t.command)
            seen.add(cmd)
            if not math.isfinite(t.last_used): raise ValueError('Invalid timestamp')
            claim(t.shortcut)

    @staticmethod
    def with_parents(groups, path):
        parts = group_path(path).split('/')
        if path:
            for i in range(1,len(parts)+1): groups.setdefault('/'.join(parts[:i]),'')
        return groups

    def replace(self, items, groups, settings=None):
        settings = self.settings() if settings is None else {**DEFAULTS, **settings}
        self.validate(items, groups, settings)
        with self.db:
            self.db.execute('DELETE FROM triggers')
            self.db.executemany('INSERT INTO triggers VALUES(?,?)', [(t.id,json.dumps(t.dict(),ensure_ascii=False)) for t in items])
            self.db.execute('DELETE FROM groups')
            self.db.executemany('INSERT INTO groups VALUES(?,?)', groups.items())
            self.db.executemany('INSERT OR REPLACE INTO config VALUES(?,?)', [(k,json.dumps(v)) for k,v in settings.items() if k in DEFAULTS])

    def used(self, ident):
        with self.db:
            row = self.db.execute('SELECT data FROM triggers WHERE id=?',(ident,)).fetchone()
            if row:
                t=Trigger(**json.loads(row[0])); t.uses+=1; t.last_used=time.time()
                self.db.execute('UPDATE triggers SET data=? WHERE id=?',(json.dumps(t.dict(),ensure_ascii=False),ident))
                if self.settings()['record_history']:
                    self.db.execute('INSERT INTO history(trigger_id,at) VALUES(?,?)',(ident,t.last_used))

    def log(self, level, message):
        # Only call with technical messages; never include typed text or templates.
        with self.db:
            self.db.execute('INSERT INTO logs(at,level,message) VALUES(?,?,?)',(time.time(),level,message))
            self.db.execute('DELETE FROM logs WHERE id NOT IN (SELECT id FROM logs ORDER BY id DESC LIMIT 2000)')

    def snapshot(self):
        return dict(format='lexora-1', triggers=[t.dict() for t in self.items()], groups=self.groups(), settings=self.settings())

    def backup(self, path):
        path = Path(path)
        # A backup must never overwrite the live database or its SQLite
        # auxiliary files, even when the selected name is an alias.
        source = self.path.resolve()
        protected = [source] + [Path(str(source) + suffix)
                                for suffix in ('-wal', '-shm', '-journal')]
        for candidate in protected:
            if path.resolve() == candidate.resolve() or (
                    path.exists() and candidate.exists() and path.samefile(candidate)):
                raise ValueError('Choose a different backup destination')
        if path.is_symlink() or any(Path(str(path) + suffix).exists()
                                   or Path(str(path) + suffix).is_symlink()
                                   for suffix in ('-wal', '-shm', '-journal')):
            raise ValueError('Choose a backup destination without SQLite sidecars or symlinks')
        # Build a standalone database before touching an existing backup.
        fd, name = tempfile.mkstemp(prefix='.lexora-backup-', dir=path.parent)
        os.close(fd)
        try:
            dest = sqlite3.connect(name)
            try:
                self.db.backup(dest)
                dest.execute('PRAGMA journal_mode=DELETE')
                if dest.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                    raise ValueError('Backup integrity check failed')
            finally:
                dest.close()
            with open(name, 'r+b') as stream:
                os.fsync(stream.fileno())
            os.replace(name, path)
        finally:
            for suffix in ('', '-wal', '-shm', '-journal'):
                Path(name + suffix).unlink(missing_ok=True)

    def close(self): self.db.close()


def decode(path):
    path=Path(path)
    if path.stat().st_size>10_000_000: raise ValueError('File exceeds 10 MB')
    raw=path.read_text(encoding='utf-8-sig')
    if path.suffix.lower()=='.json': return json.loads(raw)
    if path.suffix.lower()=='.csv': return {'matches':[{'trigger':r['command'],'replace':r['text'],'label':r.get('name',''),'group':r.get('group','')} for r in csv.DictReader(io.StringIO(raw))]}
    import yaml
    # Refuse aliases: avoid alias bombs, cycles and implicit graph expansion.
    for token in yaml.scan(raw):
        if isinstance(token,(yaml.tokens.AliasToken,yaml.tokens.AnchorToken)): raise ValueError('YAML aliases/anchors are not supported')
    return yaml.safe_load(raw)


def imported(data, default_group='Imported'):
    """Returns static candidates and a report; never interprets executable YAML."""
    report=[]; groups={}; settings={}; result=[]
    if not isinstance(data,dict): raise ValueError('Expected a mapping')
    if data.get('format')=='lexora-1':
        result=[Trigger(**r).checked() for r in data['triggers']]
        groups=data['groups']; settings=data.get('settings',{})
        if not isinstance(groups,dict) or not isinstance(settings,dict): raise ValueError('Invalid backup')
        return result,groups,settings,report
    if 'matches' not in data: raise ValueError('Expected Espanso matches or Lexora export')
    if not isinstance(data['matches'],list): raise ValueError('Invalid matches')
    for k in data.keys()-{'matches'}: report.append('Unsupported top-level field: '+str(k))
    for i,row in enumerate(data['matches'],1):
        if not isinstance(row,dict): report.append(f'#{i}: invalid entry'); continue
        allowed={'trigger','triggers','replace','label','group'}
        if set(row)-allowed or not isinstance(row.get('replace'),str) or '{{' in row['replace']:
            report.append(f'#{i}: dynamic or unsupported entry skipped'); continue
        commands=row.get('triggers',[row.get('trigger')])
        if not isinstance(commands,list): report.append(f'#{i}: invalid commands'); continue
        for cmd in commands:
            try:
                t=Trigger(uid(),row.get('label') or cmd,cmd,row['replace'],row.get('group',default_group)).checked()
                Store.with_parents(groups,t.group); result.append(t)
            except (ValueError,TypeError,AttributeError): report.append(f'#{i}: invalid trigger skipped')
    return result,groups,settings,report


def encode(path, snapshot):
    path=Path(path)
    if path.suffix.lower()=='.json': content=json.dumps(snapshot,ensure_ascii=False,indent=2)
    else:
        import yaml
        content=yaml.safe_dump(snapshot,allow_unicode=True,sort_keys=False)
    # Exclusive temporary file in the destination directory: no predictable
    # name that could overwrite another file through a pre-existing symlink.
    fd, name = tempfile.mkstemp(prefix='.lexora-export-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
