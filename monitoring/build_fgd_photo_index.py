"""
Builds/refreshes fgd-photo-index.json for the live template-dashboard-capreno.html
dashboard's "Diskusi Kelompok (FGD)" page.

Why this exists: foto_fgd_1/foto_fgd_2 values in each territory's "Demo" tab are
plain relative text paths (e.g. "Demo_Images/<id>.Foto 1 FGD.<time>.jpg"), NOT full
Drive URLs like the HSA photo columns. The live dashboard is pure client-side
(static GitHub Pages, no backend), so it cannot search Drive by filename itself.
This script does that search once (here, with real Drive API/MCP access) and
publishes the result as a small static JSON index the dashboard fetches at load:
{ "<exact relative path as stored in the sheet>": "<drive_file_id>", ... }

This script is NOT meant to be run standalone with plain `python3 build_fgd_photo_index.py`
(it has no Drive API client of its own -- no service-account credentials are
configured for this pipeline). It documents the exact procedure an agent turn
(this session, or a future scheduled trigger fire, which both have the
mcp__Google_Drive__* tools available) should follow by hand/tool-call, mirroring
how this file's logic was actually executed when the index was first built:

1. For each sheet in SHEET_SOURCES below, call
   mcp__Google_Drive__download_file_content(fileId=<id>,
     exportMimeType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
   -- xlsx export carries every tab, unlike CSV export (which only exports the
   first/default tab -- confirmed empirically: CSV export of these files returns
   the "Users" tab, not "Demo").
2. Save each downloaded xlsx locally, then call collect_fgd_photo_paths(xlsx_path)
   below (uses openpyxl + this repo's own demo_schema.extract_rows/FIELD_MAP) to
   get that sheet's non-empty foto_fgd_1/foto_fgd_2 values.
3. Union all sheets' paths, load the EXISTING fgd-photo-index.json (if any) from
   the template-dashboard-capreno repo, and compute new_paths = paths not already
   a key in it (incremental -- never re-searches/drops already-resolved entries).
4. For each path in new_paths, take its basename (part after the last "/") and
   call mcp__Google_Drive__search_files(query="title contains '<basename>'").
   Keep only the result whose "title" field is an EXACT match to the basename
   (the search is fuzzy/tokenized, not a literal substring match -- it can
   return sibling files like "...Foto 2 FGD..." when searching for "...Foto 1
   FGD..." with the same timestamp prefix, so always filter by exact title).
   If no exact-title match is found, skip that path (leave unresolved, log it,
   try again on a future run -- a brand-new photo may not be indexed by Drive's
   search yet).
5. Merge newly-resolved {path: file_id} entries into the existing index (merge_index
   below), write the result to fgd-photo-index.json in the template-dashboard-capreno
   checkout, and commit+push it there (git CLI only -- no mcp__github__* tools,
   retired for this org) if anything changed.

First real run (2026-12-06): 6 sheets checked, 4 unique photo paths found (all in
"Demo SS2": Della's Lamteng D02 x2, Rio Junaidi's OKU R01 x2), all 4 resolved with
a single exact-title Drive match each, 0 skipped.
"""
import sys
import json
import os

sys.path.insert(0, os.path.dirname(__file__))
from demo_schema import extract_rows, FIELD_MAP  # noqa: E402

# tag -> Demo-tab spreadsheet id, kept in sync with template-dashboard-capreno.html's
# SHEET_SOURCES array (same repo, different checkout -- update both if sheets change).
SHEET_SOURCES = {
    "SS1": "10LvebAU0WOKW6waN9wTY76G3L0-oFHVHRdbTRY7nt7I",
    "SS2": "1sJGHBPkl02KQR9TnIwAHyoKbHLSyuGN6Dy1tWgSeYBQ",
    "SS": "1r-zQjPc_zq8gK0rKVzeFcnZIcGDYuRA3TjtXcyjGH6g",
    "EJ": "1oI4O-T3OHCrnIdLQAK_JjQAMpYc-4xf5m3OPN1XrDK0",
    "SUL1": "13FCZTPcuPSsZPdd2feFqVZKPUlA2dfbQhOLxSoG2HmM",
    "SUL2": "1kNqo2Nikrhxx7wFO7QcDnpc2DNGgWEhBUr2PHxwZpXY",
}

INDEX_PATH_IN_DASHBOARD_REPO = "fgd-photo-index.json"  # repo root of template-dashboard-capreno


def collect_fgd_photo_paths(xlsx_path):
    """Given a downloaded Demo-tab workbook (.xlsx, all tabs), return the set of
    non-empty foto_fgd_1/foto_fgd_2 relative-path strings found in its 'Demo' tab.
    Returns an empty set if the workbook has no 'Demo' tab."""
    import openpyxl
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    if "Demo" not in wb.sheetnames:
        return set()
    rows = extract_rows(wb["Demo"])
    paths = set()
    for _rid, d in rows.items():
        for key in ("foto_fgd_1", "foto_fgd_2"):
            v = d.get(FIELD_MAP[key])
            if v:
                paths.add(v)
    return paths


def basename(path):
    return path.rsplit("/", 1)[-1]


def load_index(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def merge_index(existing, newly_resolved):
    """Never drops a previously-resolved entry; newly_resolved entries win on conflict
    (shouldn't happen in practice since keys are exact sheet-cell strings)."""
    merged = dict(existing)
    merged.update(newly_resolved)
    return merged


def save_index(path, index):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
