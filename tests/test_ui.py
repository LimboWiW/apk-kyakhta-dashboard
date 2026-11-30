"""Сквозные (E2E) тесты интерфейса в Chromium через Playwright.
Запуск: python -m http.server 8765 (в корне)  и  DASH_URL=http://localhost:8765/ python -m unittest tests.test_ui"""
import os, unittest

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

URL = os.environ.get("DASH_URL", "http://localhost:8765/")


@unittest.skipIf(sync_playwright is None, "playwright не установлен")
class UITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 1366, "height": 900}, accept_downloads=True)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.goto(URL)
        self.page.wait_for_selector(".kpi")

    def tearDown(self):
        self.page.close()

    def test_kpi_cards(self):
        self.assertEqual(self.page.locator(".kpi").count(), 8)
        self.assertIn("7613", self.page.locator(".kpi").first.inner_text().replace("\xa0", ""))

    def test_navigation_all_sections(self):
        for s in ["crops", "livestock", "economy", "plan", "map", "data", "overview"]:
            self.page.click(f"nav button[data-s={s}]")
            self.assertTrue(self.page.locator(f"section#{s}").is_visible())
        self.assertEqual(self.errors, [])

    def test_charts_rendered(self):
        self.page.click("nav button[data-s=crops]")
        self.page.wait_for_timeout(500)
        self.assertEqual(self.page.locator("section#crops canvas").count(), 4)

    def test_search_filter(self):
        self.page.click("nav button[data-s=data]")
        self.page.fill("#q", "КРС")
        rows = self.page.locator("#tbl tr")
        self.assertEqual(rows.count(), 2)  # заголовок + 1 строка

    def test_group_filter(self):
        self.page.click("nav button[data-s=data]")
        self.page.select_option("#grp", "Кадры")
        self.assertEqual(self.page.locator("#tbl tr").count(), 4)

    def test_csv_export(self):
        self.page.click("nav button[data-s=data]")
        with self.page.expect_download() as d:
            self.page.click("#csv")
        path = d.value.path()
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
        self.assertTrue(text.startswith("Раздел;Показатель"))
        self.assertGreater(len(text.splitlines()), 30)

    def test_mobile_layout(self):
        self.page.set_viewport_size({"width": 390, "height": 800})
        self.page.reload()
        self.page.wait_for_selector(".kpi")
        width = self.page.evaluate("document.documentElement.scrollWidth")
        self.assertLessEqual(width, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
