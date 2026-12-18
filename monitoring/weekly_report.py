"""
Build a one-page JPG-ready HTML report for one squad, summarizing every
demo whose Demo-tab row was detected new/changed by the daily monitoring
check within the last N days (default 7 -- i.e. "this week").

Data source: monitoring/pending/*.json -- these already hold the full
canon() fields for every row detected new/changed and not yet confirmed
via "ok", so this script does not re-download or re-parse any spreadsheet;
it only reads markers already written by the daily monitoring routine.
A row that gets its JPG report generated (and its pending marker deleted)
before the weekly job runs simply won't appear here -- that's expected,
since this report only ever reflects the then-current pending backlog.

Usage:
    python3 weekly_report.py <squad_key> <out_html> [--pending-dir DIR] [--days N]

squad_key: SS | SUL | EJEI
Prints a one-line JSON summary to stdout: {"squad":..., "label":..., "total":...}
so the caller can decide whether to send a file (skip entirely when total==0).
"""
import json, re, sys, os, datetime, argparse, html as _html

NAVY = "#0A2A5E"; BLUE = "#2F6FBF"; ORANGE = "#F07016"; MUTED = "#5B6A85"
BG = "#F4F7FB"; GREEN = "#2EAF4F"

SQUADS = {
    'SS': {'label': 'Squad SS', 'sheets': {'Demo SS', 'Demo SS1', 'Demo SS2'}},
    'SUL': {'label': 'Squad SUL', 'sheets': {'Demo SUL', 'Demo Sul 2'}},
    'EJEI': {'label': 'Squad EJ EI', 'sheets': {'Demo EJ'}},
}

BULAN_ID = ["", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

KAB_PATTERNS = [
    (r'\bKabupaten\s+([A-Za-z.\' ]+?)(?:,|$)', lambda m: m.group(1).strip()),
    (r'\bKab\.?\s+([A-Za-z.\' ]+?)(?:,|$)', lambda m: m.group(1).strip()),
    (r'\bKota\s+([A-Za-z.\' ]+?)(?:,|$)', lambda m: 'Kota ' + m.group(1).strip()),
    (r'([A-Za-z. ]+?)\s+Regency\b', lambda m: m.group(1).strip()),
]
KAB_RENAME = {'Central Lampung': 'Lampung Tengah'}


def esc(s):
    return _html.escape(str(s)) if s is not None else ""


def guess_kabupaten(lokasi):
    if not lokasi:
        return None
    for pat, fn in KAB_PATTERNS:
        m = re.search(pat, lokasi)
        if m:
            kab = fn(m)
            return KAB_RENAME.get(kab, kab)
    return None


def latest_hsa(c):
    for pt in ('21', '14', '7'):
        if f'fp_{pt}_umum' in c or f'cap_{pt}_umum' in c:
            return pt, {
                'fp_umum': c.get(f'fp_{pt}_umum'), 'fp_khusus': c.get(f'fp_{pt}_khusus'), 'fp_performa': c.get(f'fp_{pt}_performa'),
                'cap_umum': c.get(f'cap_{pt}_umum'), 'cap_khusus': c.get(f'cap_{pt}_khusus'), 'cap_performa': c.get(f'cap_{pt}_performa'),
            }
    return None, {}


def fmt_date(d):
    return f"{d.day} {BULAN_ID[d.month]} {d.year}"


def date_range_label(start, end):
    if start.month == end.month and start.year == end.year:
        return f"{start.day}-{end.day} {BULAN_ID[end.month]} {end.year}"
    return f"{fmt_date(start)} - {fmt_date(end)}"


def kab_cell(kab):
    if not kab:
        return '<span class="nodata">belum teridentifikasi</span>'
    return f'<span>{esc(kab)}</span>'


def score_cell(fp, cap):
    if fp in (None, '') and cap in (None, ''):
        return '<span class="nodata">belum ada data</span>'
    fp_s = esc(fp) if fp not in (None, '') else '&ndash;'
    cap_s = esc(cap) if cap not in (None, '') else '&ndash;'
    return f'<span class="sc fp">{fp_s}</span><span class="sc-sep">/</span><span class="sc cap">{cap_s}</span>'


def build(squad_key, pending_dir, days, out_html):
    sq = SQUADS[squad_key]
    now = datetime.datetime.utcnow()
    cutoff = now - datetime.timedelta(days=days)

    rows = []
    for fname in sorted(os.listdir(pending_dir)):
        if not fname.endswith('.json'):
            continue
        with open(os.path.join(pending_dir, fname)) as f:
            m = json.load(f)
        if m.get('sheet') not in sq['sheets']:
            continue
        detected_at = m.get('detected_at', '')
        try:
            dt = datetime.datetime.strptime(detected_at, '%Y-%m-%dT%H:%M:%SZ')
        except ValueError:
            continue
        if dt < cutoff:
            continue
        c = m['fields']
        pt, sc = latest_hsa(c)
        rows.append({
            'petugas': c.get('petugas'), 'nomor_demo': c.get('nomor_demo'),
            'kabupaten': guess_kabupaten(c.get('lokasi')),
            'varietas': c.get('varietas'), 'herbisida_fp': c.get('herbisida_fp'),
            'hsa_point': pt,
            'fp_umum': sc.get('fp_umum'), 'cap_umum': sc.get('cap_umum'),
            'fp_khusus': sc.get('fp_khusus'), 'cap_khusus': sc.get('cap_khusus'),
            'fp_performa': sc.get('fp_performa'), 'cap_performa': sc.get('cap_performa'),
            'has_fgd': bool(c.get('hasil_fgd_demo') or c.get('tgl_fgd')),
        })

    rows.sort(key=lambda r: (r['petugas'] or '', r['nomor_demo'] or ''))
    petugas_count = len(set(r['petugas'] for r in rows if r['petugas']))
    fgd_count = sum(1 for r in rows if r['has_fgd'])
    label = sq['label']
    date_range = date_range_label(cutoff.date(), now.date())

    tr_rows = []
    for r in rows:
        hsa_label = f'{r["hsa_point"]} HSA' if r['hsa_point'] else '<span class="nodata">baru</span>'
        tr_rows.append(f'''<tr>
          <td class="petugas">{esc(r["petugas"] or "-")}</td>
          <td class="nomor">{esc(r["nomor_demo"] or "-")}</td>
          <td>{kab_cell(r["kabupaten"])}</td>
          <td>{esc(r["varietas"]) if r["varietas"] else '<span class="nodata">&ndash;</span>'}</td>
          <td>{esc(r["herbisida_fp"]) if r["herbisida_fp"] else '<span class="nodata">&ndash;</span>'}</td>
          <td class="hsapt">{hsa_label}</td>
          <td>{score_cell(r["fp_umum"], r["cap_umum"])}</td>
          <td>{score_cell(r["fp_khusus"], r["cap_khusus"])}</td>
          <td>{score_cell(r["fp_performa"], r["cap_performa"])}</td>
          <td class="fgdcell">{'<span class="fgdyes">&#10003;</span>' if r["has_fgd"] else '<span class="nodata">&ndash;</span>'}</td>
        </tr>''')

    if not rows:
        body = f'''<div class="empty">Tidak ada demo baru atau berubah di {esc(label)} minggu ini ({esc(date_range)}).</div>'''
    else:
        body = f'''
  <div class="legend2"><span class="dot" style="background:{BLUE}"></span>FP (pembanding) &nbsp;&nbsp;<span class="dot" style="background:{ORANGE}"></span>Capreno &nbsp;&nbsp;skor 1&ndash;4 pada titik HSA terbaru</div>
  <table>
    <thead><tr>
      <th>Petugas</th><th>Nomor Demo</th><th>Kab/Kota</th><th>Varietas</th><th>Herbisida FP</th><th>Titik HSA</th><th>Efikasi Umum</th><th>Efikasi Khusus</th><th>Crop Perf.</th><th>FGD</th>
    </tr></thead>
    <tbody>{''.join(tr_rows)}</tbody>
  </table>
  <div class="foot">
    Skor efikasi umum/khusus/crop performance ditampilkan FP/Capreno pada titik HSA terbaru yang tersedia per demo. Demo tanpa skor dihitung "belum ada data".
    Kabupaten/kota disimpulkan dari nama lokasi bila kolom Kabupaten eksplisit kosong.
  </div>'''

    page = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family: -apple-system, 'Segoe UI', Roboto, Arial, sans-serif; background:{BG}; }}
  .wrap {{ width: 1500px; padding: 28px 32px 32px; background:#fff; }}
  .hdr {{ display:flex; align-items:flex-end; justify-content:space-between; border-bottom:3px solid {NAVY}; padding-bottom:14px; margin-bottom:18px; }}
  .hdr h1 {{ margin:0; font-size:24px; color:{NAVY}; font-weight:800; }}
  .hdr .sub {{ margin-top:4px; font-size:13px; color:{MUTED}; }}
  .stats {{ display:flex; gap:10px; }}
  .stat {{ background:{NAVY}; color:#fff; border-radius:8px; padding:8px 16px; text-align:center; min-width:92px; }}
  .stat b {{ display:block; font-size:20px; font-weight:800; }}
  .stat span {{ font-size:10px; opacity:.85; text-transform:uppercase; letter-spacing:.03em; }}
  .stat.orange {{ background:{ORANGE}; }}
  .stat.green {{ background:{GREEN}; }}
  table {{ width:100%; border-collapse:collapse; font-size:12px; }}
  thead th {{ background:{NAVY}; color:#fff; font-weight:700; text-align:left; padding:8px 8px; font-size:10.5px; text-transform:uppercase; letter-spacing:.02em; }}
  tbody td {{ padding:7px 8px; border-bottom:1px solid #E4E9F1; vertical-align:middle; }}
  tbody tr:nth-child(even) {{ background:#F7F9FC; }}
  td.petugas {{ font-weight:700; color:{NAVY}; white-space:nowrap; }}
  td.nomor {{ white-space:nowrap; }}
  td.hsapt {{ color:{MUTED}; font-size:11px; white-space:nowrap; }}
  .nodata {{ color:#AEB7C7; font-style:italic; }}
  .legend2 {{ font-size:11px; color:{MUTED}; margin-bottom:8px; display:flex; align-items:center; }}
  .legend2 .dot {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:4px; vertical-align:middle; }}
  .sc {{ font-weight:700; padding:1px 5px; border-radius:4px; font-size:11.5px; }}
  .sc.fp {{ background:#EAF0FB; color:{BLUE}; }}
  .sc.cap {{ background:#FDEEE2; color:{ORANGE}; }}
  .sc-sep {{ color:#C9D1DE; margin:0 2px; }}
  .fgdcell {{ text-align:center; }}
  .fgdyes {{ color:{GREEN}; font-weight:800; font-size:14px; }}
  .empty {{ padding:50px 0; text-align:center; color:{MUTED}; font-size:14px; font-style:italic; }}
  .foot {{ margin-top:12px; font-size:10.5px; color:{MUTED}; line-height:1.5; }}
</style></head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1>Laporan Mingguan &mdash; {esc(label)}</h1>
      <div class="sub">Demo Komersial Capreno &middot; Periode {esc(date_range)} &middot; dihasilkan dari monitoring harian</div>
    </div>
    <div class="stats">
      <div class="stat"><b>{len(rows)}</b><span>Demo Update</span></div>
      <div class="stat orange"><b>{petugas_count}</b><span>Petugas Aktif</span></div>
      <div class="stat green"><b>{fgd_count}</b><span>Sudah FGD</span></div>
    </div>
  </div>
  {body}
</div>
</body></html>'''

    with open(out_html, 'w') as f:
        f.write(page)
    return {'squad': squad_key, 'label': label, 'total': len(rows), 'petugas': petugas_count, 'fgd': fgd_count, 'date_range': date_range}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('squad_key', choices=list(SQUADS.keys()))
    ap.add_argument('out_html')
    ap.add_argument('--pending-dir', default=os.path.join(os.path.dirname(__file__), 'pending'))
    ap.add_argument('--days', type=int, default=7)
    args = ap.parse_args()
    summary = build(args.squad_key, args.pending_dir, args.days, args.out_html)
    print(json.dumps(summary))
