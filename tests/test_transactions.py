import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from selenium.webdriver.common.by import By

from everydollar_api import EveryDollarAPI


class AddTransactionBaselineTests(unittest.TestCase):
    def setUp(self):
        self.api = EveryDollarAPI.__new__(EveryDollarAPI)
        self.api.driver = MagicMock()
        self.elements = {}

        def find_element(by, locator):
            return self.elements.setdefault((by, locator), MagicMock())

        self.api.driver.find_element.side_effect = find_element
        self.wait_patch = patch.object(self.api, "_wait_for_load")
        self.waits = self.wait_patch.start()
        self.addCleanup(self.wait_patch.stop)

    def test_add_expense_transaction_fills_form_and_submits(self):
        transaction_date = datetime(2026, 4, 5)

        self.api.add_transaction(transaction_date, "Electric Company", 42.18)

        self.elements[(By.XPATH, self.api.ADD_TRANSACTION_BTN_XPATH)].click.assert_called_once()
        self.elements[(By.XPATH, self.api.SELECTOR_TYPE_EXPENSE)].click.assert_called_once()
        self.assertNotIn((By.XPATH, self.api.SELECTOR_TYPE_INCOME), self.elements)
        self.elements[(By.CLASS_NAME, self.api.AMOUNT_INPUT_CLASS)].send_keys.assert_called_once_with("42.18")
        self.elements[(By.XPATH, self.api.DATE_INPUT_XPATH)].send_keys.assert_any_call("\ue003" * 10)
        self.elements[(By.XPATH, self.api.DATE_INPUT_XPATH)].send_keys.assert_any_call("04/05/26")
        self.elements[(By.XPATH, self.api.MERCHANT_INPUT_XPATH)].send_keys.assert_called_once_with("Electric Company")
        self.elements[(By.ID, self.api.TRANSACTION_SUBMIT_BTN_ID)].click.assert_called_once()
        self.waits.assert_any_call(By.XPATH, self.api.ADD_TRANSACTION_BTN_XPATH)
        self.waits.assert_any_call(By.XPATH, self.api.MERCHANT_INPUT_XPATH)

    def test_add_income_transaction_selects_income_type(self):
        self.api.add_transaction(datetime(2026, 4, 6), "Interest", 3.25, "income")

        self.elements[(By.XPATH, self.api.SELECTOR_TYPE_INCOME)].click.assert_called_once()
        self.assertNotIn((By.XPATH, self.api.SELECTOR_TYPE_EXPENSE), self.elements)
        self.elements[(By.CLASS_NAME, self.api.AMOUNT_INPUT_CLASS)].send_keys.assert_called_once_with("3.25")
        self.elements[(By.XPATH, self.api.DATE_INPUT_XPATH)].send_keys.assert_any_call("04/06/26")
        self.elements[(By.XPATH, self.api.MERCHANT_INPUT_XPATH)].send_keys.assert_called_once_with("Interest")
        self.elements[(By.ID, self.api.TRANSACTION_SUBMIT_BTN_ID)].click.assert_called_once()


if __name__ == "__main__":
    unittest.main()
