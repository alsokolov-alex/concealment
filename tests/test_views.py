"""Тесты веб-страниц «Главная» и «События»."""
import json

import pandas as pd
import pytest

from src import views


@pytest.fixture
def sample_df():
    """Тестовый набор транзакций: две карты, статус FAILED, отрицательные суммы (поступления)."""
    return pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(
                [
                    "20.05.2020 15:30:00",
                    "19.05.2020 10:00:00",
                    "18.05.2020 12:00:00",
                    "17.05.2020 09:00:00",
                    "16.05.2020 18:00:00",
                    "15.05.2020 11:00:00",
                    "14.05.2020 13:00:00",
                    "01.05.2020 08:00:00",
                ]
            ),
            "Номер карты": ["7165", "7165", "5229", "7165", "5229", "7165", "5229", "7165"],
            "Статус": ["OK", "OK", "OK", "FAILED", "OK", "OK", "OK", "OK"],
            "Сумма платежа": [5000.0, 1500.0, -20000.0, 700.0, 300.0, 200.0, 100.0, 50.0],
            "Кешбэк": [50.0, 15.0, 0.0, 7.0, 3.0, 2.0, 1.0, 0.5],
            "Категория": ["Супермаркеты", "Переводы", "Пополнения", "Транспорт", "Развлечения",
                          "Кафе", "Аптеки", "Дом"],
            "Описание": ["Пятёрочка", "Валерий А.", "Зарплата", "Метро", "Кино", "Кофейня", "Аптека", "Магазин"],
        }
    )


@pytest.fixture
def patched_apis(monkeypatch):
    """Подменяет курсы валют и акции стабильными значениями."""
    monkeypatch.setattr(views, "get_currency_rates", lambda currencies: [{"currency": c, "rate": 90.0}
                                                                         for c in currencies])
    monkeypatch.setattr(views, "get_stock_prices", lambda stocks: [{"stock": s, "price": 100.0} for s in stocks])


def test_main_page_greeting_afternoon(patched_apis, monkeypatch, sample_df):
    monkeypatch.setattr(views, "read_transactions_excel", lambda path: sample_df)
    answer = json.loads(views.main_page("2020-05-20 14:30:00", "any.xlsx", {}))
    assert answer["greeting"] == "Добрый день"


@pytest.mark.parametrize(
    "time_str, expected",
    [
        ("2020-05-20 07:00:00", "Доброе утро"),
        ("2020-05-20 12:00:00", "Добрый день"),
        ("2020-05-20 19:00:00", "Добрый вечер"),
        ("2020-05-20 02:00:00", "Доброй ночи"),
    ],
)
def test_greetings(patched_apis, monkeypatch, sample_df, time_str, expected):
    monkeypatch.setattr(views, "read_transactions_excel", lambda path: sample_df)
    answer = json.loads(views.main_page(time_str, "any.xlsx", {}))
    assert answer["greeting"] == expected


def test_main_page_cards_info(patched_apis, monkeypatch, sample_df):
    monkeypatch.setattr(views, "read_transactions_excel", lambda path: sample_df)
    answer = json.loads(views.main_page("2020-05-20 14:30:00", "any.xlsx", {}))

    cards = {card["last_digits"]: card for card in answer["cards"]}
    # FAILED-транзакция (700) не учитывается: 5000 + 1500 + 200 + 50 = 6750
    assert cards["7165"]["total_spent"] == 6750.0
    assert cards["7165"]["cashback"] == 67.5
    assert cards["5229"]["total_spent"] == 400.0
    assert cards["5229"]["cashback"] == 4.0


def test_main_page_top_five_sorted_desc(patched_apis, monkeypatch, sample_df):
    monkeypatch.setattr(views, "read_transactions_excel", lambda path: sample_df)
    answer = json.loads(views.main_page("2020-05-20 14:30:00", "any.xlsx", {}))

    top = answer["top_transactions"]
    assert len(top) == 5  # FAILED не попадает в топ
    amounts = [item["amount"] for item in top]
    assert amounts == sorted(amounts, reverse=True)
    assert set(top[0].keys()) == {"date", "amount", "category", "description"}
    assert top[0]["date"] == "20.05.2020"  # формат dd.mm.yyyy


def test_main_page_currencies_and_stocks(patched_apis, monkeypatch, sample_df):
    monkeypatch.setattr(views, "read_transactions_excel", lambda path: sample_df)
    settings = {"user_currencies": ["USD", "EUR"], "user_stocks": ["AAPL", "MSFT"]}
    answer = json.loads(views.main_page("2020-05-20 14:30:00", "any.xlsx", settings))

    assert {rate["currency"] for rate in answer["currency_rates"]} == {"USD", "EUR"}
    assert all(rate["rate"] > 0 for rate in answer["currency_rates"])
    assert {stock["stock"] for stock in answer["stock_prices"]} == {"AAPL", "MSFT"}
    assert all(stock["price"] > 0 for stock in answer["stock_prices"])


def test_events_page_expenses_grouping(patched_apis, monkeypatch, sample_df):
    monkeypatch.setattr(views, "read_transactions_excel", lambda path: sample_df)
    answer = json.loads(views.events_page("2020-05-20", "any.xlsx", {}, period="M"))

    expenses = answer["expenses"]
    assert expenses["total_amount"] == 6800  # 6750 OK-расходов + 50 от 01.05 (карта 7165)
    # Переводы выделены отдельно
    assert "Переводы" in expenses["transfers_and_cash"]
    assert "Переводы" not in expenses["main"]
    # Поступления: -20000 → 20000, округлено до целого
    assert answer["income"]["total_amount"] == 20000


def test_events_page_top_seven_and_rest(patched_apis, monkeypatch):
    """Девять категорий: в «Основные» попадает ровно 7 + «Остальное»."""
    df = pd.DataFrame(
        {
            "Дата операции": pd.date_range("2020-05-01", periods=9),
            "Номер карты": ["1111"] * 9,
            "Статус": ["OK"] * 9,
            "Сумма платежа": [1000.0, 900.0, 800.0, 700.0, 600.0, 500.0, 400.0, 300.0, 200.0],
            "Кешбэк": [0.0] * 9,
            "Категория": [f"Категория {i}" for i in range(9)],
            "Описание": ["Тест"] * 9,
        }
    )
    monkeypatch.setattr(views, "read_transactions_excel", lambda path: df)
    answer = json.loads(views.events_page("2020-05-20", "any.xlsx", {}))

    main = answer["expenses"]["main"]
    assert len(main) == 8  # 7 категорий + «Остальное»
    assert main["Остальное"] == 500  # 300 + 200
    assert list(main.items())[:1] == [("Категория 0", 1000)]  # сортировка по убыванию


@pytest.mark.parametrize(
    "period, expected_days",
    [
        ("W", 3),  # с понедельника недели 18.05 по 20.05
        ("M", 8),  # с 01.05 по 20.05
        ("Y", 8),
        ("ALL", 8),
    ],
)
def test_events_page_periods(patched_apis, monkeypatch, sample_df, period, expected_days):
    monkeypatch.setattr(views, "read_transactions_excel", lambda path: sample_df)
    answer = json.loads(views.events_page("2020-05-20 12:00:00", "any.xlsx", {}, period=period))
    count = sum(v for section in ("main", "transfers_and_cash") for v in answer["expenses"][section].values())
    assert count == expected_days * 100  # суммы в тестовых данных кратны 100
