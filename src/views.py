"""Функции генерации JSON-ответов для веб-страниц."""

import json
import logging
from typing import Dict, List, Optional

from pandas import DataFrame

from src.utils import (filter_by_period, get_cards_info, get_currency_rates, get_greeting, get_period_start,
                       get_stock_prices, get_top_transactions, parse_date, read_transactions_excel)

logger = logging.getLogger(__name__)

MAIN_CATEGORIES_COUNT = 7
TRANSFER_CATEGORIES = ["Наличные", "Переводы"]


def main_page(date_str: str, path_to_file: str, settings: Dict) -> str:
    """JSON-ответ страницы «Главная»: приветствие, карты, топ-5 транзакций, валюты, акции."""
    date = parse_date(date_str)
    df = read_transactions_excel(path_to_file)
    df = filter_by_period(df, date, date.replace(day=1))
    df = df[df["Статус"] == "OK"]

    answer = {
        "greeting": get_greeting(date),
        "cards": get_cards_info(df),
        "top_transactions": get_top_transactions(df, 5),
        "currency_rates": get_currency_rates(settings.get("user_currencies", [])),
        "stock_prices": get_stock_prices(settings.get("user_stocks", [])),
    }
    logger.info("Ответ главной страницы сформирован")
    return json.dumps(answer, ensure_ascii=False, indent=2)


def events_page(date_str: str, path_to_file: str, settings: Dict, period: str = "M") -> str:
    """JSON-ответ страницы «События» с разбивкой по периодам W/M/Y/ALL."""
    date = parse_date(date_str)
    df = read_transactions_excel(path_to_file)
    df = filter_by_period(df, date, get_period_start(date, period))
    df = df[df["Статус"] == "OK"]

    expenses = df[df["Сумма платежа"] > 0]
    income = df[df["Сумма платежа"] < 0]

    transfers = expenses[expenses["Категория"].isin(TRANSFER_CATEGORIES)]
    main_expenses = expenses[~expenses["Категория"].isin(TRANSFER_CATEGORIES)]
    grouped = main_expenses.groupby("Категория")["Сумма платежа"].sum().sort_values(ascending=False)

    main_section: Dict[str, float] = {
        str(category): round(float(value)) for category, value in grouped.head(MAIN_CATEGORIES_COUNT).items()
    }
    rest = round(float(grouped.iloc[MAIN_CATEGORIES_COUNT:].sum()))
    if rest:
        main_section["Остальное"] = rest

    transfer_section: Dict[str, float] = {
        str(category): round(float(value))
        for category, value in transfers.groupby("Категория")["Сумма платежа"]
        .sum()
        .sort_values(ascending=False)
        .items()
    }

    answer = {
        "expenses": {
            "total_amount": round(float(expenses["Сумма платежа"].sum())),
            "main": main_section,
            "transfers_and_cash": transfer_section,
        },
        "income": {
            "total_amount": round(float(abs(income["Сумма платежа"].sum()))),
            "main": {
                category: round(float(value))
                for category, value in income.groupby("Категория")["Сумма платежа"]
                .sum()
                .apply(abs)
                .sort_values(ascending=False)
                .items()
            },
        },
        "currency_rates": get_currency_rates(settings.get("user_currencies", [])),
        "stock_prices": get_stock_prices(settings.get("user_stocks", [])),
    }
    logger.info("Ответ страницы «События» сформирован, период %s", period)
    return json.dumps(answer, ensure_ascii=False, indent=2)
