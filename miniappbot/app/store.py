"""baza.xlsx — yagona ma'lumot manbai. Bot ham, Mini App ham faqat shu modul orqali o'qiydi/yozadi.

Savdo qoidasi (Python va Excel formulalarida bir xil):
    SAVDO = tur == "real"  VA  holat != "Bekor"
"test" turidagi buyurtmalar (admin sinovlari, demo) alohida ko'rsatiladi va haqiqiy savdoga kirmaydi.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill

from . import config

DB_PATH: Path = config.DB_PATH
LOCK = threading.RLock()
TZ = dt.timezone(dt.timedelta(hours=5))  # Toshkent

COLS = {
    "Tovarlar": ["id", "nom", "kategoriya", "narx", "qoldiq", "razmerlar", "rasm", "tavsif", "faol"],
    "Savat": ["user_id", "product_id", "razmer", "miqdor"],
    "Buyurtmalar": ["order_id", "idem_key", "sana", "kun", "user_id", "ism", "telefon", "manzil", "izoh",
                    "jami", "holat", "tur", "manba"],
    "Buyurtma_qatorlari": ["order_id", "product_id", "nom", "kategoriya", "razmer", "miqdor", "narx", "summa"],
    "Foydalanuvchilar": ["user_id", "ism", "username", "rol", "qoshilgan"],
}
NUM = {"id", "narx", "qoldiq", "user_id", "product_id", "miqdor", "jami", "summa", "faol"}
STATUSES = ["Yangi", "Tasdiqlangan", "Yetkazildi", "Bekor"]
REAL, TEST = "real", "test"


class StoreError(Exception):
    pass


class NotFound(StoreError):
    pass


def now() -> dt.datetime:
    return dt.datetime.now(TZ)


def is_sale(o: dict) -> bool:
    return o["tur"] == REAL and o["holat"] != "Bekor"


# ---------------------------------------------------------------- fayl qatlami
def read_all() -> dict:
    db = {s: [] for s in COLS}
    if DB_PATH.exists():
        wb = load_workbook(DB_PATH)
        for s, cols in COLS.items():
            if s not in wb.sheetnames:
                continue
            ws = wb[s]
            hdr = {c.value: i for i, c in enumerate(ws[1]) if c.value}
            for row in ws.iter_rows(min_row=2, values_only=True):
                if all(v in (None, "") for v in row):
                    continue
                rec = {}
                for c in cols:
                    i = hdr.get(c)
                    v = row[i] if i is not None and i < len(row) and row[i] is not None else ""
                    if c in NUM:
                        try:
                            v = int(float(v)) if v != "" else 0
                        except (TypeError, ValueError):
                            v = 0
                    else:
                        v = str(v)
                    rec[c] = v
                db[s].append(rec)
        wb.close()
    return db


def write_all(db: dict) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    head_fill = PatternFill("solid", fgColor="141414")
    head_font = Font(bold=True, color="D1FE17")
    for s, cols in COLS.items():
        ws = wb.create_sheet(s)
        ws.append(cols + (["kun", "holat", "tur"] if s == "Buyurtma_qatorlari" else []))
        for r_i, r in enumerate(db[s], start=2):
            row = [r[c] for c in cols]
            if s == "Buyurtma_qatorlari":  # formulalar: buyurtma o'zgarsa Excel o'zi yangilaydi
                m = f"MATCH($A{r_i},Buyurtmalar!$A:$A,0)"
                row += [f"=INDEX(Buyurtmalar!$D:$D,{m})", f"=INDEX(Buyurtmalar!$K:$K,{m})",
                        f"=INDEX(Buyurtmalar!$L:$L,{m})"]
            ws.append(row)
        for c in ws[1]:
            c.fill, c.font = head_fill, head_font
        ws.freeze_panes = "A2"
        for i, _ in enumerate(ws[1], start=1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = 18
    wb["Tovarlar"].column_dimensions["B"].width = 34
    wb["Tovarlar"].column_dimensions["H"].width = 50
    _analytics_sheet(wb, db)
    wb.move_sheet("Analitika", offset=-(len(wb.sheetnames) - 1))
    tmp = DB_PATH.with_name(DB_PATH.stem + ".tmp.xlsx")
    wb.save(tmp)
    for attempt in range(6):
        try:
            os.replace(tmp, DB_PATH)
            return
        except PermissionError:  # Excel ochiq turgan bo'lishi mumkin
            time.sleep(0.5)
    raise StoreError("baza.xlsx band (Excel'da ochiq?). Faylni yoping va qayta urinib ko'ring.")


@contextmanager
def txn():
    with LOCK:
        db = read_all()
        yield db
        if db.pop("_dirty", False):
            write_all(db)


def read() -> dict:
    with LOCK:
        return read_all()


def categories(db: dict) -> list[str]:
    seen = []
    for p in db["Tovarlar"]:
        if p["kategoriya"] not in seen:
            seen.append(p["kategoriya"])
    return seen


# ---------------------------------------------------------------- Analitika (Excel)
def _analytics_sheet(wb: Workbook, db: dict) -> None:
    ws = wb.create_sheet("Analitika")
    B, Q = "Buyurtmalar", "Buyurtma_qatorlari"
    R = lambda col, sh=B: f"{sh}!${col}$2:${col}$5000"
    ws["A1"], ws["A1"].font = "SOTUVK — Analitika (formulalar jonli, baza.xlsx ma'lumotidan)", Font(bold=True, size=14)
    kpis = [
        ("Haqiqiy savdo (so'm)", f'=SUMIFS({R("J")},{R("L")},"real",{R("K")},"<>Bekor")'),
        ("Haqiqiy buyurtmalar soni", f'=COUNTIFS({R("L")},"real",{R("K")},"<>Bekor")'),
        ("O'rtacha chek", "=IF(B4=0,0,B3/B4)"),
        ("Test savdo (hisobga kirmaydi)", f'=SUMIFS({R("J")},{R("L")},"test",{R("K")},"<>Bekor")'),
        ("Bekor qilingan (haqiqiy)", f'=COUNTIFS({R("L")},"real",{R("K")},"Bekor")'),
    ]
    for i, (k, f) in enumerate(kpis, start=3):
        ws.cell(i, 1, k), ws.cell(i, 2, f)
    ws["A9"], ws["A9"].font = "Kunlik savdo (oxirgi 14 kun)", Font(bold=True)
    ws.append  # noqa
    for c, t in enumerate(["Sana", "Haqiqiy", "Test"], start=1):
        ws.cell(10, c, t).font = Font(bold=True)
    today = now().date()
    for i in range(14):
        r = 11 + i
        ws.cell(r, 1, str(today - dt.timedelta(days=13 - i)))
        for col, tur in ((2, "real"), (3, "test")):
            ws.cell(r, col, f'=SUMPRODUCT(({R("D")}=$A{r})*({R("L")}="{tur}")*({R("K")}<>"Bekor")*{R("J")})')
    cats = categories(db)
    ws["A27"], ws["B27"] = "Kategoriya", "Haqiqiy savdo"
    ws["A27"].font = ws["B27"].font = Font(bold=True)
    for i, c in enumerate(cats):
        r = 28 + i
        ws.cell(r, 1, c)
        ws.cell(r, 2, f'=SUMPRODUCT(({R("D", Q)}=$A{r})*({R("K", Q)}="real")*({R("J", Q)}<>"Bekor")*{R("H", Q)})')
    sr = 28 + len(cats) + 2
    ws.cell(sr, 1, "Holat (haqiqiy)").font = Font(bold=True)
    ws.cell(sr, 2, "Soni").font = Font(bold=True)
    for i, st in enumerate(STATUSES):
        ws.cell(sr + 1 + i, 1, st)
        ws.cell(sr + 1 + i, 2, f'=COUNTIFS({R("K")},$A{sr + 1 + i},{R("L")},"real")')
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 14

    ln = LineChart(); ln.title = "Kunlik savdo (so'm)"; ln.height, ln.width = 8, 18
    ln.add_data(Reference(ws, min_col=2, max_col=3, min_row=10, max_row=24), titles_from_data=True)
    ln.set_categories(Reference(ws, min_col=1, min_row=11, max_row=24))
    ws.add_chart(ln, "E2")
    if cats:
        bar = BarChart(); bar.type = "bar"; bar.title = "Kategoriya bo'yicha haqiqiy savdo"
        bar.height, bar.width = 8, 18
        bar.add_data(Reference(ws, min_col=2, min_row=27, max_row=27 + len(cats)), titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=1, min_row=28, max_row=27 + len(cats)))
        ws.add_chart(bar, "E19")
    pie = PieChart(); pie.title = "Buyurtma holatlari (haqiqiy)"; pie.height, pie.width = 8, 10
    pie.add_data(Reference(ws, min_col=2, min_row=sr, max_row=sr + 4), titles_from_data=True)
    pie.set_categories(Reference(ws, min_col=1, min_row=sr + 1, max_row=sr + 4))
    ws.add_chart(pie, "E36")


# ---------------------------------------------------------------- foydalanuvchi
def upsert_user(u: dict) -> None:
    uid = int(u["id"])
    name = f'{u.get("first_name", "")} {u.get("last_name", "")}'.strip() or u.get("username", "") or str(uid)
    new = {"ism": name, "username": u.get("username", "") or "",
           "rol": "admin" if uid in config.ADMIN_IDS else "mijoz"}
    with txn() as db:
        for r in db["Foydalanuvchilar"]:
            if r["user_id"] == uid:
                if any(r[k] != v for k, v in new.items()):
                    r.update(new); db["_dirty"] = True
                return
        db["Foydalanuvchilar"].append({"user_id": uid, **new, "qoshilgan": now().strftime("%Y-%m-%d %H:%M:%S")})
        db["_dirty"] = True


# ---------------------------------------------------------------- katalog
def _pub(p: dict) -> dict:
    sizes = [s.strip() for s in p["razmerlar"].split(",") if s.strip() and s.strip() != "-"] or ["Standart"]
    return {"id": p["id"], "nom": p["nom"], "kategoriya": p["kategoriya"], "narx": p["narx"],
            "qoldiq": p["qoldiq"], "razmerlar": sizes, "rasm": p["rasm"], "tavsif": p["tavsif"]}


def catalog() -> dict:
    db = read()
    prods = [_pub(p) for p in db["Tovarlar"] if p["faol"]]
    return {"kategoriyalar": [c for c in categories(db) if any(p["kategoriya"] == c for p in prods)],
            "tovarlar": prods}


def get_product(pid: int) -> dict | None:
    return next((_pub(p) for p in read()["Tovarlar"] if p["id"] == pid and p["faol"]), None)


# ---------------------------------------------------------------- savat
def _cart_view(db: dict, uid: int) -> dict:
    prods = {p["id"]: p for p in db["Tovarlar"]}
    lines = []
    for r in db["Savat"]:
        p = prods.get(r["product_id"])
        if r["user_id"] != uid or not p or not p["faol"]:
            continue
        lines.append({"product_id": p["id"], "nom": p["nom"], "kategoriya": p["kategoriya"], "razmer": r["razmer"],
                      "miqdor": r["miqdor"], "narx": p["narx"], "summa": p["narx"] * r["miqdor"],
                      "qoldiq": p["qoldiq"], "rasm": p["rasm"]})
    return {"lines": lines, "total": sum(l["summa"] for l in lines), "count": sum(l["miqdor"] for l in lines)}


def cart_get(uid: int) -> dict:
    return _cart_view(read(), uid)


def _cart_set(db: dict, uid: int, pid: int, size: str, qty: int) -> None:
    p = next((x for x in db["Tovarlar"] if x["id"] == pid and x["faol"]), None)
    if not p:
        raise NotFound("Tovar topilmadi")
    if size not in _pub(p)["razmerlar"]:
        raise StoreError("Razmer noto'g'ri")
    qty = max(0, min(int(qty), 50))
    other = sum(r["miqdor"] for r in db["Savat"] if r["user_id"] == uid and r["product_id"] == pid and r["razmer"] != size)
    if qty + other > p["qoldiq"]:
        raise StoreError(f"Omborda faqat {p['qoldiq']} dona qolgan")
    db["Savat"] = [r for r in db["Savat"] if not (r["user_id"] == uid and r["product_id"] == pid and r["razmer"] == size)]
    if qty:
        db["Savat"].append({"user_id": uid, "product_id": pid, "razmer": size, "miqdor": qty})
    db["_dirty"] = True


def cart_set(uid: int, pid: int, size: str, qty: int) -> dict:
    with txn() as db:
        _cart_set(db, uid, pid, size, qty)
        return _cart_view(db, uid)


def cart_add(uid: int, pid: int, size: str, delta: int) -> dict:
    with txn() as db:
        cur = sum(r["miqdor"] for r in db["Savat"] if r["user_id"] == uid and r["product_id"] == pid and r["razmer"] == size)
        _cart_set(db, uid, pid, size, cur + delta)
        return _cart_view(db, uid)


def cart_clear(uid: int) -> None:
    with txn() as db:
        db["Savat"] = [r for r in db["Savat"] if r["user_id"] != uid]
        db["_dirty"] = True


# ---------------------------------------------------------------- buyurtma
def _order_view(db: dict, o: dict) -> dict:
    return {**{k: o[k] for k in ("order_id", "sana", "user_id", "ism", "telefon", "manzil", "izoh", "jami", "holat", "tur", "manba")},
            "lines": [l for l in db["Buyurtma_qatorlari"] if l["order_id"] == o["order_id"]]}


def find_by_idem(uid: int, key: str) -> dict | None:
    db = read()
    o = next((o for o in db["Buyurtmalar"] if o["idem_key"] == f"{uid}:{key}"), None)
    return _order_view(db, o) if o else None


def place_order(uid: int, ism: str, telefon: str, manzil: str, izoh: str, idem_key: str, manba: str) -> tuple[dict, bool]:
    """(buyurtma, yangi_yaratildimi). Bir idem_key bilan qayta chaqirilsa dublikat yaratilmaydi."""
    ism, manzil, izoh = ism.strip(), manzil.strip(), (izoh or "").strip()[:300]
    phone = re.sub(r"[^\d+]", "", telefon or "")
    if not (2 <= len(ism) <= 60):
        raise StoreError("Ismni to'g'ri kiriting")
    if len(re.sub(r"\D", "", phone)) < 9:
        raise StoreError("Telefon raqami noto'g'ri")
    if len(manzil) < 5:
        raise StoreError("Manzilni to'liqroq kiriting")
    if not (8 <= len(idem_key) <= 64):
        raise StoreError("idem_key noto'g'ri")
    key = f"{uid}:{idem_key}"
    with txn() as db:
        old = next((o for o in db["Buyurtmalar"] if o["idem_key"] == key), None)
        if old:
            return _order_view(db, old), False
        cart = _cart_view(db, uid)
        if not cart["lines"]:
            raise StoreError("Savat bo'sh")
        need: dict[int, int] = {}
        for l in cart["lines"]:
            need[l["product_id"]] = need.get(l["product_id"], 0) + l["miqdor"]
        prods = {p["id"]: p for p in db["Tovarlar"]}
        for pid, n in need.items():
            if prods[pid]["qoldiq"] < n:
                raise StoreError(f"«{prods[pid]['nom']}» omborda yetarli emas (qoldi: {prods[pid]['qoldiq']})")
        for pid, n in need.items():
            prods[pid]["qoldiq"] -= n
        n = max([int(re.sub(r"\D", "", o["order_id"]) or 0) for o in db["Buyurtmalar"]] + [1000]) + 1
        oid = f"SV-{n}"
        t = now()
        order = {"order_id": oid, "idem_key": key, "sana": t.strftime("%Y-%m-%d %H:%M:%S"), "kun": t.strftime("%Y-%m-%d"),
                 "user_id": uid, "ism": ism, "telefon": phone, "manzil": manzil, "izoh": izoh, "jami": cart["total"],
                 "holat": "Yangi", "tur": TEST if uid in config.ADMIN_IDS else REAL, "manba": manba}
        db["Buyurtmalar"].append(order)
        for l in cart["lines"]:
            db["Buyurtma_qatorlari"].append({"order_id": oid, "product_id": l["product_id"], "nom": l["nom"],
                                             "kategoriya": l["kategoriya"], "razmer": l["razmer"], "miqdor": l["miqdor"],
                                             "narx": l["narx"], "summa": l["summa"]})
        db["Savat"] = [r for r in db["Savat"] if r["user_id"] != uid]
        db["_dirty"] = True
        return _order_view(db, order), True


def orders_list(uid: int | None = None, holat: str = "", tur: str = "", limit: int = 200) -> list[dict]:
    db = read()
    rows = [o for o in db["Buyurtmalar"] if (uid is None or o["user_id"] == uid)
            and (not holat or o["holat"] == holat) and (not tur or o["tur"] == tur)]
    rows.sort(key=lambda o: o["sana"], reverse=True)
    return [_order_view(db, o) for o in rows[:limit]]


def order_get(oid: str, uid: int, admin: bool) -> dict:
    db = read()
    o = next((o for o in db["Buyurtmalar"] if o["order_id"] == oid), None)
    if not o or (not admin and o["user_id"] != uid):
        raise NotFound("Buyurtma topilmadi")  # begona buyurtma mavjudligini ham fosh qilmaymiz
    return _order_view(db, o)


def set_status(oid: str, holat: str) -> tuple[dict, bool]:
    if holat not in STATUSES:
        raise StoreError("Holat noto'g'ri")
    with txn() as db:
        o = next((o for o in db["Buyurtmalar"] if o["order_id"] == oid), None)
        if not o:
            raise NotFound("Buyurtma topilmadi")
        if o["holat"] == holat:
            return _order_view(db, o), False
        prods = {p["id"]: p for p in db["Tovarlar"]}
        lines = [l for l in db["Buyurtma_qatorlari"] if l["order_id"] == oid]
        if holat == "Bekor":
            for l in lines:
                if l["product_id"] in prods:
                    prods[l["product_id"]]["qoldiq"] += l["miqdor"]
        elif o["holat"] == "Bekor":
            for l in lines:
                if l["product_id"] in prods and prods[l["product_id"]]["qoldiq"] < l["miqdor"]:
                    raise StoreError("Qayta faollashtirish uchun omborda yetarli qoldiq yo'q")
            for l in lines:
                if l["product_id"] in prods:
                    prods[l["product_id"]]["qoldiq"] -= l["miqdor"]
        o["holat"] = holat
        db["_dirty"] = True
        return _order_view(db, o), True


def set_kind(oid: str, tur: str) -> dict:
    if tur not in (REAL, TEST):
        raise StoreError("Tur noto'g'ri")
    with txn() as db:
        o = next((o for o in db["Buyurtmalar"] if o["order_id"] == oid), None)
        if not o:
            raise NotFound("Buyurtma topilmadi")
        o["tur"] = tur
        db["_dirty"] = True
        return _order_view(db, o)


# ---------------------------------------------------------------- Analitika (Python) — Excel bilan bir xil qoida
def analytics() -> dict:
    db = read()
    orders = db["Buyurtmalar"]
    omap = {o["order_id"]: o for o in orders}
    sales = [o for o in orders if is_sale(o)]
    test = [o for o in orders if o["tur"] == TEST and o["holat"] != "Bekor"]
    rev = sum(o["jami"] for o in sales)
    today = now().date()
    daily = []
    for i in range(14):
        d = str(today - dt.timedelta(days=13 - i))
        daily.append({"kun": d, "real": sum(o["jami"] for o in sales if o["kun"] == d),
                      "test": sum(o["jami"] for o in test if o["kun"] == d)})
    cats = {c: 0 for c in categories(db)}
    for l in db["Buyurtma_qatorlari"]:
        o = omap.get(l["order_id"])
        if o and is_sale(o):
            cats[l["kategoriya"]] = cats.get(l["kategoriya"], 0) + l["summa"]
    return {"daromad": rev, "buyurtmalar": len(sales), "ortacha_chek": rev // len(sales) if sales else 0,
            "test_savdo": sum(o["jami"] for o in test),
            "bekor": sum(1 for o in orders if o["tur"] == REAL and o["holat"] == "Bekor"),
            "kunlik": daily, "kategoriya": [{"nom": k, "summa": v} for k, v in cats.items()],
            "holatlar": [{"holat": s, "soni": sum(1 for o in orders if o["tur"] == REAL and o["holat"] == s)} for s in STATUSES],
            "jami_buyurtma": len(orders)}
