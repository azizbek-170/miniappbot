"""baza.xlsx va media/ ni yaratadi: python -m scripts.seed  (mavjud bazani O'ZGARTIRMAYDI, --force bilan qayta yaratadi)."""
import random, sys, datetime as dt

from app import config, store
from scripts import assets

# (nom, kategoriya, narx, qoldiq, razmerlar, tavsif, shakl, rang)
P = [
 ("Oxford oq ko'ylak", "Ko'ylaklar", 349000, 24, "S,M,L,XL", "Zich paxta poplin, klassik yoqa, slim fit.", "shirt", (226, 226, 230)),
 ("Linen osmon ko'ylak", "Ko'ylaklar", 389000, 18, "S,M,L,XL", "Yengil zig'ir mato, yozgi premium qirqim.", "shirt", (120, 160, 205)),
 ("Qora satin ko'ylak", "Ko'ylaklar", 459000, 12, "M,L,XL", "Ipakdek sirpanuvchi satin, kechki libos.", "shirt", (36, 36, 40)),
 ("Merino polo", "Ko'ylaklar", 429000, 15, "S,M,L,XL", "Merino jun aralashmasi, yumshoq va issiq.", "shirt", (90, 120, 100)),
 ("Navy klassik kostyum", "Kostyumlar", 2890000, 8, "48,50,52,54", "Italyan jun, ikki tugmali, to'liq astarli.", "suit", (30, 42, 78)),
 ("Grafit slim kostyum", "Kostyumlar", 2490000, 10, "48,50,52,54", "Slim fit, kulrang grafit, kundalik ofis uchun.", "suit", (70, 72, 80)),
 ("Qora smoking", "Kostyumlar", 3490000, 5, "48,50,52", "Satin yoqali, tantanalar uchun.", "suit", (18, 18, 20)),
 ("Bej yozgi kostyum", "Kostyumlar", 2190000, 7, "48,50,52,54", "Yengil paxta-zig'ir, issiq kunlar uchun.", "suit", (196, 176, 140)),
 ("Kashmir uzun palto", "Paltolar", 3190000, 6, "48,50,52,54", "Kashmir aralash, tizzadan pastga, ikki qator.", "coat", (110, 90, 70)),
 ("Qora jun palto", "Paltolar", 2790000, 9, "48,50,52,54", "Qalin jun, minimalist qirqim.", "coat", (28, 28, 32)),
 ("Teri kurtka", "Paltolar", 2390000, 6, "S,M,L,XL", "Naturali teri, yengil astar.", "coat", (58, 40, 34)),
 ("Puxovik premium", "Paltolar", 1890000, 14, "S,M,L,XL", "Tabiiy par, shamolga chidamli.", "coat", (60, 76, 70)),
 ("Klassik qora shim", "Shimlar", 490000, 22, "30,32,34,36", "Jun aralash, qat'iy chiziq.", "pants", (30, 30, 34)),
 ("Chino bej shim", "Shimlar", 390000, 26, "30,32,34,36", "Elastik paxta, har kuni uchun.", "pants", (190, 170, 135)),
 ("Navy jun shim", "Shimlar", 590000, 13, "30,32,34,36", "Kostyum shimi, yuqori bel.", "pants", (34, 48, 86)),
 ("Qora jins premium", "Shimlar", 690000, 17, "30,32,34,36", "Yapon denim, to'g'ri qirqim.", "pants", (24, 24, 30)),
 ("Oxford qora tufli", "Poyabzal", 1390000, 11, "40,41,42,43,44", "Naturali teri, qo'lda tikilgan.", "shoe", (22, 22, 24)),
 ("Jigarrang derbi", "Poyabzal", 1290000, 9, "40,41,42,43,44", "Teri taglik, klassik derbi.", "shoe", (100, 62, 40)),
 ("Oq premium krossovka", "Poyabzal", 990000, 20, "40,41,42,43,44", "Teri ustki qism, minimal dizayn.", "shoe", (235, 235, 238)),
 ("Zamsha loafer", "Poyabzal", 1590000, 6, "40,41,42,43", "Zamsha, yumshoq ichki taglik.", "shoe", (120, 100, 80)),
 ("Teri kamar", "Aksessuarlar", 249000, 30, "-", "Naturali teri, kumush tokali.", "belt", (60, 40, 30)),
 ("Teri hamyon", "Aksessuarlar", 329000, 25, "-", "RFID himoyali, 8 ta karta joyi.", "wallet", (40, 30, 28)),
 ("Kashmir sharf", "Aksessuarlar", 279000, 19, "-", "Yumshoq kashmir, 180 sm.", "scarf", (150, 40, 50)),
 ("Klassik soat", "Aksessuarlar", 1290000, 8, "-", "Zanglamas po'lat, safir oyna.", "watch", (50, 50, 56)),
]


def run(force=False):
    config.MEDIA_DIR.mkdir(exist_ok=True)
    assets.logo(config.MEDIA_DIR / "logo.png")
    db = {s: [] for s in store.COLS}
    for i, (nom, kat, narx, qold, raz, tav, shakl, rang) in enumerate(P, start=1):
        fn = f"p{i:02d}.png"
        assets.product(shakl, rang, config.MEDIA_DIR / fn, nom)
        db["Tovarlar"].append({"id": i, "nom": nom, "kategoriya": kat, "narx": narx, "qoldiq": qold,
                               "razmerlar": raz, "rasm": fn, "tavsif": tav, "faol": 1})
    if store.DB_PATH.exists() and not force:
        return
    rnd = random.Random(7)
    today = store.now()
    for n in range(1, 19):  # DEMO buyurtmalar: tur="test" — haqiqiy savdoga kirmaydi
        t = today - dt.timedelta(days=rnd.randint(0, 13), hours=rnd.randint(0, 9))
        oid = f"SV-{1000 + n}"
        tot = 0
        for p in rnd.sample(db["Tovarlar"], rnd.randint(1, 3)):
            q = rnd.randint(1, 2)
            db["Buyurtma_qatorlari"].append({"order_id": oid, "product_id": p["id"], "nom": p["nom"], "kategoriya": p["kategoriya"],
                                             "razmer": p["razmerlar"].split(",")[0].replace("-", "Standart"), "miqdor": q,
                                             "narx": p["narx"], "summa": p["narx"] * q})
            tot += p["narx"] * q
        db["Buyurtmalar"].append({"order_id": oid, "idem_key": f"demo:{n:08d}", "sana": t.strftime("%Y-%m-%d %H:%M:%S"),
                                  "kun": t.strftime("%Y-%m-%d"), "user_id": 0, "ism": "Demo mijoz", "telefon": "+998900000000",
                                  "manzil": "Toshkent (demo)", "izoh": "", "jami": tot,
                                  "holat": rnd.choice(["Yetkazildi", "Yetkazildi", "Tasdiqlangan", "Yangi", "Bekor"]),
                                  "tur": store.TEST, "manba": "demo"})
    store.write_all(db)


if __name__ == "__main__":
    run(force="--force" in sys.argv)
    print("OK:", store.DB_PATH)
