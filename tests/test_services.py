"""Тесты сервисов: кешбэк, Инвесткопилка и три поиска."""

import json

import pandas as pd
import pytest

from src import services


@pytest.fixture
def transactions_df():
    return pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(
                [
                    "20.05.2020 15:30:00",
                    "19.05.2020 10:00:00",
                    "18.04.2020 12:00:00",
                    "17.05.2020 09:00:00",
                ],
                format="%d.%m.%Y %H:%M:%S",
                dayfirst=True,
            ),
            "Сумма платежа": [5000.0, 1500.0, 700.0, 300.0],
            "Категория": ["Супермаркеты", "Переводы", "Супермаркеты", "Транспорт"],
            "Описание": ["Пятёрочка", "Валерий А.", "Магнит", "Метро"],
        }
    )


def test_profitable_cashback_categories(transactions_df):
    result = json.loads(services.profitable_cashback_categories(transactions_df, 2020, 5))
    # Только транзакции за май: 5000/100 + 1500/100 + 300/100
    assert result == {"Супермаркеты": 50.0, "Переводы": 15.0, "Транспорт": 3.0}


def test_profitable_cashback_empty_month(transactions_df):
    result = json.loads(services.profitable_cashback_categories(transactions_df, 2021, 1))
    assert result == {}


def test_investment_bank_example_from_task():
    """Пример из задания: покупка 1712 при шаге 50 даёт 38 в копилку."""
    transactions = [{"Дата операции": "2020-05-20", "Сумма операции": 1712}]
    assert services.investment_bank("2020-05", transactions, 50) == 38.0


@pytest.mark.parametrize(
    "limit, expected",
    [
        (10, 22.0),  # (1720-1712) + (1000-991) + (350-345)
        (50, 52.0),
        (100, 152.0),
    ],
)
def test_investment_bank_limits(limit, expected):
    transactions = [
        {"Дата операции": "2020-05-01", "Сумма операции": 1712},
        {"Дата операции": "2020-05-15", "Сумма операции": 991},
        {"Дата операции": "2020-05-20", "Сумма операции": 345},
    ]
    assert services.investment_bank("2020-05", transactions, limit) == expected


def test_investment_bank_filters_other_months():
    transactions = [
        {"Дата операции": "2020-05-01", "Сумма операции": 1712},
        {"Дата операции": "2020-06-01", "Сумма операции": 500},
    ]
    assert services.investment_bank("2020-05", transactions, 10) == 8.0  # только май


def test_investment_bank_empty():
    assert services.investment_bank("2020-05", [], 10) == 0.0


def test_simple_search_case_insensitive(transactions_df):
    result = json.loads(services.simple_search(transactions_df, "ПЯТЁРОЧКА"))
    assert len(result) == 1
    assert result[0]["description"] == "Пятёрочка"


def test_simple_search_by_category(transactions_df):
    result = json.loads(services.simple_search(transactions_df, "супер"))
    assert len(result) == 2


def test_simple_search_no_results(transactions_df):
    assert json.loads(services.simple_search(transactions_df, "билет на луну")) == []


@pytest.mark.parametrize(
    "description, found",
    [
        ("Я МТС +7 921 11-22-33", True),
        ("Тинькофф Мобайл +7 995 555-55-55", True),
        ("МТС Mobile 89000000000", True),
        ("8(900)000-00-00", True),
        ("Перевод без телефона", False),
    ],
)
def test_phone_number_search(description, found):
    df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(["20.05.2020 15:30:00"], format="%d.%m.%Y %H:%M:%S", dayfirst=True),
            "Сумма платежа": [100.0],
            "Категория": ["Связь"],
            "Описание": [description],
        }
    )
    result = json.loads(services.phone_number_search(df))
    assert (len(result) == 1) is found


def test_transfers_to_persons():
    df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(
                ["20.05.2020", "19.05.2020", "18.05.2020", "17.05.2020"], format="%d.%m.%Y", dayfirst=True
            ),
            "Сумма платежа": [500.0, 1000.0, 700.0, 300.0],
            "Категория": ["Переводы", "Переводы", "Переводы", "Супермаркеты"],
            "Описание": ["Валерий А.", "Сергей Захаров", "Магнит", "Пятёрочка"],
        }
    )
    result = json.loads(services.transfers_to_persons(df))
    assert len(result) == 1  # «Сергей Захаров» — полное имя, не подходит
    assert result[0]["description"] == "Валерий А."
