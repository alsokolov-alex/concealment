import pytest

from src.main import Category, Product


@pytest.fixture(autouse=True)
def reset_counters():
    Category.category_count = 0
    Category.product_count = 0
    yield


@pytest.fixture
def products():
    return [
        Product("Samsung Galaxy S23", "256 ГБ, серый", 85000.0, 5),
        Product("iPhone 14", "128 ГБ, синий", 90000.0, 3),
    ]


def test_product_init(products):
    product = products[0]
    assert product.name == "Samsung Galaxy S23"
    assert product.description == "256 ГБ, серый"
    assert product.price == 85000.0
    assert product.quantity == 5


def test_category_init(products):
    category = Category("Смартфоны", "Мобильные телефоны", products)
    assert category.name == "Смартфоны"
    assert category.description == "Мобильные телефоны"
    assert category.products == products
    assert isinstance(category.products, list)


def test_counters(products):
    Category("Смартфоны", "Мобильные телефоны", products)
    assert Category.category_count == 1
    assert Category.product_count == len(products)


def test_counters_accumulate(products):
    Category("Смартфоны", "Мобильные телефоны", products)
    Category("Ноутбуки", "Портативные компьютеры", [products[0]])
    assert Category.category_count == 2
    assert Category.product_count == 3
