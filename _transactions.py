"""Internal read-only transaction transport and models; public exports live in everydollar_api."""

from datetime import date, datetime, timedelta, timezone
from dataclasses import dataclass
from decimal import Decimal
import json
import math
from pathlib import Path
import tempfile
from urllib.parse import quote

from selenium.common.exceptions import TimeoutException


@dataclass
class TransactionAllocation:
    id: str
    transaction_id: str
    budget_id: str
    budget_item_id: str
    amount: Decimal
    date: date
    merchant: str | None
    label: str | None
    whole: bool


@dataclass
class Transaction:
    id: str
    source: str
    status: str
    type: str | None
    amount: Decimal
    date: date
    transaction_datetime: datetime | None
    merchant: str
    description: str | None
    account_id: str | None
    account_name: str | None
    institution_name: str | None
    financial_account_id: str | None
    bank_transaction_id: str | None
    allocations: tuple[TransactionAllocation, ...]
    check_number: str | None
    note: str | None
    deleted_at: date | None


_READ_JSON_SCRIPT = r"""
const [path, timeout, done] = arguments;
if (location.origin !== 'https://www.everydollar.com') {
    done({kind: 'session'}); return;
}
const csrf = window._CSRF;
if (typeof csrf !== 'string' || !csrf.trim()) {
    done({kind: 'session'}); return;
}
const started = performance.now();
const controller = new AbortController();
let finished = false;
function finish(result) {
    if (!finished) {
        if (performance.now() - started >= timeout) {
            controller.abort(); result = {kind: 'timeout'};
        }
        finished = true; clearTimeout(timer); done(result);
    }
}
const timer = setTimeout(() => {
    controller.abort(); finish({kind: 'timeout'});
}, timeout);
function safeNumbers(value) {
    if (typeof value === 'number')
        return Number.isFinite(value) &&
            (!Number.isInteger(value) || Number.isSafeInteger(value));
    if (value && typeof value === 'object')
        return Object.values(value).every(safeNumbers);
    return true;
}
(async () => {
    try {
        const headers = new Headers({Accept: 'application/json', 'X-CSRF-TOKEN': csrf});
        const request = new Request(path, {
            method: 'GET', credentials: 'same-origin', redirect: 'manual',
            headers, signal: controller.signal
        });
        const response = await fetch(request);
        if (response.type === 'opaqueredirect' || response.redirected ||
            (response.status >= 300 && response.status < 400)) {
            finish({kind: 'session'}); return;
        }
        if (!response.ok) {
            // Only a bounded numeric duration crosses the diagnostic boundary.
            const raw = response.headers.get('Retry-After');
            let seconds = null;
            if (raw !== null) {
                if (/^\d+$/.test(raw)) seconds = Number(raw);
                else {
                    const until = Date.parse(raw);
                    if (Number.isFinite(until))
                        seconds = Math.max(0, Math.ceil((until - Date.now()) / 1000));
                }
            }
            finish({kind: 'http', status: response.status,
                    retry_after: Number.isSafeInteger(seconds) ? String(seconds) : null});
            return;
        }
        const body = await response.text();
        if (/^\s*</.test(body)) { finish({kind: 'session'}); return; }
        if (!(response.headers.get('Content-Type') || '').toLowerCase()
                .match(/^application\/(?:[\w.-]+\+)?json(?:\s*;|$)/)) {
            finish({kind: 'content'}); return;
        }
        let data;
        try { data = JSON.parse(body); }
        catch (_) { finish({kind: 'schema'}); return; }
        finish(safeNumbers(data) ? {kind: 'ok', data} : {kind: 'schema'});
    } catch (_) {
        finish({kind: controller.signal.aborted ? 'timeout' : 'network'});
    }
})();
"""


def _string(value, nullable=False):
    if nullable and value is None:
        return None
    if not isinstance(value, str):
        raise ValueError
    return value


def _identifier(value, nullable=False):
    value = _string(value, nullable)
    if value is not None and (not value or value in ('.', '..') or
                              any(ord(c) < 32 for c in value)):
        raise ValueError
    return value


def _read_date(value):
    value = _string(value)
    result = date.fromisoformat(value)
    if result.isoformat() != value:
        raise ValueError
    return result


def _money(value):
    if type(value) is not int or abs(value) > 9007199254740991:
        raise ValueError
    return Decimal(f"{'-' if value < 0 else ''}{abs(value) // 100}.{abs(value) % 100:02d}")


def _allocation(row):
    if type(row['whole']) is not bool:
        raise ValueError
    return TransactionAllocation(
        _identifier(row['id']), _identifier(row['transactionId']),
        _identifier(row['budgetId']), _identifier(row['budgetItemId']),
        _money(row['amount']), _read_date(row['date']),
        _string(row['merchant'], True), _string(row['label'], True), row['whole'],
    )


def _transaction(row, pending=False):
    amount = _money(row['amount'])
    if pending:
        timestamp = datetime.fromisoformat(_string(row['transactionDate']).replace('Z', '+00:00'))
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError
        timestamp = timestamp.astimezone(timezone.utc)
        transaction_date, deleted, allocations = timestamp.date(), None, ()
        status = 'pending'
    else:
        timestamp = None
        transaction_date = _read_date(row['date'])
        deleted = None if row['deletedAt'] is None else _read_date(row['deletedAt'])
        if not isinstance(row['allocations'], list):
            raise ValueError
        allocations = tuple(_allocation(a) for a in row['allocations'])
        status = 'deleted' if deleted is not None else ('tracked' if allocations else 'new')
    return Transaction(
        id=_identifier(row['id']), source='pending' if pending else 'posted',
        status=status, type='expense' if amount < 0 else ('income' if amount > 0 else None),
        amount=amount, date=transaction_date, transaction_datetime=timestamp,
        merchant=_string(row['merchant']), description=_string(row['description'], True),
        account_id=_identifier(row['accountId' if pending else 'bankAccountId'], True),
        account_name=None, institution_name=None,
        financial_account_id=None if pending else _identifier(row['financialAccountId'], True),
        bank_transaction_id=None if pending else _identifier(row['bankTransactionId'], True),
        allocations=allocations,
        check_number=None if pending else _string(row['checkNumber'], True),
        note=None if pending else _string(row['note'], True), deleted_at=deleted,
    )


def _ranges(months, ytd, month, status, title_contains, save_responses, timeout):
    if months is not None and type(months) is not int:
        raise TypeError('months must be an integer or None')
    if type(ytd) is not bool or type(save_responses) is not bool:
        raise TypeError('ytd and save_responses must be booleans')
    if month is not None and (not isinstance(month, date) or isinstance(month, datetime)):
        raise TypeError('month must be a date or None')
    if not isinstance(status, str):
        raise TypeError('status must be a string')
    if title_contains is not None and not isinstance(title_contains, str):
        raise TypeError('title_contains must be a string or None')
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise TypeError('timeout must be a number')
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('timeout must be finite and positive')
    if status not in ('new', 'tracked', 'deleted', 'pending', 'all'):
        raise ValueError('unsupported transaction status')
    if months is not None and months <= 0:
        raise ValueError('months must be positive')
    if ytd and (months is not None or month is not None):
        raise ValueError('ytd cannot be combined with months or month')
    today = date.today()
    anchor = (month or today).replace(day=1)
    if anchor > today:
        raise ValueError('month cannot be in the future')
    count = today.month if ytd else (months if months is not None else 1)
    index = (anchor.year - 1) * 12 + anchor.month - 1
    if count > index + 1:
        raise ValueError('month range precedes the supported calendar')
    ranges = []
    for offset in range(count):
        year, zero_month = divmod(index - offset, 12)
        start = date(year + 1, zero_month + 1, 1)
        if start == today.replace(day=1):
            end = today
        else:
            end = (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        ranges.append((start, end))
    return ranges


def _capture(directory, name, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=directory,
                                         delete=False) as output:
            temporary = Path(output.name)
            json.dump(data, output, ensure_ascii=False)
            output.write('\n')
        temporary.replace(directory / name)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _read_json(driver, timeout, path, stage):
    try:
        result = driver.execute_async_script(_READ_JSON_SCRIPT, path, timeout * 1000)
    except TimeoutException:
        raise TimeoutError(f"{stage}: browser script timeout") from None
    except Exception:
        raise RuntimeError(f"{stage}: browser-session request failed") from None
    if not isinstance(result, dict):
        raise RuntimeError(f"{stage}: invalid browser response")
    kind = result.get('kind')
    if kind == 'ok' and 'data' in result:
        return result['data']
    if kind == 'timeout':
        raise TimeoutError(f"{stage}: fetch timeout")
    if kind == 'session' or (kind == 'http' and result.get('status') in (401, 403)):
        raise PermissionError(f"{stage}: session or redirect error")
    if kind == 'http':
        code = result.get('status')
        code = str(code) if type(code) is int and 100 <= code <= 599 else 'invalid'
        retry = result.get('retry_after')
        duration = f"; Retry-After {retry} seconds" if (
            isinstance(retry, str) and retry.isascii() and retry.isdigit() and len(retry) <= 16
        ) else ''
        category = ' rate limit' if code == '429' else ''
        raise RuntimeError(f"{stage}: HTTP {code}{category}{duration if code == '429' else ''}")
    category = kind if kind in ('network', 'content', 'schema') else 'invalid response'
    raise RuntimeError(f"{stage}: {category} error")


def read_transactions(driver, timeout, *, months: int | None = None, ytd: bool = False,
                     month: date | None = None, status: str = "new",
                     title_contains: str | None = None,
                     save_responses: bool = False,
                     include_details: bool = False,
                     include_accounts: bool = False) -> list[Transaction]:
    """Read monthly transactions using the signed-in browser's session.

    Pending dates use UTC. Optional monthly captures are private diagnostics,
    never a cache. See specs/003-read-transactions/spec.md for the contract.
    """
    if type(include_details) is not bool or type(include_accounts) is not bool:
        raise TypeError('include_details and include_accounts must be booleans')
    ranges = _ranges(months, ytd, month, status, title_contains, save_responses, timeout)
    needle = None if title_contains is None else title_contains.casefold()
    first, last = ranges[-1][0], ranges[0][1]

    def matches(transaction):
        return (first <= transaction.date <= last and
                (status == 'all' or transaction.status == status) and
                (needle is None or needle in transaction.merchant.casefold()))

    def parse(row, stage, pending=False):
        try:
            return _transaction(row, pending)
        except (KeyError, TypeError, ValueError, OverflowError):
            raise RuntimeError(f"{stage}: transaction schema error") from None

    def unique(rows, seen, stage, start, end):
        for row in rows:
            transaction = parse(row, stage)
            if not start <= transaction.date <= end:
                raise RuntimeError(f"{stage}: out-of-month transaction")
            if transaction.id in seen:
                if seen[transaction.id] != row:
                    raise RuntimeError(f"{stage}: conflicting duplicate records")
                continue
            seen[transaction.id] = row
            yield transaction

    try:
        original_timeout = driver.timeouts.script
        driver.set_script_timeout(timeout + 5)
    except Exception:
        raise RuntimeError('browser-session: unusable WebDriver') from None
    capture_directory = None
    try:
        transactions = []
        seen = {}
        if status != 'pending':
            for start, end in ranges:
                stage = f"monthly list {start.isoformat()} to {end.isoformat()}"
                path = ("/app/api/transactions/search/findByDateRange"
                        f"?startDate={start.isoformat()}&endDate={end.isoformat()}")
                # shortcut: assume complete monthly responses; revisit if upstream exposes limits.
                data = _read_json(driver, timeout, path, stage)
                if (not isinstance(data, dict) or data.get('startDate') != start.isoformat() or
                        data.get('endDate') != end.isoformat() or
                        not isinstance(data.get('transactions'), list)):
                    raise RuntimeError(f"{stage}: list schema error")
                candidates = list(unique(data['transactions'], seen, stage, start, end))
                if save_responses:
                    try:
                        if capture_directory is None:
                            root = Path(__file__).resolve().parent / 'artifacts' / 'transactions'
                            root.mkdir(parents=True, exist_ok=True)
                            capture_directory = Path(tempfile.mkdtemp(prefix='run-', dir=root))
                        _capture(capture_directory, f'transactions-{start}-to-{end}.json', data)
                    except OSError:
                        raise OSError(f"{stage}: capture write failed") from None
                for candidate in candidates:
                    if not matches(candidate):
                        continue
                    if include_details:
                        detail_stage = f"posted detail {start.isoformat()} to {end.isoformat()}"
                        detail = parse(_read_json(driver, timeout,
                            '/app/api/transactions/' + quote(candidate.id, safe=''), detail_stage
                        ), detail_stage)
                        if detail.id != candidate.id:
                            raise RuntimeError(f"{detail_stage}: identity mismatch")
                        candidate = detail
                    if matches(candidate):
                        transactions.append(candidate)
        if status in ('pending', 'all'):
            data = _read_json(driver, timeout, '/app/api/transactions/search/findByPendingStatus', 'pending')
            if not isinstance(data, list):
                raise RuntimeError('pending: list schema error')
            pending_seen = {}
            for row in data:
                transaction = parse(row, 'pending', True)
                if transaction.id in pending_seen:
                    if pending_seen[transaction.id] != row:
                        raise RuntimeError('pending: conflicting duplicate records')
                    continue
                pending_seen[transaction.id] = row
                if matches(transaction):
                    transactions.append(transaction)
        if include_accounts and transactions:
            data = _read_json(driver, timeout, '/app/api/accounts', 'accounts')
            try:
                if not isinstance(data, list):
                    raise ValueError
                accounts = {}
                for row in data:
                    account_id = _identifier(row['id'])
                    account = (_string(row['name'], True), _string(row['institutionName'], True))
                    if account_id in accounts and accounts[account_id] != account:
                        raise ValueError
                    accounts[account_id] = account
            except (KeyError, TypeError, ValueError):
                raise RuntimeError('accounts: response schema error') from None
            for transaction in transactions:
                transaction.account_name, transaction.institution_name = accounts.get(
                    transaction.account_id, (None, None))
        transactions.sort(key=lambda t: (-t.date.toordinal(), t.source, t.id))
    finally:
        try:
            driver.set_script_timeout(original_timeout)
        except Exception:
            raise RuntimeError('browser-session: script timeout restoration failed') from None
    if capture_directory is not None:
        try:
            _capture(capture_directory, 'COMPLETE', True)
        except OSError:
            raise OSError('capture: completion write failed') from None
    return transactions
