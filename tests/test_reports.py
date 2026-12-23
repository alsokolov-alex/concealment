"""Тесты отчётов и декоратора записи в файл."""

import json
from datetime import datetime

import pandas as pd
import pytest

from src import reports


@pytest.fixture
def expenses_df():
    """Траты за март–июнь 2020: рабочий день и выходной, три категории."""
    return pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(
                [
                    "01.03.2020",  # воскресенье
                    "10.03.2020",  # вторник
                    "15.04.2020",  # среда
                    "20.04.2020",  # понедельник
                    "01.06.2020",  # понедельник
                    "10.06.2020",  # среда
                    "01.09.2019",  # вне трёхмесячного окна
                ],
                format="%d.%m.%Y",
                dayfirst=True,
            ),
            "Сумма платежа": [100.0, 300.0, 500.0, 700.0, 1000.0, 200.0, 9999.0],
            "Категория": ["Кафе", "Супермаркеты", "Супермаркеты", "Транспорт", "Супермаркеты", "Кафе", "Дом"],
            "Описание": ["Кофе", "Пятёрочка", "Магнит", "Метро", "Ашан", "Пекарня", "Мебель"],
        }
    )


@pytest.fixture
def report_file(tmp_path, monkeypatch):
    """Перенаправляет файл отчёта по умолчанию во временную папку."""
    path = tmp_path / "report.json"
    monkeypatch.setattr(reports, "DEFAULT_REPORT_FILE", str(path))
    return path


def test_spending_by_category_filters_three_months(expenses_df):
    result = reports.spending_by_category(expenses_df, "Супермаркеты", "2020-06-01 12:00:00")
    # Окно: 01.03.2020–01.06.2020, категория «Супермаркеты»: 10.03, 15.04, 01.06
    assert list(result["Сумма платежа"]) == [300.0, 500.0, 1000.0]
    assert set(result.columns) == {"Дата операции", "Сумма платежа", "Категория", "Описание"}


def test_spending_by_category_date_boundary_inclusive(expenses_df):
    """Транзакция ровно на нижней границе трёх месяцев (01.03.2020) попадает в отчёт."""
    result = reports.spending_by_category(expenses_df, "Кафе", "2020-06-01 00:00:00")
    assert list(result["Сумма платежа"]) == [100.0]


def test_spending_by_category_unknown(expenses_df):
    result = reports.spending_by_category(expenses_df, "Несуществующая", "2020-06-01")
    assert len(result) == 0


def test_spending_by_weekday(expenses_df):
    result = reports.spending_by_weekday(expenses_df, "2020-06-20")
    grouped = dict(zip(result["День недели"], result["Средние траты"]))
    assert grouped["Вторник"] == 300.0
    assert grouped["Среда"] == (500.0 + 200.0) / 2
    assert grouped["Понедельник"] == (700.0 + 1000.0) / 2
    assert grouped["Воскресенье"] == 100.0


def test_spending_by_workday(expenses_df):
    result = reports.spending_by_workday(expenses_df, "2020-06-20")
    grouped = dict(zip(result["Тип дня"], result["Средние траты"]))
    # Рабочие: 300+500+700+1000+200 = 2700 / 5; выходные: 100
    assert grouped["Рабочий"] == 540.0
    assert grouped["Выходной"] == 100.0


def test_decorator_without_parameter(expenses_df, report_file):
    reports.spending_by_category(expenses_df, "Кафе", "2020-06-01")
    assert report_file.exists()
    data = json.loads(report_file.read_text(encoding="utf-8"))
    assert len(data) == 1


def test_decorator_with_parameter(expenses_df, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    decorated = reports.report_to_file("custom_report.json")(reports.spending_by_workday.__wrapped__)
    decorated(expenses_df, "2020-06-20")
    saved = tmp_path / "custom_report.json"
    assert saved.exists()
    data = json.loads(saved.read_text(encoding="utf-8"))
    assert "Тип дня" in data[0]
