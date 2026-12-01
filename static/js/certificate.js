/* Guvohnoma rasmi (canvas, A4 tik). Yuklab olish va yuborish tugmalari bilan. */
(() => {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const W = 990, H = 1400;
  const SERIF = 'Georgia, "Times New Roman", serif';
  const NAVY = "#14246b", GOLD = "#b8892b", INK = "#222a44", SOFT = "#6b7392";

  function wrap(ctx, text, maxW) {
    const words = String(text).split(/\s+/), out = [];
    let line = "";
    words.forEach((w) => {
      const t = line ? line + " " + w : w;
      if (ctx.measureText(t).width > maxW && line) { out.push(line); line = w; } else line = t;
    });
    if (line) out.push(line);
    return out;
  }
  function center(ctx, text, y, size, color, bold, maxW) {
    let s = size;
    ctx.font = `${bold ? "bold " : ""}${s}px ${SERIF}`;
    while (ctx.measureText(text).width > maxW && s > 18) {
      s -= 2; ctx.font = `${bold ? "bold " : ""}${s}px ${SERIF}`;
    }
    ctx.fillStyle = color; ctx.textAlign = "center"; ctx.fillText(text, W / 2, y);
  }
  function paragraph(ctx, text, y, size, color, lh, maxW) {
    ctx.font = `${size}px ${SERIF}`; ctx.fillStyle = color; ctx.textAlign = "center";
    wrap(ctx, text, maxW).forEach((ln, i) => ctx.fillText(ln, W / 2, y + i * lh));
    return y + wrap(ctx, text, maxW).length * lh;
  }
  function corner(ctx, x, y, sx, sy) {
    ctx.save(); ctx.translate(x, y); ctx.scale(sx, sy);
    ctx.strokeStyle = GOLD; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(0, 70); ctx.lineTo(0, 0); ctx.lineTo(70, 0); ctx.stroke();
    ctx.beginPath(); ctx.arc(0, 0, 14, 0, Math.PI / 2); ctx.stroke();
    ctx.restore();
  }

  function render(d) {
    const cv = document.createElement("canvas");
    const S = 2; cv.width = W * S; cv.height = H * S;
    const ctx = cv.getContext("2d"); ctx.scale(S, S);
    ctx.fillStyle = "#fffdf7"; ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = NAVY; ctx.lineWidth = 10; ctx.strokeRect(30, 30, W - 60, H - 60);
    ctx.strokeStyle = GOLD; ctx.lineWidth = 3; ctx.strokeRect(54, 54, W - 108, H - 108);
    corner(ctx, 54, 54, 1, 1); corner(ctx, W - 54, 54, -1, 1);
    corner(ctx, 54, H - 54, 1, -1); corner(ctx, W - 54, H - 54, -1, -1);

    const inner = W - 260;
    center(ctx, d.school.toUpperCase(), 170, 40, NAVY, true, inner);
    ctx.fillStyle = GOLD; ctx.fillRect(W / 2 - 90, 196, 180, 4);
    center(ctx, "O‘QUV MARKAZI", 238, 22, SOFT, false, inner);

    center(ctx, "GUVOHNOMA", 400, 84, NAVY, true, inner);
    center(ctx, "№ " + d.number, 450, 28, GOLD, true, inner);

    center(ctx, "Ushbu guvohnoma", 560, 28, SOFT, false, inner);
    center(ctx, d.name, 650, 58, INK, true, inner);
    ctx.fillStyle = GOLD; ctx.fillRect(130, 678, W - 260, 2);

    let y = paragraph(ctx,
      `«${d.course}» yo‘nalishi bo‘yicha ${d.days} kun (${d.hours} soat) davom etgan o‘quv kursini muvaffaqiyatli tamomlagani uchun topshirildi.`,
      760, 30, INK, 46, inner);
    y = paragraph(ctx, `Kurs davri: ${d.start} — ${d.end}`, y + 30, 26, SOFT, 40, inner);

    // imzolar
    const sy = 1030;
    ctx.strokeStyle = INK; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(130, sy); ctx.lineTo(380, sy); ctx.moveTo(W - 380, sy); ctx.lineTo(W - 130, sy); ctx.stroke();
    ctx.font = `22px ${SERIF}`; ctx.fillStyle = SOFT; ctx.textAlign = "center";
    ctx.fillText("Markaz direktori", 255, sy + 34);
    ctx.fillText("Sana: " + d.issued, W - 255, sy + 34);

    // QR
    const m = d.qr, n = m.length, cell = 5, quiet = 2, size = (n + quiet * 2) * cell;
    const qx = W / 2 - size / 2, qy = 1100;
    ctx.fillStyle = "#fff"; ctx.fillRect(qx, qy, size, size);
    ctx.fillStyle = "#000";
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++)
      if (m[r][c] === "1") ctx.fillRect(qx + (c + quiet) * cell, qy + (r + quiet) * cell, cell, cell);
    const foot = [d.address, d.phone].filter(Boolean).join("  ·  ");
    if (foot) { ctx.font = `19px ${SERIF}`; ctx.fillStyle = SOFT; ctx.textAlign = "center"; ctx.fillText(foot, W / 2, H - 92); }
    return cv;
  }

  const toBlob = (cv) => new Promise((res) => cv.toBlob(res, "image/png"));
  function download(blob, name) {
    const url = URL.createObjectURL(blob), a = document.createElement("a");
    a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }
  const say = (m, t) => (window.nanoToast ? window.nanoToast(m, t) : alert(m));

  function init() {
    const el = $("#certData"), view = $("#certView");
    if (!el || !view) return;
    const data = JSON.parse(el.textContent);
    const cv = render(data);
    cv.className = "receipt-img"; cv.setAttribute("role", "img"); cv.setAttribute("aria-label", "Guvohnoma");
    view.appendChild(cv);
    const dl = $("#btnDownload"), sh = $("#btnShare");
    if (dl) dl.addEventListener("click", async () => { download(await toBlob(cv), data.file); say("Guvohnoma yuklab olindi", "success"); });
    if (sh) sh.addEventListener("click", async () => {
      const blob = await toBlob(cv), file = new File([blob], data.file, { type: "image/png" });
      try {
        if (navigator.canShare && navigator.canShare({ files: [file] })) await navigator.share({ files: [file], title: "Guvohnoma" });
        else { download(blob, data.file); say("Bu brauzerda yuborish ishlamaydi, rasm yuklab olindi", "info"); }
      } catch (e) { if (e && e.name !== "AbortError") say("Yuborib bo‘lmadi", "error"); }
    });
  }
  init();
})();
