"""Демонстрация работы всех функций курсовой."""
import json

from typing import Any, cast

from src import reports, services, views
from src.utils import read_transactions_excel, setup_logging


FILE = "data/operations.xlsx"


with open("user_settings.json", encoding="utf-8") as settings_file:
    settings = json.load(settings_file)

setup_logging()
df = read_transactions_excel(FILE)

# Веб-страницы
print(views.main_page("2020-05-20 14:30:00", FILE, settings))
print(views.events_page("2020-05-20", FILE, settings, period="M"))

# Сервисы
print(services.profitable_cashback_categories(df, 2020, 5))
records = cast(list[dict[str, Any]], df.to_dict("records"))
print(services.investment_bank("2020-05", records, 50))
print(services.simple_search(df, "перевод"))
print(services.phone_number_search(df))
print(services.transfers_to_persons(df))

# Отчёты
print(reports.spending_by_category(df, "Супермаркеты", "2020-06-01"))
print(reports.spending_by_weekday(df, "2020-06-01"))
print(reports.spending_by_workday(df, "2020-06-01"))
