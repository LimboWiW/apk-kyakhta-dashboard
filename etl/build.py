"""ETL: исходный CSV (открытые данные администрации района) -> SQLite apk.db -> data.json для дашборда.
Запуск: python etl/build.py   (из корня репозитория)"""
import csv, json, sqlite3, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, DB, OUT = ROOT / "source/apk_kyakhta.csv", ROOT / "apk.db", ROOT / "data.json"

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE source (id INTEGER PRIMARY KEY, title TEXT NOT NULL, url TEXT NOT NULL, publisher TEXT NOT NULL, loaded_at TEXT NOT NULL);
CREATE TABLE section (code TEXT PRIMARY KEY, title TEXT NOT NULL);
CREATE TABLE indicator (id INTEGER PRIMARY KEY, section_code TEXT NOT NULL REFERENCES section(code) ON DELETE CASCADE,
    code TEXT NOT NULL, title TEXT NOT NULL, unit TEXT NOT NULL, UNIQUE(section_code, code));
CREATE TABLE observation (id INTEGER PRIMARY KEY, indicator_id INTEGER NOT NULL REFERENCES indicator(id) ON DELETE CASCADE,
    source_id INTEGER NOT NULL REFERENCES source(id), year INTEGER NOT NULL CHECK (year BETWEEN 2000 AND 2100),
    value REAL NOT NULL CHECK (value >= 0), kind TEXT NOT NULL CHECK (kind IN ('fact','calc','plan')),
    UNIQUE(indicator_id, year, kind));
CREATE INDEX ix_obs_year ON observation(year);
"""
SECTIONS = {"crops_area": "Посевные площади", "crops_harvest": "Валовой сбор", "crops_yield": "Урожайность",
            "drought": "Засуха", "livestock": "Поголовье", "production": "Продукция животноводства",
            "economy": "Экономика", "employment": "Занятость", "structure": "Субъекты АПК", "plan": "План"}

def num(s):
    s = (s or "").strip().replace(",", ".")
    return float(s) if s else None

def load(conn, rows, loaded_at):
    conn.executescript(SCHEMA)
    conn.execute("INSERT INTO source VALUES (1, ?, ?, ?, ?)", (
        "Информация АПК Кяхтинского района по итогам 2025 года", "https://admkht.gosuslugi.ru",
        "Администрация МО «Кяхтинский район»", loaded_at))
    conn.executemany("INSERT INTO section VALUES (?, ?)", SECTIONS.items())
    for r in rows:
        if r["section"] not in SECTIONS:
            raise ValueError(f"Неизвестный раздел: {r['section']}")
        v = num(r["value"])
        if v is None or v < 0:
            raise ValueError(f"Некорректное значение: {r}")
        cur = conn.execute("INSERT OR IGNORE INTO indicator(section_code, code, title, unit) VALUES (?,?,?,?)",
                           (r["section"], r["code"], r["indicator"], r["unit"]))
        iid = conn.execute("SELECT id FROM indicator WHERE section_code=? AND code=?", (r["section"], r["code"])).fetchone()[0]
        year = int(r["year"])
        conn.execute("INSERT INTO observation(indicator_id, source_id, year, value, kind) VALUES (?,1,?,?,?)",
                     (iid, year, v, "plan" if r["section"] == "plan" else "fact"))
        pct = num(r["pct_prev"])
        if pct:  # значение прошлого года восстанавливается по проценту к прошлому году
            conn.execute("INSERT INTO observation(indicator_id, source_id, year, value, kind) VALUES (?,1,?,?,'calc')",
                         (iid, year - 1, v / pct * 100))
        plan = num(r["plan_next"])
        if plan is not None:
            conn.execute("INSERT INTO observation(indicator_id, source_id, year, value, kind) VALUES (?,1,?,?,'plan')",
                         (iid, year + 1, plan))
    conn.commit()

def q(conn, section):
    sql = """SELECT i.code, i.title, i.unit,
        MAX(CASE WHEN o.year=2024 THEN o.value END), MAX(CASE WHEN o.year=2025 THEN o.value END),
        MAX(CASE WHEN o.year=2026 THEN o.value END)
        FROM indicator i LEFT JOIN observation o ON o.indicator_id=i.id
        WHERE i.section_code=? GROUP BY i.id ORDER BY i.id"""
    return conn.execute(sql, (section,)).fetchall()

def r1(x):
    return None if x is None else round(x, 1)

def pct(a, b):
    return round(b / a * 100, 1) if a else None

def export(conn):
    area = {r[0]: r for r in q(conn, "crops_area")}
    harv = {r[0]: r for r in q(conn, "crops_harvest")}
    yld = {r[0]: r for r in q(conn, "crops_yield")}
    crops = []
    for code, a in area.items():
        h = harv[code]
        c = {"name": a[1], "area": a[4], "area_pct": pct(a[3], a[4]), "harvest": h[4], "yield": yld[code][4], "area2024": r1(a[3])}
        if h[3]: c.update(harvest_pct=pct(h[3], h[4]), harvest2024=round(h[3]))
        if a[5] is not None: c["plan2026"] = a[5]
        crops.append(c)
    crops[0]["name"] = "Зерновые всего"
    simple = lambda s: [dict(name=r[1], unit=r[2], v2025=r[4], **({"v2024": r1(r[3]), "pct": pct(r[3], r[4])} if r[3] else {})) for r in q(conn, s)]
    dr = {r[0]: r[4] for r in q(conn, "drought")}
    pl = {r[0]: r[5] for r in q(conn, "plan")}
    src = conn.execute("SELECT title, url, publisher, loaded_at FROM source").fetchone()
    return {
        "meta": {"district": "МО «Кяхтинский район», Республика Бурятия", "source": f"{src[2]}: «{src[0]}»",
                 "source_url": src[1], "updated": src[3], "center": [50.355, 106.45]},
        "structure": [[r[1], r[4]] for r in q(conn, "structure")],
        "crops": crops,
        "drought": {"lost_ha": dr["lost"], "to_fodder_ha": dr["fodder"], "harvested_ha": dr["harvested"]},
        "livestock": simple("livestock"), "production": simple("production"), "economy": simple("economy"),
        "employment": [[r[1], r[4]] for r in q(conn, "employment")],
        "plan2026": {"grain": area["grain"][5], "wheat": area["wheat"][5], "oats": area["oats"][5], "barley": area["barley"][5],
                     "rye": pl["rye"], "potato": area["potato"][5], "veg": area["veg"][5], "hay": pl["hay"]},
    }

def build(src=SRC, db=DB, out=OUT, loaded_at="2026-12-01"):
    if Path(db).exists():
        Path(db).unlink()
    with open(src, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    conn = sqlite3.connect(db)
    try:
        load(conn, rows, loaded_at)
        data = export(conn)
    finally:
        conn.close()
    Path(out).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return data

if __name__ == "__main__":
    d = build()
    print("OK:", len(d["crops"]), "культур,", len(d["livestock"]), "видов скота ->", OUT.name, file=sys.stderr)
