from datetime import datetime

import pytest

from src.utils import get_greeting


@pytest.mark.parametrize(
    "hour, expected",
    [
        (7, "Доброе утро"),
        (11, "Доброе утро"),
        (12, "Добрый день"),
        (17, "Добрый день"),
        (18, "Добрый вечер"),
        (22, "Добрый вечер"),
        (23, "Доброй ночи"),
        (5, "Доброй ночи"),
    ],
)
def test_greeting(hour, expected):
    assert get_greeting(datetime(2024, 1, 1, hour)) == expected
