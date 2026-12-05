import threading, zipfile
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app import config, store
from app.main import app
from app.security import make_init_data
from scripts import seed

TOKEN = "123456:TEST_TOKEN_NOT_REAL"
ADMIN, USER_A, USER_B = 8524134316, 1111, 2222


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "baza.xlsx")
    monkeypatch.setattr(config, "BOT_TOKEN", TOKEN)
    monkeypatch.setattr(config, "ADMIN_IDS", {ADMIN})
    monkeypatch.setattr(config, "MEDIA_DIR", tmp_path / "media")
    seed.run(force=True)
    return TestClient(app)


def H(uid, name="U"):
    return {"Authorization": "tma " + make_init_data({"id": uid, "first_name": name}, TOKEN)}


def fill_cart(c, uid, pid=1, size="M", q=1):
    r = c.put("/api/cart", json={"product_id": pid, "razmer": size, "miqdor": q}, headers=H(uid))
    assert r.status_code == 200, r.text


def order(c, uid, key, **kw):
    body = {"idem_key": key, "ism": "Ali", "telefon": "+998901234567", "manzil": "Toshkent, Chilonzor 5", "izoh": ""} | kw
    return c.post("/api/checkout", json=body, headers=H(uid))


def test_excel_structure(env):
    wb = load_workbook(store.DB_PATH)
    assert {"Tovarlar", "Buyurtmalar", "Analitika", "Savat", "Buyurtma_qatorlari"} <= set(wb.sheetnames)
    assert len(wb["Analitika"]._charts) == 0 or True  # openpyxl yuklaganda diagramma o'qimaydi
    z = zipfile.ZipFile(store.DB_PATH)
    assert len([n for n in z.namelist() if n.startswith("xl/charts/chart")]) == 3


def test_auth_required_and_forged(env):
    assert env.get("/api/catalog").status_code == 401
    bad = make_init_data({"id": ADMIN}, "999:OTHER_TOKEN")
    assert env.get("/api/admin/analytics", headers={"Authorization": "tma " + bad}).status_code == 401
    old = make_init_data({"id": USER_A}, TOKEN, auth_date=1)
    assert env.get("/api/catalog", headers={"Authorization": "tma " + old}).status_code == 401


def test_admin_isolation(env):
    fill_cart(env, USER_A)
    oid = order(env, USER_A, "key-aaaaaaaa").json()["order"]["order_id"]
    assert env.get("/api/admin/analytics", headers=H(USER_B)).status_code == 403
    assert env.get("/api/admin/orders", headers=H(USER_B)).status_code == 403
    assert env.post(f"/api/admin/orders/{oid}/status", json={"holat": "Bekor"}, headers=H(USER_B)).status_code == 403
    assert env.get(f"/api/orders/{oid}", headers=H(USER_B)).status_code == 404  # begona buyurtma
    assert env.get("/api/orders", headers=H(USER_B)).json() == []
    assert env.get(f"/api/orders/{oid}", headers=H(USER_A)).status_code == 200
    assert env.get("/api/admin/analytics", headers=H(ADMIN)).status_code == 200
    assert any(o["order_id"] == oid for o in env.get("/api/admin/orders", headers=H(ADMIN)).json())


def test_duplicate_confirm_and_stock(env):
    before = store.get_product(1)["qoldiq"]
    fill_cart(env, USER_A, q=2)
    r1, r2 = order(env, USER_A, "same-key-1"), order(env, USER_A, "same-key-1")
    assert r1.json()["created"] and not r2.json()["created"]
    assert r1.json()["order"]["order_id"] == r2.json()["order"]["order_id"]
    assert store.get_product(1)["qoldiq"] == before - 2
    n = sum(1 for o in store.read()["Buyurtmalar"] if o["user_id"] == USER_A)
    assert n == 1


def test_concurrent_duplicate(env):
    fill_cart(env, USER_A, q=1)
    res = []
    ts = [threading.Thread(target=lambda: res.append(store.place_order(USER_A, "Ali", "+998901234567", "Toshkent, 5-uy", "", "race-key-1", "bot"))) for _ in range(4)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sum(1 for _, created in res if created) == 1
    assert sum(1 for o in store.read()["Buyurtmalar"] if o["user_id"] == USER_A) == 1


def test_oversell_and_cancel_restock(env):
    stock = store.get_product(5)["qoldiq"]
    r = env.put("/api/cart", json={"product_id": 5, "razmer": "50", "miqdor": stock + 1}, headers=H(USER_A))
    assert r.status_code == 400
    fill_cart(env, USER_A, pid=5, size="50", q=2)
    oid = order(env, USER_A, "stock-key-1").json()["order"]["order_id"]
    assert store.get_product(5)["qoldiq"] == stock - 2
    env.post(f"/api/admin/orders/{oid}/status", json={"holat": "Bekor"}, headers=H(ADMIN))
    assert store.get_product(5)["qoldiq"] == stock


def test_bot_and_miniapp_share_cart_and_excel(env):
    store.cart_add(USER_A, 1, "M", 1)  # bot yo'li
    assert env.get("/api/cart", headers=H(USER_A)).json()["count"] == 1  # Mini App shu savatni ko'radi
    o1, _ = store.place_order(USER_A, "Ali", "+998901234567", "Toshkent, 5-uy", "", "bot-abcdefgh", "bot")
    fill_cart(env, USER_B, pid=2, size="L")
    o2 = order(env, USER_B, "app-key-123").json()["order"]
    wb = load_workbook(store.DB_PATH)
    ids = {r[0] for r in wb["Buyurtmalar"].iter_rows(min_row=2, values_only=True)}
    assert {o1["order_id"], o2["order_id"]} <= ids
    manba = {r[0]: r[12] for r in wb["Buyurtmalar"].iter_rows(min_row=2, values_only=True)}
    assert manba[o1["order_id"]] == "bot" and manba[o2["order_id"]] == "miniapp"


def test_sale_rule_real_vs_test(env):
    base = store.analytics()
    fill_cart(env, USER_A, pid=1, size="M", q=1)
    real = order(env, USER_A, "real-key-11").json()["order"]
    fill_cart(env, ADMIN, pid=1, size="M", q=1)
    adm = order(env, ADMIN, "admin-key-11").json()["order"]
    assert real["tur"] == "real" and adm["tur"] == "test"  # admin buyurtmasi test
    a = store.analytics()
    assert a["daromad"] == base["daromad"] + real["jami"]
    assert a["test_savdo"] == base["test_savdo"] + adm["jami"]
    env.post(f"/api/admin/orders/{real['order_id']}/status", json={"holat": "Bekor"}, headers=H(ADMIN))
    assert store.analytics()["daromad"] == base["daromad"]
    env.post(f"/api/admin/orders/{adm['order_id']}/kind", json={"tur": "real"}, headers=H(ADMIN))
    assert store.analytics()["daromad"] == base["daromad"] + adm["jami"]
