"""Модульные и интеграционные тесты ETL дашборда. Запуск: python -m unittest discover tests"""
import csv, io, json, sqlite3, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "etl"))
import build  # noqa: E402


class ETLTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.data = build.build(db=cls.tmp / "t.db", out=cls.tmp / "t.json")
        cls.conn = sqlite3.connect(cls.tmp / "t.db", isolation_level=None)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_all_rows_loaded(self):
        with open(build.SRC, encoding="utf-8") as f:
            n = sum(1 for _ in f) - 1
        facts = self.conn.execute("SELECT COUNT(*) FROM observation WHERE kind IN ('fact','plan') AND year IN (2025,2026)").fetchone()[0]
        self.assertGreaterEqual(facts, n)

    def test_previous_year_restored_from_percent(self):
        cattle = next(x for x in self.data["livestock"] if x["name"] == "КРС")
        self.assertAlmostEqual(cattle["v2024"], 31080 / 0.94, delta=0.1)
        self.assertEqual(cattle["pct"], 94)

    def test_grain_harvest_drop(self):
        grain = self.data["crops"][0]
        self.assertEqual(grain["harvest"], 23949)
        self.assertEqual(grain["harvest_pct"], 21.8)

    def test_drought_balance(self):
        d = self.data["drought"]
        self.assertLessEqual(d["lost_ha"] + d["harvested_ha"] + d["to_fodder_ha"], self.data["crops"][0]["area"])

    def test_employment_total(self):
        self.assertEqual(sum(x[1] for x in self.data["employment"]), 3935)

    def test_plan_2026(self):
        p = self.data["plan2026"]
        self.assertEqual(p["grain"], 4390)
        self.assertEqual(p["wheat"] + p["oats"] + p["barley"] + p["rye"], p["grain"])

    def test_foreign_keys_and_unique(self):
        conn = sqlite3.connect(self.tmp / "t.db", isolation_level=None)
        conn.execute("PRAGMA foreign_keys = ON")
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO observation(indicator_id, source_id, year, value, kind) VALUES (9999,1,2025,1,'fact')")
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO observation(indicator_id, source_id, year, value, kind) VALUES (1,1,2025,1,'fact')")
        conn.close()

    def test_check_constraints(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO observation(indicator_id, source_id, year, value, kind) VALUES (1,1,2027,-5,'fact')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO observation(indicator_id, source_id, year, value, kind) VALUES (1,1,2027,5,'guess')")

    def test_bad_section_rejected(self):
        bad = self.tmp / "bad.csv"
        bad.write_text("section;code;indicator;unit;year;value;pct_prev;plan_next\nfoo;x;X;ед.;2025;1;;\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            build.build(src=bad, db=self.tmp / "b.db", out=self.tmp / "b.json")

    def test_negative_value_rejected(self):
        bad = self.tmp / "neg.csv"
        bad.write_text("section;code;indicator;unit;year;value;pct_prev;plan_next\nlivestock;x;X;гол.;2025;-3;;\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            build.build(src=bad, db=self.tmp / "n.db", out=self.tmp / "n.json")

    def test_json_is_valid_for_frontend(self):
        d = json.loads((self.tmp / "t.json").read_text(encoding="utf-8"))
        for key in ("meta", "crops", "livestock", "production", "economy", "employment", "plan2026", "drought", "structure"):
            self.assertIn(key, d)


if __name__ == "__main__":
    unittest.main(verbosity=2)
