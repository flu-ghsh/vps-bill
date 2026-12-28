from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable

from dateutil.relativedelta import relativedelta


def parse_amount_minor(value: str) -> int:
    raw = value.strip().replace(" ", "").replace(",", ".")
    try:
        d = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError("Некорректная сумма") from exc
    if d < 0:
        raise ValueError("Сумма не может быть отрицательной")
    return int((d * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def money(amount_minor: int, currency: str) -> str:
    amount = Decimal(amount_minor) / Decimal(100)
    value = f"{amount:,.2f}".replace(",", " ")
    if value.endswith(".00"):
        value = value[:-3]
    symbols = {"RUB": "₽", "USD": "$", "EUR": "€"}
    symbol = symbols.get(currency.upper())
    return f"{value} {symbol or currency.upper()}"


def parse_date(value: str) -> date:
    raw = value.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            pass
    raise ValueError("Дата должна быть в формате ДД.ММ.ГГГГ или YYYY-MM-DD")


def next_due(current: str, cycle: str, cycle_days: int | None = None) -> str:
    d = date.fromisoformat(current)
    if cycle == "daily":
        d = d + timedelta(days=1)
    elif cycle == "weekly":
        d = d + timedelta(weeks=1)
    elif cycle == "monthly":
        d = d + relativedelta(months=1)
    elif cycle == "days30":
        d = d + timedelta(days=30)
    elif cycle == "days31":
        d = d + timedelta(days=31)
    elif cycle == "quarterly":
        d = d + relativedelta(months=3)
    elif cycle == "semiannual":
        d = d + relativedelta(months=6)
    elif cycle == "yearly":
        d = d + relativedelta(years=1)
    elif cycle == "custom":
        if not cycle_days or cycle_days < 1:
            raise ValueError("Для custom нужен cycle_days > 0")
        d = d + timedelta(days=cycle_days)
    else:
        raise ValueError(f"Неизвестный цикл: {cycle}")
    return d.isoformat()


def days_until(due_iso: str, today: date | None = None) -> int:
    today = today or date.today()
    return (date.fromisoformat(due_iso) - today).days


def cycle_label(cycle: str, cycle_days: int | None = None) -> str:
    labels = {
        "daily": "ежедневно",
        "weekly": "раз в неделю",
        "monthly": "ежемесячно",
        "days30": "каждые 30 дней",
        "days31": "каждые 31 день",
        "quarterly": "раз в 3 месяца",
        "semiannual": "раз в 6 месяцев",
        "yearly": "ежегодно",
    }
    if cycle == "custom":
        return f"каждые {cycle_days} дн."
    return labels.get(cycle, cycle)


def sum_by_currency(rows: Iterable[dict], amount_key: str = "amount_minor") -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for row in rows:
        # The monthly daily-use row is informational. Balance top-ups already
        # count as real payments, so do not count consumption a second time.
        if row.get("kind") == "ip_change_balance":
            continue
        if str(row.get("note") or "").startswith("Расход за ежедневный VPS (начисление"):
            continue
        out[row["currency"].upper()] += int(row[amount_key])
    return dict(out)


def monthly_equivalent_minor(amount_minor: int, cycle: str, cycle_days: int | None = None) -> int:
    """Approximate recurring monthly cost while preserving original currency."""
    if cycle == "daily":
        factor = Decimal(365) / Decimal(12)
    elif cycle == "weekly":
        factor = Decimal(52) / Decimal(12)
    elif cycle == "monthly":
        factor = Decimal(1)
    elif cycle == "days30":
        factor = Decimal(365) / Decimal(12 * 30)
    elif cycle == "days31":
        factor = Decimal(365) / Decimal(12 * 31)
    elif cycle == "quarterly":
        factor = Decimal(1) / Decimal(3)
    elif cycle == "semiannual":
        factor = Decimal(1) / Decimal(6)
    elif cycle == "yearly":
        factor = Decimal(1) / Decimal(12)
    elif cycle == "custom" and cycle_days:
        factor = Decimal(365) / Decimal(12 * cycle_days)
    else:
        factor = Decimal(0)
    return int((Decimal(amount_minor) * factor).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def annual_equivalent_minor(amount_minor: int, cycle: str, cycle_days: int | None = None) -> int:
    return monthly_equivalent_minor(amount_minor, cycle, cycle_days) * 12


def ip_change_totals(rows: Iterable[dict]) -> dict[str, int]:
    """All IP change fees, including prepaid wallet consumption."""
    totals: dict[str, int] = defaultdict(int)
    for row in rows:
        if row.get("kind") in {"ip_change", "ip_change_balance"}:
            totals[row["currency"].upper()] += int(row["amount_minor"])
    return dict(totals)


def payment_kind_label(row: dict) -> str:
    return {"ip_change": "Смена IP", "ip_change_balance": "Смена IP · с баланса"}.get(row.get("kind"), "")
