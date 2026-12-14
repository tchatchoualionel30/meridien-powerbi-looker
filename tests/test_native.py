"""Ancrer la recette dans les sorties DAX réelles et le fichier de démonstration."""
from decimal import Decimal
import hashlib
from pathlib import Path
import tempfile
from unittest.mock import patch
import unittest

import parity
import build


class Native(unittest.TestCase):
    def test_instantanes_desktop_originaux(self):
        for name, fingerprint in {
            'retail': '770ba330a23f4d5fc616c07b1271210d468ff8499eaf537310875a50d3e64132',
            'web': '03ae704faf77f98c28f8b52901b5dc4a12793c2548d1649df2a3974ac20fb7f9'
        }.items():
            data = (parity.ROOT / 'dax' / (name + '.csv')).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), fingerprint)

    def test_relecture_des_avoir_et_historique(self):
        rows = parity.native("web")
        self.assertEqual(rows['2011-01', 'Japan'], [0, Decimal('109.8'), Decimal('-109.8'), 0, None, None])
        self.assertEqual(len(rows), 344)
        retail = parity.native('retail')
        self.assertEqual(len(retail), 528)
        self.assertEqual(retail['2021','Vêtements et chaussures'][1:], [None, None])
        self.assertEqual(retail['2025','*'], [None, None, None])
        self.assertEqual(sum(r.count(None) for r in rows.values()), 18)
        self.assertEqual(sum(r.count(None) for r in retail.values()), 394)

    def test_contrats_des_requetes_dax(self):
        for name, labels in parity.MAP.items():
            text = parity.read('dax/' + name + '.dax')
            self.assertTrue(text.startswith("EVALUATE"))
            for k, label in labels.items():
                self.assertIn(f'"{k}"', text)
                self.assertIn(f"CALCULATE([{label}]", text)

    def test_rejet_des_exports_modifies(self):
        original = parity.read('dax/web.csv')
        with tempfile.TemporaryDirectory() as place:
            path = Path(place) / 'dax/web.csv'
            path.parent.mkdir()
            for bad in (original.replace('segment,', 'segment2,', 1),
                        original + '\n' + original.splitlines()[1]):
                path.write_text(bad, encoding='utf8')
                with patch.object(parity,'ROOT',Path(place)), self.assertRaises(ValueError):
                    parity.native('web')
        actual = parity.native("web")
        actual['*','*'][0] += Decimal('0.01')
        with patch.object(parity, "native", return_value=actual), self.assertRaisesRegex(ValueError, "gross"):
            parity.audit()

    def test_demo_autonome_correspond_au_modele(self):
        data = parity.audit()
        self.assertEqual(parity.totals(data), 3648)
        text = build.render(data)
        self.assertTrue(text.strip() == parity.read('docs/index.html').strip())
        self.assertNotIn('<script src=',text)
        self.assertNotIn('/*PAYLOAD*/',text)
        self.assertNotIn('/*JS*/',text)
