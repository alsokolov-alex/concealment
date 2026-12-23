"""Отчёты с декоратором сохранения результата в файл."""

import functools
import json
import logging
import os
from datetime import datetime
from typing import Any, Callable, Optional

import pandas as pd
from pandas import DataFrame

from src.utils import parse_date

logger = logging.getLogger(__name__)

DEFAULT_REPORT_FILE = "report.json"


def report_to_file(filename: Optional[str] = None) -> Callable:
    """Декоратор: с параметром пишет отчёт в указанный файл, без параметра — в файл по умолчанию."""

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            result = func(*args, **kwargs)
            path = filename or DEFAULT_REPORT_FILE
            try:
                if isinstance(result, DataFrame):
                    result.to_json(path, orient="records", force_ascii=False, indent=2, date_format="iso")
                else:
                    with open(path, "w", encoding="utf-8") as file:
                        json.dump(result, file, ensure_ascii=False, indent=2)
                logger.info("Отчёт сохранён в %s", path)
            except OSError as error:
                logger.error("Не удалось записать отчёт: %s", error)
            return result

        return wrapper

    return decorator


def _last_three_months(df: DataFrame, date: datetime) -> DataFrame:
    """Оставляет транзакции за последние три месяца от переданной даты."""
    start = (date - pd.DateOffset(months=3)).replace(day=1)
    dates = pd.to_datetime(df["Дата операции"], dayfirst=True, errors="coerce")
    mask = (dates >= start) & (dates <= date)
    expenses: DataFrame = df[mask & (df["Сумма платежа"] > 0)].copy()
    expenses["Дата операции"] = dates[mask & (df["Сумма платежа"] > 0)]
    return expenses


@report_to_file()
def spending_by_category(transactions: DataFrame, category: str, date: Optional[str] = None) -> DataFrame:
    """Траты по категории за последние три месяца от переданной даты."""
    target_date = parse_date(date)
    expenses = _last_three_months(transactions, target_date)
    result = expenses[expenses["Категория"] == category][["Дата операции", "Сумма платежа", "Категория", "Описание"]]
    logger.info("Отчёт по категории «%s»: %d транзакций", category, len(result))
    return result


@report_to_file()
def spending_by_weekday(transactions: DataFrame, date: Optional[str] = None) -> DataFrame:
    """Средние траты по каждому дню недели за последние три месяца."""
    target_date = parse_date(date)
    expenses = _last_three_months(transactions, target_date)
    weekdays = {
        0: "Понедельник",
        1: "Вторник",
        2: "Среда",
        3: "Четверг",
        4: "Пятница",
        5: "Суббота",
        6: "Воскресенье",
    }
    expenses["День недели"] = expenses["Дата операции"].dt.day_of_week.map(weekdays)
    result = (
        expenses.groupby("День недели")["Сумма платежа"]
        .mean()
        .round(2)
        .reindex(list(weekdays.values()))
        .reset_index()
        .rename(columns={"Сумма платежа": "Средние траты"})
        .dropna()
    )
    logger.info("Отчёт по дням недели сформирован")
    return result


@report_to_file()
def spending_by_workday(transactions: DataFrame, date: Optional[str] = None) -> DataFrame:
    """Средние траты в рабочие и выходные дни за последние три месяца."""
    target_date = parse_date(date)
    expenses = _last_three_months(transactions, target_date)
    expenses["Тип дня"] = expenses["Дата операции"].dt.day_of_week.apply(lambda d: "Выходной" if d >= 5 else "Рабочий")
    result = (
        expenses.groupby("Тип дня")["Сумма платежа"]
        .mean()
        .round(2)
        .reset_index()
        .rename(columns={"Сумма платежа": "Средние траты"})
    )
    logger.info("Отчёт по типам дней сформирован")
    return result
