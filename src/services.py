"""Сервисы: кешбэк, Инвесткопилка и поиск."""
import json
import logging
import re
import pandas as pd
from functools import reduce
from math import ceil
from typing import Any, Dict, List

from pandas import DataFrame

from src.utils import DATE_FORMAT, parse_date

logger = logging.getLogger(__name__)

PHONE_PATTERN = r"(?:\+7|8)[\s\-()]*\d{3}[\s\-()]*\d{3}[\s\-()]*\d{2}[\s\-()]*\d{2}"
PERSON_TRANSFER_PATTERN = r"^[А-ЯЁ][а-яё]+\s[А-ЯЁ]\.$"
TRANSFER_CATEGORY = "Переводы"


def profitable_cashback_categories(data: DataFrame, year: int, month: int) -> str:
    """Категории, по которым в указанный месяц можно заработать больше всего кешбэка.

    Кешбэк считается как 1 рубль на каждые 100 рублей расходов.
    """
    df = data.copy()
    df["Дата операции"] = pd.to_datetime(df["Дата операции"], dayfirst=True, errors="coerce")
    mask = (df["Дата операции"].dt.year == year) & (df["Дата операции"].dt.month == month)
    df = df[mask & (df["Сумма платежа"] > 0)]

    if df.empty:
        logger.warning("За %d-%02d нет транзакций", year, month)

    # map-reduce: считаем кешбэк по каждой транзакции и складываем по категориям
    cashback_by_category: Dict[str, float] = reduce(
        lambda acc, pair: acc | {pair[0]: round(acc.get(pair[0], 0) + pair[1], 2)},
        map(
            lambda row: (row["Категория"], round(row["Сумма платежа"] / 100, 2)),
            df.to_dict("records"),
        ),
        {},
    )
    logger.info("Кешбэк по категориям за %d-%d рассчитан: %d категорий", year, month, len(cashback_by_category))
    return json.dumps(cashback_by_category, ensure_ascii=False, indent=2)


def investment_bank(month: str, transactions: List[Dict[str, Any]], limit: int) -> float:
    """Считает сумму, которая ушла бы в «Инвесткопилку» за месяц с шагом округления limit.

    month — строка 'YYYY-MM', transactions — список словарей с полями
    'Дата операции' ('YYYY-MM-DD') и 'Сумма операции' (число).
    """
    target_month = month[:7]

    def round_up(amount: float) -> float:
        return ceil(amount / limit) * limit

    saved = sum(
        round_up(tr["Сумма операции"]) - tr["Сумма операции"]
        for tr in filter(
            lambda tr: str(tr["Дата операции"]).startswith(target_month),
            transactions,
        )
        if tr["Сумма операции"] > 0
    )
    logger.info("Инвесткопилка за %s при шаге %d: %.2f", month, limit, saved)
    return float(round(saved, 2))


def simple_search(df: DataFrame, query: str) -> str:
    """Поиск транзакций по подстроке в описании или категории (без учёта регистра)."""
    query = query.lower()
    mask = (
            df["Описание"].astype(str).str.lower().str.contains(query, na=False)
            | df["Категория"].astype(str).str.lower().str.contains(query, na=False)
    )
    found = df[mask]

    result = [
        {
            "date": row["Дата операции"].strftime(DATE_FORMAT) if pd.notna(row["Дата операции"]) else "",
            "amount": float(row["Сумма платежа"]),
            "category": str(row["Категория"]),
            "description": str(row["Описание"]),
        }
        for _, row in found.iterrows()
    ]
    logger.info("Простой поиск «%s»: найдено %d транзакций", query, len(result))
    return json.dumps(result, ensure_ascii=False, indent=2)


def phone_number_search(df: DataFrame) -> str:
    """Возвращает транзакции, в описании которых есть мобильный номер."""
    has_phone = df["Описание"].astype(str).apply(lambda text: bool(re.search(PHONE_PATTERN, text)))
    found = df[has_phone]

    result = [
        {
            "date": row["Дата операции"].strftime(DATE_FORMAT) if pd.notna(row["Дата операции"]) else "",
            "amount": float(row["Сумма платежа"]),
            "category": str(row["Категория"]),
            "description": str(row["Описание"]),
        }
        for _, row in found.iterrows()
    ]
    logger.info("Поиск по телефонам: найдено %d транзакций", len(result))
    return json.dumps(result, ensure_ascii=False, indent=2)


def transfers_to_persons(df: DataFrame) -> str:
    """Возвращает транзакции категории «Переводы», где в описании есть имя и первая буква фамилии."""
    mask = (df["Категория"] == TRANSFER_CATEGORY) & (
        df["Описание"].astype(str)
        .apply(lambda text: bool(re.search(PERSON_TRANSFER_PATTERN, text)))
    )
    found = df[mask]

    result = [
        {
            "date": row["Дата операции"].strftime(DATE_FORMAT) if pd.notna(row["Дата операции"]) else "",
            "amount": float(row["Сумма платежа"]),
            "category": str(row["Категория"]),
            "description": str(row["Описание"]),
        }
        for _, row in found.iterrows()
    ]
    logger.info("Поиск переводов физлицам: найдено %d транзакций", len(result))
    return json.dumps(result, ensure_ascii=False, indent=2)
