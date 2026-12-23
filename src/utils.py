"""Вспомогательные функции проекта."""

import logging
import re
from datetime import datetime
from typing import Dict, List, Optional, cast

import pandas as pd
import requests

logger = logging.getLogger(__name__)

DATE_FORMAT = "%d.%m.%Y"


def setup_logging() -> None:
    """Настраивает логирование в файл и консоль."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler("app.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def read_transactions_excel(path: str) -> pd.DataFrame:
    """Читает транзакции из Excel-файла и приводит типы."""
    logger.info("Чтение файла %s", path)
    df = pd.read_excel(path)
    df["Дата операции"] = pd.to_datetime(df["Дата операции"], dayfirst=True, errors="coerce")
    df["Сумма платежа"] = pd.to_numeric(df["Сумма платежа"], errors="coerce").fillna(0)
    df["Кешбэк"] = pd.to_numeric(df["Кешбэк"], errors="coerce").fillna(0)
    df["Номер карты"] = df["Номер карты"].astype(str).str.strip()
    logger.info("Загружено %d транзакций", len(df))
    return df


def filter_by_period(df: pd.DataFrame, date: datetime, start: datetime) -> pd.DataFrame:
    """Оставляет транзакции за дни от start до date включительно (время суток не учитывается)."""
    dates = df["Дата операции"].dt.normalize()
    mask = (dates >= pd.Timestamp(start).normalize()) & (dates <= pd.Timestamp(date).normalize())
    return cast(pd.DataFrame, df[mask].copy())


def get_period_start(date: datetime, period: str) -> datetime:
    """Начало периода: W — неделя, M — месяц, Y — год, ALL — самая ранняя дата."""
    if period == "W":
        return date - pd.Timedelta(days=date.weekday())
    if period == "M":
        return date.replace(day=1)
    if period == "Y":
        return date.replace(month=1, day=1)
    return datetime(2000, 1, 1)  # ALL — берём всё до указанной даты


def get_greeting(date: datetime) -> str:
    """Приветствие по времени суток (06–11:59 утро, 12–17:59 день, 18–22:59 вечер, иначе ночь)."""
    hour = date.hour
    if 6 <= hour < 12:
        return "Доброе утро"
    if 12 <= hour < 18:
        return "Добрый день"
    if 18 <= hour < 23:
        return "Добрый вечер"
    return "Доброй ночи"


def get_cards_info(df: pd.DataFrame) -> List[Dict]:
    """Расходы и кешбэк по каждой карте."""
    cards = []
    for card, group in df.groupby("Номер карты"):
        if not re.fullmatch(r"\d{4}", str(card)):
            continue
        expenses = group.loc[group["Сумма платежа"] > 0, "Сумма платежа"].sum()
        cashback = round(expenses / 100, 2)
        cards.append({"last_digits": card, "total_spent": round(expenses, 2), "cashback": cashback})
    return cards


def get_top_transactions(df: pd.DataFrame, top_n: int = 5) -> List[Dict]:
    """Топ-N транзакций по сумме платежа."""
    top = df.nlargest(top_n, "Сумма платежа")
    result = []
    for _, row in top.iterrows():
        result.append(
            {
                "date": row["Дата операции"].strftime(DATE_FORMAT),
                "amount": float(row["Сумма платежа"]),
                "category": str(row["Категория"]),
                "description": str(row["Описание"]),
            }
        )
    return result


def get_currency_rates(currencies: List[str]) -> List[Dict]:
    """Курс выбранных валют к рублю через открытый API (без ключа)."""
    result = []
    try:
        response = requests.get("https://open.er-api.com/v6/latest/RUB", timeout=10)
        response.raise_for_status()
        data = response.json()
        rates = data.get("rates", {})
        for currency in currencies:
            rate = rates.get(currency)
            if rate and rate > 0:
                result.append({"currency": currency, "rate": round(1 / rate, 2)})
            else:
                logger.warning("Курс для %s не найден", currency)
                result.append({"currency": currency, "rate": 0.0})
    except (requests.RequestException, ValueError) as error:
        logger.error("Ошибка при получении курсов валют: %s", error)
    return result


def get_stock_prices(stocks: List[str]) -> List[Dict]:
    """Цены акций S&P 500 через бесплатный сервис stooq (без ключа)."""
    result = []
    for stock in stocks:
        try:
            response = requests.get(
                "https://stooq.com/q/l/",
                params={"s": f"{stock.lower()}.us", "f": "sd2t2ohlcv", "h": "", "e": "csv"},
                timeout=10,
            )
            response.raise_for_status()
            price = (
                response.json() if response.headers.get("content-type", "").startswith("application/json") else None
            )
            if price is None:
                lines = response.text.strip().splitlines()
                if len(lines) >= 2:
                    price = float(lines[1].split(",")[-1])
            if price and float(price) > 0:
                result.append({"stock": stock, "price": float(price)})
            else:
                logger.warning("Цена для %s не найдена", stock)
        except (requests.RequestException, ValueError, IndexError) as error:
            logger.error("Ошибка при получении цены акции %s: %s", stock, error)
    return result


def parse_date(date_str: Optional[str]) -> datetime:
    """Разбирает строку даты. Если дата не передана, возвращает текущее время."""
    if date_str is None:
        return datetime.now()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    raise ValueError(f"Неизвестный формат даты: {date_str}")
