"""
Build a self-contained HTML "report card" for one FGD (Focus Group Discussion)
session, styled to match the Dashboard Capreno SS1 palette (same visual
language as make_report_html.py). Meant to be screenshotted to JPG afterwards
(see monitoring/screenshot.js) for sharing in the WA group.

Usage:
    python3 make_fgd_report_html.py <payload.json> <output.html>

payload.json shape:
{
  "sheet": "Demo SS1",
  "detected_at": "2026-12-06T06:00:00Z",
  "fields": { ...canonical dict, see fgd_schema.FIELD_MAP keys... },
  "photos": { "foto_penting": "/abs/path/local.jpg", "foto_yakin": null },  # optional
  "new_keys": ["skor_yakin", ...]   # optional: canonical keys that are NEW this round, highlighted
}
"""
import sys, json, html as _html

sys.path.insert(0, __import__("os").path.dirname(__file__))
import fgd_schema as fg

NAVY = "#0A2A5E"; BLUE = "#2F6FBF"; ORANGE = "#F07016"; GREY = "#C9D1DE"; MUTED = "#5B6A85"
BG = "#F4F7FB"


def esc(s):
    return _html.escape(str(s)) if s is not None else ""


def score_gauge(label, value):
    try:
        n = float(value)
    except (TypeError, ValueError):
        return ""
    w = max(6, n / 10 * 100)
    return f'''<div class="gauge-row">
      <div class="glabel">{esc(label)}</div>
      <div class="gbar"><div class="gseg" style="width:{w:.0f}%">{esc(value)}/10</div></div>
    </div>'''


def build(payload):
    f = payload.get("fields", {})
    photos = payload.get("photos", {}) or {}
    new_keys = set(payload.get("new_keys", []) or [])
    sheet = payload.get("sheet", "")
    detected_at = payload.get("detected_at", "")

    petugas = f.get("petugas", "-")
    lokasi = f.get("lokasi", "-")
    nomor_lokasi = f.get("nomor_lokasi")

    def mark(key, text):
        if not text:
            return ""
        cls = " new" if key in new_keys else ""
        return f'<span class="fld{cls}">{esc(text)}</span>'

    info_rows = []

    def info(label, key):
        v = f.get(key)
        if not v:
            return
        info_rows.append(f'<div class="irow"><div class="ilabel">{esc(label)}</div><div class="ival">{mark(key, v)}</div></div>')

    if nomor_lokasi:
        info_rows.append(f'<div class="irow"><div class="ilabel">Nomor Lokasi</div><div class="ival">{mark("nomor_lokasi", nomor_lokasi)}</div></div>')
    info("Jumlah Petani Hadir", "jumlah_petani")
    info("Gulma sulit dikendalikan", "gulma_sulit")
    info("Herbisida dipakai sekarang", "herbisida_sekarang")
    info("Frekuensi aplikasi", "frekuensi_aplikasi")

    score_blocks = []
    for label, key in fg.SCORE_FIELDS:
        v = f.get(key)
        if v in (None, ""):
            continue
        cls = " new" if key in new_keys else ""
        score_blocks.append(f'<div class="scard{cls}">{score_gauge(label, v)}</div>')

    def photo_cell(key, label):
        path = photos.get(key)
        cls = " new" if key in new_keys else ""
        if path:
            return f'<div class="pcell{cls}"><img src="file://{esc(path)}"><div class="plabel">{esc(label)}</div></div>'
        return ""

    photo_blocks = [c for c in (photo_cell("foto_penting", "Foto diskusi"), photo_cell("foto_yakin", "Foto plot Bayer")) if c]

    quote_blocks = []

    def quote(label, key, prefix=""):
        v = f.get(key)
        if not v:
            return
        cls = " new" if key in new_keys else ""
        quote_blocks.append(
            f'<div class="quote{cls}"><div class="qhead">{esc(label)}</div>'
            f'<div class="qbody">{esc(prefix)}"{esc(v)}"</div></div>'
        )

    quote("Herbisida yang dipakai & harganya", "herbisida_harga")
    quote("Alasan memakai produk tersebut", "alasan_pakai")
    quote("Manfaat yang dirasakan", "manfaat")
    quote("Hasil FGD", "hasil_fgd")
    quote("Harapan / masukan untuk Bayer", "harapan_masukan")

    ringkasan = f.get("ringkasan_fgd")
    ringkasan_html = ""
    if ringkasan:
        cls = " new" if "ringkasan_fgd" in new_keys else ""
        body = esc(ringkasan).replace("\n", "<br>")
        ringkasan_html = f'<div class="sec">Ringkasan FGD (AI)</div><div class="ringkasan{cls}">{body}</div>'

    html = f'''<!doctype html>
<html><head><meta charset="utf-8"><style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family: -apple-system, 'Segoe UI', Arial, sans-serif; background:{BG}; }}
  .card {{ width:860px; margin:0 auto; background:#fff; }}
  .hdr {{ background:linear-gradient(135deg,{NAVY},{BLUE}); color:#fff; padding:22px 28px; }}
  .hdr .tag {{ font-size:11px; letter-spacing:.06em; text-transform:uppercase; color:#BFD3F2; font-weight:700; }}
  .hdr h1 {{ margin:4px 0 2px; font-size:26px; }}
  .hdr .sub {{ font-size:13px; color:#DCE7F7; }}
  .body {{ padding:22px 28px 10px; }}
  .irow {{ display:flex; border-bottom:1px solid #EDF1F7; padding:6px 0; font-size:13px; }}
  .ilabel {{ width:190px; flex:none; color:{MUTED}; }}
  .ival {{ flex:1; color:#1D2B44; font-weight:600; }}
  .fld.new {{ background:#FFF1E4; border:1px solid {ORANGE}; border-radius:4px; padding:1px 6px; }}
  .sec {{ font-size:13px; font-weight:700; color:{NAVY}; margin:20px 0 8px; text-transform:uppercase; letter-spacing:.04em; }}
  .scard {{ border:1px solid #E1E7F0; border-radius:8px; padding:10px 14px; margin-bottom:8px; }}
  .scard.new {{ border:2px solid {ORANGE}; }}
  .gauge-row {{ display:flex; align-items:center; gap:10px; }}
  .glabel {{ width:260px; flex:none; font-size:12.5px; color:#34435C; }}
  .gbar {{ flex:1; height:22px; background:#F1F4F9; border-radius:4px; overflow:hidden; }}
  .gseg {{ height:100%; background:{ORANGE}; display:flex; align-items:center; justify-content:flex-end; padding-right:8px; color:#fff; font-size:11.5px; font-weight:700; border-radius:4px; }}
  .pgroup {{ margin-bottom:14px; }}
  .prow {{ display:flex; gap:10px; }}
  .pcell {{ flex:1; border:1px solid #E1E7F0; border-radius:8px; overflow:hidden; background:#F8FAFC; }}
  .pcell.new {{ border:2px solid {ORANGE}; }}
  .pcell img {{ width:100%; height:180px; object-fit:cover; display:block; }}
  .plabel {{ text-align:center; font-size:10.5px; color:{MUTED}; padding:5px; }}
  .quote {{ background:#F8FAFC; border-left:3px solid {GREY}; border-radius:4px; padding:8px 12px; margin-bottom:8px; }}
  .quote.new {{ border-left:3px solid {ORANGE}; background:#FFF8F2; }}
  .qhead {{ font-size:11px; font-weight:700; color:{NAVY}; margin-bottom:3px; }}
  .qbody {{ font-size:12.5px; color:#34435C; font-style:italic; white-space:pre-line; }}
  .ringkasan {{ background:#F4F7FB; border-left:3px solid {BLUE}; border-radius:4px; padding:12px 14px; font-size:12.5px; line-height:1.6; color:#1D2B44; }}
  .ringkasan.new {{ border-left:3px solid {ORANGE}; background:#FFF8F2; }}
  .ftr {{ padding:16px 28px 22px; font-size:10.5px; color:{MUTED}; border-top:1px solid #EDF1F7; margin-top:6px; }}
</style></head>
<body><div class="card">
  <div class="hdr">
    <div class="tag">Laporan FGD Capreno &middot; {esc(sheet)}</div>
    <h1>{esc(petugas)}</h1>
    <div class="sub">Lokasi: {esc(lokasi)}</div>
  </div>
  <div class="body">
    <div class="sec">Info sesi FGD</div>
    {''.join(info_rows) if info_rows else '<div style="color:' + MUTED + ';font-size:12px">Belum ada data.</div>'}

    {'<div class="sec">Skor penilaian petani (1-10)</div>' + ''.join(score_blocks) if score_blocks else ''}

    {'<div class="sec">Foto</div><div class="pgroup"><div class="prow">' + ''.join(photo_blocks) + '</div></div>' if photo_blocks else ''}

    {'<div class="sec">Rangkuman diskusi</div>' + ''.join(quote_blocks) if quote_blocks else ''}

    {ringkasan_html}
  </div>
  <div class="ftr">Terdeteksi: {esc(detected_at)} &middot; Kotak oranye = data yang baru masuk pada pengecekan ini &middot; Dihasilkan otomatis oleh sistem monitoring Dashboard Capreno SS1.</div>
</div></body></html>'''
    return html


if __name__ == "__main__":
    payload_path, out_path = sys.argv[1], sys.argv[2]
    with open(payload_path, encoding="utf-8") as fh:
        payload = json.load(fh)
    html_out = build(payload)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html_out)
