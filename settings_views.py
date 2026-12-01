"""Sozlamalar bo'limi: maktab ma'lumotlari, guruhlar, yo'nalishlar, parol (PIN), zaxira nusxa,
Excel eksport va bildirishnomalar."""
import io
import os
import re
import sqlite3
import tempfile
import time
from datetime import date, datetime

from flask import (abort, flash, g, jsonify, redirect, render_template, request, send_file,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import secrets

from core import (DB_PATH, SCHEDULE_DAYS, SCHEDULES, UZ_MONTHS, app, due_day, ensure_schema,
                  get_db, get_setting, month_key, month_stats, parse_month, payment_rows,
                  set_setting, valid_time)
from core import absence_streaks, absence_threshold, prior_debts, DEFAULT_ABSENCE_TEXT
from xlsx import make_xlsx

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# ============================================================ PAROL (PIN) va kirish
FAILS = {}            # ip -> [urinishlar soni, birinchi urinish vaqti]
MAX_FAILS, LOCK_SECONDS = 5, 300


def locked_for():
    ip = request.remote_addr or "?"
    rec = FAILS.get(ip)
    if not rec:
        return 0
    left = LOCK_SECONDS - (time.time() - rec[1])
    if left <= 0:
        FAILS.pop(ip, None)
        return 0
    return int(left) + 1 if rec[0] >= MAX_FAILS else 0


def register_fail():
    ip = request.remote_addr or "?"
    rec = FAILS.get(ip)
    if not rec or time.time() - rec[1] > LOCK_SECONDS:
        FAILS[ip] = [1, time.time()]
    else:
        rec[0] += 1


def clear_fails():
    FAILS.pop(request.remote_addr or "?", None)


def pin_ok(pin):
    h = get_setting(get_db(), "pin_hash", "")
    return bool(h) and check_password_hash(h, pin or "")


def lock_message():
    wait = locked_for()
    return f"Juda ko‘p urinish. {wait} soniyadan keyin qayta urining" if wait else None


REQUIRE_PIN = os.environ.get("NANO_REQUIRE_PIN") == "1"


@app.before_request
def auth_guard():
    if request.endpoint in (None, "static", "kirish"):
        return None
    if not get_setting(get_db(), "pin_hash", ""):
        # serverda (NANO_REQUIRE_PIN=1) PIN o'rnatilmaguncha boshqa sahifalar yopiq
        if REQUIRE_PIN and request.endpoint != "s_xavfsizlik":
            if request.path.startswith("/api/"):
                return jsonify(ok=False, error="Avval PIN o‘rnating"), 401
            flash("Ma‘lumotlar himoyasi uchun avval PIN o‘rnating", "error")
            return redirect(url_for("s_xavfsizlik"))
        return None
    if session.get("auth"):
        return None
    if request.path.startswith("/api/"):
        return jsonify(ok=False, error="Avval PIN kiriting"), 401
    nxt = request.path if request.method == "GET" else None
    return redirect(url_for("kirish", next=nxt))


@app.route("/kirish", methods=["GET", "POST"])
def kirish():
    db = get_db()
    if not get_setting(db, "pin_hash", ""):
        return redirect(url_for("index"))
    nxt = request.values.get("next", "")
    if not nxt.startswith("/") or nxt.startswith("//"):
        nxt = ""
    error = None
    if request.method == "POST":
        error = lock_message()
        if not error:
            if pin_ok(request.form.get("pin", "")):
                clear_fails()
                session.clear()
                session["auth"] = True
                session.permanent = True
                return redirect(nxt or url_for("index"))
            register_fail()
            error = lock_message() or "PIN noto‘g‘ri"
    return render_template("kirish.html", error=error, next=nxt)


@app.post("/chiqish")
def chiqish():
    session.clear()
    return redirect(url_for("kirish"))


@app.route("/sozlamalar/xavfsizlik", methods=["GET", "POST"])
def s_xavfsizlik():
    db = get_db()
    has_pin = bool(get_setting(db, "pin_hash", ""))
    errors = []
    if request.method == "POST":
        act = request.form.get("action", "")
        cur = request.form.get("current", "")
        new = request.form.get("new", "")
        rep = request.form.get("repeat", "")
        if act not in ("set", "remove"):
            abort(400)
        errors_lock = lock_message()
        if errors_lock:
            errors.append(errors_lock)
        elif has_pin and not pin_ok(cur):
            register_fail()
            errors.append("Joriy PIN noto‘g‘ri")
        elif act == "remove" and REQUIRE_PIN:
            errors.append("Serverda PINni o‘chirib bo‘lmaydi")
        elif act == "remove":
            set_setting(db, "pin_hash", "")
            db.commit()
            clear_fails()
            flash("PIN o‘chirildi. Panel endi parolsiz ochiladi", "success")
            return redirect(url_for("s_xavfsizlik"))
        elif not re.fullmatch(r"\d{4,8}", new):
            errors.append("PIN 4 dan 8 gacha raqamdan iborat bo‘lsin")
        elif new != rep:
            errors.append("Ikkala PIN bir xil emas")
        else:
            set_setting(db, "pin_hash", generate_password_hash(new))
            db.commit()
            clear_fails()
            session["auth"] = True
            session.permanent = True
            flash("PIN saqlandi", "success")
            return redirect(url_for("s_xavfsizlik"))
    return render_template("s_xavfsizlik.html", nav="settings", has_pin=has_pin, errors=errors,
                           require_pin=REQUIRE_PIN)


# ===================================================================== SOZLAMALAR
@app.route("/sozlamalar")
def sozlamalar():
    db = get_db()
    return render_template(
        "sozlamalar.html", nav="settings",
        has_pin=bool(get_setting(db, "pin_hash", "")),
        school=(get_setting(db, "school_name", "") or "NANO IT SCHOOL"),
        group_count=db.execute("SELECT COUNT(*) FROM groups").fetchone()[0],
        course_count=db.execute("SELECT COUNT(*) FROM courses").fetchone()[0],
    )


@app.route("/sozlamalar/umumiy", methods=["GET", "POST"])
def s_umumiy():
    db = get_db()
    errors = []
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in
                ("school_name", "school_phone", "school_address")}
        form["due_day"] = request.form.get("due_day", "").strip() or str(due_day(db))
        form["absence_days"] = request.form.get("absence_days", "").strip()
        form["absence_template"] = request.form.get("absence_template", get_setting(db, "absence_template", "")).strip()
        try:
            ad = int(form["absence_days"] or absence_threshold(db))
            if not 1 <= ad <= 10:
                raise ValueError
        except ValueError:
            errors.append("Ketma-ket kelmagan kunlar soni 1 dan 10 gacha bo‘lsin")
        if len(form["absence_template"]) > 400:
            errors.append("Xabar matni 400 belgidan oshmasin")
        if not form["school_name"]:
            errors.append("Maktab nomini kiriting")
        if len(form["school_name"]) > 40:
            errors.append("Nom 40 belgidan oshmasin")
        try:
            dd = int(form["due_day"])
            if not 1 <= dd <= 28:
                raise ValueError
        except ValueError:
            errors.append("To‘lov kuni 1 dan 28 gacha bo‘lsin")
        if not errors:
            for k in ("school_name", "school_phone", "school_address"):
                set_setting(db, k, form[k])
            set_setting(db, "due_day", str(dd))
            set_setting(db, "absence_days", str(ad))
            set_setting(db, "absence_template", form["absence_template"])
            db.commit()
            flash("Sozlamalar saqlandi", "success")
            return redirect(url_for("s_umumiy"))
    else:
        form = {
            "school_name": get_setting(db, "school_name", "") or "NANO IT SCHOOL",
            "school_phone": get_setting(db, "school_phone", ""),
            "school_address": get_setting(db, "school_address", ""),
            "due_day": str(due_day(db)),
            "absence_days": str(absence_threshold(db)),
            "absence_template": get_setting(db, "absence_template", "") or DEFAULT_ABSENCE_TEXT,
        }
    return render_template("s_umumiy.html", nav="settings", form=form, errors=errors)


# ----------------------------------------------------------- guruhlar va dars vaqtlari
@app.route("/sozlamalar/guruhlar")
def s_guruhlar():
    db = get_db()
    groups = db.execute(
        """SELECT g.*, COUNT(s.id) AS students FROM groups g
           LEFT JOIN students s ON s.group_id = g.id GROUP BY g.id ORDER BY g.id""").fetchall()
    slots = db.execute("SELECT * FROM slots ORDER BY start_time, end_time").fetchall()
    return render_template("s_guruhlar.html", nav="settings", groups=groups, slots=slots,
                           schedules=SCHEDULES)


@app.route("/sozlamalar/guruhlar/yangi", methods=["GET", "POST"], defaults={"gid": None})
@app.route("/sozlamalar/guruhlar/<int:gid>", methods=["GET", "POST"])
def s_guruh(gid):
    db = get_db()
    row = None
    if gid is not None:
        row = db.execute("SELECT * FROM groups WHERE id = ?", (gid,)).fetchone()
        if row is None:
            abort(404)
    errors = []
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in ("name", "start_time", "end_time", "schedule")}
        if not form["name"] or len(form["name"]) > 30:
            errors.append("Guruh nomini kiriting (30 belgigacha)")
        if not (valid_time(form["start_time"]) and valid_time(form["end_time"])):
            errors.append("Dars vaqtini to‘g‘ri kiriting")
        elif form["start_time"] >= form["end_time"]:
            errors.append("Tugash vaqti boshlanishidan keyin bo‘lsin")
        if form["schedule"] not in SCHEDULES:
            errors.append("Dars kunlarini tanlang")
        if not errors:
            vals = (form["name"], form["start_time"], form["end_time"], form["schedule"])
            if gid is None:
                db.execute("INSERT INTO groups (name, start_time, end_time, schedule) VALUES (?, ?, ?, ?)", vals)
                flash("Guruh qo‘shildi", "success")
            else:
                db.execute("UPDATE groups SET name = ?, start_time = ?, end_time = ?, schedule = ? WHERE id = ?",
                           vals + (gid,))
                flash("Guruh saqlandi", "success")
            db.commit()
            return redirect(url_for("s_guruhlar"))
    else:
        form = ({"name": row["name"], "start_time": row["start_time"], "end_time": row["end_time"],
                 "schedule": row["schedule"] or "har"} if row else
                {"name": "", "start_time": "14:00", "end_time": "16:00", "schedule": "toq"})
    return render_template("s_guruh.html", nav="settings", form=form, errors=errors,
                           schedules=SCHEDULES, editing=row is not None)


@app.post("/sozlamalar/guruhlar/<int:gid>/ochirish")
def s_guruh_ochirish(gid):
    db = get_db()
    row = db.execute(
        "SELECT g.name, COUNT(s.id) AS n FROM groups g LEFT JOIN students s ON s.group_id = g.id "
        "WHERE g.id = ? GROUP BY g.id", (gid,)).fetchone()
    if row is None:
        abort(404)
    if row["n"]:
        flash(f"«{row['name']}» guruhida {row['n']} ta o‘quvchi bor. Avval ularni boshqa guruhga o‘tkazing", "error")
    else:
        db.execute("DELETE FROM groups WHERE id = ?", (gid,))
        db.commit()
        flash("Guruh o‘chirildi", "success")
    return redirect(url_for("s_guruhlar"))


@app.post("/sozlamalar/vaqtlar/qosh")
def s_vaqt_qosh():
    db = get_db()
    a, b = request.form.get("start_time", "").strip(), request.form.get("end_time", "").strip()
    if not (valid_time(a) and valid_time(b)) or a >= b:
        flash("Dars vaqtini to‘g‘ri kiriting (tugash boshlanishidan keyin)", "error")
    else:
        try:
            db.execute("INSERT INTO slots (start_time, end_time) VALUES (?, ?)", (a, b))
            db.commit()
            flash("Dars vaqti qo‘shildi", "success")
        except sqlite3.IntegrityError:
            flash("Bu dars vaqti allaqachon bor", "error")
    return redirect(url_for("s_guruhlar"))


@app.post("/sozlamalar/vaqtlar/<int:sid>/ochirish")
def s_vaqt_ochirish(sid):
    db = get_db()
    db.execute("DELETE FROM slots WHERE id = ?", (sid,))
    db.commit()
    flash("Dars vaqti o‘chirildi (o‘quvchilarning vaqti o‘zgarmaydi)", "success")
    return redirect(url_for("s_guruhlar"))


# ------------------------------------------------------------ yo'nalishlar va narxlar
def parse_price(raw):
    return int(re.sub(r"\D", "", raw or "") or 0)


@app.route("/sozlamalar/yonalishlar")
def s_yonalishlar():
    db = get_db()
    courses = db.execute(
        """SELECT c.*, (SELECT COUNT(*) FROM students s WHERE s.course = c.name) AS students
           FROM courses c ORDER BY c.name COLLATE NOCASE""").fetchall()
    return render_template("s_yonalishlar.html", nav="settings", courses=courses)


@app.post("/sozlamalar/yonalishlar/qosh")
def s_yonalish_qosh():
    db = get_db()
    name, price = request.form.get("name", "").strip(), parse_price(request.form.get("price"))
    if not name or len(name) > 40:
        flash("Yo‘nalish nomini kiriting (40 belgigacha)", "error")
    elif price <= 0:
        flash("Oylik narxni kiriting", "error")
    else:
        try:
            db.execute("INSERT INTO courses (name, price) VALUES (?, ?)", (name, price))
            db.commit()
            flash("Yo‘nalish qo‘shildi", "success")
        except sqlite3.IntegrityError:
            flash("Bunday yo‘nalish allaqachon bor", "error")
    return redirect(url_for("s_yonalishlar"))


@app.post("/sozlamalar/yonalishlar/<int:cid>")
def s_yonalish_saqla(cid):
    db = get_db()
    row = db.execute("SELECT name FROM courses WHERE id = ?", (cid,)).fetchone()
    if row is None:
        abort(404)
    name, price = request.form.get("name", "").strip(), parse_price(request.form.get("price"))
    if not name or len(name) > 40 or price <= 0:
        flash("Nom va narxni to‘g‘ri kiriting", "error")
        return redirect(url_for("s_yonalishlar"))
    try:
        db.execute("UPDATE courses SET name = ?, price = ? WHERE id = ?", (name, price, cid))
        if name != row["name"]:   # o'quvchilardagi yo'nalish nomi ham yangilansin
            db.execute("UPDATE students SET course = ? WHERE course = ?", (name, row["name"]))
        db.commit()
        flash("Saqlandi. Yangi narx faqat yangi qabul qilinadigan o‘quvchilarga qo‘llanadi", "success")
    except sqlite3.IntegrityError:
        flash("Bunday nomli yo‘nalish allaqachon bor", "error")
    return redirect(url_for("s_yonalishlar"))


@app.post("/sozlamalar/yonalishlar/<int:cid>/ochirish")
def s_yonalish_ochirish(cid):
    db = get_db()
    db.execute("DELETE FROM courses WHERE id = ?", (cid,))
    db.commit()
    flash("Yo‘nalish o‘chirildi (o‘quvchilarda nomi saqlanib qoladi)", "success")
    return redirect(url_for("s_yonalishlar"))


# ============================================================ ZAXIRA NUSXA va EXCEL
def snapshot_bytes():
    """Bazaning toza nusxasi (PIN va maxfiy kalitsiz)."""
    src = sqlite3.connect(DB_PATH)
    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        dst = sqlite3.connect(tmp)
        src.backup(dst)
        src.close()
        dst.execute("DELETE FROM settings WHERE key IN ('pin_hash', 'secret_key', 'last_backup')")
        dst.commit()
        dst.execute("VACUUM")
        dst.close()
        with open(tmp, "rb") as f:
            return f.read()
    finally:
        os.remove(tmp)


@app.route("/sozlamalar/zaxira")
def s_zaxira():
    db = get_db()
    last = get_setting(db, "last_backup", "")
    return render_template(
        "s_zaxira.html", nav="settings", last_backup=last,
        students=db.execute("SELECT COUNT(*) FROM students").fetchone()[0],
        month=month_key(),
    )


@app.route("/sozlamalar/zaxira/yuklab")
def s_zaxira_yuklab():
    db = get_db()
    data = snapshot_bytes()
    set_setting(db, "last_backup", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    db.commit()
    return send_file(io.BytesIO(data), as_attachment=True,
                     download_name=f"nano-zaxira-{date.today().isoformat()}.db",
                     mimetype="application/octet-stream")


@app.post("/sozlamalar/zaxira/tiklash")
def s_tiklash():
    f = request.files.get("file")
    if not f or not f.filename:
        flash("Zaxira faylini tanlang", "error")
        return redirect(url_for("s_zaxira"))

    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        f.save(tmp)
        src = sqlite3.connect(tmp)
        try:
            ok = src.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.DatabaseError:
            ok, tables = False, set()
        if not ok or not {"students", "groups", "attendance", "payments"} <= tables:
            src.close()
            flash("Bu to‘g‘ri zaxira fayli emas", "error")
            return redirect(url_for("s_zaxira"))

        # joriy xavfsizlik sozlamalarini saqlab qolamiz (zaxira ularni o'zgartirmasin)
        db = get_db()
        keep = {k: get_setting(db, k, "") for k in ("pin_hash", "secret_key")}
        db.close()
        g.pop("db", None)

        cur = sqlite3.connect(DB_PATH)           # xavfsizlik uchun joriy bazaning nusxasi
        old = sqlite3.connect(DB_PATH + ".oldingi")
        cur.backup(old)
        old.close()
        cur.close()

        dst = sqlite3.connect(DB_PATH)
        src.backup(dst)
        src.close()
        ensure_schema(dst)
        set_setting(dst, "pin_hash", keep["pin_hash"])
        set_setting(dst, "secret_key", keep["secret_key"] or secrets.token_hex(32))
        dst.commit()
        dst.close()
    finally:
        os.remove(tmp)
    flash("Ma‘lumotlar zaxiradan tiklandi", "success")
    return redirect(url_for("s_zaxira"))


def xlsx_response(sheets, name):
    return send_file(io.BytesIO(make_xlsx(sheets)), as_attachment=True, download_name=name,
                     mimetype=XLSX_MIME)


@app.route("/eksport/oquvchilar.xlsx")
def eksport_oquvchilar():
    db = get_db()
    rows = [["№", "F.I.Sh.", "Tug‘ilgan sana", "Telefon 1", "Telefon 2", "Yo‘nalish", "Guruh",
             "Dars vaqti", "Oylik to‘lov (so‘m)"]]
    q = db.execute(
        """SELECT s.*, g.name AS gname, COALESCE(s.lesson_start, g.start_time) AS ts,
                  COALESCE(s.lesson_end, g.end_time) AS te
           FROM students s LEFT JOIN groups g ON g.id = s.group_id
           ORDER BY s.full_name COLLATE NOCASE""").fetchall()
    for i, s in enumerate(q, 1):
        bd = date.fromisoformat(s["birth_date"]).strftime("%d.%m.%Y") if s["birth_date"] else ""
        rows.append([i, s["full_name"], bd, s["phone1"], s["phone2"] or "", s["course"],
                     s["gname"] or "", f"{s['ts']}–{s['te']}" if s["ts"] else "", s["monthly_fee"]])
    return xlsx_response([("O‘quvchilar", rows)], f"oquvchilar-{date.today().isoformat()}.xlsx")


@app.route("/eksport/hisobot.xlsx")
def eksport_hisobot():
    db = get_db()
    y, m = parse_month(request.args.get("oy"))
    month = f"{y:04d}-{m:02d}"
    st = month_stats(db, month)

    summary = [["Ko‘rsatkich", "Qiymat"],
               ["Oy", f"{UZ_MONTHS[m - 1]} {y}"],
               ["Jami o‘quvchilar", st["total"]],
               ["To‘laganlar", st["paid_count"]],
               ["To‘lamaganlar", st["total"] - st["paid_count"]],
               ["Kutilgan summa (so‘m)", st["expected"]],
               ["To‘langan summa (so‘m)", st["paid"]],
               ["Qolgan summa (so‘m)", st["remaining"]],
               ["To‘lov bajarilishi (%)", st["percent_paid"]],
               ["Keldi (marta)", st["present"]],
               ["Kelmadi (marta)", st["absent"]],
               ["Kelish foizi (%)", st["percent_att"]]]

    pay = [["№", "F.I.Sh.", "Oylik to‘lov", "To‘langan", "Qolgan", "Holat"]]
    for i, r in enumerate(st["rows"], 1):
        status = "To‘ladi" if r["is_paid"] else ("Muddati o‘tgan" if r["overdue"] else "To‘lamadi")
        pay.append([i, r["full_name"], r["fee"], min(r["paid"], r["fee"]), r["remaining"], status])
    n = len(pay)
    pay.append(["", "JAMI", sum(r["fee"] for r in st["rows"]), st["paid"], st["remaining"], ""])

    att = [["№", "F.I.Sh.", "Guruh", "Keldi", "Kelmadi", "Kelish foizi (%)"]]
    q = db.execute(
        """SELECT s.full_name, g.name AS gname,
                  COALESCE(SUM(a.status = 'present'), 0) AS p, COALESCE(SUM(a.status = 'absent'), 0) AS a
           FROM students s LEFT JOIN groups g ON g.id = s.group_id
           LEFT JOIN attendance a ON a.student_id = s.id AND a.day LIKE ?
           GROUP BY s.id ORDER BY s.full_name COLLATE NOCASE""", (month + "-%",)).fetchall()
    for i, r in enumerate(q, 1):
        tot = r["p"] + r["a"]
        att.append([i, r["full_name"], r["gname"] or "", r["p"], r["a"],
                    round(r["p"] * 100 / tot) if tot else 0])

    return xlsx_response([("Xulosa", summary), ("To‘lovlar", pay, {0, n}), ("Davomat", att)],
                         f"hisobot-{month}.xlsx")


# ================================================================= BILDIRISHNOMALAR
def build_notifications(db):
    items, today, now = [], date.today(), datetime.now()

    # 1) to'lov muddati
    dd = due_day(db)
    unpaid = [r for r in payment_rows(db, month_key(today)) if not r["is_paid"]]
    if unpaid:
        names = ", ".join(r["full_name"] for r in unpaid[:4])
        if len(unpaid) > 4:
            names += f" va yana {len(unpaid) - 4} ta"
        if today.day > dd:
            items.append({"kind": "late", "href": url_for("tolovlar"), "text": names,
                          "title": f"{len(unpaid)} ta o‘quvchi to‘lov muddatini o‘tkazdi"})
        elif dd - today.day <= 3:
            left = dd - today.day
            items.append({"kind": "soon", "href": url_for("tolovlar"),
                          "title": "To‘lov muddati bugun" if left == 0 else f"To‘lov muddatiga {left} kun qoldi",
                          "text": f"{len(unpaid)} ta o‘quvchi hali to‘lamagan: {names}"})

    # 1b) oldingi oylardan qarzdorlar
    debts = prior_debts(db)
    if debts:
        names = ", ".join(d["full_name"] for d in debts[:3]) + (f" va yana {len(debts) - 3} ta" if len(debts) > 3 else "")
        items.append({"kind": "debt", "href": url_for("qarzlar"),
                      "title": f"{len(debts)} ta o‘quvchining oldingi oylardan qarzi bor", "text": names})

    # 1c) ketma-ket darsga kelmaganlar
    th = absence_threshold(db)
    ab = [(sid, st) for sid, st in absence_streaks(db).items() if st["streak"] >= th]
    if ab:
        rows = db.execute("SELECT id, full_name FROM students WHERE id IN (%s)" % ",".join("?" * len(ab)),
                          [a[0] for a in ab]).fetchall()
        names = ", ".join(r["full_name"] for r in rows[:3]) + (f" va yana {len(rows) - 3} ta" if len(rows) > 3 else "")
        items.append({"kind": "absent", "href": url_for("kelmaganlar"),
                      "title": f"{len(rows)} ta o‘quvchi {th} kundan ortiq ketma-ket kelmadi",
                      "text": names + ". Ota-onaga xabar matni tayyor"})

    # 2) bugungi davomat belgilanmagan guruhlar (dars kuni va dars boshlangan bo'lsa)
    if today.weekday() != 6:
        rows = db.execute(
            """SELECT g.id, g.name, g.start_time, g.end_time, g.schedule,
                      COUNT(DISTINCT s.id) AS n,
                      COUNT(DISTINCT a.student_id) AS marked
               FROM groups g LEFT JOIN students s ON s.group_id = g.id
               LEFT JOIN attendance a ON a.student_id = s.id AND a.day = ?
               GROUP BY g.id ORDER BY g.id""", (today.isoformat(),)).fetchall()
        for g_ in rows:
            days = SCHEDULE_DAYS.get(g_["schedule"] or "har", SCHEDULE_DAYS["har"])
            if g_["n"] and not g_["marked"] and today.weekday() in days and now.strftime("%H:%M") >= g_["start_time"]:
                items.append({"kind": "att", "href": url_for("davomat", group=g_["id"]),
                              "title": f"{g_['name']}: bugungi davomat belgilanmagan",
                              "text": f"Dars {g_['start_time']}–{g_['end_time']}, {g_['n']} ta o‘quvchi"})

    # 3) zaxira nusxa
    last = get_setting(db, "last_backup", "")
    try:
        days = (now - datetime.strptime(last, "%Y-%m-%d %H:%M:%S")).days if last else None
    except ValueError:
        days = None
    if days is None or days >= 7:
        items.append({"kind": "backup", "href": url_for("s_zaxira"),
                      "title": "Zaxira nusxa olinmagan" if days is None else f"Zaxira nusxa {days} kun oldin olingan",
                      "text": "Ma‘lumotlar yo‘qolmasligi uchun nusxa oling"})
    return items


@app.context_processor
def inject_notifications():
    try:
        db = get_db()
        if get_setting(db, "pin_hash", "") and not session.get("auth"):
            return {"notif_count": 0}
        return {"notif_count": len(build_notifications(db))}
    except Exception:  # bildirishnoma xatosi sahifani buzmasin
        return {"notif_count": 0}


@app.route("/bildirishnomalar")
def bildirishnomalar():
    return render_template("bildirishnomalar.html", nav="home", items=build_notifications(get_db()))
