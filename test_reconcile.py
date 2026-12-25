from pathlib import Path
import tempfile
import unittest

from reconcile import cents, phone, reconcile, records, report


def sample(base):
    base.mkdir(parents=True)
    (base / "receipts.csv").write_text(
        "id,amount,phone\nR1,41,\nR2,12.10,0100000000\nR1,41,\n")
    (base / "orders.csv").write_text(
        "id,amount,phone\nA,35,\nB,6,\nC,12.10,+60100000000\n")
    (base / "splits.csv").write_text("receipt,order,amount\nR1,A,35\n")


class Ledger(unittest.TestCase):
    def test_money(self):
        self.assertEqual(cents("12.1"), 1210)
        for s in ["-1", "NaN", "0", "1.009", "1e5", "=1"]:
            self.assertRaises(ValueError, cents, s)

    def test_number(self):
        self.assertEqual(phone("010-000 0000"), phone("+60 10 000 0000"))
        self.assertRaises(ValueError, phone, "123")

    def test_split_both_ways(self):
        matches, remaining, due = reconcile(
            {"r": (4100, ""), "s": (100, "")}, {"a": (3500, ""), "b": (700, "")},
            [("r", "a", "35"), ("r", "b", "6"), ("s", "b", "1")])
        self.assertEqual(len(matches), 3)
        self.assertEqual(sum(remaining.values()) + sum(due.values()), 0)

    def test_no_ambiguous_proposals(self):
        a = {"a": (200, "p"), "b": (200, "p")}
        b = {"c": (200, "p")}
        self.assertFalse(reconcile(a, b)[0])
        self.assertFalse(reconcile(b, a)[0])
        self.assertFalse(reconcile({"r": (1, "")}, {"o": (1, "")})[0])

    def test_bad_split(self):
        entries = {"x": (200, "p")}
        for splits in [[("x", "y", "1")], [("x", "x", "3")], [("x", "x", "1")] * 2]:
            self.assertRaises(ValueError, reconcile, entries, entries, splits)

    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "inputs", Path(d) / "report"
            sample(src)
            report(src, out)
            self.assertIn("B,R1,6.00,partial", (out / "candidates.csv").read_text())
            self.assertIn("R2,C,12.10,proposed", (out / "matches.csv").read_text())
            self.assertIn("receipt,R1", (out / "duplicates.csv").read_text())
            self.assertRaises(FileExistsError, report, src, out)

    def test_conflict_and_formula(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.csv"
            for content in ["a,10,\na,11,", "=cmd,1,"]:
                path.write_text("id,amount,phone\n" + content)
                self.assertRaises(ValueError, records, path)
