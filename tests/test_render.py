import sys, unittest, json, tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import render
import graphics
from hand_draw_rl import compact_mixed_spaces, sample_overshoot

class TestInk(unittest.TestCase):
    def test_units(self):
        for a,b in [('0.5 s后','0.5s后'),('再过0.5 s','再过0.5s'),('按 SB 2','按SB2'),
                    ('1 second','1 second'),('图4 标题','图4 标题'),('表1 标题','表1 标题')]:
            self.assertEqual(compact_mixed_spaces(a),b)

    def test_ends(self):
        rng=np.random.default_rng(482)
        xs=np.array([sample_overshoot(rng) for _ in range(30000)])
        rates=[np.mean((xs>=a)&(xs<=b)) for a,b in [(.3,1.1),(-.08,.12),(-.4,-.2)]]
        self.assertAlmostEqual(sum(rates),1)
        np.testing.assert_allclose(rates,[.40,.45,.15],atol=.012)

    def test_offsets(self):
        from unittest.mock import Mock
        c=Mock()
        c.stringWidth.return_value=7.0
        graphics.Graphics(597).formula(c,[(0,481),(0,481),(0,591),(0,591)])
        shifts=[call.args[1] for call in c.translate.call_args_list if abs(call.args[1])>200]
        self.assertEqual(len(shifts),4)
        for y,t in zip(shifts,[477.5,477.5,591,591]):
            self.assertTrue(1.5<=abs(y-(graphics.H-t))<=2.5)

    def test_report(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(render,'draw_hand_z_bar',wraps=render.draw_hand_z_bar) as bar:
            out=Path(tmp)/'test.pdf'
            render.render(ROOT/'examples/plc.json',out)
            self.assertEqual(bar.call_count,1)
            with fitz.open(out) as doc:
                self.assertEqual(len(doc),8)
                for i,p in enumerate(doc):
                    images=p.get_image_info()
                    self.assertEqual(len(images),1)
                    self.assertTrue(images[-1]['has-mask'])
