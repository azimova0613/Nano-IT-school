"""Kichik QR-kod yaratuvchi (tashqi kutubxonasiz).

Bayt rejimi, xatolarni tuzatish darajasi M, 1–10 versiyalar (~210 baytgacha).
make_qr("matn") -> ['1010...', ...]  (har qator — modullar qatori, '1' = qora)
"""

# versiya: (har blokdagi EC baytlar, [(bloklar soni, blokdagi ma'lumot baytlari), ...])
_EC_M = {
    1: (10, [(1, 16)]),
    2: (16, [(1, 28)]),
    3: (26, [(1, 44)]),
    4: (18, [(2, 32)]),
    5: (24, [(2, 43)]),
    6: (16, [(4, 27)]),
    7: (18, [(4, 31)]),
    8: (22, [(2, 38), (2, 39)]),
    9: (22, [(3, 36), (2, 37)]),
    10: (26, [(4, 43), (1, 44)]),
}
_ALIGN = {
    1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30],
    6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50],
}

# GF(256), ko'phad 0x11D
_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gmul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _rs_generator(n):
    poly = [1]
    for i in range(n):
        nxt = [0] * (len(poly) + 1)
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _gmul(c, _EXP[i])
        poly = nxt
    return poly


def _rs_remainder(data, n):
    gen = _rs_generator(n)
    rem = [0] * n
    for b in data:
        factor = b ^ rem[0]
        rem = rem[1:] + [0]
        for i in range(n):
            rem[i] ^= _gmul(gen[i + 1], factor)
    return rem


def _capacity(version):
    ec, blocks = _EC_M[version]
    return sum(n * d for n, d in blocks)


def _build_codewords(data, version):
    cap = _capacity(version)
    bits = "0100" + format(len(data), "016b" if version >= 10 else "08b")
    bits += "".join(format(b, "08b") for b in data)
    bits += "0" * min(4, cap * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    cw = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    pad = [0xEC, 0x11]
    while len(cw) < cap:
        cw.append(pad[(len(cw) - len(bits) // 8) % 2])

    ec_len, groups = _EC_M[version]
    blocks, pos = [], 0
    for count, size in groups:
        for _ in range(count):
            blocks.append(cw[pos:pos + size])
            pos += size
    ecs = [_rs_remainder(b, ec_len) for b in blocks]

    out = []
    for i in range(max(len(b) for b in blocks)):
        for b in blocks:
            if i < len(b):
                out.append(b[i])
    for i in range(ec_len):
        for e in ecs:
            out.append(e[i])
    return out


def _bch(value, poly, total_bits, data_bits):
    v = value << (total_bits - data_bits)
    top = poly.bit_length() - 1
    for i in range(total_bits - 1, top - 1, -1):
        if v >> i & 1:
            v ^= poly << (i - top)
    return (value << (total_bits - data_bits)) | v


def _format_bits(mask):
    return _bch((0b00 << 3) | mask, 0x537, 15, 5) ^ 0x5412  # daraja M = 00


def _version_bits(version):
    return _bch(version, 0x1F25, 18, 6)


_MASKS = [
    lambda r, c: (r + c) % 2 == 0,
    lambda r, c: r % 2 == 0,
    lambda r, c: c % 3 == 0,
    lambda r, c: (r + c) % 3 == 0,
    lambda r, c: (r // 2 + c // 3) % 2 == 0,
    lambda r, c: (r * c) % 2 + (r * c) % 3 == 0,
    lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0,
    lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0,
]


def _penalty(m):
    n = len(m)
    p = 0
    for grid in (m, [list(col) for col in zip(*m)]):
        for row in grid:
            run, prev = 1, row[0]
            for v in row[1:]:
                if v == prev:
                    run += 1
                else:
                    if run >= 5:
                        p += run - 2
                    run, prev = 1, v
            if run >= 5:
                p += run - 2
            s = "".join("1" if v else "0" for v in row)
            p += 40 * (s.count("10111010000") + s.count("00001011101"))
    for r in range(n - 1):
        for c in range(n - 1):
            if m[r][c] == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]:
                p += 3
    dark = sum(sum(1 for v in row if v) for row in m)
    p += 10 * (abs(dark * 100 // (n * n) - 50) // 5)
    return p


def _make_matrix(codewords, version):
    n = 17 + 4 * version
    mod = [[False] * n for _ in range(n)]
    func = [[False] * n for _ in range(n)]

    def put(r, c, v):
        mod[r][c] = v
        func[r][c] = True

    def finder(r0, c0):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < n and 0 <= c < n:
                    inside = 0 <= dr <= 6 and 0 <= dc <= 6
                    ring = max(abs(dr - 3), abs(dc - 3))
                    put(r, c, inside and ring != 2)

    finder(0, 0)
    finder(0, n - 7)
    finder(n - 7, 0)
    for i in range(8, n - 8):
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    pos = _ALIGN[version]
    corners = {(pos[0], pos[0]), (pos[0], pos[-1]), (pos[-1], pos[0])} if pos else set()
    for r in pos:
        for c in pos:
            if (r, c) in corners:  # qidiruv kvadratlariga to'g'ri keladigan joylar
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    put(r + dr, c + dc, max(abs(dr), abs(dc)) != 1)
    put(n - 8, 8, True)  # qora modul
    for i in range(9):  # format zonalarini band qilish
        func[8][i] = func[i][8] = True
    for i in range(8):
        func[8][n - 1 - i] = func[n - 1 - i][8] = True
    if version >= 7:
        vb = _version_bits(version)
        for i in range(18):
            bit = (vb >> i) & 1 == 1
            a, b = i // 3, n - 11 + i % 3
            put(a, b, bit)
            put(b, a, bit)

    bits = [(cw >> (7 - i)) & 1 for cw in codewords for i in range(8)]
    idx, up = 0, True
    c = n - 1
    while c > 0:
        if c == 6:
            c -= 1
        rows = range(n - 1, -1, -1) if up else range(n)
        for r in rows:
            for cc in (c, c - 1):
                if not func[r][cc]:
                    mod[r][cc] = bool(bits[idx]) if idx < len(bits) else False
                    idx += 1
        up = not up
        c -= 2

    best = None
    for mask_id, fn in enumerate(_MASKS):
        m = [row[:] for row in mod]
        for r in range(n):
            for c in range(n):
                if not func[r][c] and fn(r, c):
                    m[r][c] = not m[r][c]
        fb = _format_bits(mask_id)
        for i in range(15):
            bit = (fb >> i) & 1 == 1
            # 1-nusxa
            if i < 6:
                m[i][8] = bit
            elif i < 8:
                m[i + 1][8] = bit
            else:
                m[n - 15 + i][8] = bit
            # 2-nusxa
            if i < 8:
                m[8][n - 1 - i] = bit
            elif i < 9:
                m[8][15 - i] = bit
            else:
                m[8][14 - i] = bit
        score = _penalty(m)
        if best is None or score < best[0]:
            best = (score, m)
    return best[1]


def make_qr(text):
    data = text.encode("utf-8")
    for version in range(1, 11):
        if len(data) <= _capacity(version) - (3 if version >= 10 else 2):
            break
    else:
        raise ValueError("QR uchun matn juda uzun")
    matrix = _make_matrix(_build_codewords(data, version), version)
    return ["".join("1" if v else "0" for v in row) for row in matrix]
