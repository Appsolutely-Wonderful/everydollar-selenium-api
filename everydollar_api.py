"""
Functions for interacting with the EveryDollar website

pre-requisites:
install geckodriver https://github.com/mozilla/geckodriver/releases
pip install selenium

Credits: This is possible thanks to the developers of selenium and selenium-python
"""
from __future__ import annotations
from selenium import webdriver
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.common.exceptions import ElementClickInterceptedException, StaleElementReferenceException
from time import monotonic
from datetime import datetime


class EveryDollarAPI:
    """
    Provides an interface for the everydollar website
    """
    LOGIN_URL = "https://www.everydollar.com/app/sign-in"
    BUDGET_URL = "https://www.everydollar.com/app/budget"
    USER_ID_FIELD_ID = "username"
    PASSWORD_FIELD_ID = "password"
    EMAIL_SUBMIT_BTN_XPATH = "//form[.//input[@id='username']]//button[@data-action-button-primary='true']"
    PASSWORD_SUBMIT_BTN_XPATH = "//form[.//input[@id='password']]//button[@data-action-button-primary='true']"
    LOGIN_BTN_XPATH = PASSWORD_SUBMIT_BTN_XPATH
    RECOVERY_BUDGET_XPATH = "//*[self::a or self::button][normalize-space(.)='Go to Budget']"
    TRANSACTIONS_TAB_CSS = "button[id$='-tab-transactions']"
    EXPECTED_TITLE_CONTENTS = "Ramsey Account - Sign In"
    ADD_TRANSACTION_MENU_BTN_XPATH = "//button[@data-testid='OperationsPanelTriggerTransactions']"
    ADD_TRANSACTION_BTN_CLASS = "AddTransactionLink-module__AddTransactionLink--f_qUlBKnZh35SSsz"
    ADD_TRANSACTION_BTN_XPATH = "//a[@title='Add Transaction']"
    ADD_NEW_BTN_ID = "TransactionDrawer_addNew"
    AMOUNT_INPUT_CLASS = "TransactionForm-amountInput"
    DATE_INPUT_XPATH = "//input[@name='date']"
    MERCHANT_INPUT_XPATH = "//input[@name='merchant']"
    SELECTOR_TYPE_EXPENSE = "//label[.='Expense']"
    SELECTOR_TYPE_INCOME = "//label[.='Income']"
    TRANSACTION_SUBMIT_BTN_ID = "TransactionModal_submit"
    timeout = 30 # seconds
    def __init__(self, headless, *, browser="firefox", browser_binary=None):
        """
        Initializes the selenium driver
        """
        self.driver = None
        if browser == "firefox":
            opts = Options()
            driver_class = webdriver.Firefox
        elif browser == "chromium":
            opts = webdriver.ChromeOptions()
            driver_class = webdriver.Chrome
        else:
            raise ValueError("browser must be 'firefox' or 'chromium'")
        if headless:
            opts.add_argument("--headless")
        if browser_binary is not None:
            opts.binary_location = browser_binary
        self.driver = driver_class(options=opts)

    def close(self):
        """
        Close selenium driver
        """
        self.driver.close()

    def _wait_for_load(self, by, val):
        """
        Waits for the given xpath element to be loaded
        """
        element_present = EC.presence_of_element_located((by, val))
        try:
            self._wait_for(element_present)
        except TimeoutException:
            print("Timed out waiting for page to load")
            raise TimeoutError

    def _wait_for_clickable(self, by, val):
        """
        Waits for the given xpath element to be clickable
        """
        try:
            self._wait_for(EC.element_to_be_clickable((by, val)))
        except TimeoutException:
            print("Timed out waiting for an element to be clickable")
            raise TimeoutError

    def _wait_for(self, test):
        WebDriverWait(self.driver, self.timeout).until(test)

    def __del__(self):
        """
        Close selenium driver when object is destroyed
        """
        if self.driver is not None:
            self.driver.close()

    def _wait_for_login(self, condition, step, timeout=None):
        if timeout is not None and timeout <= 0:
            raise TimeoutError("Login timed out while " + step)
        try:
            return WebDriverWait(
                self.driver,
                self.timeout if timeout is None else max(0, timeout),
                ignored_exceptions=(StaleElementReferenceException,),
            ).until(condition)
        except TimeoutException as exc:
            raise TimeoutError("Login timed out while " + step) from exc

    def _click_for_login(self, locator, step, timeout=None):
        def click_when_ready(driver):
            element = EC.element_to_be_clickable(locator)(driver)
            if not element:
                return False
            try:
                element.click()
            except ElementClickInterceptedException:
                return False
            return True

        self._wait_for_login(click_when_ready, step, timeout)

    def login(self, username, password):
        """Sign in through the email and password screens, then open transactions."""
        self.driver.get(self.LOGIN_URL)
        for field_id, value, submit_xpath, step in (
            (self.USER_ID_FIELD_ID, username, self.EMAIL_SUBMIT_BTN_XPATH, "email"),
            (self.PASSWORD_FIELD_ID, password, self.PASSWORD_SUBMIT_BTN_XPATH, "password"),
        ):
            field = self._wait_for_login(
                EC.element_to_be_clickable((By.ID, field_id)),
                "waiting for the " + step + " field",
            )
            field.clear()
            field.send_keys(value)
            self._click_for_login(
                (By.XPATH, submit_xpath), "clicking the " + step + " submit button"
            )

        budget_requested = False
        destinations = (
            ("dialog", (By.ID, "Modal_close")),
            ("recovery", (By.XPATH, self.RECOVERY_BUDGET_XPATH)),
            ("tab", (By.CSS_SELECTOR, self.TRANSACTIONS_TAB_CSS)),
            ("open", (By.XPATH, self.ADD_TRANSACTION_BTN_XPATH)),
            ("menu", (By.XPATH, self.ADD_TRANSACTION_MENU_BTN_XPATH)),
        )

        def ready_destination(driver):
            for name, locator in destinations:
                if name == "recovery" and budget_requested:
                    continue
                for element in driver.find_elements(*locator):
                    if element.is_displayed() and element.is_enabled():
                        return name, locator, element
            return False

        deadline = monotonic() + self.timeout
        while True:
            name, locator, element = self._wait_for_login(
                ready_destination, "waiting for authenticated EveryDollar controls",
                deadline - monotonic(),
            )
            if name == "recovery":
                budget_requested = True
                self.driver.get(self.BUDGET_URL)
                continue
            if name == "dialog":
                self._click_for_login(
                    locator, "closing the optional dialog", deadline - monotonic()
                )
                self._wait_for_login(
                    EC.invisibility_of_element(element),
                    "waiting for the " + name + " screen to close",
                    deadline - monotonic(),
                )
                continue
            if name == "tab":
                if element.get_attribute("aria-selected") != "true":
                    self._click_for_login(
                        locator, "selecting the transactions tab", deadline - monotonic()
                    )
                self._wait_for_login(
                    lambda driver: driver.find_element(
                        By.CSS_SELECTOR, self.TRANSACTIONS_TAB_CSS
                    ).get_attribute("aria-selected") == "true",
                    "waiting for the transactions tab to be selected",
                    deadline - monotonic(),
                )
            elif name == "menu":
                self._click_for_login(
                    locator, "opening the transactions menu", deadline - monotonic()
                )
                self._wait_for_login(
                    EC.element_to_be_clickable((By.XPATH, self.ADD_TRANSACTION_BTN_XPATH)),
                    "waiting for the add transaction control",
                    deadline - monotonic(),
                )
            break
        print("Successfully logged in")

    def _open_transaction_menu(self):
        target = By.XPATH, self.ADD_TRANSACTION_BTN_XPATH
        self._wait_for_load(*target)
        self._wait_for_clickable(*target)

        # clickable test isn't sufficient sometimes
        self._retry(lambda: self.driver.find_element(By.XPATH, self.ADD_TRANSACTION_BTN_XPATH).click())

        self._wait_for_load(By.XPATH, self.MERCHANT_INPUT_XPATH)

    def _retry(self, func: callable, attempts: int = 3, wait: int = 1):
        """
        Execute an arbitrary callable catching any exceptions and retrying up to attempts times.
        Each time an exception occurs if we haven't exceeded our attempts we sleep for the indicated
        period and try again.

        input:
            func - a callable that accepts no arguments
            attempts - optional number of attempts to make. Default 3, will never allow less than 2)
            wait - optional number of seconds to wait between attempts. Default 1, must be > 0
        """
        attempts = max(attempts, 2)       # If you only want to execute this one time why are you calling this?
        wait = wait if wait > 0 else 0.5  # Can explicitly be set to less than a half second but not below 0
        while True:
            try:
                attempts -= 1
                func()
                return
            except:
                if attempts < 1:
                    raise
                sleep(wait)

    def _transaction_type(self, type):
        """
        Selects the type of transaction (expense or income)

        input:
            type - string
        """
        if (str.lower(type) == 'expense'):
            self.driver.find_element(By.XPATH, self.SELECTOR_TYPE_EXPENSE).click()
        elif (str.lower(type) == 'income'):
            self.driver.find_element(By.XPATH, self.SELECTOR_TYPE_INCOME).click()
        else:
            print(f"Unexpected transaction type: {type}")

    def _enter_amount(self, amount):
        """
        Enters date into the form.

        input:
            amount - float
        """
        amt_str = str(amount)
        amount_field = self.driver.find_element(By.CLASS_NAME, self.AMOUNT_INPUT_CLASS)
        amount_field.send_keys(amt_str)

    def _enter_date(self, date):
        """
        Enters date into the form.

        input:
            date - datetime object
        """
        date_field = self.driver.find_element(By.XPATH, self.DATE_INPUT_XPATH)
        # Backspace enough to clear the current date
        date_field.send_keys(u'\ue003' * 10)
        # convert datetime to string
        date_str = date.strftime("%m/%d/%y")
        date_field.send_keys(date_str)

    def _enter_merchant(self, merchant):
        """
        Enters the merchant into the form.

        input:
            merchant - string
        """
        merch_input = self.driver.find_element(By.XPATH, self.MERCHANT_INPUT_XPATH)
        merch_input.send_keys(merchant)

    def _enter_note(self, note):
        """
        Enters the note into the form. Opens the options area to expose thie field if needed

        input:
            note - string
        """
        self._open_more_options()
        note_field = self.driver.find_element(By.XPATH, "//*[@name='note']")
        note_field.send_keys(note)

    def _open_more_options(self):
        """
        Opens the more options section if it is not already open
        """
        more_button = self.driver.find_element(By.XPATH, "//*[@id='TransactionModal_moreOptions']")
        more_button.click()

    def _submit_transaction(self):
        """
        Submits the add new transaction form
        """
        submit_btn = self.driver.find_element(By.ID, self.TRANSACTION_SUBMIT_BTN_ID)
        submit_btn.click()

    def add_transaction(self, date: datetime , merchant: str, amount: float, type: str = 'expense', note: str|None = None):
        self._open_transaction_menu()
        self._transaction_type(type)
        self._enter_amount(amount)
        self._enter_date(date)
        self._enter_merchant(merchant)
        self._enter_note(note)
        self._submit_transaction()
