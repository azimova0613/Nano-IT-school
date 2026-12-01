# aHost serveriga joylash

## 1. Fayllarni yuklash
1. aHost kabinetiga (cPanel) kiring → **File Manager**.
2. `nano_it_school.zip` ni **public_html ichiga emas**, uy papkasiga (`/home/foydalanuvchi/`) yuklab, **Extract** qiling. Natijada `/home/foydalanuvchi/nano_it_school/` papkasi bo'ladi. (Baza fayli saytdan ochilib ketmasligi uchun public_html ichida bo'lmasligi kerak.)

## 2. Python ilovasini yaratish
cPanel → **Setup Python App** → **Create Application**:
- Python version: 3.9 yoki yuqori
- Application root: `nano_it_school`
- Application URL: kerakli domen yoki pastki domen (masalan `panel.sizningsayt.uz`)
- Application startup file: `passenger_wsgi.py`
- Application Entry point: `application`

Yaratgach, shu sahifadagi **Run Pip Install** (yoki `requirements.txt` ni qo'shish) orqali Flask o'rnating, so'ng **Restart** bosing.

## 3. HTTPS (majburiy)
cPanel → **SSL/TLS Status** → domen uchun **AutoSSL / Let's Encrypt** ni yoqing. HTTPS bo'lmasa, Bluetooth chop etish ishlamaydi.

## 4. Birinchi kirish
Saytni oching. Panel **avval PIN o'rnatishni so'raydi** (4–8 raqam). Buni darhol o'zingiz qiling, aks holda ma'lumotlarga boshqa odam ham kirib qolishi mumkin. PIN o'rnatilmaguncha boshqa sahifalar yopiq.

## 5. Ma'lumotlarni telefondan ko'chirish (ixtiyoriy)
Telefondagi eski ma'lumotlar kerak bo'lsa: telefonda Sozlamalar → Zaxira nusxa → yuklab oling. Serverda shu bo'limdan «Tiklash» bilan yuklang.

## Muhim
- Doimiy zaxira: Sozlamalar → Zaxira nusxa orqali haftada kamida bir marta yuklab oling.
- Ma'lumotlar `school.db` faylida (ilova papkasida). Ilovani yangilaganda shu faylni o'chirmang.
- Yangilash: yangi zipni shu papkaga **Extract (ustiga yozish)** qiling va Setup Python App'da **Restart** bosing.
- Agar tarifingizda «Setup Python App» yo'q bo'lsa, Python qo'llab-quvvatlanmaydi. Bu holda aHost qo'llab-quvvatlashidan Python yoki VPS tarifini so'rang.
