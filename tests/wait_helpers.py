"""Shared real Selenium waits with CI-safe unit-test defaults."""

from selenium.webdriver.support.wait import WebDriverWait


DEFAULT_TIMEOUT_MS = 1000


class WaitUntil(WebDriverWait):
    def __init__(self, driver, timeout_ms=DEFAULT_TIMEOUT_MS, **kwargs):
        super().__init__(driver, timeout_ms / 1000, poll_frequency=0.01, **kwargs)
