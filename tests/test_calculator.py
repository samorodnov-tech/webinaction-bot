import json
import shutil
import subprocess

import pytest

from utils.calculator import PRICING_PATH, describe, estimate, load_pricing, parse_request
from utils.validators import ValidationError

CASES = [
    ("landing", [], "normal"),
    ("landing", ["design", "seo"], "fast"),
    ("bot", ["payments", "crm", "miniapp", "ai"], "normal"),
    ("webapp", ["account", "payments"], "fast"),
    ("automation", ["crm"], "fast"),
    ("shop", ["design", "cms", "payments", "crm", "account", "seo", "multilang"], "fast"),
]


def payload(**overrides):
    data = {"v": 1, "type": "bot", "options": ["payments"], "urgency": "normal",
            "name": "Никита", "contact": "@nikita_dev", "comment": ""}
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


def test_base_estimate_matches_pricing():
    e = estimate("landing", [], "normal")
    assert (e.price_min, e.price_max, e.weeks_min, e.weeks_max) == (25000, 45000, 1, 2)


def test_options_and_urgency():
    e = estimate("landing", ["design", "seo"], "fast")
    # (25+10+5) * 1.3 = 52 тыс. → 50 тыс.; (45+25+15) * 1.3 = 110.5 тыс. → 110 тыс.
    assert (e.price_min, e.price_max) == (50000, 110000)
    # недели: (1+1+0) * 0.7 = 1.4 → 1; (2+1+0) * 0.7 = 2.1 → 2
    assert (e.weeks_min, e.weeks_max) == (1, 2)


def test_every_option_of_every_type_exists():
    pricing = load_pricing()
    for key, t in pricing["types"].items():
        for option in t["options"]:
            assert option in pricing["options"], f"{key}: нет дополнения {option}"


def test_parse_valid_request():
    req = parse_request(payload(options=["payments", "payments"], contact="8 900 123 45 67"))
    assert req.type == "bot" and req.options == ["payments"]  # дубли убраны
    assert req.contact == "+79001234567"


@pytest.mark.parametrize(
    "raw",
    [
        "не json",
        json.dumps([1, 2]),
        payload(v=2),
        payload(type="space_station"),
        payload(options=["account"]),  # у бота нет личного кабинета в списке
        payload(options="payments"),
        payload(urgency="yesterday"),
        payload(name="1"),
        payload(contact="позвоните"),
        payload(comment="а" * 501),
    ],
)
def test_parse_rejects_bad_data(raw):
    with pytest.raises(ValidationError):
        parse_request(raw)


def test_price_from_client_is_ignored():
    """Даже если клиент пришлёт свою цену, бот считает сам."""
    req = parse_request(payload(price_min=1, price_max=1))
    text = describe(req, estimate(req.type, req.options, req.urgency))
    assert "25 000 ₽" in text  # 15 000 + 10 000 за оплату


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js не установлен")
def test_js_and_python_formulas_match():
    """Запускаем webapp/calc.js через Node и сверяем с Python на тех же входных данных."""
    calc_js = PRICING_PATH.parent / "calc.js"
    script = (
        f"const c = require({json.dumps(str(calc_js))});"
        f"const p = require({json.dumps(str(PRICING_PATH))});"
        f"const cases = {json.dumps(CASES)};"
        "console.log(JSON.stringify(cases.map(([t, o, u]) => c.estimate(p, t, o, u))));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    js = json.loads(out.stdout)
    for (t, o, u), j in zip(CASES, js, strict=True):
        py = estimate(t, o, u)
        assert (j["priceMin"], j["priceMax"], j["weeksMin"], j["weeksMax"]) == (
            py.price_min, py.price_max, py.weeks_min, py.weeks_max
        ), (t, o, u)
