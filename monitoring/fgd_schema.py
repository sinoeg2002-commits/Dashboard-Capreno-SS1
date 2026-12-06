"""
Shared schema/extraction helpers for the Dashboard Capreno SS1 "FGD" sheets.

Every territory spreadsheet (Demo SS, SS1, SS2, EJ, SUL, Sul 2) has its own "FGD"
tab (separate from "Demo"), recording one Focus Group Discussion session per
row. Column wording is mostly identical across territories, but two columns
vary: some territories ask an open "Hasil FGD" free-text question, others ask
a differently-worded "harapan/masukan" question instead -- never both. A
"Nomor Lokasi" column and a bonus AI-written "Ringkasan FGD" column only exist
in Demo SS1/SS2. This module mirrors demo_schema.py's conventions so other
scripts (baseline builder, diff, report generator) share one mapping.
"""
import re, hashlib, json

# canonical_key -> exact header text (as seen in the "FGD" tab, row 1)
FIELD_MAP = {
    "user_email": "User_Email",
    "petugas": "Nama_Users",
    "nomor_lokasi": "Nomor Lokasi",  # optional: SS1/SS2 only
    "lokasi": "Lokasi FGD",
    "jumlah_petani": "Jumlah Petani",
    "gulma_sulit": "Sebutkan 3 nama gulma yang sulit dikendalikan",
    "foto_penting": "Foto pentingnya pengendalian gulma",
    "skor_penting": "Menurut Bapak Ibu seberapa penting pengendalian gulma di tanaman jagung? (1 = sangat tidak penting, 10 = sangat penting)",
    "herbisida_harga": "Herbisida apa saja yang dipakai untuk mengendalikan gulma? dan berapa masing-masing harganya?",
    "herbisida_sekarang": "Herbisida apa yang dipakai sekarang?",
    "frekuensi_aplikasi": "Dalam 1 musim berapa kali aplikasi herbisida? umur berapa?",
    "alasan_pakai": "Sebutkan alasan menggunakan produk herbisida tersebut (sekaligus urutkan alasannya dari yang paling penting)",
    "manfaat": "Jelaskan manfaat yang dirasakan dari penggunaan herbisida tersebut",
    "foto_yakin": "gambar yakin",
    "skor_yakin": "Setelah Bapak Ibu melihat plot Bayer bagaiamana tingkat keyakinan Bapak Ibu terhadap produk herbisida terbaru tersebut? (1= sangat tidak yakin, 10=sangat yakin)",
    "hasil_fgd": "Hasil FGD tulis di sini. Jika perekaman menggunakan AI Chat GPT atau Gemini, copy paste hasil FGD di sini",  # optional: SS/SS1/SS2 only
    "harapan_masukan": "Jika Bayer mengeluarkan herbisida baru untuk mengendalikan gulma pada tanaman jagung bagaimana harapan atau masukan dari bapak/ibu ?",  # optional: EJ/SUL/Sul2 only
    "id": "Id",
    "ringkasan_fgd": "Ringkasan FGD",  # optional: SS1 only
}

HEADER_TO_KEY = {v: k for k, v in FIELD_MAP.items()}

# 1-10 self-rating scores worth rendering prominently in a report.
SCORE_FIELDS = [
    ("Seberapa penting pengendalian gulma", "skor_penting"),
    ("Keyakinan setelah lihat plot Bayer", "skor_yakin"),
]


def extract_rows(ws):
    """Given an openpyxl worksheet (the 'FGD' tab), return {id: {header: value, ...}}.
    Keeps only non-empty cells. Stops at the first fully-blank row (no
    User_Email, no Id). Keyed by the row's 'Id' column; falls back to a
    positional key if Id is blank (shouldn't normally happen -- every FGD row
    seen so far has an Id, even otherwise-blank stray rows)."""
    headers = [c.value for c in ws[1]]
    email_col = headers.index(FIELD_MAP["user_email"]) if FIELD_MAP["user_email"] in headers else None
    id_col = headers.index(FIELD_MAP["id"]) if FIELD_MAP["id"] in headers else None
    out = {}
    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True)):
        email = row[email_col] if email_col is not None else None
        rid = row[id_col] if id_col is not None else None
        if not email and not rid:
            break
        key = str(rid) if rid else f"row:{i + 2}"
        d = {}
        for h, v in zip(headers, row):
            if h is None or v in (None, ""):
                continue
            if hasattr(v, "isoformat"):
                v = v.isoformat()
            d[h] = v
        out[key] = d
    return out


def canon(row_dict):
    """Map a {header: value} row dict to {canonical_key: value} using FIELD_MAP."""
    return {k: row_dict[h] for k, h in FIELD_MAP.items() if h in row_dict}


def row_hash(row_dict):
    """Stable sha256 of a full {header: value} row dict (every non-empty cell),
    same approach as demo_schema.row_hash -- detects any field-level change
    cheaply without storing the full row text in the baseline."""
    norm = json.dumps(row_dict, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def compact_row(row_dict):
    """What gets stored in the baseline per FGD row: the short canonical
    fields plus a hash of the full raw row."""
    c = canon(row_dict)
    c["_hash"] = row_hash(row_dict)
    return c


def drive_id_from_foto_link(link):
    """Extract a Drive file id from a photo link value. Returns None if blank."""
    if not link:
        return None
    m = re.search(r"id=([A-Za-z0-9_-]{10,})", link)
    return m.group(1) if m else None
