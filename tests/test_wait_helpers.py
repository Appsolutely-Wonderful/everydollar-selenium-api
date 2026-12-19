import unittest
from unittest.mock import Mock, patch

from selenium.common.exceptions import StaleElementReferenceException, TimeoutException

from wait_helpers import WaitUntil


class WaitUntilTests(unittest.TestCase):
    def test_default_and_custom_millisecond_deadlines(self):
        for options, deadline in (({}, 1), ({"timeout_ms": 250}, 0.25)):
            with self.subTest(options=options):
                wait = WaitUntil(Mock(), **options)
                condition = Mock(return_value=False)
                with patch(
                    "selenium.webdriver.support.wait.time.monotonic",
                    side_effect=[0, deadline / 2, deadline + 0.001],
                ), patch("selenium.webdriver.support.wait.time.sleep") as sleep:
                    with self.assertRaises(TimeoutException):
                        wait.until(condition)
                self.assertEqual(condition.call_count, 2)
                self.assertEqual(sleep.call_count, 2)
                sleep.assert_called_with(0.01)

    def test_until_returns_immediately_or_retries_ignored_conditions(self):
        driver = Mock()
        wait = WaitUntil(driver, ignored_exceptions=(StaleElementReferenceException,))
        result = object()
        condition = Mock(return_value=result)

        with patch("selenium.webdriver.support.wait.time.sleep") as sleep:
            self.assertIs(wait.until(condition), result)
        condition.assert_called_once_with(driver)
        sleep.assert_not_called()

        condition.reset_mock()
        condition.side_effect = [StaleElementReferenceException(), False, result]
        with patch("selenium.webdriver.support.wait.time.sleep") as sleep:
            self.assertIs(wait.until(condition), result)
        self.assertEqual(condition.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        sleep.assert_called_with(0.01)

    def test_until_raises_selenium_timeout_when_condition_stays_false(self):
        wait = WaitUntil(Mock(), timeout_ms=0)

        with patch("selenium.webdriver.support.wait.time.sleep"):
            with self.assertRaises(TimeoutException):
                wait.until(lambda driver: False)


if __name__ == "__main__":
    unittest.main()
