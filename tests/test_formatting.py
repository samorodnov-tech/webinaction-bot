from utils.formatting import budget_label


def test_budget_label_new_and_old_keys():
    assert budget_label("30_80") == "30–80 тыс. ₽"
    # заявки, сохранённые до смены цен, показываются со старой подписью
    assert budget_label("150_500") == "150–500 тыс. ₽"
    assert budget_label("") == "—"
    assert budget_label(None) == "—"
    assert budget_label("что-то своё") == "что-то своё"
