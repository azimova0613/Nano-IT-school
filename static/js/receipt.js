/* Chek ko'rinishidagi rasm chizuvchi (canvas). Hisobot va to'lov cheki uchun umumiy. */
(() => {
  "use strict";
  const $ = (s) => document.querySelector(s);

  const W = 520;          // qog'oz kengligi (CSS px)
  const MARGIN = 16;      // qog'oz atrofidagi fon
  const PAD = 30;         // qog'oz ichki chekka
  const SCALE = 2;        // aniqlik
  const FONT = '"Courier New", Courier, monospace';
  const INK = "#1b1b1b", PAPER = "#ffffff", BG = "#e9edf7", SOFT = "#666666";
  const TOOTH = 12;       // qog'oz chetidagi tishchalar

  function font(size, bold) { return `${bold ? "bold " : ""}${size}px ${FONT}`; }

  /* matnni kenglikka qarab qatorlarga bo'lish */
  function wrap(ctx, text, maxW) {
    const out = [];
    let line = "";
    for (const word of String(text).split(" ")) {
      const test = line ? line + " " + word : word;
      if (ctx.measureText(test).width <= maxW) { line = test; continue; }
      if (line) out.push(line);
      line = word;
      while (ctx.measureText(line).width > maxW) {   // juda uzun so'z
        let i = line.length;
        while (i > 1 && ctx.measureText(line.slice(0, i)).width > maxW) i--;
        out.push(line.slice(0, i));
        line = line.slice(i);
      }
    }
    if (line) out.push(line);
    return out.length ? out : [""];
  }

  /* qatorlarni o'lchash va (draw=true bo'lsa) chizish; balandlikni qaytaradi */
  function layout(ctx, lines, draw, top) {
    const inner = W - PAD * 2;
    let y = top;
    for (const ln of lines) {
      switch (ln.k) {
        case "title": {
          if (draw) { ctx.font = font(30, true); ctx.fillStyle = INK; ctx.textAlign = "center"; ctx.fillText(ln.t, W / 2, y + 30); }
          y += 44; break;
        }
        case "c": {
          ctx.font = font(ln.s || 19, !!ln.b);
          const parts = wrap(ctx, ln.t, inner);
          parts.forEach((p) => {
            if (draw) { ctx.fillStyle = ln.soft ? SOFT : INK; ctx.textAlign = "center"; ctx.fillText(p, W / 2, y + 20); }
            y += 28;
          });
          break;
        }
        case "left": {
          ctx.font = font(ln.s || 19, !!ln.b);
          wrap(ctx, ln.t, inner).forEach((p) => {
            if (draw) { ctx.fillStyle = ln.soft ? SOFT : INK; ctx.textAlign = "left"; ctx.fillText(p, PAD, y + 20); }
            y += 28;
          });
          break;
        }
        case "row": {
          const size = ln.s || 19;
          ctx.font = font(size, !!ln.b);
          const lw = ctx.measureText(ln.l).width, rw = ctx.measureText(ln.r).width;
          if (lw + rw + 14 <= inner) {
            if (draw) {
              ctx.fillStyle = INK;
              ctx.textAlign = "left"; ctx.fillText(ln.l, PAD, y + 20);
              ctx.textAlign = "right"; ctx.fillText(ln.r, W - PAD, y + 20);
            }
            y += size > 22 ? 38 : 29;
          } else {                      // sig'masa: chap matn tepada, qiymat pastda o'ngda
            wrap(ctx, ln.l, inner).forEach((p) => {
              if (draw) { ctx.fillStyle = INK; ctx.textAlign = "left"; ctx.fillText(p, PAD, y + 20); }
              y += 28;
            });
            if (draw) { ctx.textAlign = "right"; ctx.fillText(ln.r, W - PAD, y + 20); }
            y += 29;
          }
          break;
        }
        case "hr": {
          if (draw) {
            ctx.strokeStyle = INK; ctx.lineWidth = ln.thick ? 2 : 1.2;
            ctx.setLineDash(ln.thick ? [] : [6, 5]);
            ctx.beginPath(); ctx.moveTo(PAD, y + 12); ctx.lineTo(W - PAD, y + 12); ctx.stroke();
            ctx.setLineDash([]);
          }
          y += 24; break;
        }
        case "gap": y += ln.h || 10; break;
        case "qr": {
          const n = ln.m.length;
          const mod = Math.max(3, Math.floor(210 / n));
          const size = mod * n;
          if (draw) {
            const x0 = Math.round((W - size) / 2);
            ctx.fillStyle = INK;
            for (let r = 0; r < n; r++)
              for (let c = 0; c < n; c++)
                if (ln.m[r][c] === "1") ctx.fillRect(x0 + c * mod, y + r * mod, mod, mod);
          }
          y += size + 8; break;
        }
        default: break;
      }
    }
    return y - top;
  }

  function render(lines) {
    const probe = document.createElement("canvas").getContext("2d");
    const bodyH = layout(probe, lines, false, 0);
    const paperTop = MARGIN, paperH = bodyH + 56 + TOOTH * 2;
    const totalW = W + MARGIN * 2, totalH = paperH + MARGIN * 2;

    const cv = document.createElement("canvas");
    cv.width = totalW * SCALE; cv.height = totalH * SCALE;
    const ctx = cv.getContext("2d");
    ctx.scale(SCALE, SCALE);
    ctx.textBaseline = "alphabetic";

    ctx.fillStyle = BG; ctx.fillRect(0, 0, totalW, totalH);

    // qog'oz (tishli yuqori va pastki chet) + soya
    ctx.save();
    ctx.translate(MARGIN, paperTop);
    ctx.shadowColor = "rgba(30,50,120,.22)"; ctx.shadowBlur = 14; ctx.shadowOffsetY = 4;
    ctx.fillStyle = PAPER;
    ctx.beginPath();
    ctx.moveTo(0, TOOTH);
    for (let x = 0; x < W; x += TOOTH * 2) { ctx.lineTo(x + TOOTH, 0); ctx.lineTo(x + TOOTH * 2, TOOTH); }
    ctx.lineTo(W, paperH - TOOTH);
    for (let x = W; x > 0; x -= TOOTH * 2) { ctx.lineTo(x - TOOTH, paperH); ctx.lineTo(x - TOOTH * 2, paperH - TOOTH); }
    ctx.closePath(); ctx.fill();
    ctx.restore();

    ctx.save();
    ctx.translate(MARGIN, paperTop);
    layout(ctx, lines, true, TOOTH + 26);
    ctx.restore();
    return cv;
  }

  const toBlob = (cv) => new Promise((res) => cv.toBlob(res, "image/png"));

  function download(blob, name) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  const say = (m, t) => (window.nanoToast ? window.nanoToast(m, t) : alert(m));

  /* ---------- Bluetooth chek printeri (ESC/POS, 58 mm = 384 nuqta) ---------- */
  const PRINT_W = 384;

  function escposBytes(cv) {
    // faqat qog'oz qismini kesib olamiz (atrofidagi fon va soyasiz)
    const sx = MARGIN * SCALE, sw = W * SCALE;
    const h = Math.round(cv.height * PRINT_W / sw);
    const c2 = document.createElement("canvas");
    c2.width = PRINT_W; c2.height = h;
    const x = c2.getContext("2d", { willReadFrequently: true });
    x.fillStyle = "#fff"; x.fillRect(0, 0, PRINT_W, h);
    x.imageSmoothingQuality = "high";
    x.drawImage(cv, sx, 0, sw, cv.height, 0, 0, PRINT_W, h);
    const px = x.getImageData(0, 0, PRINT_W, h).data;
    const wb = PRINT_W / 8;
    const raster = new Uint8Array(wb * h);
    for (let y = 0; y < h; y++) for (let i = 0; i < PRINT_W; i++) {
      const o = (y * PRINT_W + i) * 4;
      const lum = 0.299 * px[o] + 0.587 * px[o + 1] + 0.114 * px[o + 2];
      if (lum < 150) raster[y * wb + (i >> 3)] |= 0x80 >> (i & 7);
    }
    const out = [0x1b, 0x40];                                  // ESC @
    for (let y0 = 0; y0 < h; y0 += 200) {                      // 200 qatorlik bo'laklar
      const rows = Math.min(200, h - y0);
      out.push(0x1d, 0x76, 0x30, 0, wb & 255, wb >> 8, rows & 255, rows >> 8);
      for (let k = y0 * wb; k < (y0 + rows) * wb; k++) out.push(raster[k]);
    }
    out.push(0x1b, 0x64, 4);                                   // 4 qator bo'sh joy
    return new Uint8Array(out);
  }

  const BLE_SERVICES = [
    "000018f0-0000-1000-8000-00805f9b34fb", "0000ff00-0000-1000-8000-00805f9b34fb",
    "0000ffe0-0000-1000-8000-00805f9b34fb", "0000fee7-0000-1000-8000-00805f9b34fb",
    "0000ae30-0000-1000-8000-00805f9b34fb", "e7810a71-73ae-499d-8c15-faa9aef0c3f2",
    "49535343-fe7d-4ae5-8fa9-9fafd205e455", "00001101-0000-1000-8000-00805f9b34fb",
  ];
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function printBLE(bytes) {
    const dev = await navigator.bluetooth.requestDevice({
      acceptAllDevices: true, optionalServices: BLE_SERVICES,
    });
    const server = await dev.gatt.connect();
    let ch = null;
    for (const svc of await server.getPrimaryServices()) {
      for (const c of await svc.getCharacteristics()) {
        if (c.properties.write || c.properties.writeWithoutResponse) { ch = c; break; }
      }
      if (ch) break;
    }
    if (!ch) { try { dev.gatt.disconnect(); } catch (_) {} throw new Error("NO_CHAR"); }
    let size = 180, i = 0;
    while (i < bytes.length) {
      const part = bytes.slice(i, i + size);
      try {
        if (ch.properties.writeWithoutResponse) await ch.writeValueWithoutResponse(part);
        else await ch.writeValue(part);
        i += part.length;
        await sleep(size > 60 ? 25 : 12);
      } catch (e) {
        if (size <= 20) throw e;
        size = Math.max(20, size >> 1);
        await sleep(60);
      }
    }
    await sleep(400);
    try { dev.gatt.disconnect(); } catch (_) {}
  }

  function printRawbt(bytes) {
    let bin = "";
    for (let i = 0; i < bytes.length; i += 8192) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
    location.href = "rawbt:base64," + btoa(bin);
  }

  function initPrint(cv) {
    const btn = $("#btnPrint"), raw = $("#btnRawbt");
    if (!btn) return;
    if (raw) raw.addEventListener("click", (e) => { e.preventDefault(); printRawbt(escposBytes(cv)); });
    btn.addEventListener("click", async () => {
      if (!navigator.bluetooth) {
        say("Bu brauzer Bluetooth’ni qo‘llamaydi. RawBT orqali chop eting", "info");
        return;
      }
      btn.disabled = true;
      try {
        await printBLE(escposBytes(cv));
        say("Chop etishga yuborildi", "success");
      } catch (e) {
        if (e && e.name === "NotFoundError") say("Printer tanlanmadi", "info");
        else if (e && e.message === "NO_CHAR") say("Bu qurilma chek printeri emas yoki mos kelmadi. RawBT orqali urinib ko‘ring", "error");
        else say("Chop etib bo‘lmadi. Printer yoqilganini tekshiring yoki RawBT orqali urinib ko‘ring", "error");
      } finally { btn.disabled = false; }
    });
  }

  function init() {
    const dataEl = $("#receiptData"), view = $("#receiptView");
    if (!dataEl || !view) return;
    const data = JSON.parse(dataEl.textContent);
    const cv = render(data.lines);
    cv.className = "receipt-img";
    cv.setAttribute("role", "img");
    cv.setAttribute("aria-label", data.title);
    view.appendChild(cv);
    initPrint(cv);

    const dl = $("#btnDownload"), sh = $("#btnShare");
    if (dl) dl.addEventListener("click", async () => {
      download(await toBlob(cv), data.file);
      say("Rasm yuklab olindi", "success");
    });
    if (sh) sh.addEventListener("click", async () => {
      const blob = await toBlob(cv);
      const file = new File([blob], data.file, { type: "image/png" });
      try {
        if (navigator.canShare && navigator.canShare({ files: [file] })) {
          await navigator.share({ files: [file], title: data.title });
        } else {
          download(blob, data.file);
          say("Bu brauzerda yuborish ishlamaydi, rasm yuklab olindi. Uni o‘zingiz yuboring", "info");
        }
      } catch (e) {
        if (e && e.name !== "AbortError") say("Yuborib bo‘lmadi", "error");
      }
    });
  }
  init();
})();
