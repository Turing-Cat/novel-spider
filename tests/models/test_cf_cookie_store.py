from models.database import Database


def test_save_and_get_active_cookie(tmp_path):
    db = Database(str(tmp_path / "novels.db"))

    cookie_id = db.save_site_cookie(
        site="69shuba",
        cookie_jar='[{"name":"cf_clearance","value":"x"}]',
        user_agent="ua",
        expires_at=None,
    )

    row = db.get_active_site_cookie("69shuba")
    assert cookie_id > 0
    assert row is not None
    assert row["site"] == "69shuba"
    assert row["status"] == "active"


def test_mark_cookie_invalid(tmp_path):
    db = Database(str(tmp_path / "novels.db"))
    db.save_site_cookie(
        site="69shuba",
        cookie_jar='[{"name":"cf_clearance","value":"x"}]',
        user_agent="ua",
        expires_at=None,
    )

    affected = db.mark_site_cookie_invalid("69shuba")
    row = db.get_active_site_cookie("69shuba")

    assert affected == 1
    assert row is None
