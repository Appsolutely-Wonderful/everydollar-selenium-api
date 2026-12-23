"""Synthetic read-contract tests; no account exports or credentials."""
from copy import deepcopy
from datetime import date, datetime, timezone
from decimal import Decimal, localcontext
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from selenium.common.exceptions import TimeoutException, WebDriverException

from everydollar_api import (EveryDollarAPI, ManualTransaction, PendingTransaction,
                             SyncedTransaction, Transaction, TransactionAllocation)


class DateMeta(type):
    def __instancecheck__(cls, instance):
        return isinstance(instance, date)


class Today(date, metaclass=DateMeta):
    @classmethod
    def today(cls):
        return cls(2026, 12, 18)


def posted(identifier='one', **changes):
    row = dict(id=identifier, amount=-964, allocations=[], date='2026-12-17',
               merchant='Synthetic Café', deletedAt=None, checkNumber=None,
               description=None, financialAccountId=None, note=None,
               bankAccountId='account', bankTransactionId='bank-transaction')
    row.update(changes)
    return row


def allocation(identifier='split-one', amount=-500):
    return dict(id=identifier, transactionId='urn:transaction:one', budgetId='budget',
                budgetItemId='urn:item:' + identifier, amount=amount, date='2026-12-17',
                merchant='Synthetic Café', label='Dining', whole=False)


def pending(identifier='pending-one', **changes):
    row = dict(id=identifier, accountId='account', amount=-100,
               merchant='Pending Café', description='Pending description',
               transactionDate='2026-12-18T00:30:00Z')
    row.update(changes)
    return row


class ReadTransactionsTests(unittest.TestCase):
    def setUp(self):
        self.api = EveryDollarAPI.__new__(EveryDollarAPI)
        self.api.driver = MagicMock()
        self.api.driver.timeouts.script = 7
        self.addCleanup(setattr, self.api, 'driver', None)
        clock = patch('_transactions.date', Today)
        clock.start()
        self.addCleanup(clock.stop)
        self.rows = [posted()]
        self.pending = []
        self.details = {}
        self.accounts = [dict(id='account', name='Checking', institutionName='Test Bank')]
        self.requests = []
        self.api.driver.execute_async_script.side_effect = self.respond

    def respond(self, script, path, timeout):
        self.assertEqual(timeout, self.api.timeout * 1000)
        self.requests.append(path)
        if 'findByDateRange?' in path:
            start, end = path.split('startDate=')[1].split('&endDate=')
            data = dict(startDate=start, endDate=end,
                        transactions=[r for r in self.rows if start <= r['date'] <= end])
        elif path.endswith('findByPendingStatus'):
            data = self.pending
        elif path.endswith('/accounts'):
            data = self.accounts
        else:
            identifier = path.rsplit('/', 1)[1]
            data = self.details.get(identifier, next((r for r in self.rows if r['id'] == identifier), None))
        return dict(kind='ok', data=deepcopy(data))

    def test_opt_in_details_accounts_models_and_exact_money(self):
        self.details['one'] = posted(description='Full description', note='A note', checkNumber='0012')
        result = self.api.get_transactions(include_details=True, include_accounts=True)
        self.assertEqual(len(result), 1)
        item = result[0]
        self.assertIsInstance(item, Transaction)
        self.assertIsInstance(item, SyncedTransaction)
        self.assertEqual((item.id, item.source, item.status, item.type), ('one', 'posted', 'new', 'expense'))
        self.assertEqual((item.amount, item.date, item.transaction_datetime),
                         (Decimal('-9.64'), date(2026, 12, 17), None))
        self.assertEqual((item.description, item.note, item.check_number), ('Full description', 'A note', '0012'))
        self.assertEqual((item.account_name, item.institution_name), ('Checking', 'Test Bank'))
        self.assertEqual((item.account_id, item.financial_account_id, item.bank_transaction_id),
                         ('account', None, 'bank-transaction'))
        self.assertEqual(item.allocations, ())
        self.assertEqual(self.requests, [
            '/app/api/transactions/search/findByDateRange?startDate=2026-12-01&endDate=2026-12-18',
            '/app/api/transactions/one', '/app/api/accounts'])
        self.assertEqual([c.args[0] for c in self.api.driver.set_script_timeout.call_args_list], [35, 7])
        self.api.driver.find_element.assert_not_called()
        self.api.driver.close.assert_not_called()

    def test_default_returns_monthly_fields_without_detail_or_account_gets(self):
        self.rows = [posted(note='List note', checkNumber='0012', description=None)]
        self.details['one'] = posted(description='Detail description')
        item = self.api.get_transactions()[0]
        self.assertIsInstance(item, SyncedTransaction)
        self.assertEqual((item.description, item.note, item.check_number), (None, 'List note', '0012'))
        self.assertEqual((item.account_id, item.financial_account_id, item.bank_transaction_id),
                         ('account', None, 'bank-transaction'))
        self.assertEqual((item.account_name, item.institution_name), (None, None))
        self.assertEqual(len(self.requests), 1)
        self.assertIn('findByDateRange?', self.requests[0])

    def test_enrichment_flags_are_independent(self):
        self.details['one'] = posted(description='Full description')
        for details, accounts in ((False, False), (True, False), (False, True), (True, True)):
            with self.subTest(details=details, accounts=accounts):
                self.requests.clear()
                item = self.api.get_transactions(include_details=details, include_accounts=accounts)[0]
                self.assertEqual(item.description, 'Full description' if details else None)
                self.assertEqual(item.account_name, 'Checking' if accounts else None)
                self.assertEqual(item.institution_name, 'Test Bank' if accounts else None)
                self.assertEqual(self.requests.count('/app/api/transactions/one'), int(details))
                self.assertEqual(self.requests.count('/app/api/accounts'), int(accounts))
                self.assertEqual(len(self.requests), 1 + int(details) + int(accounts))

    def test_pending_ignores_details_flag_and_accounts_remain_optional(self):
        self.pending = [pending()]
        for accounts in (False, True):
            self.requests.clear()
            item = self.api.get_transactions(status='pending', include_details=True,
                                             include_accounts=accounts)[0]
            self.assertEqual(item.description, 'Pending description')
            self.assertEqual(item.account_name, 'Checking' if accounts else None)
            self.assertEqual(len(self.requests), 1 + int(accounts))
        self.rows = []
        self.pending = []
        self.requests.clear()
        self.assertEqual(self.api.get_transactions(status='all', include_details=True,
                                                  include_accounts=True), [])
        self.assertEqual(len(self.requests), 2)
        self.assertNotIn('/app/api/accounts', self.requests)

    def test_lifecycle_deleted_precedence_and_split_order(self):
        splits = [allocation(), allocation('split-two', -464)]
        for deleted, allocations, expected in [(None, [], 'new'), (None, splits, 'tracked'),
                                               ('2026-12-18', splits, 'deleted'),
                                               (None, splits, 'tracked'), (None, [], 'new')]:
            with self.subTest(status=expected):
                self.rows = [posted(deletedAt=deleted, allocations=allocations)]
                item = self.api.get_transactions(status=expected)[0]
                self.assertEqual(item.status, expected)
                self.assertEqual(item.deleted_at, date(2026, 12, 18) if deleted else None)
                if allocations:
                    self.assertIsInstance(item.allocations[0], TransactionAllocation)
                    self.assertEqual([a.amount for a in item.allocations], [Decimal('-5.00'), Decimal('-4.64')])
                    self.assertFalse(any(a.whole for a in item.allocations))

    def test_sign_zero_null_and_empty_fields(self):
        self.rows = [posted(str(i), amount=value, bankAccountId=None,
                            note='', financialAccountId='financial') for i, value in enumerate([-1, 0, 1])]
        result = self.api.get_transactions()
        self.assertEqual([t.type for t in result], ['expense', None, 'income'])
        self.assertTrue(all(t.note == '' and t.account_name is None and t.financial_account_id == 'financial'
                            for t in result))
        self.accounts = []
        self.assertTrue(all(t.account_name is None for t in self.api.get_transactions()))

    def test_posted_origin_subtypes_nullable_merchant_and_private_snapshot(self):
        self.rows = [posted('manual', bankTransactionId=None, merchant=None),
                     posted('synced', bankTransactionId='bank-id')]
        results = self.api.get_transactions(title_contains='')
        self.assertEqual([type(item) for item in results], [ManualTransaction, SyncedTransaction])
        self.assertTrue(all(isinstance(item, Transaction) for item in results))
        self.assertEqual([item.id for item in self.api.get_transactions(title_contains='x')], [])
        manual = results[0]
        self.assertNotIn('_original', repr(manual))
        self.assertFalse(ManualTransaction.__dataclass_fields__['_original'].init)
        self.assertFalse(ManualTransaction.__dataclass_fields__['_original'].compare)
        twin = self.api.get_transactions()[0]
        self.assertEqual(manual, twin)

    def test_money_independent_of_decimal_context(self):
        self.rows = [posted(amount=9007199254740991)]
        with localcontext() as context:
            context.prec = 3
            self.assertEqual(self.api.get_transactions()[0].amount, Decimal('90071992547409.91'))

    def test_ranges_month_history_ytd_leap_year_and_empty_months(self):
        self.rows = []
        cases = [({}, [('2026-12-01', '2026-12-18')]),
                 (dict(month=date(2026, 2, 28), months=3),
                  [('2026-02-01', '2026-02-28'), ('2026-01-01', '2026-01-31'), ('2025-12-01', '2025-12-31')]),
                 (dict(month=date(2024, 2, 7)), [('2024-02-01', '2024-02-29')])]
        for kwargs, expected in cases:
            with self.subTest(kwargs=kwargs):
                self.requests.clear()
                self.assertEqual(self.api.get_transactions(**kwargs), [])
                self.assertEqual(self.requests, [
                    f'/app/api/transactions/search/findByDateRange?startDate={start}&endDate={end}'
                    for start, end in expected])
        self.requests.clear()
        self.api.get_transactions(ytd=True)
        self.assertEqual(len(self.requests), 12)
        self.assertTrue(self.requests[-1].endswith('startDate=2026-01-01&endDate=2026-01-31'))

    def test_invalid_arguments_before_browser_access(self):
        cases = [(dict(months=True), TypeError), (dict(months=1.5), TypeError),
                 (dict(months=0), ValueError), (dict(months=-1), ValueError),
                 (dict(ytd=1), TypeError), (dict(save_responses=1), TypeError),
                 (dict(include_details=1), TypeError), (dict(include_accounts='true'), TypeError),
                 (dict(month=datetime(2026, 1, 1)), TypeError), (dict(month='2026-01-01'), TypeError),
                 (dict(month=date(2027, 1, 1)), ValueError), (dict(months=999999), ValueError),
                 (dict(ytd=True, months=1), ValueError), (dict(ytd=True, month=date(2026, 1, 1)), ValueError),
                 (dict(status='NEW'), ValueError), (dict(status=None), TypeError),
                 (dict(title_contains=1), TypeError)]
        for kwargs, error in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(error):
                self.api.get_transactions(**kwargs)
        self.api.driver.set_script_timeout.assert_not_called()
        self.api.driver.execute_async_script.assert_not_called()
        for timeout in (0, -1, float('nan'), float('inf'), True, '30'):
            self.api.timeout = timeout
            with self.subTest(timeout=timeout), self.assertRaises((ValueError, TypeError)):
                self.api.get_transactions()
        self.api.driver.set_script_timeout.assert_not_called()

    def test_title_casefold_substring_no_trim_and_no_regex(self):
        self.rows = [posted('one', merchant='Straße'), posted('two', merchant='Other')]
        self.assertEqual([t.id for t in self.api.get_transactions(title_contains='STRASSE')], ['one'])
        self.assertEqual(len(self.api.get_transactions(title_contains='')), 2)
        self.assertEqual(self.api.get_transactions(title_contains=' Straße'), [])
        self.assertEqual(self.api.get_transactions(title_contains='.*'), [])

    def test_details_authoritative_and_refiltered(self):
        for changes in (dict(merchant='Changed'), dict(deletedAt='2026-12-18'), dict(date='2026-11-30')):
            self.details['one'] = posted(**changes)
            self.requests.clear()
            self.assertEqual(self.api.get_transactions(title_contains='Café', include_details=True), [])
            self.assertEqual(len(self.requests), 2)
        self.details['one'] = posted('different')
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            self.api.get_transactions(include_details=True)

    def test_duplicates_distinct_ids_and_conflicts(self):
        self.rows = [posted(), posted(), posted('two')]
        self.assertEqual([t.id for t in self.api.get_transactions(include_details=True)], ['one', 'two'])
        self.assertEqual(self.requests.count('/app/api/transactions/one'), 1)
        self.rows.append(posted(merchant='Conflict'))
        with self.assertRaisesRegex(RuntimeError, 'duplicate'):
            self.api.get_transactions()

    def test_pending_utc_calendar_source_identity_and_order(self):
        self.pending = [pending('one', transactionDate='2026-12-17T23:30:00-02:00'),
                        pending('older', transactionDate='2026-12-01T00:30:00+02:00'),
                        pending('one', transactionDate='2026-12-17T23:30:00-02:00')]
        result = self.api.get_transactions(status='all')
        self.assertEqual([(t.source, t.id) for t in result], [('pending', 'one'), ('posted', 'one')])
        item = result[0]
        self.assertIsInstance(item, PendingTransaction)
        self.assertEqual(item.date, date(2026, 12, 18))
        self.assertEqual(item.transaction_datetime, datetime(2026, 12, 18, 1, 30, tzinfo=timezone.utc))
        self.assertEqual((item.status, item.type, item.amount), ('pending', 'expense', Decimal('-1.00')))
        self.assertEqual((item.allocations, item.note, item.check_number, item.deleted_at,
                          item.financial_account_id, item.bank_transaction_id), ((), None, None, None, None, None))
        self.assertEqual(item.description, 'Pending description')
        self.assertEqual(sum('findByPendingStatus' in path for path in self.requests), 1)
        self.requests.clear()
        self.api.get_transactions(status='pending', months=3)
        self.assertEqual(self.requests, ['/app/api/transactions/search/findByPendingStatus'])

    def test_sort_date_desc_source_then_lexical_id(self):
        self.rows = [posted('z'), posted('a'), posted('latest', date='2026-12-18')]
        self.pending = [pending('p', transactionDate='2026-12-17T12:00:00Z')]
        self.assertEqual([t.id for t in self.api.get_transactions(status='all')], ['latest', 'p', 'a', 'z'])

    def test_pending_conflict_naive_timestamp_and_missing_fields(self):
        for rows in ([pending(), pending(amount=-2)], [pending(transactionDate='2026-12-18T00:00:00')],
                     [dict(id='missing')]):
            self.pending = rows
            with self.subTest(rows=rows), self.assertRaises(RuntimeError):
                self.api.get_transactions(status='pending')

    def test_malformed_posted_records_are_skipped_with_valid_records_kept(self):
        for changes in (dict(amount=True), dict(amount=1.5), dict(amount=9007199254740992),
                        dict(date='20261217'), dict(date='bad-private-value'), dict(id=123),
                        dict(id='..'), dict(allocations={}),
                        dict(allocations=[dict(allocation(), whole=1)]), dict(deletedAt='invalid')):
            self.rows = [posted('invalid', **changes), posted('valid')]
            # Avoid fixture-side date filtering so the library sees invalid dates.
            def invalid(script, path, timeout):
                return dict(kind='ok', data=dict(startDate='2026-12-01', endDate='2026-12-18',
                                                transactions=deepcopy(self.rows)))
            self.api.driver.execute_async_script.side_effect = invalid
            with self.subTest(changes=changes), self.assertLogs('_transactions', level='WARNING') as logs:
                result = self.api.get_transactions()
            self.assertEqual([item.id for item in result], ['valid'])
            self.assertNotIn('bad-private-value', '\n'.join(logs.output))
            self.assertNotIn('invalid', '\n'.join(logs.output))
        self.rows = [posted('invalid', merchant=None), posted('valid')]
        self.assertEqual([item.id for item in self.api.get_transactions()], ['invalid', 'valid'])
        self.assertIsNone(self.api.get_transactions()[0].merchant)
        self.rows = [posted()]
        del self.rows[0]['note']
        self.rows.append(posted('valid'))
        self.api.driver.execute_async_script.side_effect = lambda script, path, timeout: dict(
            kind='ok', data=dict(startDate='2026-12-01', endDate='2026-12-18',
                                 transactions=deepcopy(self.rows)))
        with self.assertLogs('_transactions', level='WARNING'):
            self.assertEqual([item.id for item in self.api.get_transactions()], ['valid'])

    def test_unclassifiable_posted_origin_is_skipped(self):
        for source_value in ('', 12, [], False):
            self.rows = [posted('invalid', bankTransactionId=source_value), posted('valid')]
            with self.subTest(source=source_value), self.assertLogs('_transactions', level='WARNING'):
                self.assertEqual([item.id for item in self.api.get_transactions()], ['valid'])

    def test_all_invalid_posted_records_are_distinct_from_empty_result(self):
        self.rows = [posted('invalid', bankTransactionId='')]
        self.api.driver.execute_async_script.side_effect = lambda script, path, timeout: dict(
            kind='ok', data=dict(startDate='2026-12-01', endDate='2026-12-18',
                                 transactions=deepcopy(self.rows)))
        with self.assertLogs('_transactions', level='WARNING') as logs:
            self.assertEqual(self.api.get_transactions(), [])
        warning = '\n'.join(logs.output)
        self.assertIn('1', warning)
        self.assertNotIn('invalid', warning)
        self.assertNotIn('bad-private-value', warning)
        self.assertNotIn('bank-transaction', warning)

    def test_bad_envelopes_and_out_of_month(self):
        for data in ([], {}, dict(startDate='2026-12-01', endDate='2026-12-18', transactions={}),
                     dict(startDate='2026-12-01', endDate='2026-12-18', transactions=[posted(date='2026-11-30')])):
            self.api.driver.execute_async_script.side_effect = None
            self.api.driver.execute_async_script.return_value = dict(kind='ok', data=data)
            with self.subTest(data=data), self.assertRaises(RuntimeError):
                self.api.get_transactions()

    def test_transport_categories_restore_timeout_no_retries_private_messages(self):
        cases = [(dict(kind='http', status=code), PermissionError if code in (401, 403) else RuntimeError)
                 for code in (401, 403, 404, 429, 500, 503)]
        cases += [(dict(kind=kind), error) for kind, error in
                  [('timeout', TimeoutError), ('session', PermissionError), ('network', RuntimeError),
                   ('schema', RuntimeError), ('content', RuntimeError), ('private-value', RuntimeError)]]
        cases += [(None, RuntimeError)]
        for response, error in cases:
            self.api.driver.reset_mock()
            self.api.driver.execute_async_script.side_effect = None
            self.api.driver.execute_async_script.return_value = response
            with self.subTest(response=response), self.assertRaises(error) as caught:
                self.api.get_transactions()
            self.assertNotIn('private-value', str(caught.exception))
            self.api.driver.execute_async_script.assert_called_once()
            self.assertEqual(self.api.driver.set_script_timeout.call_args.args, (7,))
        self.api.driver.execute_async_script.return_value = dict(kind='http', status=429, retry_after='12')
        with self.assertRaisesRegex(RuntimeError, 'rate limit; Retry-After 12 seconds'):
            self.api.get_transactions()
        self.api.driver.execute_async_script.return_value = dict(kind='http', status=429, retry_after='private-value')
        with self.assertRaises(RuntimeError) as caught:
            self.api.get_transactions()
        self.assertNotIn('private-value', str(caught.exception))

    def test_selenium_timeout_and_closed_driver(self):
        for exception, expected in ((TimeoutException('secret'), TimeoutError),
                                    (WebDriverException('secret'), RuntimeError)):
            self.api.driver.execute_async_script.side_effect = exception
            with self.assertRaises(expected) as caught:
                self.api.get_transactions()
            self.assertNotIn('secret', str(caught.exception))
            self.assertEqual(self.api.driver.set_script_timeout.call_args.args, (7,))
        self.api.driver = None
        with self.assertRaisesRegex(RuntimeError, 'browser-session'):
            self.api.get_transactions()

    def test_failure_at_later_stages_returns_no_collection(self):
        original = self.respond
        for failing_stage in ('/one', '/accounts', 'findByPendingStatus', '2026-11-01'):
            def fail(script, path, timeout):
                if failing_stage in path:
                    return dict(kind='http', status=500)
                return original(script, path, timeout)
            self.api.driver.execute_async_script.side_effect = fail
            with self.subTest(stage=failing_stage), self.assertRaises(RuntimeError):
                self.api.get_transactions(status='all', months=2, include_details=True, include_accounts=True)

    def test_accounts_malformed_failure_and_conflicting_ids(self):
        for accounts in ({}, [dict(id='account')],
                         [dict(id='account', name='a', institutionName='b'),
                          dict(id='account', name='different', institutionName='b')]):
            self.accounts = accounts
            with self.subTest(accounts=accounts), self.assertRaises(RuntimeError):
                self.api.get_transactions(include_accounts=True)

    def test_no_capture_default_pending_only_and_no_cache_reuse(self):
        with patch('_transactions.tempfile.mkdtemp') as create:
            self.api.get_transactions()
            self.api.get_transactions(status='pending', save_responses=True)
            create.assert_not_called()
        self.assertEqual(len(self.requests), 2)

    def test_captures_unique_utf8_and_complete_only_on_success(self):
        with tempfile.TemporaryDirectory() as directory:
            module_path = Path(directory) / 'everydollar_api.py'
            with patch('_transactions.__file__', str(module_path)):
                self.api.get_transactions(save_responses=True)
                self.api.get_transactions(save_responses=True)
                root = Path(directory) / 'artifacts' / 'transactions'
                runs = list(root.iterdir())
                self.assertEqual(len(runs), 2)
                for run in runs:
                    filename = run / 'transactions-2026-12-01-to-2026-12-18.json'
                    self.assertIn('Café', filename.read_text(encoding='utf-8'))
                    self.assertEqual(json.loads(filename.read_text())['transactions'], self.rows)
                    self.assertTrue((run / 'COMPLETE').exists())
                    self.assertEqual(len(list(run.iterdir())), 2)
                self.details['one'] = None
                self.assertEqual(self.api.get_transactions(save_responses=True, include_details=True), [])
                incomplete = [run for run in root.iterdir() if not (run / 'COMPLETE').exists()]
                self.assertEqual(len(incomplete), 1)
                self.assertTrue((incomplete[0] / 'PARTIAL').exists())
                self.assertEqual(len(list(incomplete[0].glob('rejected-records-*.json'))), 1)
                self.assertEqual(len(list(incomplete[0].glob('transactions-*.json'))), 1)

    def test_skipped_posted_capture_is_numbered_private_and_partial(self):
        self.rows = [posted('bad-one', bankTransactionId=''),
                     posted('good'), posted('bad-two', amount=True)]
        with tempfile.TemporaryDirectory() as directory, patch(
                '_transactions.__file__', str(Path(directory) / 'module.py')):
            with self.assertLogs('_transactions', level='WARNING'):
                result = self.api.get_transactions(save_responses=True)
            self.assertEqual([item.id for item in result], ['good'])
            run, = (Path(directory) / 'artifacts' / 'transactions').iterdir()
            rejected = sorted(run.glob('rejected-records-*.json'))
            self.assertEqual([item.name for item in rejected],
                             ['rejected-records-0001.json', 'rejected-records-0002.json'])
            diagnostics = [json.loads(item.read_text(encoding='utf-8')) for item in rejected]
            self.assertEqual([item['row']['id'] for item in diagnostics], ['bad-one', 'bad-two'])
            self.assertTrue(all(item['stage'] and item['reason'] for item in diagnostics))
            self.assertTrue((run / 'PARTIAL').exists())
            self.assertFalse((run / 'COMPLETE').exists())

    def test_all_rejected_capture_has_partial_zero_returned(self):
        self.rows = [posted('bad', bankTransactionId='')]
        with tempfile.TemporaryDirectory() as directory, patch(
                '_transactions.__file__', str(Path(directory) / 'module.py')):
            with self.assertLogs('_transactions', level='WARNING'):
                self.assertEqual(self.api.get_transactions(save_responses=True), [])
            run, = (Path(directory) / 'artifacts' / 'transactions').iterdir()
            manifest = json.loads((run / 'PARTIAL').read_text(encoding='utf-8'))
            self.assertEqual((manifest['returned'], manifest['rejected']), (0, 1))
            self.assertFalse((run / 'COMPLETE').exists())

    def test_rejected_record_capture_failure_is_safe_oserror(self):
        self.rows = [posted('bad', bankTransactionId='')]
        with tempfile.TemporaryDirectory() as directory, patch(
                '_transactions.__file__', str(Path(directory) / 'module.py')):
            from _transactions import _capture
            def fail_rejected(directory, name, data):
                if name.startswith('rejected-records-'):
                    raise OSError('private secret')
                return _capture(directory, name, data)
            with patch('_transactions._capture', side_effect=fail_rejected):
                with self.assertRaisesRegex(OSError, 'capture write failed') as caught:
                    self.api.get_transactions(save_responses=True)
            self.assertNotIn('private secret', str(caught.exception))
            self.assertFalse(list(Path(directory).rglob('COMPLETE')))
            self.assertFalse(list(Path(directory).rglob('PARTIAL')))

    def test_capture_write_and_marker_failures(self):
        with tempfile.TemporaryDirectory() as directory, patch('_transactions.__file__', str(Path(directory) / 'module.py')):
            with patch('_transactions._capture', side_effect=OSError('secret')):
                with self.assertRaisesRegex(OSError, 'capture write failed') as caught:
                    self.api.get_transactions(save_responses=True)
                self.assertNotIn('secret', str(caught.exception))
            from _transactions import _capture
            def fail_marker(directory, name, data):
                if name == 'COMPLETE':
                    raise OSError('secret')
                return _capture(directory, name, data)
            with patch('_transactions._capture', side_effect=fail_marker):
                with self.assertRaisesRegex(OSError, 'completion write failed'):
                    self.api.get_transactions(save_responses=True)
            self.assertFalse(list(Path(directory).rglob('COMPLETE')))

    def test_timeout_restoration_failure_leaves_capture_incomplete(self):
        with tempfile.TemporaryDirectory() as directory, patch(
                '_transactions.__file__', str(Path(directory) / 'module.py')):
            self.api.driver.set_script_timeout.side_effect = [None, WebDriverException('secret')]
            with self.assertRaisesRegex(RuntimeError, 'restoration failed') as caught:
                self.api.get_transactions(save_responses=True)
            self.assertNotIn('secret', str(caught.exception))
            self.assertEqual(len(list(Path(directory).rglob('transactions-*.json'))), 1)
            self.assertFalse(list(Path(directory).rglob('COMPLETE')))

    def test_atomic_capture_failure_cleans_temporary_file(self):
        from _transactions import _capture
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / 'month.json'
            destination.write_text('original', encoding='utf-8')
            with patch.object(Path, 'replace', side_effect=OSError('cannot replace')):
                with self.assertRaises(OSError):
                    _capture(Path(directory), 'month.json', {'merchant': 'Synthetic Café'})
            self.assertEqual(destination.read_text(), 'original')
            self.assertEqual(list(Path(directory).iterdir()), [destination])

    def test_date_captured_once_and_calendar_underflow_boundary(self):
        self.rows = []
        with patch.object(Today, 'today', return_value=Today(2026, 12, 18)) as today:
            self.api.get_transactions(months=3)
            today.assert_called_once_with()
        self.requests.clear()
        self.api.get_transactions(month=date(1, 1, 1))
        self.assertTrue(self.requests[0].endswith('startDate=0001-01-01&endDate=0001-01-31'))
        with self.assertRaises(ValueError):
            self.api.get_transactions(month=date(1, 1, 1), months=2)

    def test_large_synthetic_months_have_no_client_cap(self):
        for count in (1000, 5000, 10000):
            with self.subTest(count=count):
                self.rows = [posted(f'row-{i:05d}') for i in range(count)]
                by_id = {row['id']: row for row in self.rows}
                original = self.respond
                def fast(script, path, timeout):
                    if path.rsplit('/', 1)[-1] in by_id:
                        self.requests.append(path)
                        return dict(kind='ok', data=by_id[path.rsplit('/', 1)[-1]])
                    return original(script, path, timeout)
                self.api.driver.execute_async_script.side_effect = fast
                self.requests.clear()
                self.assertEqual(len(self.api.get_transactions()), count)
                self.assertEqual(len(self.requests), 1)


if __name__ == '__main__':
    unittest.main()
