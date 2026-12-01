(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  /* ---------- Xabarlar (toast) ---------- */
  function autoHide(el) {
    setTimeout(() => el.classList.add("hide"), 3200);
    setTimeout(() => el.remove(), 3700);
  }
  function toast(msg, type = "info") {
    let stack = $("#toasts");
    if (!stack) {
      stack = document.createElement("div");
      stack.id = "toasts";
      stack.className = "toast-stack";
      document.body.appendChild(stack);
    }
    const t = document.createElement("div");
    t.className = "toast " + type;
    t.textContent = msg;
    stack.appendChild(t);
    autoHide(t);
  }
  $$(".toast").forEach(autoHide);
  window.nanoToast = toast;

  async function postJSON(url, data) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    let json = {};
    try { json = await res.json(); } catch (_) {}
    if (!res.ok || !json.ok) throw new Error(json.error || "Xatolik yuz berdi");
    return json;
  }

  /* ---------- Hali tayyor bo'lmagan tugmalar ---------- */
  $$("[data-soon]").forEach((el) =>
    el.addEventListener("click", (e) => {
      e.preventDefault();
      toast("Bu bo‘lim tez orada qo‘shiladi");
    })
  );

  /* ---------- Telefon maskasi: +998 90 123 45 67 ---------- */
  function fmtPhone(value) {
    let d = value.replace(/\D/g, "");
    if (d.startsWith("998")) d = d.slice(3);
    d = d.slice(0, 9);
    let out = "+998";
    if (d.length) out += " " + d.slice(0, 2);
    if (d.length > 2) out += " " + d.slice(2, 5);
    if (d.length > 5) out += " " + d.slice(5, 7);
    if (d.length > 7) out += " " + d.slice(7, 9);
    return out;
  }
  $$("[data-phone]").forEach((el) => {
    el.addEventListener("input", () => {
      const v = el.value;
      if (v.startsWith("+") && v.length <= 4) { el.value = ""; return; }
      el.value = v.trim() ? fmtPhone(v) : "";
    });
  });

  /* ---------- Summa maskasi: 250 000 ---------- */
  $$("[data-money]").forEach((el) => {
    el.addEventListener("input", () => {
      const d = el.value.replace(/\D/g, "").replace(/^0+(?=\d)/, "");
      el.value = d ? d.replace(/\B(?=(\d{3})+(?!\d))/g, " ") : "";
    });
  });

  /* ---------- Sana maydoni: "Sana tanlang..." ko'rinib turadi ---------- */
  $$("[data-date]").forEach((el) => {
    const toDate = () => {
      el.type = "date";
      try { el.showPicker && el.showPicker(); } catch (_) {}
    };
    const toText = () => { if (!el.value) el.type = "text"; };
    el.addEventListener("focus", toDate);
    el.addEventListener("click", toDate);
    el.addEventListener("blur", toText);
    if (el.value) el.type = "date";
  });

  /* ---------- O'quvchilar ro'yxati: qidiruv ---------- */
  const stList = $("#stList");
  const stSearch = $("#stSearch");
  if (stList && stSearch) {
    stSearch.addEventListener("input", () => {
      const q = stSearch.value.trim().toLowerCase();
      $$(".st-row", stList).forEach((r) => (r.hidden = !!q && !r.dataset.name.includes(q)));
    });
  }

  /* ---------- Ko'rinish: mavzu (shu qurilmada saqlanadi) ---------- */
  const store = {
    get: (k, d) => { try { return localStorage.getItem(k) || d; } catch (_) { return d; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch (_) {} },
  };
  function applyTheme(t) {
    const dark = t === "dark" || (t === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
  }
  const markSeg = () => {
    const t = store.get("nano_theme", "light");
    $$("[data-theme-set]").forEach((b) => b.classList.toggle("active", b.dataset.themeSet === t));
  };
  $$("[data-theme-set]").forEach((b) => b.addEventListener("click", () => {
    store.set("nano_theme", b.dataset.themeSet); applyTheme(b.dataset.themeSet); markSeg();
  }));
  markSeg();

  /* ---------- Faqat raqam kiritiladigan maydonlar (PIN) ---------- */
  $$("[data-digits]").forEach((el) =>
    el.addEventListener("input", () => { el.value = el.value.replace(/\D/g, ""); })
  );

  /* ---------- Qabul: yo'nalish tanlansa, oylik summa o'zi chiqadi ---------- */
  const courseSel = $("#course"), feeInp = $("#fee");
  if (courseSel && feeInp) {
    let touched = !!feeInp.value;
    feeInp.addEventListener("input", () => { touched = true; });
    courseSel.addEventListener("change", () => {
      const price = parseInt((courseSel.selectedOptions[0] || {}).dataset?.price || "0", 10);
      if (!touched && price > 0) feeInp.value = String(price).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    });
  }

  /* ---------- O'chirishni tasdiqlash ---------- */
  $$("form[data-confirm]").forEach((f) =>
    f.addEventListener("submit", (e) => {
      if (!confirm(f.dataset.confirm)) e.preventDefault();
    })
  );

  /* ---------- Davomat ---------- */
  const attList = $("#attList");
  if (attList) {
    const day = attList.dataset.day;
    attList.addEventListener("click", async (e) => {
      const btn = e.target.closest(".btn-att");
      if (!btn) return;
      const row = btn.closest(".att-row");
      const status = btn.dataset.status;
      const wasActive = btn.classList.contains("active");
      const buttons = $$(".btn-att", row);
      buttons.forEach((b) => (b.disabled = true));
      try {
        await postJSON("/api/attendance", {
          student_id: Number(row.dataset.id),
          day,
          status: wasActive ? null : status,
        });
        buttons.forEach((b) => b.classList.remove("active"));
        if (!wasActive) btn.classList.add("active");
      } catch (err) {
        toast(err.message, "error");
      } finally {
        buttons.forEach((b) => (b.disabled = false));
      }
    });

    const pick = $("#dayPick");
    if (pick) {
      pick.addEventListener("change", () => {
        if (!pick.value) return;
        const url = new URL(location.href);
        url.searchParams.set("day", pick.value);
        location.href = url.toString();
      });
      pick.addEventListener("click", () => {
        try { pick.showPicker && pick.showPicker(); } catch (_) {}
      });
    }
  }

  /* ---------- To'lovlar: qidiruv, filtr, to'lovni saqlash ---------- */
  const payList = $("#payList");
  if (payList) {
    const rows = $$(".pay-row", payList);
    const search = $("#search");
    const filterBtn = $("#filterBtn");
    const menu = $("#filterMenu");
    let status = "all";

    const apply = () => {
      const q = (search.value || "").trim().toLowerCase();
      rows.forEach((r) => {
        const okStatus = status === "all" || r.dataset.status === status;
        const okName = !q || r.dataset.name.includes(q);
        r.hidden = !(okStatus && okName);
      });
    };
    search.addEventListener("input", apply);

    filterBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      menu.hidden = !menu.hidden;
    });
    menu.addEventListener("click", (e) => {
      const b = e.target.closest("[data-f]");
      if (!b) return;
      status = b.dataset.f;
      $$("[data-f]", menu).forEach((x) => x.classList.toggle("on", x === b));
      menu.hidden = true;
      apply();
    });
    document.addEventListener("click", () => (menu.hidden = true));

  }

  /* ---------- To'lov formalari (To'lovlar sahifasi va o'quvchi kartochkasi) ---------- */
  $$("[data-pay-form]").forEach((form) =>
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const amount = parseInt(form.amount.value.replace(/\D/g, ""), 10);
      const btn = $("button", form);
      if (!amount) {
        toast("Summani kiriting", "error");
        form.amount.focus();
        return;
      }
      btn.disabled = true;
      try {
        const body = { student_id: Number(form.dataset.id), amount };
        if (form.dataset.month) body.month = form.dataset.month;
        const res = await postJSON("/api/payments", body);
        try { sessionStorage.setItem("flash", "To‘lov saqlandi. Chek tayyor"); } catch (_) {}
        location.href = "/chek/" + res.id;
      } catch (err) {
        toast(err.message, "error");
        btn.disabled = false;
      }
    })
  );

  /* ---------- Matnni nusxalash ---------- */
  $$("[data-copy]").forEach((b) =>
    b.addEventListener("click", async () => {
      const text = (document.getElementById(b.dataset.copy) || {}).textContent || "";
      try {
        await navigator.clipboard.writeText(text.trim());
      } catch (_) {
        const ta = document.createElement("textarea");
        ta.value = text.trim();
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand("copy"); } catch (_) {}
        ta.remove();
      }
      toast("Matn nusxalandi", "success");
    })
  );


  /* ---------- SMS: tarixga yozish, e'lon matni, asl matnga qaytarish ---------- */
  document.addEventListener("click", (e) => {
    const a = e.target.closest("[data-log]");
    if (!a) return;
    const ch = a.dataset.ch || "call";
    try {
      fetch("/api/sms/log", {
        method: "POST", keepalive: true, headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ student_id: Number(a.dataset.sid), kind: a.dataset.kind, channel: ch }),
      });
    } catch (_) {}
    const card = a.closest(".sms-card");
    if (card && !$(".tag.sent", card)) {
      const t = document.createElement("span");
      t.className = "tag adv sent";
      t.textContent = "yuborildi";
      const h = $("h3", card);
      if (h) h.appendChild(t);
    }
  });

  const newsText = $("#newsText");
  if (newsText) {
    const build = (ch, d, text) => {
      const q = encodeURIComponent(text);
      return ch === "sms" ? `sms:+${d}?body=${q}` : ch === "tg" ? `tg://msg?text=${q}` : `https://wa.me/${d}?text=${q}`;
    };
    const refresh = () => {
      $$(".sms-card").forEach((card) => {
        const text = newsText.value.replace(/\{ism\}/g, card.dataset.name);
        $$(".contact", card).forEach((c) =>
          $$("[data-ch]", c).forEach((a) => { a.href = build(a.dataset.ch, c.dataset.d, text); })
        );
      });
    };
    newsText.addEventListener("input", refresh);
    refresh();
  }

  $$("[data-reset]").forEach((b) =>
    b.addEventListener("click", () => {
      const t = document.getElementById(b.dataset.reset);
      if (t) t.value = b.dataset.default;
    })
  );

  try {
    const msg = sessionStorage.getItem("flash");
    if (msg) {
      sessionStorage.removeItem("flash");
      toast(msg, "success");
    }
  } catch (_) {}
})();
