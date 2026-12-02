"""Preview reload and recovery against a real project file."""
from pathlib import Path
import tempfile
import unittest

from motionkit2d.preview import _render


class PreviewTests(unittest.TestCase):
    def test_reloads_and_keeps_last_good_frame_during_syntax_error(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'project.py'
            def write(color):
                project.write_text('from motionkit2d import Video, Scene\n'
                                   f"VIDEO=Video([Scene('x',1,lambda im,f:im.paste('{color}',(0,0,*im.size)))],"
                                   'width=32,height=32,fps=1)\n',encoding='utf-8')
            write('red')
            metadata,first=_render(str(project),0,'cpu',True)
            self.assertEqual(metadata['frames'],1)
            self.assertIsNone(metadata['error'])
            project.write_text('VIDEO = (',encoding='utf-8')
            metadata,stale=_render(str(project),0,'cpu',True)
            self.assertIn('SyntaxError',metadata['error'])
            self.assertEqual(stale,first)
            write('blue')
            metadata,updated=_render(str(project),0,'cpu',True)
            self.assertIsNone(metadata['error'])
            self.assertNotEqual(updated,first)
