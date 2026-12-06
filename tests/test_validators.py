import pytest

from utils.validators import (
    ValidationError,
    validate_contact,
    validate_description,
    validate_name,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Никита", "Никита"),
        ("  Анна   Мария ", "Анна Мария"),
        ("Jean-Luc", "Jean-Luc"),
        ("O'Brien", "O'Brien"),
        ("Ли", "Ли"),
    ],
)
def test_name_valid(raw, expected):
    assert validate_name(raw) == expected


@pytest.mark.parametrize(
    "raw", ["А", "", "   ", "x" * 51, "Никита123", "<b>Вася</b>", "--", "/start"]
)
def test_name_invalid(raw):
    with pytest.raises(ValidationError):
        validate_name(raw)


def test_description_bounds():
    assert validate_description("  Нужен сайт для кафе  ") == "Нужен сайт для кафе"
    with pytest.raises(ValidationError):
        validate_description("коротко")
    with pytest.raises(ValidationError):
        validate_description("а" * 1001)
    assert len(validate_description("а" * 1000)) == 1000


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("+7 900 123-45-67", "+79001234567"),
        ("8 (900) 123-45-67", "+79001234567"),
        ("79001234567", "+79001234567"),
        ("@nikita_dev", "@nikita_dev"),
        ("https://t.me/nikita_dev", "@nikita_dev"),
        ("t.me/nikita_dev", "@nikita_dev"),
        ("Nikita@Mail.RU", "nikita@mail.ru"),
    ],
)
def test_contact_valid(raw, expected):
    assert validate_contact(raw) == expected


@pytest.mark.parametrize("raw", ["позвоните мне", "123", "@ab", "mail@", "+7 900", "@1abcdef"])
def test_contact_invalid(raw):
    with pytest.raises(ValidationError):
        validate_contact(raw)


def test_content_texts_render():
    """Услуги и контакты собираются без ошибок, пустой контакт скрыт."""
    from content import CONTACTS, SERVICES
    from utils.formatting import contacts_text, services_text

    text = services_text()
    assert all(s["title"] in text for s in SERVICES)
    assert "⏱" in text
    contacts = contacts_text()
    assert CONTACTS["phone"] in contacts
    assert "Сайт:" not in contacts
