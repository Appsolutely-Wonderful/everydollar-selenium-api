import unittest
from unittest.mock import patch

from selenium.webdriver import ChromeOptions
from selenium.webdriver.firefox.options import Options as FirefoxOptions

from everydollar_api import EveryDollarAPI


class FirefoxConstructorBaselineTests(unittest.TestCase):
    def assert_firefox_constructor(self, call, headless):
        with patch("everydollar_api.webdriver.Firefox") as firefox, patch(
            "everydollar_api.webdriver.Chrome"
        ) as chrome:
            api = call()

            firefox.assert_called_once()
            chrome.assert_not_called()
            options = firefox.call_args.kwargs["options"]
            self.assertIsInstance(options, FirefoxOptions)
            self.assertEqual(options.arguments, ["--headless"] if headless else [])
            self.assertNotIn(
                "binary", options.to_capabilities().get("moz:firefoxOptions", {})
            )
            self.assertIs(api.driver, firefox.return_value)

    def test_positional_headless_true_uses_firefox_with_headless_option(self):
        self.assert_firefox_constructor(lambda: EveryDollarAPI(True), headless=True)

    def test_positional_headless_false_uses_firefox_without_headless_option(self):
        self.assert_firefox_constructor(lambda: EveryDollarAPI(False), headless=False)

    def test_keyword_headless_true_uses_firefox_with_headless_option(self):
        self.assert_firefox_constructor(
            lambda: EveryDollarAPI(headless=True), headless=True
        )

    def test_keyword_headless_false_uses_firefox_without_headless_option(self):
        self.assert_firefox_constructor(
            lambda: EveryDollarAPI(headless=False), headless=False
        )


class BrowserSelectionTests(unittest.TestCase):
    def test_explicit_browsers_support_both_headless_modes_and_custom_binary(self):
        for browser in ("firefox", "chromium"):
            for headless in (False, True):
                for binary in (None, "C:/Program Files/Browser/browser.exe"):
                    with self.subTest(browser=browser, headless=headless, binary=binary), \
                            patch("everydollar_api.webdriver.Firefox") as firefox, \
                            patch("everydollar_api.webdriver.Chrome") as chrome:
                        api = EveryDollarAPI(
                            headless, browser=browser, browser_binary=binary
                        )
                        selected, unused = (
                            (firefox, chrome) if browser == "firefox"
                            else (chrome, firefox)
                        )
                        selected.assert_called_once()
                        unused.assert_not_called()
                        options = selected.call_args.kwargs["options"]
                        self.assertEqual(
                            options.arguments, ["--headless"] if headless else []
                        )
                        if browser == "firefox" and binary is not None:
                            # Selenium 4.7.2 opens a log even with a mocked driver.
                            self.addCleanup(options.binary._log_file.close)
                        self.assertIs(api.driver, selected.return_value)
                        if browser == "firefox":
                            self.assertIsInstance(options, FirefoxOptions)
                            capabilities = options.to_capabilities().get(
                                "moz:firefoxOptions", {}
                            )
                        else:
                            self.assertIsInstance(options, ChromeOptions)
                            capabilities = options.to_capabilities()["goog:chromeOptions"]
                        self.assertEqual(capabilities.get("binary"), binary)

    def test_invalid_browser_does_not_start_a_driver(self):
        with patch("everydollar_api.webdriver.Firefox") as firefox, \
                patch("everydollar_api.webdriver.Chrome") as chrome:
            with self.assertRaisesRegex(ValueError, "firefox.*chromium"):
                EveryDollarAPI(True, browser="unsupported")
            firefox.assert_not_called()
            chrome.assert_not_called()

    def test_failed_driver_startup_preserves_original_error(self):
        for browser, target in (("firefox", "Firefox"), ("chromium", "Chrome")):
            with self.subTest(browser=browser), patch(
                "everydollar_api.webdriver." + target,
                side_effect=RuntimeError("driver unavailable"),
            ):
                with self.assertRaisesRegex(RuntimeError, "driver unavailable"):
                    EveryDollarAPI(True, browser=browser)


if __name__ == "__main__":
    unittest.main()
