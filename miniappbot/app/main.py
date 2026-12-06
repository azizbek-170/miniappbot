import asyncio
import importlib
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import api, config, events, push, store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("sotuvk")

BASE_DIR: Path = Path(__file__).resolve().parent.parent
WEBAPP_DIR: Path = Path(getattr(config, "WEBAPP_DIR", config.ROOT / "webapp"))
MEDIA_DIR: Path = Path(getattr(config, "MEDIA_DIR", BASE_DIR / "media"))

# Ichki loyiha ildizini sys.path ga qo'shish (scripts va boshqa modullar uchun)
for candidate in (BASE_DIR, Path(config.ROOT)):
    cand_str = str(candidate)
    if candidate.exists() and cand_str not in sys.path:
        sys.path.insert(0, cand_str)


def _install_push_events() -> None:
    prev_created = events.handlers.get("order_created")
    prev_changed = events.handlers.get("status_changed")

    async def on_order_created(order: dict) -> None:
        if prev_created:
            await prev_created(order)
        try:
            push.notify_admins_new_order(
                admin_ids=list(getattr(config, "ADMIN_IDS", []) or []),
                order_id=str(order.get("order_id", "")),
                total=order.get("jami", ""),
            )
        except Exception as exc:
            log.warning("Yangi buyurtma bo'yicha push yuborishda xato: %s", exc)

    async def on_status_changed(order: dict) -> None:
        if prev_changed:
            await prev_changed(order)
        uid = int(order.get("user_id") or 0)
        if uid > 0:
            try:
                push.notify_customer_order_status(
                    user_id=uid,
                    order_id=str(order.get("order_id", "")),
                    status=str(order.get("holat", "")),
                )
            except Exception as exc:
                log.warning("Holat o'zgarishi bo'yicha push yuborishda xato: %s", exc)

    events.handlers["order_created"] = on_order_created
    events.handlers["status_changed"] = on_status_changed


def _ensure_seed_data() -> None:
    db_path = Path(store.DB_PATH)
    if not db_path.exists():
        seed_mod = importlib.import_module("scripts.seed")
        seed_mod.run()


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    bot = None
    _ensure_seed_data()

    if config.BOT_TOKEN:
        from . import bot as botmod

        bot, dp = botmod.build()
        botmod.install_events(bot)
        _install_push_events()
        await botmod.setup_menu(bot)
        task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
        log.info("Bot ishga tushdi")
    else:
        _install_push_events()
        log.warning("BOT_TOKEN yo'q — faqat API ishlaydi")

    try:
        yield
    finally:
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if bot is not None:
            await bot.session.close()


app = FastAPI(title="Sotuvk", lifespan=lifespan)
app.include_router(api.router)


@app.exception_handler(store.NotFound)
async def _not_found_handler(_, exc: Exception):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(store.StoreError)
async def _store_error_handler(_, exc: Exception):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/")
def root():
    return RedirectResponse("/app/")


@app.get("/manifest.webmanifest")
def manifest():
    path = WEBAPP_DIR / "manifest.webmanifest"
    if not path.is_file():
        return JSONResponse({"detail": "manifest.webmanifest topilmadi"}, status_code=404)
    return FileResponse(path, media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    path = WEBAPP_DIR / "sw.js"
    if not path.is_file():
        return JSONResponse({"detail": "sw.js topilmadi"}, status_code=404)
    return FileResponse(
        path,
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"},
    )


icons_dir = WEBAPP_DIR / "icons"
if icons_dir.is_dir():
    app.mount("/icons", StaticFiles(directory=str(icons_dir)), name="icons")

if MEDIA_DIR.is_dir():
    app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")

if WEBAPP_DIR.is_dir():
    app.mount("/app", StaticFiles(directory=str(WEBAPP_DIR), html=True), name="webapp")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(getattr(config, "PORT", 8000)))