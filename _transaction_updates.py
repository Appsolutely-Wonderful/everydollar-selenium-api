"""Private transaction update transport and orchestration."""

from copy import deepcopy
from datetime import date, datetime
from decimal import Decimal
import logging
import math
from urllib.parse import quote

from selenium.common.exceptions import TimeoutException

from _transaction_models import (ManualTransaction, SyncedTransaction, Transaction,
                                 parse_transaction, public_values)
from _transactions import _read_json


_LOGGER = logging.getLogger(__name__)
_SAFE_INTEGER = 9007199254740991
_EDITABLE = frozenset(("merchant", "note", "check_number", "amount", "date"))


class TransactionConflictError(RuntimeError):
    """The server changed a field the caller edited since it was read."""


class TransactionWriteError(RuntimeError):
    """A PUT may have been rejected, applied, or needs readback investigation."""

    def __init__(self, outcome, stage, status=None):
        if outcome not in ("rejected", "unknown", "unverified", "applied"):
            raise ValueError("invalid write outcome")
        if stage not in ("put", "verify", "cleanup"):
            raise ValueError("invalid write stage")
        self.outcome = outcome
        self.stage = stage
        self.status = status if type(status) is int and 100 <= status <= 599 else None
        message = f"{stage}: transaction write {outcome}"
        if self.status is not None:
            message += f" (HTTP {self.status})"
        super().__init__(message)


_PUT_JSON_SCRIPT = r"""
const [path, payload, timeout_ms, done] = arguments;
if (location.origin !== 'https://www.everydollar.com') {
    done({kind: 'session', sent: false}); return;
}
const csrf = window._CSRF;
if (typeof csrf !== 'string' || !csrf.trim()) {
    done({kind: 'session', sent: false}); return;
}
const started = performance.now();
const controller = new AbortController();
let finished = false;
function finish(result) {
    if (!finished) {
        if (performance.now() - started >= timeout_ms) {
            controller.abort(); result = {kind: 'timeout', sent: true};
        }
        finished = true; clearTimeout(timer); done(result);
    }
}
const timer = setTimeout(() => {
    controller.abort(); finish({kind: 'timeout', sent: true});
}, timeout_ms);
(async () => {
    try {
        const headers = new Headers({
            Accept: 'application/json', 'Content-Type': 'application/json',
            'X-CSRF-TOKEN': csrf
        });
        const request = new Request(path, {
            method: 'PUT', credentials: 'same-origin', redirect: 'manual', headers,
            body: JSON.stringify(payload), signal: controller.signal
        });
        const response = await fetch(request);
        if (response.type === 'opaqueredirect' || response.redirected ||
                (response.status >= 300 && response.status < 400)) {
            finish({kind: 'redirect', sent: true}); return;
        }
        if (response.status === 204) {
            finish({kind: 'ok', status: 204}); return;
        }
        if (response.status === 200) {
            const contentType = (response.headers.get('Content-Type') || '').toLowerCase();
            if (!contentType.match(/^application\/(?:[\w.-]+\+)?json(?:\s*;|$)/)) {
                finish({kind: 'untrusted', sent: true}); return;
            }
            const body = await response.text();
            try { JSON.parse(body); }
            catch (_) { finish({kind: 'untrusted', sent: true}); return; }
            finish({kind: 'ok', status: 200}); return;
        }
        finish({kind: 'http', status: response.status, sent: true});
    } catch (_) {
        finish({kind: controller.signal.aborted ? 'timeout' : 'network', sent: true});
    }
})();
"""


def _put_json(driver, timeout, path, payload):
    """PUT a prevalidated payload without exposing a response body to Python."""
    try:
        result = driver.execute_async_script(_PUT_JSON_SCRIPT, path, payload, timeout * 1000)
    except TimeoutException:
        raise TransactionWriteError("unknown", "put") from None
    except Exception:
        raise TransactionWriteError("unknown", "put") from None
    if not isinstance(result, dict):
        raise TransactionWriteError("unknown", "put")
    kind = result.get("kind")
    status = result.get("status")
    status = status if type(status) is int and 100 <= status <= 599 else None
    if kind == "ok" and status in (200, 204):
        return {"status": status}
    if kind == "session" and result.get("sent") is False:
        raise PermissionError("put: session or CSRF unavailable")
    if kind == "http" and status is not None and 400 <= status < 500 and status != 408:
        raise TransactionWriteError("rejected", "put", status)
    raise TransactionWriteError("unknown", "put", status)


def _canonical_text(value):
    return "" if value is None or value == "" else value


def _same_value(name, left, right):
    if name in ("merchant", "note", "check_number"):
        return _canonical_text(left) == _canonical_text(right)
    return left == right


def _derived_type(amount):
    return "expense" if amount < 0 else ("income" if amount > 0 else None)


def _cents(value):
    if not isinstance(value, Decimal):
        raise TypeError("amount must be a Decimal")
    if not value.is_finite() or value == 0:
        raise ValueError("amount must be a finite nonzero Decimal")
    numerator, denominator = value.as_integer_ratio()
    scaled = numerator * 100
    if scaled % denominator:
        raise ValueError("amount must be exact to cents")
    cents = scaled // denominator
    if abs(cents) > _SAFE_INTEGER:
        raise ValueError("amount exceeds JavaScript safe integer range")
    return cents


def _validate_timeout(timeout):
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise TypeError("timeout must be a number")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be finite and positive")


def _baseline(transaction):
    original = getattr(transaction, "_original", None)
    current = public_values(transaction)
    if type(original) is not tuple:
        raise ValueError("transaction has no library read baseline")
    try:
        values = dict(original)
    except (TypeError, ValueError):
        raise ValueError("transaction has no valid read baseline") from None
    if tuple(values) != tuple(current) or len(values) != len(original):
        raise ValueError("transaction has no valid read baseline")
    return values, current


def _validate_local(transaction):
    if not isinstance(transaction, Transaction):
        raise TypeError("transaction must be a Transaction")
    if not isinstance(transaction, (ManualTransaction, SyncedTransaction)):
        raise ValueError("transaction is not an editable posted transaction")
    original, current = _baseline(transaction)
    if current["id"] != original["id"]:
        raise ValueError("transaction id is protected")
    for name, value in current.items():
        if name not in _EDITABLE and name != "type" and value != original[name]:
            raise ValueError(f"transaction {name} is protected")
    if (current["source"] != "posted" or current["status"] not in ("new", "tracked") or
            current["deleted_at"] is not None):
        raise ValueError("transaction state is not editable")

    if not isinstance(transaction.amount, Decimal):
        raise TypeError("amount must be a Decimal")
    if not transaction.amount.is_finite():
        raise ValueError("amount must be finite")
    if not isinstance(transaction.date, date) or isinstance(transaction.date, datetime):
        raise TypeError("date must be a date")
    changed = {name for name in _EDITABLE
               if not _same_value(name, current[name], original[name])}
    if "amount" in changed:
        _cents(transaction.amount)
    for name in ("merchant", "note", "check_number"):
        if name not in changed:
            continue
        value = getattr(transaction, name)
        if not isinstance(value, str):
            raise TypeError(f"{name} must be a string")
        if name == "merchant":
            try:
                length = len(value.encode("utf-16-le")) // 2
            except UnicodeError:
                raise ValueError("merchant must be valid Unicode") from None
            if length > 300:
                raise ValueError("merchant exceeds 300 UTF-16 code units")

    expected_type = _derived_type(transaction.amount)
    if current["type"] != expected_type:
        raise ValueError("transaction type is derived from amount")
    return original, changed


def _strict_detail(driver, timeout, path, stage):
    data = _read_json(driver, timeout, path, stage)
    try:
        transaction = parse_transaction(data)
    except (KeyError, TypeError, ValueError, OverflowError):
        raise RuntimeError(f"{stage}: transaction schema error") from None
    return data, transaction


def _require_fresh(transaction, fresh, original, changed, stage):
    if fresh.id != original["id"]:
        raise RuntimeError(f"{stage}: identity mismatch")
    if type(fresh) is not type(transaction):
        raise RuntimeError(f"{stage}: transaction is not editable")
    if (fresh.source != "posted" or fresh.status not in ("new", "tracked") or
            fresh.deleted_at is not None):
        raise ValueError(f"{stage}: transaction state is not editable")
    fresh_values = public_values(fresh)
    for name in changed:
        if not _same_value(name, fresh_values[name], original[name]):
            raise TransactionConflictError(f"{stage}: transaction conflict on {name}")


def _payload(fresh_data, fresh, transaction, changed):
    try:
        allocations = deepcopy(fresh_data["allocations"])
    except (KeyError, TypeError):
        raise RuntimeError("pre-write: transaction schema error") from None
    amount = transaction.amount if "amount" in changed else fresh.amount
    payload = {
        "amount": _cents(amount), "date": fresh.date.isoformat(),
        "merchant": fresh.merchant, "note": fresh.note,
        "checkNumber": fresh.check_number, "allocations": allocations,
        "accountId": fresh.account_id,
    }
    if "date" in changed:
        payload["date"] = transaction.date.isoformat()
    for model_name, wire_name in (("merchant", "merchant"), ("note", "note"),
                                  ("check_number", "checkNumber")):
        if model_name in changed:
            payload[wire_name] = getattr(transaction, model_name)
    return payload


def _verify_allocations(before, after, merchant_changed, saved_merchant):
    if len(before) != len(after):
        return False
    for old, new in zip(before, after):
        old_values, new_values = public_values(old), public_values(new)
        for name, old_value in old_values.items():
            if name in ("id", "merchant"):
                continue
            if new_values.get(name) != old_value:
                return False
        expected = saved_merchant if merchant_changed else old.merchant
        if not _same_value("merchant", new.merchant, expected):
            return False
    return True


def _verify(fresh, verified, transaction, changed):
    if verified.id != fresh.id or type(verified) is not type(fresh):
        return False
    fresh_values, verified_values = public_values(fresh), public_values(verified)
    expected = dict(fresh_values)
    for name in changed:
        expected[name] = getattr(transaction, name)
    expected["type"] = _derived_type(expected["amount"])
    for name, value in expected.items():
        if name != "allocations" and not _same_value(name, verified_values[name], value):
            return False
    return _verify_allocations(fresh.allocations, verified.allocations,
                               "merchant" in changed, verified.merchant)


def update_transaction(driver, timeout, transaction):
    """Validate, write, and verify one library-read posted transaction."""
    _validate_timeout(timeout)
    original, changed = _validate_local(transaction)
    if not changed:
        return transaction

    path = "/app/api/transactions/" + quote(original["id"], safe="")
    try:
        original_timeout = driver.timeouts.script
        driver.set_script_timeout(timeout + 5)
    except Exception:
        raise RuntimeError("browser-session: unusable WebDriver") from None

    error = None
    result = None
    dispatched = False
    verified = False
    try:
        fresh_data, fresh = _strict_detail(driver, timeout, path, "pre-write")
        _require_fresh(transaction, fresh, original, changed, "pre-write")
        if fresh.allocations and ("amount" in changed or "date" in changed):
            _LOGGER.warning("update: allocated amount/date change is unsupported")
            raise NotImplementedError("allocated amount/date changes are unsupported")
        payload = _payload(fresh_data, fresh, transaction, changed)
        dispatched = True
        _put_json(driver, timeout, path, payload)
        try:
            _, readback = _strict_detail(driver, timeout, path, "verify")
            if not _verify(fresh, readback, transaction, changed):
                raise RuntimeError("verification mismatch")
        except Exception:
            raise TransactionWriteError("unverified", "verify") from None
        result = readback
        verified = True
    except Exception as caught:
        error = caught

    finally:
        try:
            driver.set_script_timeout(original_timeout)
        except Exception:
            if error is not None:
                raise error from None
            if dispatched and verified:
                raise TransactionWriteError("applied", "cleanup") from None
            raise RuntimeError("browser-session: script timeout restoration failed") from None
    if error is not None:
        raise error
    return result
