"""Contrast regression for the actual Tk theme assignments."""
import ast
import unittest
from pathlib import Path

def luminance(color):
    rgb = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
    return sum(w*(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)
               for w, v in zip((.2126, .7152, .0722), rgb))

def contrast(a, b):
    lo, hi = sorted((luminance(a), luminance(b)))
    return (hi+.05)/(lo+.05)

class ThemeContrastTests(unittest.TestCase):
    def test_text_and_selection_contrast(self):
        tree = ast.parse((Path(__file__).resolve().parents[1] / 'lexora' / 'ui.py').read_text(encoding='utf-8'))
        colors = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'colors')
        assignments = [n for n in colors.body if isinstance(n, ast.Assign)]
        palette = next(n.value for n in assignments if isinstance(n.targets[0], ast.Tuple))
        selection = next(n.value for n in assignments if isinstance(n.targets[0], ast.Attribute) and n.targets[0].attr == 'selection_fg')
        for branch in ('body', 'orelse'):
            bg, fg, surface, accent = ast.literal_eval(getattr(palette, branch))
            selected = ast.literal_eval(getattr(selection, branch))
            for a, b in ((fg, bg), (fg, surface), (accent, bg), (selected, accent)):
                self.assertGreaterEqual(contrast(a, b), 4.5, (a, b))
