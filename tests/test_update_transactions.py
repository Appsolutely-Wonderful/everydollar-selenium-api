"""Synthetic save-contract tests; browser responses contain invented records only."""

from copy import deepcopy
from datetime import date, datetime
from decimal import Decimal, localcontext
from types import SimpleNamespace
import unittest
import warnings

from everydollar_api import (
    EveryDollarAPI,
    ManualTransaction,
    PendingTransaction,
    SyncedTransaction,
    TransactionConflictError,
    TransactionWriteError,
)
from _transaction_models import parse_transaction


def posted(identifier="one", **changes):
    row = {
        "id": identifier, "amount": -964, "date": "2026-12-17",
        "merchant": "Synthetic Cafe", "description": "Bank description",
        "bankAccountId": "account", "bankTransactionId": "bank-transaction",
        "financialAccountId": "financial-account", "allocations": [],
        "checkNumber": "0012", "note": "Original note", "deletedAt": None,
    }
    row.update(changes)
    return row


def allocation(identifier="allocation-one", **changes):
    row = {
        "id": identifier, "transactionId": "one", "budgetId": "budget",
        "budgetItemId": "item", "amount": -964, "date": "2026-12-17",
        "merchant": "Synthetic Cafe", "label": "Dining", "whole": True,
    }
    row.update(changes)
    return row


def pending(identifier="pending-one"):
    return {
        "id": identifier, "accountId": "account", "amount": -100,
        "merchant": "Pending Cafe", "description": "Pending description",
        "transactionDate": "2026-12-17T00:00:00Z",
    }


class FakeDriver:
    def __init__(self, respond):
        self.timeouts = SimpleNamespace(script=7)
        self.respond = respond
        self.timeout_calls = []
        self.fail_restore = False

    def set_script_timeout(self, timeout):
        self.timeout_calls.append(timeout)
        if timeout == 7 and self.fail_restore:
            raise RuntimeError("cleanup failure")

    def execute_async_script(self, script, path, *args):
        return self.respond(script, path, *args)


class UpdateTransactionsTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.get_results = []
        self.put_results = []
        self.api = EveryDollarAPI.__new__(EveryDollarAPI)
        self.api.driver = FakeDriver(self.respond)
        self.addCleanup(setattr, self.api, "driver", None)

    def item(self, **changes):
        return parse_transaction(posted(**changes))

    def respond(self, script, path, *args):
        self.assertEqual(args[-1], self.api.timeout * 1000)
        if len(args) == 1:
            self.requests.append(("GET", path))
            return deepcopy(self.get_results.pop(0))
        self.assertEqual(len(args), 2)
        self.requests.append(("PUT", path, deepcopy(args[0])))
        return deepcopy(self.put_results.pop(0))

    @staticmethod
    def ok(row):
        return {"kind": "ok", "data": row}

    def save(self, item, before=None, after=None, put=None):
        self.get_results = [self.ok(before or posted()), self.ok(after or before or posted())]
        self.put_results = [put or {"kind": "ok", "status": 204}]
        return self.api.update_transaction(item)

    def assert_no_requests(self, item, error):
        with self.assertRaises(error):
            self.api.update_transaction(item)
        self.assertEqual(self.requests, [])

    def test_identical_instance_is_a_network_free_noop(self):
        item = self.item()
        self.assertIs(self.api.update_transaction(item), item)
        self.assertEqual(self.requests, [])

    def test_library_snapshot_is_a_deep_copy_and_nested_edits_are_rejected_before_fetch(self):
        item = self.item(allocations=[allocation()])
        item.allocations[0].merchant = "caller change"
        self.assert_no_requests(item, ValueError)

    def test_ineligible_untracked_and_protected_changes_never_fetch(self):
        cases = []
        untracked = self.item()
        untracked._original = None
        cases.append((untracked, ValueError))
        deleted = self.item(deletedAt="2026-12-18")
        cases.append((deleted, ValueError))
        pending_item = parse_transaction(pending(), pending=True)
        cases.append((pending_item, ValueError))
        for field, value in (
            ("id", "different"), ("account_id", "other-account"),
            ("description", "changed description"), ("type", "income"),
        ):
            changed = self.item()
            setattr(changed, field, value)
            cases.append((changed, ValueError))
        for item, error in cases:
            with self.subTest(item=type(item).__name__):
                self.requests.clear()
                self.assert_no_requests(item, error)

    def test_nullable_text_noop_and_clear_rules(self):
        item = self.item(merchant=None, note=None, checkNumber=None)
        self.assertIs(self.api.update_transaction(item), item)
        self.assertEqual(self.requests, [])
        for field in ("merchant", "note", "check_number"):
            item = self.item()
            setattr(item, field, None)
            with self.subTest(field=field):
                self.requests.clear()
                self.assert_no_requests(item, TypeError)
        item = self.item()
        item.merchant = ""
        result = self.save(item, after=posted(merchant=None))
        self.assertIsInstance(result, SyncedTransaction)
        self.assertEqual(self.requests[1][2]["merchant"], "")

    def test_explicit_type_override_cannot_bypass_amount_sign(self):
        item = self.item()
        item.amount = Decimal("9.64")
        item.type = "expense"
        self.assert_no_requests(item, ValueError)

    def test_money_validation_is_exact_and_context_independent(self):
        invalid = (None, True, 2.0, Decimal("0"), Decimal("NaN"), Decimal("sNaN"),
                   Decimal("Infinity"), Decimal("1.001"), Decimal("90071992547409.92"))
        for amount in invalid:
            item = self.item()
            item.amount = amount
            with self.subTest(amount=repr(amount)):
                self.requests.clear()
                self.assert_no_requests(item, (TypeError, ValueError))
        item = self.item()
        with localcontext() as context:
            context.prec = 2
            item.amount = Decimal("-70.00")
            self.save(item, after=posted(amount=-7000))
        self.assertEqual(self.requests[1][2]["amount"], -7000)
        self.requests.clear()
        item = self.item(amount=9007199254740990)
        item.amount = Decimal("90071992547409.91")
        self.save(item, before=posted(amount=9007199254740990),
                  after=posted(amount=9007199254740991))
        self.assertEqual(self.requests[1][2]["amount"], 9007199254740991)

    def test_equal_integer_amount_is_invalid_and_historical_zero_can_be_corrected(self):
        wrong_type = self.item(amount=-100)
        wrong_type.amount = -1
        self.assert_no_requests(wrong_type, TypeError)
        item = self.item(amount=0)
        self.assertIs(self.api.update_transaction(item), item)
        item.amount = Decimal("-1.00")
        result = self.save(item, before=posted(amount=0), after=posted(amount=-100))
        self.assertEqual(result.amount, Decimal("-1.00"))
        self.assertEqual(self.requests[1][2]["amount"], -100)

    def test_date_and_text_boundaries_preserve_values(self):
        for value in (None, datetime(2027, 1, 1), "2027-01-01"):
            item = self.item()
            item.date = value
            with self.subTest(value=repr(value)):
                self.requests.clear()
                self.assert_no_requests(item, (TypeError, ValueError))
        item = self.item()
        item.date = date(2027, 1, 1)
        item.merchant = " " + "a" * 297 + "\U0001f600"  # exactly 300 UTF-16 units
        item.check_number = "0007"
        result = self.save(item, after=posted(date="2027-01-01", merchant=item.merchant,
                                               checkNumber="0007"))
        self.assertEqual((result.date, result.merchant, result.check_number),
                         (date(2027, 1, 1), item.merchant, "0007"))
        oversized = self.item()
        oversized.merchant = "a" * 299 + "\U0001f600"
        self.requests.clear()
        self.assert_no_requests(oversized, ValueError)

    def test_full_payload_overlays_only_edited_value_and_preserves_fresh_server_values(self):
        item = self.item()
        item.merchant = "Changed merchant"
        fresh = posted(note="Fresh note", checkNumber="0099", bankAccountId=None,
                       allocations=[allocation()])
        verified = deepcopy(fresh)
        verified["merchant"] = "Changed merchant"
        verified["allocations"] = [allocation(merchant="Changed merchant")]
        result = self.save(item, before=fresh, after=verified)
        self.assertEqual(self.requests, [
            ("GET", "/app/api/transactions/one"),
            ("PUT", "/app/api/transactions/one", {
                "amount": -964, "date": "2026-12-17", "merchant": "Changed merchant",
                "note": "Fresh note", "checkNumber": "0099",
                "allocations": [allocation()], "accountId": None,
            }),
            ("GET", "/app/api/transactions/one"),
        ])
        self.assertEqual((result.note, result.check_number, result.account_id),
                         ("Fresh note", "0099", None))
        self.assertEqual((result.account_name, result.institution_name), (None, None))

    def test_fresh_edited_field_conflict_has_no_put(self):
        item = self.item()
        item.note = "Caller note"
        self.get_results = [self.ok(posted(note="Other client note"))]
        with self.assertRaises(TransactionConflictError):
            self.api.update_transaction(item)
        self.assertEqual(self.requests, [("GET", "/app/api/transactions/one")])

    def test_fresh_deletion_and_new_allocation_restrictions_stop_before_put(self):
        item = self.item()
        item.merchant = "Changed"
        self.get_results = [self.ok(posted(deletedAt="2026-12-18"))]
        with self.assertRaises(ValueError):
            self.api.update_transaction(item)
        self.assertEqual(len(self.requests), 1)
        for field, value in (("amount", Decimal("-10.00")), ("date", date(2027, 1, 1))):
            item = self.item()
            setattr(item, field, value)
            self.requests.clear()
            self.get_results = [self.ok(posted(allocations=[allocation()]))]
            with self.subTest(field=field), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                with self.assertLogs("_transaction_updates", "WARNING"), \
                        self.assertRaises(NotImplementedError):
                    self.api.update_transaction(item)
            self.assertEqual(len(self.requests), 1)

    def test_sign_change_derives_returned_type_and_refreshes_a_new_baseline(self):
        item = self.item()
        item.amount = Decimal("9.64")
        result = self.save(item, after=posted(amount=964))
        self.assertIsInstance(result, SyncedTransaction)
        self.assertEqual((result.amount, result.type), (Decimal("9.64"), "income"))
        self.assertEqual(item._original, tuple(parse_transaction(posted())._original))
        self.assertIsNot(result, item)
        self.assertIs(self.api.update_transaction(result), result)

    def test_manual_save_returns_manual_subtype(self):
        item = parse_transaction(posted(bankTransactionId=None))
        item.note = "Updated"
        result = self.save(item, before=posted(bankTransactionId=None),
                           after=posted(bankTransactionId=None, note="Updated"))
        self.assertIsInstance(result, ManualTransaction)

    def test_allocation_verification_permits_new_ids_and_merchant_propagation_only(self):
        original = allocation()
        item = self.item(allocations=[original])
        item.merchant = "Parent changed"
        fresh = posted(allocations=[original])
        updated_allocation = allocation("regenerated", merchant="Parent changed")
        updated = posted(merchant="Parent changed", allocations=[updated_allocation])
        result = self.save(item, before=fresh, after=updated)
        self.assertEqual(result.allocations[0].id, "regenerated")
        self.assertEqual(result.allocations[0].merchant, "Parent changed")
        item = self.item(allocations=[original])
        item.note = "Only note"
        changed_financial = posted(note="Only note", allocations=[allocation(amount=-963)])
        self.get_results = [self.ok(posted(allocations=[original])), self.ok(changed_financial)]
        self.put_results = [{"kind": "ok", "status": 204}]
        with self.assertRaises(TransactionWriteError) as caught:
            self.api.update_transaction(item)
        self.assertEqual((caught.exception.outcome, caught.exception.stage), ("unverified", "verify"))

    def test_split_allocations_allow_new_ids_but_reject_assignment_financial_and_order_drift(self):
        original = [
            allocation("first", amount=-500, budgetItemId="item-one", whole=False),
            allocation("second", amount=-464, budgetItemId="item-two", whole=False),
        ]
        item = self.item(allocations=original)
        item.merchant = "Split parent"
        verified = posted(merchant="Split parent", allocations=[
            allocation("new-first", amount=-500, budgetItemId="item-one", whole=False,
                       merchant="Split parent"),
            allocation("new-second", amount=-464, budgetItemId="item-two", whole=False,
                       merchant="Split parent"),
        ])
        result = self.save(item, before=posted(allocations=original), after=verified)
        self.assertEqual([part.id for part in result.allocations], ["new-first", "new-second"])
        for mutation in ("count", "order", "budget", "date", "amount"):
            item = self.item(allocations=original)
            item.note = "Changed note"
            changed = posted(note="Changed note", allocations=[
                allocation("regenerated-first", amount=-500, budgetItemId="item-one", whole=False),
                allocation("regenerated-second", amount=-464, budgetItemId="item-two", whole=False),
            ])
            if mutation == "count":
                changed["allocations"] = changed["allocations"][:1]
            elif mutation == "order":
                changed["allocations"].reverse()
            elif mutation == "budget":
                changed["allocations"][0]["budgetId"] = "different-budget"
            elif mutation == "date":
                changed["allocations"][0]["date"] = "2026-12-18"
            else:
                changed["allocations"][0]["amount"] = -499
            self.requests.clear()
            self.get_results = [self.ok(posted(allocations=original)), self.ok(changed)]
            self.put_results = [{"kind": "ok", "status": 204}]
            with self.subTest(mutation=mutation), self.assertRaises(TransactionWriteError) as caught:
                self.api.update_transaction(item)
            self.assertEqual((caught.exception.outcome, caught.exception.stage), ("unverified", "verify"))

    def test_write_outcomes_are_safe_and_never_retry(self):
        cases = [
            ({"kind": "http", "status": 422, "sent": True}, "rejected", "put", 422),
            ({"kind": "http", "status": 408, "sent": True}, "unknown", "put", 408),
            ({"kind": "http", "status": 503, "sent": True}, "unknown", "put", 503),
            ({"kind": "timeout", "sent": True}, "unknown", "put", None),
            ({"kind": "network", "sent": True}, "unknown", "put", None),
            ({"kind": "ok", "status": 202}, "unknown", "put", 202),
        ]
        for reply, outcome, stage, status in cases:
            item = self.item()
            item.note = "Changed"
            self.requests.clear()
            self.get_results = [self.ok(posted())]
            self.put_results = [reply]
            with self.subTest(reply=reply), self.assertRaises(TransactionWriteError) as caught:
                self.api.update_transaction(item)
            error = caught.exception
            self.assertEqual((error.outcome, error.stage, error.status), (outcome, stage, status))
            self.assertEqual(sum(request[0] == "PUT" for request in self.requests), 1)
            self.assertNotIn("one", str(error))

    def test_prewrite_and_verification_failures_do_not_expose_record_values(self):
        item = self.item()
        item.note = "Changed"
        self.get_results = [{"kind": "session", "sent": False}]
        with self.assertRaises(PermissionError) as caught:
            self.api.update_transaction(item)
        self.assertEqual(self.requests, [("GET", "/app/api/transactions/one")])
        self.assertNotIn("Synthetic", str(caught.exception))
        for verification in ({"kind": "network", "sent": True}, self.ok({})):
            self.requests.clear()
            self.get_results = [self.ok(posted()), verification]
            self.put_results = [{"kind": "ok", "status": 204}]
            with self.subTest(verification=verification), self.assertRaises(TransactionWriteError) as caught:
                self.api.update_transaction(item)
            self.assertEqual((caught.exception.outcome, caught.exception.stage), ("unverified", "verify"))
            self.assertEqual(sum(request[0] == "PUT" for request in self.requests), 1)

    def test_invalid_timeout_and_malformed_unicode_fail_before_browser_work(self):
        item = self.item()
        item.note = "Changed"
        self.api.timeout = 0
        self.assert_no_requests(item, ValueError)
        self.api.timeout = EveryDollarAPI.timeout
        item = self.item()
        item.merchant = "\ud800"
        self.assert_no_requests(item, ValueError)

    def test_cleanup_failure_reports_applied_without_replacing_a_known_put_failure(self):
        item = self.item()
        item.note = "Changed"
        self.api.driver.fail_restore = True
        self.get_results = [self.ok(posted()), self.ok(posted(note="Changed"))]
        self.put_results = [{"kind": "ok", "status": 204}]
        with self.assertRaises(TransactionWriteError) as caught:
            self.api.update_transaction(item)
        self.assertEqual((caught.exception.outcome, caught.exception.stage), ("applied", "cleanup"))
        self.assertEqual(sum(request[0] == "PUT" for request in self.requests), 1)
        self.requests.clear()
        self.get_results = [self.ok(posted())]
        self.put_results = [{"kind": "timeout", "sent": True}]
        with self.assertRaises(TransactionWriteError) as caught:
            self.api.update_transaction(item)
        self.assertEqual((caught.exception.outcome, caught.exception.stage), ("unknown", "put"))


if __name__ == "__main__":
    unittest.main()
