"""Transaction models and strict response parsing."""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal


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
    merchant: str | None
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
    _original: tuple | None = field(default=None, init=False, repr=False, compare=False)

    def __setattr__(self, name, value):
        object.__setattr__(self, name, value)
        if name == 'amount' and hasattr(self, 'type'):
            try:
                derived = 'expense' if value < 0 else ('income' if value > 0 else None)
            except (TypeError, ValueError, ArithmeticError):
                return
            object.__setattr__(self, 'type', derived)


@dataclass
class ManualTransaction(Transaction):
    pass


@dataclass
class SyncedTransaction(Transaction):
    pass


@dataclass
class PendingTransaction(Transaction):
    pass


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


def _freeze(value):
    if isinstance(value, TransactionAllocation):
        return tuple((name, _freeze(getattr(value, name))) for name in value.__dataclass_fields__)
    if isinstance(value, (tuple, list)):
        return tuple(_freeze(item) for item in value)
    return value


def public_values(transaction):
    return {name: _freeze(getattr(transaction, name)) for name in transaction.__dataclass_fields__
            if not name.startswith('_')}


def snapshot_transaction(transaction):
    transaction._original = tuple(public_values(transaction).items())


def _allocation(row):
    if type(row['whole']) is not bool:
        raise ValueError
    return TransactionAllocation(
        _identifier(row['id']), _identifier(row['transactionId']),
        _identifier(row['budgetId']), _identifier(row['budgetItemId']),
        _money(row['amount']), _read_date(row['date']),
        _string(row['merchant'], True), _string(row['label'], True), row['whole'],
    )


def parse_transaction(row, pending=False):
    amount = _money(row['amount'])
    if pending:
        timestamp = datetime.fromisoformat(_string(row['transactionDate']).replace('Z', '+00:00'))
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError
        timestamp = timestamp.astimezone(timezone.utc)
        transaction_date, deleted, allocations, status = timestamp.date(), None, (), 'pending'
        subtype = PendingTransaction
    else:
        bank_id = _identifier(row['bankTransactionId'], True)
        if bank_id is None:
            subtype = ManualTransaction
        elif bank_id:
            subtype = SyncedTransaction
        else:
            raise ValueError
        timestamp = None
        transaction_date = _read_date(row['date'])
        deleted = None if row['deletedAt'] is None else _read_date(row['deletedAt'])
        if not isinstance(row['allocations'], list):
            raise ValueError
        allocations = tuple(_allocation(a) for a in row['allocations'])
        status = 'deleted' if deleted is not None else ('tracked' if allocations else 'new')
    transaction = subtype(
        id=_identifier(row['id']), source='pending' if pending else 'posted', status=status,
        type='expense' if amount < 0 else ('income' if amount > 0 else None), amount=amount,
        date=transaction_date, transaction_datetime=timestamp, merchant=_string(row['merchant'], True),
        description=_string(row['description'], True),
        account_id=_identifier(row['accountId' if pending else 'bankAccountId'], True),
        account_name=None, institution_name=None,
        financial_account_id=None if pending else _identifier(row['financialAccountId'], True),
        bank_transaction_id=None if pending else bank_id, allocations=allocations,
        check_number=None if pending else _string(row['checkNumber'], True),
        note=None if pending else _string(row['note'], True), deleted_at=deleted,
    )
    snapshot_transaction(transaction)
    return transaction
