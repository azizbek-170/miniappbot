import html, logging, uuid

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (CallbackQuery, FSInputFile, InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb,
                           MenuButtonWebApp, Message, WebAppInfo)

from . import auth_link, config, events, store

log = logging.getLogger("sotuvk.bot")
router = Router()
e = html.escape


def money(n: int) -> str:
    return f"{n:,}".replace(",", " ") + " so'm"


def kb(*rows) -> Kb:
    return Kb(inline_keyboard=[list(r) for r in rows if r])


def webapp_btn(text="📱 Mini App"):
    if config.WEBAPP_URL.startswith("https://"):
        return [Btn(text=text, web_app=WebAppInfo(url=config.WEBAPP_URL + "/app/"))]
    return []


def is_admin(uid: int) -> bool:
    return uid in config.ADMIN_IDS


class Checkout(StatesGroup):
    name = State()
    phone = State()
    address = State()


def home_kb(uid: int) -> Kb:
    n = store.cart_get(uid)["count"]
    rows = [[Btn(text="🛍 Katalog", callback_data="cats"), Btn(text=f"🧺 Savat ({n})", callback_data="cart")],
            [Btn(text="📦 Buyurtmalarim", callback_data="my")], webapp_btn()]
    if is_admin(uid):
        rows.append([Btn(text="📊 Admin panel", callback_data="adm")])
    return kb(*rows)


async def show(cb: CallbackQuery, text: str, markup: Kb):
    m = cb.message
    if m.photo:
        await m.delete()
        await m.answer(text, reply_markup=markup)
        return
    try:
        await m.edit_text(text, reply_markup=markup)
    except TelegramBadRequest:
        pass


def order_text(o: dict) -> str:
    kind = "🧪 TEST" if o["tur"] == store.TEST else "💰 REAL"
    lines = "\n".join(f"• {e(l['nom'])} ({e(l['razmer'])}) × {l['miqdor']} = {money(l['summa'])}" for l in o["lines"])
    return (f"<b>{e(o['order_id'])}</b> · {e(o['holat'])} · {kind}\n{lines}\n\n<b>Jami: {money(o['jami'])}</b>\n"
            f"👤 {e(o['ism'])}\n📞 {e(o['telefon'])}\n📍 {e(o['manzil'])}"
            + (f"\n💬 {e(o['izoh'])}" if o["izoh"] else "") + f"\n🕒 {o['sana']} · {e(o['manba'])}")


def admin_order_kb(o: dict) -> Kb:
    oid = o["order_id"]
    other = store.REAL if o["tur"] == store.TEST else store.TEST
    return kb([Btn(text="✅ Tasdiqlash", callback_data=f"st:{oid}:Tasdiqlangan"),
               Btn(text="🚚 Yetkazildi", callback_data=f"st:{oid}:Yetkazildi")],
              [Btn(text="❌ Bekor", callback_data=f"st:{oid}:Bekor"),
               Btn(text=f"🔁 {'REAL' if other == store.REAL else 'TEST'} qilish", callback_data=f"kd:{oid}:{other}")],
              webapp_btn("📱 Mini App'da ochish"))


# ------------------------------------------------------------------ asosiy
@router.message(CommandStart())
@router.message(Command("menu"))
async def start(m: Message, state: FSMContext):
    await state.clear()
    u = m.from_user
    store.upsert_user({"id": u.id, "first_name": u.first_name or "", "last_name": u.last_name or "", "username": u.username or ""})
    try:
        await m.answer_photo(FSInputFile(config.MEDIA_DIR / "logo.png"))
    except Exception:
        pass
    await m.answer("<b>SOTUVK</b> — erkaklar premium kiyimlari.\nTanlang:", reply_markup=home_kb(u.id))


@router.message(Command("code"))
async def pwa_code(m: Message):
    u = m.from_user
    if not u:
        return
    store.upsert_user({"id": u.id, "first_name": u.first_name or "", "last_name": u.last_name or "", "username": u.username or ""})
    full_name = " ".join(x for x in [u.first_name, u.last_name] if x) or (u.username or f"Foydalanuvchi {u.id}")
    code, ttl_sec = auth_link.create_otp_code(user_id=u.id, ism=full_name, is_admin=is_admin(u.id))
    await m.answer(
        f"🔐 <b>PWA hisobini tasdiqlash kodi:</b>\n\n"
        f"<code>{e(code)}</code>\n\n"
        f"Kod <b>{ttl_sec // 60} daqiqa</b> amal qiladi va faqat <b>1 marta</b> ishlatiladi.\n"
        f"Uni saytdagi <b>Profil → Hisobni ulash</b> bo'limiga kiriting."
    )


@router.callback_query(F.data == "m:home")
async def home(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await show(cb, "<b>SOTUVK</b> — erkaklar premium kiyimlari.\nTanlang:", home_kb(cb.from_user.id))
    await cb.answer()


@router.callback_query(F.data == "noop")
async def noop(cb: CallbackQuery):
    await cb.answer()


# ------------------------------------------------------------------ katalog
@router.callback_query(F.data == "cats")
async def cats(cb: CallbackQuery):
    cs = store.catalog()["kategoriyalar"]
    rows = [[Btn(text=c, callback_data=f"cat:{i}")] for i, c in enumerate(cs)]
    await show(cb, "Kategoriyani tanlang:", kb(*rows, [Btn(text="⬅️ Menyu", callback_data="m:home")]))
    await cb.answer()


@router.callback_query(F.data.startswith("cat:"))
async def cat(cb: CallbackQuery):
    cat_data = store.catalog()
    i = int(cb.data[4:])
    name = cat_data["kategoriyalar"][i]
    rows = [[Btn(text=f"{p['nom']} — {money(p['narx'])}", callback_data=f"p:{p['id']}")]
            for p in cat_data["tovarlar"] if p["kategoriya"] == name]
    await show(cb, f"<b>{e(name)}</b>", kb(*rows, [Btn(text="⬅️ Kategoriyalar", callback_data="cats")]))
    await cb.answer()


@router.callback_query(F.data.startswith("p:"))
async def product(cb: CallbackQuery):
    p = store.get_product(int(cb.data[2:]))
    if not p:
        return await cb.answer("Tovar topilmadi", show_alert=True)
    cs = store.catalog()["kategoriyalar"]
    cap = (f"<b>{e(p['nom'])}</b>\n{e(p['tavsif'])}\n\n💵 {money(p['narx'])}\n📦 Qoldiq: {p['qoldiq']} dona\n\n"
           "Razmerni bosing — savatga 1 dona qo'shiladi:")
    sizes = [Btn(text=s, callback_data=f"add:{p['id']}:{s}") for s in p["razmerlar"]]
    markup = kb(sizes, [Btn(text="🧺 Savat", callback_data="cart"),
                        Btn(text="⬅️ Orqaga", callback_data=f"cat:{cs.index(p['kategoriya'])}")])
    await cb.message.delete()
    try:
        await cb.message.answer_photo(FSInputFile(config.MEDIA_DIR / p["rasm"]), caption=cap, reply_markup=markup)
    except Exception:
        await cb.message.answer(cap, reply_markup=markup)
    await cb.answer()


@router.callback_query(F.data.startswith("add:"))
async def add(cb: CallbackQuery):
    _, pid, size = cb.data.split(":", 2)
    try:
        c = store.cart_add(cb.from_user.id, int(pid), size, 1)
        await cb.answer(f"Savatga qo'shildi ✅ (savatda {c['count']} ta)")
    except store.StoreError as ex:
        await cb.answer(str(ex), show_alert=True)


# ------------------------------------------------------------------ savat
async def cart_screen(cb: CallbackQuery):
    c = store.cart_get(cb.from_user.id)
    if not c["lines"]:
        return await show(cb, "🧺 Savat bo'sh.", kb([Btn(text="🛍 Katalog", callback_data="cats")], [Btn(text="⬅️ Menyu", callback_data="m:home")]))
    txt = "🧺 <b>Savat</b>\n\n" + "\n".join(f"• {e(l['nom'])} ({e(l['razmer'])}) × {l['miqdor']} = {money(l['summa'])}" for l in c["lines"])
    txt += f"\n\n<b>Jami: {money(c['total'])}</b>"
    rows = [[Btn(text="➖", callback_data=f"q:{l['product_id']}:{l['razmer']}:-1"),
             Btn(text=f"{l['nom'][:18]} {l['razmer']} ×{l['miqdor']}", callback_data="noop"),
             Btn(text="➕", callback_data=f"q:{l['product_id']}:{l['razmer']}:1")] for l in c["lines"]]
    rows += [[Btn(text="✅ Rasmiylashtirish", callback_data="co")],
             [Btn(text="🗑 Tozalash", callback_data="clr"), Btn(text="⬅️ Menyu", callback_data="m:home")]]
    await show(cb, txt, kb(*rows))


@router.callback_query(F.data == "cart")
async def cart(cb: CallbackQuery):
    await cart_screen(cb)
    await cb.answer()


@router.callback_query(F.data.startswith("q:"))
async def qty(cb: CallbackQuery):
    _, pid, size, d = cb.data.split(":")
    try:
        store.cart_add(cb.from_user.id, int(pid), size, int(d))
    except store.StoreError as ex:
        return await cb.answer(str(ex), show_alert=True)
    await cart_screen(cb)
    await cb.answer()


@router.callback_query(F.data == "clr")
async def clear(cb: CallbackQuery):
    store.cart_clear(cb.from_user.id)
    await cart_screen(cb)
    await cb.answer()


# ------------------------------------------------------------------ buyurtma berish
CANCEL = kb([Btn(text="❌ Bekor qilish", callback_data="m:home")])


@router.callback_query(F.data == "co")
async def co(cb: CallbackQuery, state: FSMContext):
    if not store.cart_get(cb.from_user.id)["lines"]:
        return await cb.answer("Savat bo'sh", show_alert=True)
    await state.set_state(Checkout.name)
    await show(cb, "Ismingizni yozing:", CANCEL)
    await cb.answer()


@router.message(Checkout.name)
async def co_name(m: Message, state: FSMContext):
    if not m.text or not 2 <= len(m.text.strip()) <= 60:
        return await m.answer("Ismni 2–60 belgida yozing:", reply_markup=CANCEL)
    await state.update_data(name=m.text.strip())
    await state.set_state(Checkout.phone)
    await m.answer("Telefon raqamingiz (masalan +998901234567):", reply_markup=CANCEL)


@router.message(Checkout.phone)
async def co_phone(m: Message, state: FSMContext):
    if not m.text or sum(ch.isdigit() for ch in m.text) < 9:
        return await m.answer("Telefon raqami noto'g'ri, qayta yozing:", reply_markup=CANCEL)
    await state.update_data(phone=m.text.strip())
    await state.set_state(Checkout.address)
    await m.answer("Yetkazish manzili (shahar, ko'cha, uy):", reply_markup=CANCEL)


@router.message(Checkout.address)
async def co_addr(m: Message, state: FSMContext):
    if not m.text or len(m.text.strip()) < 5:
        return await m.answer("Manzilni to'liqroq yozing:", reply_markup=CANCEL)
    token = uuid.uuid4().hex[:16]
    await state.update_data(address=m.text.strip(), token=token)
    d, c = await state.get_data(), store.cart_get(m.from_user.id)
    txt = ("<b>Buyurtmani tasdiqlang</b>\n\n" +
           "\n".join(f"• {e(l['nom'])} ({e(l['razmer'])}) × {l['miqdor']} = {money(l['summa'])}" for l in c["lines"]) +
           f"\n\n<b>Jami: {money(c['total'])}</b> (to'lov yetkazilganda)\n👤 {e(d['name'])}\n📞 {e(d['phone'])}\n📍 {e(d['address'])}")
    await m.answer(txt, reply_markup=kb([Btn(text="✅ Tasdiqlash", callback_data=f"ok:{token}")], [Btn(text="❌ Bekor", callback_data="m:home")]))


@router.callback_query(F.data.startswith("ok:"))
async def confirm(cb: CallbackQuery, state: FSMContext):
    token, uid = cb.data[3:], cb.from_user.id
    key = "bot-" + token
    done = store.find_by_idem(uid, key)
    if done:
        await show(cb, f"✅ Buyurtma allaqachon qabul qilingan: <b>{e(done['order_id'])}</b>", kb([Btn(text="⬅️ Menyu", callback_data="m:home")]))
        return await cb.answer()
    d = await state.get_data()
    if d.get("token") != token:
        await show(cb, "Sessiya tugagan. Savatdan qaytadan boshlang.", kb([Btn(text="🧺 Savat", callback_data="cart")]))
        return await cb.answer()
    try:
        order, created = store.place_order(uid, d["name"], d["phone"], d["address"], "", key, "bot")
    except store.StoreError as ex:
        return await cb.answer(str(ex), show_alert=True)
    await state.clear()
    await show(cb, f"✅ Buyurtma qabul qilindi: <b>{e(order['order_id'])}</b>\nJami: {money(order['jami'])}\nTez orada bog'lanamiz.",
               kb([Btn(text="📦 Buyurtmalarim", callback_data="my")], [Btn(text="⬅️ Menyu", callback_data="m:home")]))
    if created:
        await events.fire("order_created", order)
    await cb.answer()


@router.callback_query(F.data == "my")
async def my(cb: CallbackQuery):
    os_ = store.orders_list(uid=cb.from_user.id, limit=10)
    txt = "📦 <b>Buyurtmalarim</b>\n\n" + ("\n".join(f"• {e(o['order_id'])} — {money(o['jami'])} — {e(o['holat'])}" for o in os_) or "Hali buyurtma yo'q.")
    await show(cb, txt, kb([Btn(text="⬅️ Menyu", callback_data="m:home")]))
    await cb.answer()


# ------------------------------------------------------------------ admin (har bir handlerda server tekshiruvi)
def guard(cb: CallbackQuery) -> bool:
    return is_admin(cb.from_user.id)


@router.callback_query(F.data == "adm")
async def adm(cb: CallbackQuery):
    if not guard(cb):
        return await cb.answer("Ruxsat yo'q", show_alert=True)
    a = store.analytics()
    txt = (f"📊 <b>Analitika</b> (faqat REAL savdo)\n💰 Savdo: {money(a['daromad'])}\n🧾 Buyurtmalar: {a['buyurtmalar']}\n"
           f"📈 O'rtacha chek: {money(a['ortacha_chek'])}\n🧪 Test savdo (hisobda emas): {money(a['test_savdo'])}\n❌ Bekor: {a['bekor']}")
    await show(cb, txt, kb([Btn(text="🆕 Oxirgi buyurtmalar", callback_data="ao")], webapp_btn("📱 Admin Mini App"),
                           [Btn(text="⬅️ Menyu", callback_data="m:home")]))
    await cb.answer()


@router.callback_query(F.data == "ao")
async def ao(cb: CallbackQuery):
    if not guard(cb):
        return await cb.answer("Ruxsat yo'q", show_alert=True)
    rows = [[Btn(text=f"{o['order_id']} · {money(o['jami'])} · {o['holat']} {'🧪' if o['tur'] == 'test' else ''}",
                 callback_data=f"od:{o['order_id']}")] for o in store.orders_list(limit=8)]
    await show(cb, "Oxirgi buyurtmalar:", kb(*rows, [Btn(text="⬅️ Admin", callback_data="adm")]))
    await cb.answer()


@router.callback_query(F.data.startswith("od:"))
async def od(cb: CallbackQuery):
    if not guard(cb):
        return await cb.answer("Ruxsat yo'q", show_alert=True)
    o = store.order_get(cb.data[3:], cb.from_user.id, True)
    await show(cb, order_text(o), admin_order_kb(o))
    await cb.answer()


@router.callback_query(F.data.startswith("st:"))
async def st(cb: CallbackQuery):
    if not guard(cb):
        return await cb.answer("Ruxsat yo'q", show_alert=True)
    _, oid, holat = cb.data.split(":")
    try:
        o, changed = store.set_status(oid, holat)
    except store.StoreError as ex:
        return await cb.answer(str(ex), show_alert=True)
    if changed:
        await events.fire("status_changed", o)
    await show(cb, order_text(o), admin_order_kb(o))
    await cb.answer("Yangilandi")


@router.callback_query(F.data.startswith("kd:"))
async def kd(cb: CallbackQuery):
    if not guard(cb):
        return await cb.answer("Ruxsat yo'q", show_alert=True)
    _, oid, tur = cb.data.split(":")
    o = store.set_kind(oid, tur)
    await show(cb, order_text(o), admin_order_kb(o))
    await cb.answer("Yangilandi")


# ------------------------------------------------------------------ yig'ish
def build():
    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    return bot, dp


def install_events(bot: Bot):
    async def created(o):
        for aid in config.ADMIN_IDS:
            await bot.send_message(aid, "🆕 <b>Yangi buyurtma!</b>\n\n" + order_text(o), reply_markup=admin_order_kb(o))

    async def changed(o):
        if o["user_id"] > 0:
            await bot.send_message(o["user_id"], f"Buyurtma <b>{e(o['order_id'])}</b> holati: <b>{e(o['holat'])}</b>")

    events.handlers["order_created"] = created
    events.handlers["status_changed"] = changed


async def setup_menu(bot: Bot):
    if config.WEBAPP_URL.startswith("https://"):
        try:
            await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Sotuvk", web_app=WebAppInfo(url=config.WEBAPP_URL + "/app/")))
        except Exception:
            log.warning("Menyu tugmasini o'rnatib bo'lmadi")
    else:
        log.warning("WEBAPP_URL (https) berilmagan — botda Mini App tugmasi ko'rinmaydi")