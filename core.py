"""Umumiy yadro: Flask ilovasi, baza, sozlamalar va yordamchi funksiyalar."""
import os
import re
import secrets
import sqlite3
from urllib.parse import quote
from datetime import date, datetime, timedelta

from flask import Flask, g

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.environ.get("NANO_DB", os.path.join(BASE_DIR, "school.db"))

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024  # zaxira faylini yuklash uchun
app.permanent_session_lifetime = timedelta(days=60)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("NANO_HTTPS") == "1")

# Birinchi ishga tushishdagi standart qiymatlar (keyin Sozlamalardan o'zgartiriladi)
DEFAULT_COURSES = [
    ("Python dasturlash", 250000),
    ("Frontend (HTML, CSS, JS)", 250000),
    ("Grafik dizayn", 250000),
    ("Kompyuter savodxonligi", 250000),
    ("Robototexnika", 250000),
    ("Ingliz tili", 250000),
]
DEFAULT_SLOTS = [("09:00", "10:30"), ("10:30", "12:00"), ("14:00", "15:30"),
                 ("15:30", "17:00"), ("17:00", "18:30")]
DEFAULT_GROUPS = [
    ("Toq kunlar", "14:00", "16:00", "toq"),
    ("Juft kunlar", "16:00", "18:00", "juft"),
    ("Har kunlik", "18:00", "20:00", "har"),
]
SCHEDULES = {
    "toq": "Toq kunlar (Du, Chor, Ju)",
    "juft": "Juft kunlar (Se, Pay, Sha)",
    "har": "Har kuni (Du–Sha)",
}
SCHEDULE_DAYS = {"toq": (0, 2, 4), "juft": (1, 3, 5), "har": (0, 1, 2, 3, 4, 5)}

UZ_MONTHS = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
             "Iyul", "Avgust", "Sentyabr", "Oktyabr", "Noyabr", "Dekabr"]

# Birinchi ishga tushishda ko'rinish uchun demo o'quvchilar (NANO_DEMO=0 bo'lsa qo'shilmaydi)
DEMO_STUDENTS = [
    ("Abdullayev Azizbek", "2012-03-14", "+998 90 123 45 67", "Python dasturlash", True),
    ("Karimova Dilshoda", "2011-07-02", "+998 91 234 56 78", "Frontend (HTML, CSS, JS)", False),
    ("Saidov Sardor", "2012-11-23", "+998 93 345 67 89", "Python dasturlash", True),
    ("Tursunova Malika", "2010-05-09", "+998 94 456 78 90", "Grafik dizayn", False),
    ("Raximov Jamshid", "2011-01-30", "+998 97 567 89 01", "Robototexnika", True),
    ("Ibrohimova Samar", "2012-09-17", "+998 88 678 90 12", "Kompyuter savodxonligi", False),
    ("Nazarov Shahzod", "2011-12-05", "+998 99 789 01 23", "Python dasturlash", True),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    schedule TEXT
);
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    birth_date TEXT,
    phone1 TEXT NOT NULL,
    phone2 TEXT,
    course TEXT NOT NULL,
    monthly_fee INTEGER NOT NULL,
    group_id INTEGER REFERENCES groups(id),
    lesson_start TEXT,
    lesson_end TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS attendance (
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('present', 'absent')),
    PRIMARY KEY (student_id, day)
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    month TEXT NOT NULL,            -- YYYY-MM
    amount INTEGER NOT NULL,
    paid_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_payments_month ON payments(month, student_id);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    price INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sms_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER,
    student_name TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL,
    channel TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    UNIQUE (start_time, end_time)
);
"""


# --------------------------------------------------------------------------- DB
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def get_setting(db, key, default=None):
    row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return default if row is None or row[0] is None else row[0]


def set_setting(db, key, value):
    db.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


def ensure_schema(db):
    """Jadvallarni yaratadi, eski bazani yangilaydi, standart ma'lumotlarni qo'shadi."""
    db.executescript(SCHEMA)

    def cols(table):
        return {r[1] for r in db.execute(f"PRAGMA table_info({table})")}

    for col in ("lesson_start", "lesson_end"):
        if col not in cols("students"):
            db.execute(f"ALTER TABLE students ADD COLUMN {col} TEXT")
    if "schedule" not in cols("groups"):
        db.execute("ALTER TABLE groups ADD COLUMN schedule TEXT")
    for prefix, sched in (("Toq", "toq"), ("Juft", "juft"), ("Har", "har")):
        db.execute("UPDATE groups SET schedule = ? WHERE schedule IS NULL AND name LIKE ?",
                   (sched, prefix + "%"))

    if get_setting(db, "seeded") != "1":
        if db.execute("SELECT COUNT(*) FROM groups").fetchone()[0] == 0:
            db.executemany("INSERT INTO groups (name, start_time, end_time, schedule) VALUES (?, ?, ?, ?)",
                           DEFAULT_GROUPS)
        if db.execute("SELECT COUNT(*) FROM courses").fetchone()[0] == 0:
            db.executemany("INSERT INTO courses (name, price) VALUES (?, ?)", DEFAULT_COURSES)
        if db.execute("SELECT COUNT(*) FROM slots").fetchone()[0] == 0:
            db.executemany("INSERT INTO slots (start_time, end_time) VALUES (?, ?)", DEFAULT_SLOTS)
        set_setting(db, "seeded", "1")


def seed_demo(db):
    group_id = db.execute("SELECT id FROM groups ORDER BY id LIMIT 1").fetchone()[0]
    month = month_key()
    for name, birth, phone, course, paid in DEMO_STUDENTS:
        cur = db.execute(
            "INSERT INTO students (full_name, birth_date, phone1, course, monthly_fee, group_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (name, birth, phone, course, 250000, group_id),
        )
        if paid:
            db.execute("INSERT INTO payments (student_id, month, amount) VALUES (?, ?, ?)",
                       (cur.lastrowid, month, 250000))


def init_db():
    fresh = not os.path.exists(DB_PATH)
    db = sqlite3.connect(DB_PATH)
    db.execute("PRAGMA foreign_keys = ON")
    ensure_schema(db)
    if not get_setting(db, "secret_key"):
        set_setting(db, "secret_key", secrets.token_hex(32))
    if fresh and os.environ.get("NANO_DEMO", "1") == "1":
        seed_demo(db)
    db.commit()
    key = get_setting(db, "secret_key")
    db.close()
    return key


def reset_pin():
    """PIN esdan chiqsa: Termux'da  python -c "import core; core.reset_pin()"  """
    db = sqlite3.connect(DB_PATH)
    ensure_schema(db)
    set_setting(db, "pin_hash", "")
    db.commit()
    db.close()
    print("PIN o'chirildi. Endi panel parolsiz ochiladi.")


# ----------------------------------------------------------------------- helpers
def month_key(d=None):
    return (d or date.today()).strftime("%Y-%m")


def parse_day(value):
    try:
        return date.fromisoformat(value) if value else date.today()
    except ValueError:
        return date.today()


def parse_month(value):
    """'2026-11' -> (2026, 11); noto'g'ri bo'lsa joriy oy."""
    try:
        y, m = (int(x) for x in (value or "").split("-"))
        date(y, m, 1)
        return y, m
    except ValueError:
        t = date.today()
        return t.year, t.month


def shift_month(y, m, delta):
    idx = y * 12 + (m - 1) + delta
    return idx // 12, idx % 12 + 1


def fmt(n):
    return f"{int(n or 0):,}".replace(",", " ")


def normalize_phone(raw):
    """'901234567' / '+998901234567' -> '+998 90 123 45 67'; yaroqsiz bo'lsa None."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("998"):
        digits = digits[3:]
    if len(digits) != 9:
        return None
    return f"+998 {digits[:2]} {digits[2:5]} {digits[5:7]} {digits[7:]}"


def valid_time(value):
    return bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value or ""))


def due_day(db):
    try:
        return min(max(int(get_setting(db, "due_day", "10")), 1), 28)
    except (TypeError, ValueError):
        return 10


def add_months(month, n):
    y, m = shift_month(int(month[:4]), int(month[5:7]), n)
    return f"{y:04d}-{m:02d}"


def month_list(start, end):
    """'2026-09' dan '2026-11' gacha oylar ro'yxati."""
    out, cur = [], start
    while cur <= end and len(out) < 600:
        out.append(cur)
        cur = add_months(cur, 1)
    return out


def month_title(month):
    return f"{UZ_MONTHS[int(month[5:7]) - 1]} {month[:4]}"


def start_month(student):
    return (student["created_at"] or "")[:7] or month_key()


def student_months(db, s, ahead=1):
    """O'quvchining oylar bo'yicha to'lov holati: qabul oyidan keyingi oygacha (oldindan to'lash uchun)."""
    cur, fee = month_key(), s["monthly_fee"]
    pays = {r["month"]: (r["total"], r["last"]) for r in db.execute(
        "SELECT month, SUM(amount) AS total, MAX(id) AS last FROM payments WHERE student_id = ? GROUP BY month",
        (s["id"],))}
    created = start_month(s)
    first = min([created] + list(pays))
    out = []
    for m in month_list(first, add_months(cur, ahead)):
        if m < created and m not in pays:
            continue
        paid, last = pays.get(m, (0, None))
        is_paid = paid >= fee
        out.append({
            "month": m, "title": month_title(m), "fee": fee, "paid": paid, "last_pid": last,
            "remaining": max(fee - paid, 0), "is_paid": is_paid,
            "is_future": m > cur, "is_current": m == cur,
            "debt": m < cur and m >= created and not is_paid,
        })
    return out


def prior_debts(db):
    """Oldingi oylardan to'lanmagan qarzi bor o'quvchilar (qabul oyidan boshlab hisoblanadi)."""
    cur = month_key()
    pays = {(r["student_id"], r["month"]): r["total"] for r in db.execute(
        "SELECT student_id, month, SUM(amount) AS total FROM payments GROUP BY student_id, month")}
    result = []
    for s in db.execute("SELECT id, full_name, monthly_fee, created_at FROM students "
                        "ORDER BY full_name COLLATE NOCASE"):
        start = start_month(s)
        if start >= cur:
            continue
        owed = [(m, s["monthly_fee"] - pays.get((s["id"], m), 0))
                for m in month_list(start, add_months(cur, -1))
                if pays.get((s["id"], m), 0) < s["monthly_fee"]]
        if owed:
            result.append({"id": s["id"], "full_name": s["full_name"], "months": owed,
                           "total": sum(x[1] for x in owed)})
    return result


def absence_threshold(db):
    try:
        return min(max(int(get_setting(db, "absence_days", "3")), 1), 10)
    except (TypeError, ValueError):
        return 3


DEFAULT_ABSENCE_TEXT = ("Assalomu alaykum! {ism} so'nggi {kun} ta darsga ketma-ket kelmadi. "
                        "Iltimos, sababini ma'lum qiling. {maktab}")


def absence_streaks(db):
    """Oxirgi belgilangan kunlardan boshlab ketma-ket 'kelmadi' soni: {student_id: {...}}.
    Faqat so'nggi 10 kun ichida belgilangan o'quvchilar hisobga olinadi."""
    today = date.today()
    since = (today - timedelta(days=45)).isoformat()
    fresh = (today - timedelta(days=10)).isoformat()
    streaks, cur_sid, run, first_day, last_day, done = {}, None, 0, None, None, False
    rows = db.execute("SELECT student_id, day, status FROM attendance WHERE day >= ? "
                      "ORDER BY student_id, day DESC", (since,)).fetchall()

    def flush():
        if cur_sid is not None and run and last_day >= fresh:
            streaks[cur_sid] = {"streak": run, "since": first_day, "last": last_day}

    for r in rows:
        if r["student_id"] != cur_sid:
            flush()
            cur_sid, run, first_day, last_day, done = r["student_id"], 0, None, r["day"], False
        if done:
            continue
        if r["status"] == "absent":
            run += 1
            first_day = r["day"]
        else:
            done = True
    flush()
    return streaks


# SMS turlari: kalit -> (nom, sozlama kaliti, tayyor matn)
SMS_KINDS = {
    "absent": ("Darsga kelmadi", "absence_template", DEFAULT_ABSENCE_TEXT),
    "debt": ("Oldingi oylar qarzi", "sms_tpl_debt",
             "Assalomu alaykum! {ism}ning {oy} uchun to'lovi qolgan: {summa} so'm. "
             "Iltimos, to'lovni amalga oshiring. {maktab} {telefon}"),
    "remind": ("To'lov eslatmasi", "sms_tpl_remind",
               "Assalomu alaykum! {ism}ning {oy} oyi uchun to'lov muddati {sana}. "
               "To'lanishi kerak: {summa} so'm. {maktab}"),
    "paid": ("To'lov qabul qilindi", "sms_tpl_paid",
             "Assalomu alaykum! {ism}ning {oy} uchun {summa} so'm to'lovi qabul qilindi. Rahmat! {maktab}"),
    "news": ("E'lon (hammaga)", "sms_tpl_news",
             "Assalomu alaykum! Hurmatli ota-onalar, e'lon: ... {maktab} {telefon}"),
}


def sms_template(db, kind):
    _, key, default = SMS_KINDS[kind]
    return get_setting(db, key, "") or default


def render_sms(db, kind, name, **v):
    """SMS matnini tayyorlaydi: {ism} {kun} {summa} {oy} {sana} {maktab} {telefon}."""
    school = (get_setting(db, "school_name", "") or "NANO IT SCHOOL").strip()
    phone = (get_setting(db, "school_phone", "") or "").strip()
    vals = {"ism": name, "kun": "", "summa": "", "oy": "", "sana": "", "maktab": school, "telefon": phone}
    vals.update({k: str(x) for k, x in v.items()})
    text = sms_template(db, kind)
    for k, x in vals.items():
        text = text.replace("{" + k + "}", x)
    return re.sub(r"[ \t]+", " ", text).strip()


def contact_links(phone, text):
    """Qo'ng'iroq / SMS / Telegram / WhatsApp havolalari."""
    p = normalize_phone(phone or "") or ""
    digits = re.sub(r"\D", "", p)
    if not digits:
        return None
    q = quote(text, safe="")
    return {"phone": p, "digits": digits, "tel": "tel:+" + digits, "sms": f"sms:+{digits}?body={q}",
            "tg": f"tg://msg?text={q}", "wa": f"https://wa.me/{digits}?text={q}"}


def absence_message(db, name, days):
    return render_sms(db, "absent", name, kun=days)


COURSE_LESSONS = 96      # kursda jami dars kuni
LESSON_HOURS = 1.5       # bir dars soati (96 kun = 144 soat)


def fmt_hours(h):
    return (f"{h:.1f}".rstrip("0").rstrip(".")).replace(".", ",")


def course_progress(db, s, schedule):
    """Kurs bo'yicha qolgan kun/soat va taxminiy yakunlanish sanasi.
    Faqat 'Keldi' belgilangan darslar hisoblanadi; kelmagan kun kursni uzaytiradi."""
    try:
        start = date.fromisoformat((s["created_at"] or "")[:10])
    except ValueError:
        start = date.today()
    done = db.execute("SELECT COUNT(*) FROM attendance WHERE student_id=? AND status='present'",
                      (s["id"],)).fetchone()[0]
    left = max(COURSE_LESSONS - done, 0)
    days = SCHEDULE_DAYS.get(schedule)
    out = {"start": start, "done": min(done, COURSE_LESSONS), "left": left, "total": COURSE_LESSONS,
           "hours_total": COURSE_LESSONS * LESSON_HOURS, "hours_done": min(done, COURSE_LESSONS) * LESSON_HOURS,
           "hours_left": left * LESSON_HOURS, "percent": min(round(done * 100 / COURSE_LESSONS), 100),
           "finished": left == 0, "end": None, "per_week": len(days) if days else None}
    if left and days:
        d = date.today()
        marked = db.execute("SELECT 1 FROM attendance WHERE student_id=? AND day=?",
                            (s["id"], d.isoformat())).fetchone()
        if marked:
            d += timedelta(days=1)
        n = 0
        while True:
            if d.weekday() in days:
                n += 1
                if n == left:
                    break
            d += timedelta(days=1)
        out["end"] = d
        out["days_to_end"] = (d - date.today()).days
    elif left == 0:
        last = db.execute("SELECT MAX(day) FROM attendance WHERE student_id=? AND status='present'",
                          (s["id"],)).fetchone()[0]
        out["end"] = date.fromisoformat(last) if last else None
    return out


def payment_rows(db, month):
    """Har bir o'quvchi uchun shu oydagi to'lov holati (muddati o'tganlik bilan).
    Faqat shu oygacha qabul qilingan o'quvchilar kiradi."""
    rows = db.execute(
        """
        SELECT s.id, s.full_name, s.monthly_fee AS fee, COALESCE(SUM(p.amount), 0) AS paid,
               MAX(p.id) AS last_pid
        FROM students s
        LEFT JOIN payments p ON p.student_id = s.id AND p.month = ?
        WHERE substr(s.created_at, 1, 7) <= ?
        GROUP BY s.id
        ORDER BY s.full_name COLLATE NOCASE
        """,
        (month, month),
    ).fetchall()
    today, dd = date.today(), due_day(db)
    cur_month = month_key(today)
    result = []
    for r in rows:
        fee, paid = r["fee"], r["paid"]
        is_paid = paid >= fee
        if is_paid:
            overdue = False
        elif month < cur_month:
            overdue = True
        else:
            overdue = month == cur_month and today.day > dd
        result.append({
            "id": r["id"], "full_name": r["full_name"], "fee": fee, "paid": paid,
            "is_paid": is_paid, "remaining": max(fee - paid, 0),
            "last_pid": r["last_pid"], "overdue": overdue,
        })
    return result


def school_header(db):
    """Chek va hisobot tepasidagi maktab nomi, manzili va telefoni."""
    name = (get_setting(db, "school_name", "") or "").strip() or "NANO IT SCHOOL"
    lines = [{"k": "title", "t": name.upper()}]
    for key in ("school_address", "school_phone"):
        val = (get_setting(db, key, "") or "").strip()
        if val:
            lines.append({"k": "c", "t": val, "soft": True, "s": 15})
    return lines


def month_stats(db, month):
    """Hisobot va Excel uchun umumiy hisob-kitob."""
    like = month + "-%"
    rows = payment_rows(db, month)
    expected = sum(r["fee"] for r in rows)
    paid = sum(min(r["paid"], r["fee"]) for r in rows)
    debtors = sorted((r for r in rows if not r["is_paid"]), key=lambda r: -r["remaining"])
    att = db.execute(
        "SELECT COALESCE(SUM(status='present'),0) AS p, COALESCE(SUM(status='absent'),0) AS a "
        "FROM attendance WHERE day LIKE ?", (like,)).fetchone()
    marked = att["p"] + att["a"]
    groups = db.execute(
        """
        SELECT g.name, COUNT(DISTINCT s.id) AS students,
               COALESCE(SUM(a.status = 'present'), 0) AS present,
               COALESCE(SUM(a.status = 'absent'), 0) AS absent
        FROM groups g
        LEFT JOIN students s ON s.group_id = g.id
        LEFT JOIN attendance a ON a.student_id = s.id AND a.day LIKE ?
        GROUP BY g.id ORDER BY g.id
        """, (like,)).fetchall()
    absentees = db.execute(
        """
        SELECT s.full_name, COUNT(*) AS n FROM attendance a
        JOIN students s ON s.id = a.student_id
        WHERE a.status = 'absent' AND a.day LIKE ?
        GROUP BY s.id ORDER BY n DESC, s.full_name LIMIT 5
        """, (like,)).fetchall()
    return {
        "rows": rows, "expected": expected, "paid": paid, "remaining": max(expected - paid, 0),
        "percent_paid": round(paid * 100 / expected) if expected else 0,
        "paid_count": sum(1 for r in rows if r["is_paid"]), "total": len(rows),
        "debtors": debtors, "present": att["p"], "absent": att["a"],
        "percent_att": round(att["p"] * 100 / marked) if marked else 0,
        "groups": groups, "absentees": absentees,
    }


# ----------------------------------------------------------------------- filters
@app.template_filter("som")
def som(value):
    """4800000 -> '4 800 000' (bo'linmas bo'shliq bilan)."""
    return f"{int(value or 0):,}".replace(",", " ")


@app.template_filter("dmy")
def dmy(value):
    d = value if isinstance(value, date) else date.fromisoformat(value)
    return d.strftime("%d.%m.%Y")


@app.template_filter("initials")
def initials(name):
    parts = (name or "").split()
    return "".join(p[0] for p in parts[:2]).upper() or "?"


@app.template_filter("name_parts")
def name_parts(name):
    parts = (name or "").split(None, 1)
    return (parts[0] if parts else "", parts[1] if len(parts) > 1 else "")


app.secret_key = os.environ.get("SECRET_KEY") or init_db()
if os.environ.get("SECRET_KEY"):
    init_db()
