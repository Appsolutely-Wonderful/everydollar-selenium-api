import unittest
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
