from core.cookie_manager import CookieManager
from models.database import Database


def test_cookie_manager_marks_invalid(tmp_path):
    db = Database(str(tmp_path / "novels.db"))
    mgr = CookieManager(db)

    mgr.save_cookie("69shuba", '[{"name":"cf_clearance","value":"x"}]', "ua", None)
    assert mgr.get_valid_cookie("69shuba") is not None

    mgr.mark_invalid("69shuba")
    assert mgr.get_valid_cookie("69shuba") is None
