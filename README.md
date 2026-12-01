# Nano IT School — boshqaruv paneli

Mobil dizayn asosida yozilgan veb-ilova: **HTML + CSS + JS** (frontend) va **Python Flask + SQLite** (backend).

## Ishga tushirish

```bash
pip install -r requirements.txt
python app.py
```

Brauzerda: <http://127.0.0.1:5000>

Termux'da (telefonda) ishlatish uchun `~/nano.sh` fayli:
```bash
cat > ~/nano.sh <<'EOF'
cd ~/nano_it_school
python -c "import app; app.app.run(host='127.0.0.1', port=5000)"
EOF
bash ~/nano.sh
```

## Imkoniyatlar

| Bo'lim | Nima qiladi |
|---|---|
| Bosh sahifa | Jami / bugun kelgan o'quvchilar, to'lov summalari, guruhlar. «Jami o'quvchilar» ro'yxatga olib boradi |
| Qabul | Yangi o'quvchi: ism, sana, telefonlar, yo'nalish (narxi o'zi chiqadi), guruh, dars vaqti |
| O'quvchilar | To'liq ro'yxat, qidiruv, tahrirlash va o'chirish. Ismni bossangiz — **o'quvchi kartochkasi**: telefonlar va qo'ng'iroq tugmasi, kurs davomiyligi (qabul sanasi, yakunlanish sanasi, qolgan kun/soat), **guvohnoma** (rasm, yuklab olish/yuborish), davomat foizi, oylar bo'yicha to'lov va to'lovlar tarixi |
| Davomat | Guruh va sana bo'yicha «Keldi / Kelmadi». Ketma-ket 3 kun (sozlanadi) kelmaganlar uchun bildirishnoma va ota-onaga SMS / Telegram / WhatsApp xabar matni |
| To'lovlar | Summa kiritish → QR kodli **to'lov cheki**; muddati o'tganlar qizil chiziq bilan. Oylar bo'yicha o'tish (oldingi oylar qarzi va keyingi oylarga **oldindan to'lash**), «Oldingi oylar qarzi» ro'yxati |
| Hisobotlar | Oylik hisobot chek rasmi (yuklab olish / yuborish) va Excel |
| SMS | Ota-onalarga xabar: kelmaganlar, qarzdorlar, to'lov eslatmasi, e'lon. Matn tayyor, SMS / Telegram / WhatsApp ochiladi, «Yuborish»ni o'zingiz bosasiz. Matnlarni tahrirlash, tarix, to'lov chekidan keyin ham xabar |
| Bildirishnomalar | Qo'ng'iroqcha: to'lov muddati, davomat belgilanmagan guruhlar, zaxira eslatmasi |
| Sozlamalar | Markaz ma'lumotlari, guruhlar va dars vaqtlari, yo'nalishlar va narxlar, PIN, zaxira nusxa, Excel, mavzu |

## Chek printeri (Bluetooth)

To'lov cheki sahifasida «Chop etish» tugmasi bor (58 mm termal printer, ESC/POS). Chrome brauzerida printerni Bluetooth ro'yxatidan tanlaysiz. Printer ro'yxatda chiqmasa (eski «klassik» Bluetooth printerlar), Play Market'dan **RawBT** ilovasini o'rnating va sahifadagi «RawBT ilovasi orqali chop eting» havolasini bosing.

## Parol (PIN)

Sozlamalar → Parol (PIN) orqali o'rnatiladi (4–8 raqam). 5 marta xato kiritilsa, 5 daqiqa bloklanadi.

**PIN esdan chiqsa** (Termux'da):
```bash
cd ~/nano_it_school
python -c "import core; core.reset_pin()"
```

## Zaxira nusxa

Sozlamalar → Zaxira nusxa va Excel. Hamma ma'lumot bitta `.db` faylga yuklab olinadi. Yangi telefonda xuddi shu bo'limdan «Tiklash» bilan qaytariladi. Tiklashdan oldin joriy baza `school.db.oldingi` nomi bilan saqlanadi. Zaxira faylida PIN bo'lmaydi.

## Yangilash (yangi zip kelganda)

```bash
cd ~
unzip -o ~/storage/downloads/"nano_it_school (N).zip"
bash ~/nano.sh
```
`unzip -o` kodni almashtiradi, `school.db` (ma'lumotlar) o'chmaydi, baza o'zi yangilanadi.

## Serverga joylash

aHost (cPanel) uchun qo'llanma: `DEPLOY.md`. Kirish fayli: `passenger_wsgi.py`.

## Fayllar

```
app.py              # asosiy sahifalar: bosh, qabul, o'quvchilar, davomat, to'lov, chek, hisobot
core.py             # Flask ilovasi, baza, sozlamalar, yordamchi funksiyalar
sms.py              # SMS bo'limi
passenger_wsgi.py   # server (aHost/cPanel) kirish fayli
DEPLOY.md           # serverga joylash qo'llanmasi
settings_views.py   # sozlamalar, PIN, zaxira, Excel, bildirishnomalar
qr.py               # QR kod yaratuvchi (kutubxonasiz)
xlsx.py             # Excel (.xlsx) yaratuvchi (kutubxonasiz)
templates/          # HTML shablonlar
static/css/style.css, static/js/app.js, static/js/receipt.js
static/img/director.png   # (ixtiyoriy) bosh sahifadagi rasm
school.db           # birinchi ishga tushishda yaratiladi
```

## Demo ma'lumot

Birinchi ishga tushishda 7 ta namunaviy o'quvchi qo'shiladi. Tozalash: `school.db` ni o'chirib, `NANO_DEMO=0 python app.py` bilan ishga tushiring.
