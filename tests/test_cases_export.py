"""Кейсы в Mini App (webapp/cases.json) должны совпадать с content.PORTFOLIO.

Если тест упал — вы поменяли кейсы в content.py и забыли запустить
python scripts/export_cases.py
"""
import importlib.util
import json

from config import BASE_DIR
from utils.calculator import load_pricing

SCRIPT = BASE_DIR / "scripts" / "export_cases.py"
spec = importlib.util.spec_from_file_location("export_cases", SCRIPT)
export_cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export_cases)


def test_cases_json_is_up_to_date():
    saved = json.loads(export_cases.CASES_JSON.read_text(encoding="utf-8"))
    assert saved == export_cases.build_cases(), "Запустите: python scripts/export_cases.py"


def test_case_images_exist():
    for case in export_cases.build_cases():
        for src in filter(None, [case["cover"], *case["gallery"]]):
            assert (export_cases.WEBAPP_DIR / src).is_file(), f"Нет картинки {src}"


def test_calc_type_is_known():
    types = load_pricing()["types"]
    for case in export_cases.build_cases():
        assert not case["calc_type"] or case["calc_type"] in types, case["title"]
