import io
import unittest
from unittest.mock import Mock, patch

from scripts import browser_smoke


class BrowserSmokeTests(unittest.TestCase):
    def setUp(self):
        self.driver = Mock()
        self.driver.title = "EveryDollar browser smoke"
        self.driver.capabilities = {"browserVersion": "159.0.0.0"}
        self.driver.service.path = "/driver/chromedriver"
        self.driver.find_element.return_value.text = "Browser and driver are working."
        self.api = Mock(driver=self.driver)
        self.driver_result = Mock(stdout="ChromeDriver 159.0.0.0", stderr="")

    def test_explicit_chromium_smoke_uses_local_page_and_quits(self):
        output = io.StringIO()
        with patch.object(browser_smoke, "EveryDollarAPI", return_value=self.api) as api, \
                patch.object(browser_smoke.subprocess, "run", return_value=self.driver_result):
            result = browser_smoke.main(["--browser", "chromium"], stdout=output)

        self.assertEqual(result, 0)
        api.assert_called_once_with(headless=True, browser="chromium")
        self.assertTrue(self.driver.get.call_args.args[0].startswith("data:text/html"))
        self.driver.quit.assert_called_once_with()
        self.assertIn("chromium 159.0.0.0", output.getvalue())
        self.assertIn("ChromeDriver 159.0.0.0", output.getvalue())
        self.assertIn("/driver/chromedriver", output.getvalue())

    def test_default_browser_is_headless_firefox(self):
        with patch.object(browser_smoke, "EveryDollarAPI", return_value=self.api) as api, \
                patch.object(browser_smoke.subprocess, "run", return_value=self.driver_result):
            result = browser_smoke.main([], stdout=io.StringIO())

        self.assertEqual(result, 0)
        api.assert_called_once_with(headless=True, browser="firefox")
        self.driver.quit.assert_called_once_with()

    def test_firefox_headed_option_is_forwarded_and_quits(self):
        output = io.StringIO()
        with patch.object(browser_smoke, "EveryDollarAPI", return_value=self.api) as api, \
                patch.object(browser_smoke.subprocess, "run", return_value=self.driver_result):
            result = browser_smoke.main(["--browser", "firefox", "--headed"], stdout=output)

        self.assertEqual(result, 0)
        api.assert_called_once_with(headless=False, browser="firefox")
        self.driver.quit.assert_called_once_with()
        self.assertIn("Browser smoke passed", output.getvalue())

    def test_constructor_failure_is_actionable_and_nonzero(self):
        errors = io.StringIO()
        with patch.object(
            browser_smoke, "EveryDollarAPI", side_effect=RuntimeError("manager download failed")
        ):
            result = browser_smoke.main([], stderr=errors)

        self.assertEqual(result, 1)
        self.assertIn("manager download failed", errors.getvalue())
        self.assertIn("Selenium Manager can reach", errors.getvalue())

    def test_local_page_failure_still_quits(self):
        self.driver.get.side_effect = RuntimeError("local page failed")
        errors = io.StringIO()
        with patch.object(browser_smoke, "EveryDollarAPI", return_value=self.api):
            result = browser_smoke.main([], stderr=errors)

        self.assertEqual(result, 1)
        self.driver.quit.assert_called_once_with()
        self.assertIn("local page failed", errors.getvalue())

    def test_wrong_local_page_text_fails_and_quits(self):
        self.driver.find_element.return_value.text = "Unexpected local page"
        errors = io.StringIO()
        output = io.StringIO()
        with patch.object(browser_smoke, "EveryDollarAPI", return_value=self.api):
            result = browser_smoke.main([], stdout=output, stderr=errors)

        self.assertEqual(result, 1)
        self.assertIn("local smoke page did not return", errors.getvalue())
        self.assertTrue(self.driver.quit.called)
        self.assertEqual(output.getvalue(), "")
        self.assertIsNone(self.api.driver)

    def test_quit_failure_is_reported_and_clears_api_driver(self):
        self.driver.quit.side_effect = RuntimeError("quit failed")
        errors = io.StringIO()
        output = io.StringIO()
        with patch.object(browser_smoke, "EveryDollarAPI", return_value=self.api), \
                patch.object(browser_smoke.subprocess, "run", return_value=self.driver_result):
            result = browser_smoke.main([], stdout=output, stderr=errors)

        self.assertEqual(result, 1)
        self.assertIn("quit failed", errors.getvalue())
        self.assertEqual(output.getvalue(), "")
        self.assertIsNone(self.api.driver)

    def test_navigation_and_quit_failures_are_both_reported(self):
        self.driver.get.side_effect = RuntimeError("page load failed")
        self.driver.quit.side_effect = RuntimeError("quit failed")
        errors = io.StringIO()
        with patch.object(browser_smoke, "EveryDollarAPI", return_value=self.api):
            result = browser_smoke.main([], stderr=errors)

        self.assertEqual(result, 1)
        self.assertIn("page load failed", errors.getvalue())
        self.assertIn("cleanup also failed", errors.getvalue())
        self.assertIn("quit failed", errors.getvalue())
        self.assertIsNone(self.api.driver)


if __name__ == "__main__":
    unittest.main()
