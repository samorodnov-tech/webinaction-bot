from datetime import datetime, timedelta


async def test_add_user_new_and_existing(db):
    assert await db.add_user(1, "nik", "Никита") is True
    assert await db.add_user(1, "nik2", "Никита") is False  # повторный /start
    assert await db.get_active_user_ids() == [1]


async def test_blocked_user_excluded_and_restored(db):
    await db.add_user(1, None, "A")
    await db.add_user(2, None, "B")
    await db.set_blocked(2)
    assert await db.get_active_user_ids() == [1]
    await db.add_user(2, None, "B")  # снова нажал /start — разблокирован
    assert sorted(await db.get_active_user_ids()) == [1, 2]


async def test_add_lead_and_last_leads(db):
    ids = []
    for i in range(12):
        ids.append(
            await db.add_lead(1, "nik", f"Имя{i}", "bot", "описание задачи", "+79001234567",
                              created_at=1_000_000 + i)
        )
    assert ids == list(range(1, 13))
    last = await db.get_last_leads(10)
    assert len(last) == 10
    assert last[0]["name"] == "Имя11"  # самые новые сверху
    assert last[0]["project_type"] == "bot"


async def test_stats_periods(db):
    now = datetime(2026, 12, 3, 15, 0)
    today = now.timestamp()
    three_days_ago = (now - timedelta(days=3)).timestamp()
    month_ago = (now - timedelta(days=30)).timestamp()

    await db.add_user(1, None, "A", created_at=today)
    await db.add_user(2, None, "B", created_at=three_days_ago)
    await db.add_user(3, None, "C", created_at=month_ago)
    await db.set_blocked(3)
    for ts in (today, today, three_days_ago, month_ago):
        await db.add_lead(1, None, "Имя", "site", "описание задачи", "@nikita", created_at=ts)

    stats = await db.get_stats(now=now)
    assert stats == {
        "users_total": 3,
        "users_active": 2,
        "users_today": 1,
        "users_week": 2,
        "leads_total": 4,
        "leads_today": 2,
        "leads_week": 3,
    }


async def test_migration_adds_budget_to_old_database(tmp_path):
    """Старая база без колонки budget после init() получает её, данные не теряются."""
    import aiosqlite

    from database import Database

    path = tmp_path / "old.db"
    async with aiosqlite.connect(path) as conn:
        await conn.execute(
            "CREATE TABLE leads (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, "
            "username TEXT, name TEXT NOT NULL, project_type TEXT NOT NULL, "
            "description TEXT NOT NULL, contact TEXT NOT NULL, created_at REAL NOT NULL)"
        )
        await conn.execute(
            "INSERT INTO leads (user_id, name, project_type, description, contact, created_at) "
            "VALUES (1, 'Старая', 'site', 'старая заявка', '@old_user', 1)"
        )
        await conn.commit()

    db = Database(path)
    await db.init()
    await db.init()  # повторный запуск не должен падать
    await db.add_lead(2, None, "Новая", "bot", "новая заявка", "@new_user", budget="gt200")

    leads = await db.get_last_leads()
    assert {lead["name"]: lead["budget"] for lead in leads} == {"Старая": "", "Новая": "gt200"}
