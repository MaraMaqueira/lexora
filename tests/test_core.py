import unittest, tempfile, pathlib, json
from lexora.core import Trigger, normalize, hotkey, fields, fill, search, PrefixBuffer
from lexora.store import Store, imported, decode, encode, DEFAULTS
from lexora.platforms import Base
import queue

class CoreTests(unittest.TestCase):
    def test_normalization(self): self.assertEqual(normalize('ÁCCIÓN'),'accion')
    def test_search(self):
        rows=[Trigger('1','Información',':info','Texto de fibra','Trabajo/Fibra',uses=1),Trigger('2','Otro',':otro','Información',uses=50),Trigger('3','Informacion',':hidden','x',enabled=False)]
        self.assertEqual(search(rows,'informacion')[0].id,'2') # exact matches, then use
        self.assertEqual(search(rows,'informacion',usage=False)[0].id,'1')
        self.assertEqual(search(rows,'infromacion',group='Trabajo')[0].id,'1')
        self.assertEqual(search(rows,'fibra')[0].id,'1')
        self.assertEqual(search(rows,'inf',contextual=True)[0].id,'1')
        self.assertNotIn('3',[x.id for x in search(rows,'')])
    def test_fields(self):
        self.assertEqual(len(fields('Hola [edit]\n[edit]')),2)
        self.assertEqual(fill('[edit] [edit]',['[edit]','ñ']),'[edit] ñ')
        with self.assertRaises(ValueError):fill('[edit]',[])
    def test_prefix(self):
        b=PrefixBuffer('::');self.assertIsNone(b.feed('x'));self.assertIsNone(b.feed(':'));self.assertEqual(b.feed(':'),'::');self.assertEqual(b.feed('a'),'::a');self.assertEqual(b.feed('\b'),'::');self.assertIsNone(b.feed('\b'));self.assertIsNone(b.feed(' '))
    def test_hotkeys(self):
        self.assertEqual(hotkey('ALT+Control+F9'),'ctrl+alt+f9')
        for k in ('a','ctrl+ctrl+a','ctrl+return','ctrl+a+b'):
            with self.assertRaises(ValueError):hotkey(k)
    def test_manual_backend_no_insertion(self):
        self.assertFalse(Base(queue.Queue()).replace(None,':x','hello\nworld'))

class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=pathlib.Path(self.tmp.name);self.s=Store(self.path/'a.db');self.a=Trigger('a','Hola',':hola','Hola [edit]','A/B','ctrl+alt+h');self.g={'A':'','A/B':''};self.s.replace([self.a],self.g)
    def tearDown(self):self.s.close();self.tmp.cleanup()
    def test_atomic_duplicate(self):
        with self.assertRaises(ValueError):self.s.replace([self.a,Trigger('b','b',':HÓLA','text')],self.g)
        self.assertEqual(len(self.s.items()),1)
    def test_conflict(self):
        with self.assertRaises(ValueError):self.s.replace([self.a],{'A':'ctrl+alt+h','A/B':''})
    def test_invalid_config(self):
        with self.assertRaises(ValueError):self.s.replace([self.a],self.g,{**DEFAULTS,'prefix':''})
        self.assertEqual(self.s.settings()['prefix'],':')
    def test_usage_and_backup(self):
        self.s.used('a');self.assertEqual(self.s.items()[0].uses,1);self.s.backup(self.path/'backup.db');b=Store(self.path/'backup.db');self.assertEqual(b.items()[0].uses,1);b.close()
    def test_json_yaml_roundtrip(self):
        for ext in ('json','yaml'):
            p=self.path/f'out.{ext}';encode(p,self.s.snapshot());rows,g,c,r=imported(decode(p));self.assertEqual(rows[0].text,self.a.text);self.assertEqual(g,self.g);self.assertFalse(r)
    def test_espanso_unsafe_ignored(self):
        rows,g,c,r=imported({'matches':[{'trigger':':safe','replace':'A\nB 😃'},{'trigger':':bad','replace':'{{v}}','vars':[{'type':'shell'}]},{'trigger':':bad2','replace':'x','script':'evil'}]});self.assertEqual(len(rows),1);self.assertEqual(len(r),2)
    def test_yaml_unsafe_tag_and_alias(self):
        p=self.path/'bad.yaml'
        for raw in ('!!python/object/apply:os.system [echo bad]','x: &x [*x]'):
            p.write_text(raw)
            with self.assertRaises(Exception):decode(p)

if __name__=='__main__':unittest.main()
