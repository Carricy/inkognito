import json
import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from background import load_background, suggest
from render import render


class BackgroundTest(unittest.TestCase):
    def test_image(self):
        with load_background(ROOT/'examples/paper.png') as doc:
            self.assertEqual(len(suggest(doc[0])),3)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'result.pdf'
            render(ROOT/'examples/custom.json',out)
            with fitz.open(out) as doc:
                self.assertEqual(len(doc),1)
                self.assertEqual(len(doc[0].get_images()),2)

    def test_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'job.json'
            out = Path(tmp)/'result.pdf'
            with fitz.open() as paper:
                paper.new_page(width=420,height=620).insert_text((25,42),'First')
                paper.new_page(width=760,height=500).insert_text((25,42),'Second')
                paper.new_page(width=350,height=600).set_rotation(90)
                paper.save(Path(tmp)/'paper.pdf')
            job = dict(background='paper.pdf',regions=[
                dict(page=2,rect=[480,110,725,240],text='测试 ABC'),
                dict(page=3,rect=[120,50,350,160],text='旋转页')])
            src.write_text(json.dumps(job),encoding='utf8')
            render(src,out)
            with fitz.open(out) as doc:
                self.assertEqual([(p.rect.width,p.rect.height) for p in doc],
                                 [(420,620),(760,500),(600,350)])
                self.assertIn('Second',doc[1].get_text())
                self.assertFalse(doc[0].get_images())
                self.assertTrue(doc[2].get_images())
            job['regions'][0]['rect'][2]=800
            src.write_text(json.dumps(job),encoding='utf8')
            with self.assertRaisesRegex(ValueError,'越界'):
                render(src,out)

    def test_plain(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'simple.json'
            src.write_text(json.dumps(dict(purpose=['测试普通版'])),encoding='utf8')
            render(src,src.with_suffix('.pdf'))
            with fitz.open(src.with_suffix('.pdf')) as doc:
                self.assertEqual(len(doc),4)
