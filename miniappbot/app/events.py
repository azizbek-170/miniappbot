import logging
log = logging.getLogger("sotuvk.events")
handlers: dict = {}


async def fire(name: str, *args):
    h = handlers.get(name)
    if not h:
        return
    try:
        await h(*args)
    except Exception:
        log.exception("event handler failed: %s", name)
