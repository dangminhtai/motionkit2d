"""Preview reload and recovery against a real project file."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from motionkit2d.preview import _render


class PreviewTests(unittest.TestCase):
    def test_anchor_overlay_marks_prop_anchor(self):
        from io import BytesIO
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'anchors.py'
            project.write_text('from motionkit2d import Asset,Prop,Transform,Video,Scene,SceneGraph,Node\n'
                               "asset=Asset('dot',(10,10),{'grip':(5,5)},lambda image:None)\n"
                               "VIDEO=Video([Scene('x',1,SceneGraph([Node('prop',Prop(asset,transform=Transform(10,10)))]))],"
                               'width=32,height=32,fps=1)\n',encoding='utf-8')
            _,plain=_render(str(project),0,'cpu',True)
            _,marked=_render(str(project),0,'cpu',False,True)
            self.assertNotEqual(Image.open(BytesIO(plain)).getpixel((15,15)),
                                Image.open(BytesIO(marked)).getpixel((15,15)))

    def test_imported_project_module_reloads_after_edit(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'project.py'
            helper=Path(directory)/'preview_helper_colors.py'
            project.write_text('from motionkit2d import Video, Scene\n'
                               'from preview_helper_colors import COLOR\n'
                               "VIDEO=Video([Scene('x',1,lambda im,f:im.paste(COLOR,(0,0,*im.size)))],"
                               'width=32,height=32,fps=1)\n',encoding='utf-8')
            helper.write_text("COLOR='red'\n",encoding='utf-8')
            second=helper.stat().st_mtime_ns//1_000_000_000
            os.utime(helper,ns=(second*1_000_000_000+100_000_000,)*2)
            with patch.object(sys,'dont_write_bytecode',False):
                _,first=_render(str(project),0,'cpu',True)
                self.assertTrue(list((Path(directory)/'__pycache__').glob('preview_helper_colors*.pyc')))
                helper.write_text("COLOR='tan'\n",encoding='utf-8')
                os.utime(helper,ns=(second*1_000_000_000+200_000_000,)*2)
                _,updated=_render(str(project),0,'cpu')
            self.assertNotEqual(first,updated)

    def test_declared_asset_change_invalidates_cached_frame(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'asset_project.py'
            asset=Path(directory)/'color.txt';asset.write_text('red',encoding='utf-8')
            project.write_text('from pathlib import Path\nfrom motionkit2d import Video,Scene\n'
                               "PREVIEW_ASSETS=['color.txt']\n"
                               "color=Path(__file__).with_name('color.txt').read_text().strip()\n"
                               "VIDEO=Video([Scene('x',1,lambda im,f:im.paste(color,(0,0,*im.size)))],"
                               'width=32,height=32,fps=1)\n',encoding='utf-8')
            _,first=_render(str(project),0,'cpu',True)
            asset.write_text('blue',encoding='utf-8')
            _,updated=_render(str(project),0,'cpu')
            self.assertNotEqual(first,updated)

    def test_bounds_overlay_changes_preview_without_changing_source(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'graph.py'
            project.write_text('from motionkit2d import Video,Scene,SceneGraph,Node,Rect\n'
                               "VIDEO=Video([Scene('x',1,SceneGraph([Node('box',bounds=Rect(2,2,8,8))]))],"
                               'width=32,height=32,fps=1)\n',encoding='utf-8')
            _,plain=_render(str(project),0,'cpu',True)
            _,marked=_render(str(project),0,'cpu',False,True)
            _,again=_render(str(project),0,'cpu')
            self.assertNotEqual(marked,plain)
            self.assertEqual(again,plain)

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
