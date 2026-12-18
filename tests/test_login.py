import contextlib
import io
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    StaleElementReferenceException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement

from everydollar_api import EveryDollarAPI
from wait_helpers import DEFAULT_TIMEOUT_MS, WaitUntil


FIXTURES = Path(__file__).parent / "fixtures"
EMAIL_HTML = (FIXTURES / "login-email.html").read_text(encoding="utf-8")
PASSWORD_HTML = (FIXTURES / "login-password.html").read_text(encoding="utf-8")


class FakeElement(WebElement):
    def __init__(self, name, driver, *, displayed=True, enabled=True, on_click=None,
                 attributes=None):
        super().__init__(driver, name)
        self.name = name
        self.driver = driver
        self.displayed = displayed
        self.enabled = enabled
        self.on_click = on_click
        self.attributes = attributes or {}

    def is_displayed(self):
        if self.name == "modal-close" and self.driver.stage != "modal":
            return False
        return self.displayed

    def is_enabled(self):
        return self.enabled

    def get_attribute(self, name):
        return self.attributes.get(name)

    def clear(self):
        self.driver.events.append(("clear", self.name))

    def send_keys(self, value):
        self.driver.events.append(("send_keys", self.name, value))

    def click(self):
        self.driver._perform_click(self.name, self.on_click)


class StagedLoginDriver:
    """Small Selenium-compatible driver that exposes the login flow in stages."""

    EMAIL_PRIMARY_XPATH = (
        "//form[.//input[@id='username']]//button[@data-action-button-primary='true']"
    )
    PASSWORD_PRIMARY_XPATH = (
        "//form[.//input[@id='password']]//button[@data-action-button-primary='true']"
    )
    RECOVERY_BUDGET_XPATH = (
        "//*[self::a or self::button][normalize-space(.)='Go to Budget']"
    )
    TRANSACTIONS_TAB_CSS = "button[id$='-tab-transactions']"
    BUDGET_URL = "https://www.everydollar.com/app/budget"

    def __init__(
        self,
        *,
        modal=False,
        missing=(),
        hidden_password_decoy=False,
        delayed_password_polls=0,
        recovery=True,
        tab_selected=True,
        tab_available=True,
        disabled=(),
        tab_click_selects=True,
        modal_closes=True,
        recovery_navigates=True,
        legacy_panel_open=False,
        stale_once=(),
        intercept_once=(),
        intercept_persistent=(),
    ):
        self.stage = "start"
        self.events = []
        self.modal_enabled = modal
        self.missing = set(missing)
        self.hidden_password_decoy = hidden_password_decoy
        self.password_polls_before_ready = delayed_password_polls
        self.password_polls = 0
        self.recovery = recovery
        self.tab_selected = tab_selected
        self.tab_available = tab_available
        self.disabled = set(disabled)
        self.tab_click_selects = tab_click_selects
        self.modal_closes = modal_closes
        self.recovery_navigates = recovery_navigates
        self.legacy_panel_open = legacy_panel_open
        self.stale_once = set(stale_once)
        self.intercept_remaining = {name: 1 for name in intercept_once}
        self.intercept_persistent = set(intercept_persistent)
        self.click_attempts = {}
        self.title = "Ramsey Account - Sign In"
        self.email_html = EMAIL_HTML
        self.password_html = PASSWORD_HTML

    def get(self, url):
        self.events.append(("get", url))
        if url == EveryDollarAPI.LOGIN_URL:
            self.stage = "email"
        elif url == self.BUDGET_URL:
            self.budget_requests = getattr(self, "budget_requests", 0) + 1
            if self.recovery_navigates:
                self.stage = "budget"

    def close(self):
        pass

    def _perform_click(self, name, callback):
        attempts = self.click_attempts.get(name, 0) + 1
        self.click_attempts[name] = attempts
        self.events.append(("click", name))
        remaining = self.intercept_remaining.get(name, 0)
        if name in self.intercept_persistent or remaining:
            if remaining:
                self.intercept_remaining[name] = remaining - 1
            raise ElementClickInterceptedException(
                "simulated overlay intercept for " + name
            )
        if callback:
            callback()

    def _element(
        self, name, *, on_click=None, displayed=True, enabled=True, attributes=None
    ):
        return FakeElement(
            name,
            self,
            displayed=displayed,
            enabled=enabled,
            on_click=on_click,
            attributes=attributes,
        )

    def find_element(self, by, locator):
        stale_key = (by, locator)
        if stale_key in self.stale_once:
            self.stale_once.remove(stale_key)
            raise StaleElementReferenceException("transient stale fake element")
        if by == By.ID and locator == "username":
            if self.stage == "email" and "email" not in self.missing:
                return self._element("username", enabled="username" not in self.disabled)
        if by == By.ID and locator == "password":
            if self.stage == "password" and "password" not in self.missing:
                self.password_polls += 1
                if self.password_polls > self.password_polls_before_ready:
                    return self._element("password", enabled="password" not in self.disabled)
            if self.stage in ("email", "password") and self.hidden_password_decoy:
                return self._element("hidden-password-decoy", displayed=False, enabled=False)
        if by == By.XPATH and locator == self.EMAIL_PRIMARY_XPATH:
            if self.stage == "email" and "email-submit" not in self.missing:
                return self._element(
                    "email-continue",
                    on_click=self._submit_email,
                    enabled="email-submit" not in self.disabled,
                )
        if by == By.XPATH and locator == self.PASSWORD_PRIMARY_XPATH:
            if self.stage == "password" and "password-submit" not in self.missing:
                return self._element(
                    "password-sign-in",
                    on_click=self._submit_password,
                    enabled="password-submit" not in self.disabled,
                )
        if by == By.ID and locator == "Modal_close":
            if self.stage == "modal":
                element = self._element(
                    "modal-close",
                    on_click=self._close_modal if self.modal_closes else None,
                )
                if self.modal_closes:
                    element.on_click = lambda: (
                        self._close_modal(), setattr(element, "displayed", False)
                    )
                return element
        if by == By.XPATH and locator == self.RECOVERY_BUDGET_XPATH:
            if self.stage == "recovery":
                element = self._element(
                    "go-to-budget",
                    on_click=lambda: (_ for _ in ()).throw(
                        ElementClickInterceptedException(
                            "Go to Budget is a navigation control"
                        )
                    ),
                )
                return element
        if by == By.CSS_SELECTOR and locator == self.TRANSACTIONS_TAB_CSS:
            if self.tab_available and self.stage in ("authenticated", "budget", "transactions"):
                return self._element(
                    "transactions-tab",
                    on_click=self._select_transactions_tab,
                    attributes={"aria-selected": "true" if self.tab_selected else "false"},
                )
        if by == By.XPATH and locator == EveryDollarAPI.ADD_TRANSACTION_MENU_BTN_XPATH:
            if self.stage == "authenticated" and "transactions-menu" not in self.missing:
                return self._element("transactions-menu", on_click=self._open_transactions)
        if by == By.XPATH and locator == EveryDollarAPI.ADD_TRANSACTION_BTN_XPATH:
            if (
                self.stage in ("transactions", "budget")
                or (self.stage == "authenticated" and self.legacy_panel_open)
            ) and "add-transaction" not in self.missing:
                return self._element("add-transaction")
        raise NoSuchElementException(f"No element for {by}={locator}")

    def find_elements(self, by, locator):
        try:
            return [self.find_element(by, locator)]
        except NoSuchElementException:
            return []

    def _submit_email(self):
        self.stage = "password"

    def _submit_password(self):
        if "authenticated" in self.missing:
            self.stage = "not-authenticated"
        elif self.recovery:
            self.stage = "modal" if self.modal_enabled else "recovery"
        else:
            self.stage = "modal" if self.modal_enabled else "authenticated"

    def _close_modal(self):
        self.stage = "recovery" if self.recovery else "authenticated"

    def _select_transactions_tab(self):
        if self.tab_click_selects:
            self.tab_selected = True

    def _open_transactions(self):
        self.stage = "transactions"


class ModernLoginTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch(
            "everydollar_api.WebDriverWait",
            lambda driver, timeout, **kwargs: WaitUntil(
                driver, timeout_ms=timeout * 1000, **kwargs
            ),
        ))

    def make_api(self, driver, *, timeout_ms=DEFAULT_TIMEOUT_MS):
        api = EveryDollarAPI.__new__(EveryDollarAPI)
        api.driver = driver
        api.timeout = timeout_ms / 1000
        return api

    def run_login(self, driver, username="user", password="secret"):
        return self.make_api(driver).login(username, password)

    def test_login_submits_email_then_password_and_waits_for_transaction_panel(self):
        driver = StagedLoginDriver(hidden_password_decoy=True, delayed_password_polls=2)
        api = self.make_api(driver)
        username = "example@example.invalid"
        password = "fixture-secret-password"
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            api.login(username, password)

        self.assertEqual(driver.stage, "budget")
        self.assertEqual(
            [event[1] for event in driver.events if event[0] == "click"],
            ["email-continue", "password-sign-in"],
        )
        self.assertEqual(
            [event[1] for event in driver.events if event[0] == "get"],
            [EveryDollarAPI.LOGIN_URL, driver.BUDGET_URL],
        )
        self.assertEqual(
            [event[1:] for event in driver.events if event[0] == "send_keys"],
            [("username", username), ("password", password)],
        )
        email_click = driver.events.index(("click", "email-continue"))
        password_typing = driver.events.index(("send_keys", "password", password))
        password_click = driver.events.index(("click", "password-sign-in"))
        self.assertLess(email_click, password_typing)
        self.assertLess(password_typing, password_click)
        self.assertNotIn(username, output.getvalue())
        self.assertNotIn(password, output.getvalue())

    def test_login_dismisses_optional_modal_then_recovers_to_budget(self):
        driver = StagedLoginDriver(modal=True)
        self.run_login(driver)

        clicks = [event[1] for event in driver.events if event[0] == "click"]
        self.assertEqual(clicks, ["email-continue", "password-sign-in", "modal-close"])
        self.assertEqual(driver.budget_requests, 1)

    def test_login_uses_legacy_menu_path_without_opening_add_transaction_form(self):
        driver = StagedLoginDriver(recovery=False, tab_available=False)
        self.run_login(driver)

        self.assertEqual(driver.stage, "transactions")
        self.assertIn(("click", "transactions-menu"), driver.events)
        self.assertNotIn(("click", "add-transaction"), driver.events)

    def test_login_leaves_an_already_open_legacy_transactions_panel_untouched(self):
        driver = StagedLoginDriver(
            recovery=False, tab_available=False, legacy_panel_open=True
        )
        self.run_login(driver)

        self.assertNotIn(("click", "transactions-menu"), driver.events)
        self.assertNotIn(("click", "add-transaction"), driver.events)

    def test_login_does_not_toggle_already_selected_transactions_tab(self):
        driver = StagedLoginDriver(recovery=True, tab_selected=True)
        self.run_login(driver)

        self.assertNotIn(("click", "transactions-tab"), driver.events)
        self.assertEqual(driver.budget_requests, 1)
        self.assertNotIn(("click", "add-transaction"), driver.events)

    def test_login_selects_transactions_tab_and_waits_until_selected(self):
        driver = StagedLoginDriver(recovery=True, tab_selected=False)
        self.run_login(driver)

        self.assertIn(("click", "transactions-tab"), driver.events)
        self.assertTrue(driver.tab_selected)
        self.assertNotIn(("click", "add-transaction"), driver.events)

    def test_login_times_out_if_transactions_tab_stays_unselected_after_click(self):
        driver = StagedLoginDriver(recovery=True, tab_selected=False, tab_click_selects=False)
        output = io.StringIO()

        with contextlib.redirect_stdout(output), self.assertRaises(TimeoutError) as caught:
            self.run_login(driver)

        self.assertIn("transactions tab", str(caught.exception).lower())
        self.assertEqual(
            [event for event in driver.events if event == ("click", "transactions-tab")],
            [("click", "transactions-tab")],
        )
        self.assertNotIn("Successfully logged in", output.getvalue())

    def test_login_waits_through_a_transient_stale_email_field(self):
        driver = StagedLoginDriver(stale_once=((By.ID, "username"),))

        self.run_login(driver)

        self.assertIn(("send_keys", "username", "user"), driver.events)
        self.assertIn(("send_keys", "password", "secret"), driver.events)

    def test_login_tolerates_slow_poll_scheduling(self):
        driver = StagedLoginDriver(
            delayed_password_polls=2, intercept_once=("email-continue",)
        )
        sleep = time.sleep
        with patch(
            "selenium.webdriver.support.wait.time.sleep",
            side_effect=lambda interval: sleep(max(interval, 0.02)),
        ):
            self.run_login(driver)

        self.assertEqual(driver.stage, "budget")
        self.assertEqual(driver.click_attempts["email-continue"], 2)

    def test_login_times_out_if_optional_dialog_does_not_close(self):
        driver = StagedLoginDriver(modal=True, modal_closes=False)
        output = io.StringIO()

        with contextlib.redirect_stdout(output), self.assertRaises(TimeoutError) as caught:
            self.run_login(driver)

        self.assertIn("dialog", str(caught.exception).lower())
        self.assertNotIn("Successfully logged in", output.getvalue())
        self.assertNotIn(("click", "go-to-budget"), driver.events)

    def test_login_times_out_if_budget_route_still_shows_recovery(self):
        driver = StagedLoginDriver(recovery=True, recovery_navigates=False)
        output = io.StringIO()

        with contextlib.redirect_stdout(output), self.assertRaises(TimeoutError) as caught:
            self.run_login(driver)

        self.assertIn("authenticated", str(caught.exception).lower())
        self.assertNotIn("Successfully logged in", output.getvalue())
        self.assertNotIn(("click", "transactions-tab"), driver.events)
        self.assertEqual(driver.budget_requests, 1)

    def test_login_does_not_request_budget_before_authentication(self):
        driver = StagedLoginDriver(missing=("authenticated",))
        output = io.StringIO()

        with contextlib.redirect_stdout(output), self.assertRaises(TimeoutError):
            self.run_login(driver)

        self.assertEqual(
            [event[1] for event in driver.events if event[0] == "get"],
            [EveryDollarAPI.LOGIN_URL],
        )
        self.assertNotIn("Successfully logged in", output.getvalue())

    def test_authenticated_tab_flow_does_not_request_budget(self):
        driver = StagedLoginDriver(recovery=False, tab_available=True)

        self.run_login(driver)

        self.assertEqual(
            [event[1] for event in driver.events if event[0] == "get"],
            [EveryDollarAPI.LOGIN_URL],
        )

    def test_login_retries_clicks_intercepted_once_by_an_overlay(self):
        scenarios = (
            ("email-continue", {}),
            ("password-sign-in", {}),
            ("modal-close", {"modal": True}),
            (
                "transactions-tab",
                {"recovery": False, "tab_selected": False},
            ),
            (
                "transactions-menu",
                {"recovery": False, "tab_available": False},
            ),
        )
        for click_name, options in scenarios:
            with self.subTest(click_name=click_name):
                driver = StagedLoginDriver(
                    intercept_once=(click_name,), **options
                )
                output = io.StringIO()

                with contextlib.redirect_stdout(output):
                    self.run_login(driver)

                self.assertEqual(driver.click_attempts[click_name], 2)
                self.assertIn(("get", EveryDollarAPI.LOGIN_URL), driver.events)
                self.assertIn("Successfully logged in", output.getvalue())

    def test_persistently_intercepted_login_clicks_timeout_with_step_context(self):
        scenarios = (
            ("email-continue", "email", {}),
            ("password-sign-in", "password", {}),
            ("modal-close", "dialog", {"modal": True}),
            (
                "transactions-tab",
                "transactions tab",
                {"recovery": False, "tab_selected": False},
            ),
            (
                "transactions-menu",
                "menu",
                {"recovery": False, "tab_available": False},
            ),
        )
        for click_name, expected_step, options in scenarios:
            with self.subTest(click_name=click_name):
                driver = StagedLoginDriver(
                    intercept_persistent=(click_name,), **options
                )
                output = io.StringIO()
                with contextlib.redirect_stdout(output), self.assertRaises(
                    TimeoutError
                ) as caught:
                    self.run_login(driver)

                self.assertIn(expected_step, str(caught.exception).lower())
                self.assertNotIn("Successfully logged in", output.getvalue())
                self.assertGreater(driver.click_attempts[click_name], 0)
                self.assertEqual(
                    [event[1] for event in driver.events if event[0] == "get"],
                    [EveryDollarAPI.LOGIN_URL],
                )

    def test_disabled_credentials_and_primary_buttons_are_never_used(self):
        scenarios = (
            ("username", "email", "send_keys", "username"),
            ("email-submit", "email", "click", "email-continue"),
            ("password", "password", "send_keys", "password"),
            ("password-submit", "password", "click", "password-sign-in"),
        )
        for disabled, stage, event_type, control in scenarios:
            with self.subTest(disabled=disabled):
                driver = StagedLoginDriver(disabled=(disabled,))
                output = io.StringIO()
                with contextlib.redirect_stdout(output), self.assertRaises(
                    TimeoutError
                ):
                    self.run_login(driver)

                self.assertNotIn(
                    (event_type, control),
                    [(event[0], event[1]) for event in driver.events],
                )
                if stage == "email":
                    self.assertNotIn("password-sign-in", [event[1] for event in driver.events if event[0] == "click"])
                self.assertNotIn("Successfully logged in", output.getvalue())

    def test_login_fails_without_email_control(self):
        self.assert_login_timeout(missing=("email",), expected_step="email")

    def test_login_fails_without_email_submit_control(self):
        self.assert_login_timeout(missing=("email-submit",), expected_step="email")

    def test_login_fails_without_usable_password_control(self):
        self.assert_login_timeout(
            missing=("password",), hidden_password_decoy=True, expected_step="password"
        )

    def test_login_fails_without_password_submit_control(self):
        self.assert_login_timeout(missing=("password-submit",), expected_step="password")

    def test_login_does_not_report_success_without_authenticated_menu(self):
        self.assert_login_timeout(
            missing=("authenticated",), expected_step="authenticated"
        )

    def test_login_fails_when_add_transaction_panel_is_missing(self):
        self.assert_login_timeout(
            missing=("add-transaction",),
            expected_step="add",
            recovery=False,
            tab_available=False,
        )

    def assert_login_timeout(
        self, *, missing, expected_step, hidden_password_decoy=False,
        recovery=True, tab_available=True,
    ):
        driver = StagedLoginDriver(
            missing=missing,
            hidden_password_decoy=hidden_password_decoy,
            recovery=recovery,
            tab_available=tab_available,
        )
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(TimeoutError) as caught:
            self.run_login(driver, "private-user", "private-password")

        self.assertIn(expected_step, str(caught.exception).lower())
        self.assertNotIn("private-user", str(caught.exception))
        self.assertNotIn("private-password", str(caught.exception))
        self.assertNotIn("private-user", output.getvalue())
        self.assertNotIn("private-password", output.getvalue())
        self.assertNotIn("Successfully logged in", output.getvalue())


if __name__ == "__main__":
    unittest.main()
