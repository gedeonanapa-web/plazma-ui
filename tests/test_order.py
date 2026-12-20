import json
import re
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from shutil import copyfile

from build import DATA, build
from order import load_order, prepare, validate


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.order = load_order(DATA)

    def test_given_offer(self):
        model = prepare(self.order)
        self.assertEqual(model["number"], "853933")
        self.assertEqual(model["payer"]["inn"], "0000000000")
        offer = model["stages"]["offer"]
        self.assertEqual(offer["items"], self.order["items"])
        self.assertEqual(offer["matched"], 9)
        self.assertEqual(offer["totalKopecks"], 13_178_600)
        self.assertEqual(offer["invoice"]["paymentStatus"], "unpaid")

    def test_pending_is_unknown(self):
        last = prepare(self.order)["stages"]["offer"]["items"][-1]
        self.assertEqual((last["quantity"], last["status"]), (4, "pending"))
        self.assertIsNone(last["unitPriceKopecks"])
        self.assertIsNone(last["lineTotalKopecks"])

    def test_earlier_stages_have_no_invoice(self):
        snapshot = deepcopy(self.order)
        stages = prepare(self.order)["stages"]
        for key, count, cost in [("received", 0, None), ("matching", 7, 6_584_400)]:
            stage = stages[key]
            self.assertEqual(len(stage["items"]), 10)
            self.assertEqual((stage["matched"], stage["totalKopecks"]), (count, cost))
            self.assertIsNone(stage["invoice"])
            for item in stage["items"][count:]:
                self.assertEqual(item["status"], "pending")
                for field in ("supplierSku", "supplierName", "shippingEta", "lineTotalKopecks"):
                    self.assertIsNone(item[field])
        self.assertEqual(self.order, snapshot)

    def test_bad_line_price(self):
        self.order["items"][0]["unitPriceKopecks"] += 1
        with self.assertRaisesRegex(ValueError, "Строка 1"):
            validate(self.order)

    def test_bad_summary(self):
        self.order["totalKopecks"] += 1
        with self.assertRaisesRegex(ValueError, "Сводка"):
            validate(self.order)

    def test_rejects_non_demo_payer(self):
        self.order["payer"]["isFictional"] = False
        with self.assertRaisesRegex(ValueError, "учебные"):
            prepare(self.order)

    def test_rejects_price_on_pending_item(self):
        self.order["items"][-1]["unitPriceKopecks"] = 0
        with self.assertRaisesRegex(ValueError, "Строка 10"):
            validate(self.order)

    def test_duplicate_ids(self):
        self.order["items"][0]["id"] = 2
        with self.assertRaises(ValueError):
            validate(self.order)

    def test_mismatch_with_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copyfile(DATA / "order.json", root / "order.json")
            data = (DATA / "positions.csv").read_bytes()
            (root / "positions.csv").write_bytes(data.replace(b"DEMO-001", b"OTHER"))
            with self.assertRaisesRegex(ValueError, "CSV"):
                load_order(root)

    def test_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build(root)
            html = (root / "index.html").read_text(encoding="utf-8")
            payload = re.search(r'id="data">(.*?)</script>', html).group(1)
            model = json.loads(payload)
            self.assertEqual(model, prepare(self.order))
            href = model["stages"]["offer"]["invoice"]["url"]
            self.assertEqual(href, "./materials/invoice-demo.pdf")
            self.assertEqual((root / href).read_bytes(), (DATA / "invoice-demo.pdf").read_bytes())
            for path in ["styles.css", "app.js", "assets/box.svg", "assets/mark.svg"]:
                self.assertTrue((root / path).is_file())
            build(root)
            self.assertEqual(html, (root / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

