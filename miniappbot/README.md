# Sotuvk — erkaklar premium kiyimlari (Telegram bot + Mini App)

## Ishga tushirish (Windows, uv)
1. Papkaga oching: `C:\Users\ROG STRIX\Desktop\projects\miniappbot`
2. `.env` (BOT_TOKEN allaqachon bor) ga qo'shing: `WEBAPP_URL=https://...` va `ADMIN_IDS=8524134316`
3. `uv venv` → `uv pip install -r requirements.txt`
4. Ochiq HTTPS manzil (Mini App uchun shart): `cloudflared tunnel --url http://localhost:8000` (yoki ngrok) → chiqqan https manzilni `WEBAPP_URL` ga yozing
5. `uv run python -m app.main` (baza.xlsx yo'q bo'lsa avtomatik yaratiladi)
6. Telegramda botga `/start` yozing. Testlar: `uv run pytest -q`

## Qoidalar
- Savdo = `tur == real` va `holat != Bekor`. Excel (Analitika listi) va Mini App/bot analitikasi shu qoidada.
- Admin (ID 8524134316) buyurtmalari avtomatik `test`; admin ularni botda/Mini App'da REAL ga o'tkaza oladi. Demo buyurtmalar ham `test`.
- Idempotentlik: har buyurtma `idem_key` bilan; qayta tasdiqlash dublikat yaratmaydi.
- baza.xlsx Excel'da ochiq bo'lsa yozish bloklanadi — tahrirdan keyin faylni yoping. Qo'lda o'zgartirsangiz (qoldiq, narx) ilova keyingi yozishda saqlaydi, lekin Excel formatlash/diagramma har yozishda qayta quriladi.
