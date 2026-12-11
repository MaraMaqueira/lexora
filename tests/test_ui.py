"""Run separately under an actual display or xvfb-run."""
import os, tempfile, unittest
from lexora.core import Trigger

@unittest.skipUnless(os.name=='nt' or os.environ.get('DISPLAY'),'Desktop display required')
class UITests(unittest.TestCase):
    def test_desktop_workflow(self):
        from lexora.ui import App
        with tempfile.TemporaryDirectory() as d:
            a=App(d)
            try:
                a.commit([Trigger('x','Saludo',':hola','Hola [edit]\nGracias','Trabajo')],{'Trabajo':''});a.root.update();self.assertTrue(a.table.exists('x'))
                a.table.selection_set('x');a.root.update();self.assertIn('Hola',a.preview_text.get('1.0','end'))
                for f in (a.help,a.search_dialog,a.settings,a.stats,a.logs,a.editor):f();a.root.update()
                a.confirm(a.items[0]);a.root.update();self.assertEqual(a.store.items()[0].uses,0)
                # No clipboard or external target change occurs simply by opening a dialog.
                a.toggle();a.root.update();self.assertFalse(a.cfg['enabled'])
                a.undo_change();a.root.update();self.assertTrue(a.cfg['enabled'])
            finally:a.exit()
