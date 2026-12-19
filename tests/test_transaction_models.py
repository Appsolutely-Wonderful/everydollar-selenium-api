"""Pure contract tests for transaction response models."""
import unittest
from dataclasses import fields
from datetime import date, datetime, timezone
from decimal import Decimal

from _transaction_models import (ManualTransaction, PendingTransaction, SyncedTransaction,
                                 Transaction, TransactionAllocation, parse_transaction,
                                 public_values, snapshot_transaction)


def posted(**changes):
    row = dict(id='txn', amount=-1234, date='2026-12-17', merchant='Market',
               deletedAt=None, allocations=[], bankAccountId='account',
               bankTransactionId='bank-txn', financialAccountId=None,
               checkNumber=None, note=None, description=None)
    row.update(changes)
    return row


def allocation(**changes):
    row = dict(id='split', transactionId='txn', budgetId='budget',
               budgetItemId='item', amount=-1234, date='2026-12-17',
               merchant=None, label=None, whole=False)
    row.update(changes)
    return row


class TransactionModelTests(unittest.TestCase):
    def test_public_field_order_and_private_baseline_contract(self):
        expected = ['id', 'source', 'status', 'type', 'amount', 'date',
                    'transaction_datetime', 'merchant', 'description', 'account_id',
                    'account_name', 'institution_name', 'financial_account_id',
                    'bank_transaction_id', 'allocations', 'check_number', 'note', 'deleted_at']
        self.assertEqual([f.name for f in fields(Transaction) if f.name != '_original'], expected)
        values = ['txn', 'posted', 'new', 'expense', Decimal('-1'), date(2026, 1, 1), None,
                  None, None, None, None, None, None, None, (), None, None, None]
        item = ManualTransaction(*values)
        self.assertEqual(item._original, None)
        self.assertEqual(item.id, 'txn')
        self.assertEqual(item.deleted_at, None)

    def test_parser_selects_origin_subtype_and_exact_money(self):
        manual = parse_transaction(posted(bankTransactionId=None, merchant=None))
        synced = parse_transaction(posted())
        self.assertIs(type(manual), ManualTransaction)
        self.assertIs(type(synced), SyncedTransaction)
        self.assertEqual(manual.amount, Decimal('-12.34'))
        self.assertIsNone(manual.merchant)
        self.assertIsInstance(manual, Transaction)
        self.assertIsNotNone(manual._original)

    def test_amount_assignment_keeps_derived_type_in_sync_without_raising(self):
        item = parse_transaction(posted())
        item.amount = Decimal('12.34')
        self.assertEqual(item.type, 'income')
        item.amount = Decimal('0')
        self.assertIsNone(item.type)
        item.amount = Decimal('-0.01')
        self.assertEqual(item.type, 'expense')
        for invalid in (None, Decimal('NaN')):
            with self.subTest(invalid=invalid):
                item.amount = invalid

    def test_snapshot_and_public_values_freeze_allocation_values(self):
        item = parse_transaction(posted(allocations=[allocation()]))
        before = item._original
        split = item.allocations[0]
        split.merchant = 'Changed'
        frozen = public_values(item)
        self.assertEqual(frozen['allocations'][0], tuple((name, getattr(split, name))
                                                        for name in split.__dataclass_fields__))
        self.assertEqual(item._original, before)
        self.assertNotIn('_original', frozen)
        snapshot_transaction(item)
        self.assertEqual(item._original, tuple(public_values(item).items()))
        self.assertNotEqual(item._original, before)

    def test_pending_timestamp_normalized_to_utc_and_pending_fields_separate(self):
        item = parse_transaction(dict(id='pending', amount=0, transactionDate='2026-12-17T19:30:00-05:00',
                                       accountId='account', merchant=None, description=None), pending=True)
        self.assertIs(type(item), PendingTransaction)
        self.assertEqual(item.transaction_datetime, datetime(2026, 12, 18, 0, 30, tzinfo=timezone.utc))
        self.assertEqual(item.date, date(2026, 12, 18))
        self.assertIsNone(item.bank_transaction_id)
        self.assertEqual(item.allocations, ())
        self.assertIsNone(item.merchant)

    def test_strict_response_values_reject_malformed_data(self):
        bad_rows = [posted(bankTransactionId=''), posted(date='2026-2-3'), posted(amount=True),
                    posted(amount=1.5), posted(amount=9007199254740992),
                    posted(allocations=[allocation(whole=1)]),
                    posted(allocations=[allocation(date='2026-02-30')])]
        for row in bad_rows:
            with self.subTest(row=row), self.assertRaises(ValueError):
                parse_transaction(row)
        pending = dict(id='pending', amount=1, transactionDate='2026-12-17T19:30:00',
                       accountId='account', merchant=None, description=None)
        with self.assertRaises(ValueError):
            parse_transaction(pending, pending=True)


if __name__ == '__main__':
    unittest.main()
