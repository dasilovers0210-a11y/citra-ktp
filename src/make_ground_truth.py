"""Bangun ground truth KTP secara otomatis dari 100 citra bersih.

Strategi
--------
1. Deteksi 15 baris teks dengan profil proyeksi (pola tetap pada seluruh dataset).
2. OCR utama dengan RapidOCR (deteksi + pengenalan berbasis ONNX).
3. Kelompokkan kotak OCR ke baris berdasarkan tumpang-tindih vertikal, lalu pisahkan
   label dan nilai pada titik dua pertama.
4. Nilai yang berisi salah baca kecil diselaraskan ke himpunan nilai sah
   (KAWIN, WNI, SEUMUR HIDUP, KATOLIK, ...) agar ground truth tidak tercemar.
5. NIK dibaca tiga kali (skala 2, 4, 6) dan diambil suara terbanyak: digit NIK
   adalah informasi paling kritis dan paling rawan pada font dot-matrix.
6. Golongan darah dibaca terpisah dengan Tesseract (--psm 10, whitelist ABO)
   karena hanya berupa satu-dua huruf dan sering tidak terdeteksi RapidOCR.

Keluaran
--------
- dataset/ground_truth.csv     : field terstruktur (UTF-8-SIG agar rapi di Excel)
- dataset/gt_text/ktp_XXX.txt  : teks kanonik 15 baris (dipakai untuk CER)
- dataset/gt_raw/ktp_XXX.txt   : teks mentah OCR per baris (untuk audit)
"""
from __future__ import annotations

import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

import nik_glyph

ROOT = Path(r"C:\HomeWork\PCD\UAS")
SRC_DIR = ROOT / "archive"
OUT_CSV = ROOT / "dataset" / "ground_truth.csv"
GT_TEXT = ROOT / "dataset" / "gt_text"
GT_RAW = ROOT / "dataset" / "gt_raw"

TESSERACT = ROOT / ".tools" / "tesseract" / "Library" / "bin" / "tesseract.exe"
TESSDATA = ROOT / ".tools" / "tesseract" / "share" / "tessdata"

# area teks: foto dimulai pada x ~ 523
TEXT_TOP, TEXT_BOT = 15, 425
TEXT_LEFT, TEXT_RIGHT = 0, 518

AGAMA = ["ISLAM", "KRISTEN", "KATHOLIK", "HINDU", "BUDDHA", "KONGHUCU"]
STATUS = ["BELUM KAWIN", "KAWIN", "CERAI HIDUP", "CERAI MATI"]
WARGA = ["WNI", "WNA"]
GOL = ["A", "B", "AB", "O"]
JK = ["LAKI-LAKI", "PEREMPUAN"]

LABELS = [None, None, "NIK", "Nama", "Tempat/Tgl Lahir", "Jenis Kelamin", "Alamat",
          "RT/RW", "Kel/Desa", "Kecamatan", "Agama", "Status Perkawinan", "Pekerjaan",
          "Kewarganegaraan", "Berlaku Hingga"]

FIELDS = ["provinsi", "kota", "nik", "nama", "tempat_lahir", "tanggal_lahir",
          "jenis_kelamin", "gol_darah", "alamat", "rt_rw", "kel_desa", "kecamatan",
          "agama", "status", "pekerjaan", "kewarganegaraan", "berlaku"]


# --------------------------------------------------------------------------- #
# utilitas teks
# --------------------------------------------------------------------------- #
def canon(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a or not b:
        return len(a) or len(b)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def snap(value: str, candidates, max_dist: int = 2) -> str:
    c = canon(value)
    if not c:
        return ""
    for cand in candidates:
        if canon(cand) == c:
            return cand
    best, best_d = None, 10 ** 9
    for cand in candidates:
        d = levenshtein(c, canon(cand))
        if d < best_d:
            best, best_d = cand, d
    if best is not None and best_d <= max_dist:
        return best
    return (value or "").strip()


def clean(s: str) -> str:
    s = (s or "").replace("：", ":").replace("｜", "|")
    s = re.sub(r"\s+", " ", s)
    return s.strip(" :|")


def value_after_colon(text: str) -> str:
    if ":" in text:
        return clean(text.split(":", 1)[1])
    return ""


def strip_label(text: str, label: str) -> str:
    """Buang label di awal teks (label boleh ter-OCR dengan spasi berbeda)."""
    toks = clean(text).split()
    acc = ""
    target = canon(label)
    for i, t in enumerate(toks):
        acc += canon(t)
        if acc == target:
            return clean(" ".join(toks[i + 1:]))
        if not target.startswith(acc):
            break
    # label dapat menempel pada nilai, mis. "PROVINSISULAWESI SELATAN"
    v = clean(text)
    i = 0
    for ch in v:
        if i < len(target) and ch.upper() == target[i]:
            i += 1
        else:
            break
    if i == len(target):
        return re.sub(r"^[\s:.,\-]+", "", v[i:]).strip()
    return v


def extract_value(text: str, label: str) -> str:
    """Nilai = teks setelah titik dua; bila kosong, buang label di awal."""
    v = value_after_colon(text)
    if v:
        return v
    return strip_label(text.rstrip(":| "), label)


# --------------------------------------------------------------------------- #
# deteksi baris
# --------------------------------------------------------------------------- #
def bands_of(proj: np.ndarray, rel: float, gap: int = 2, min_h: int = 6):
    thr = max(proj.max() * rel, 1)
    mask = proj >= thr
    out, start, empty = [], None, 0
    for i, v in enumerate(mask):
        if v:
            if start is None:
                start = i
            empty = 0
        else:
            if start is not None:
                empty += 1
                if empty >= gap:
                    a, b = start, i - empty + 1
                    if b - a >= min_h:
                        out.append((a, b))
                    start, empty = None, 0
    if start is not None and len(mask) - start >= min_h:
        out.append((start, len(mask)))
    return out


def text_bands(gray: np.ndarray):
    roi = gray[TEXT_TOP:TEXT_BOT, TEXT_LEFT:TEXT_RIGHT]
    bw = cv2.threshold(roi, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    return [(a + TEXT_TOP, b + TEXT_TOP) for (a, b) in bands_of(bw.sum(axis=1), 0.10)]


# --------------------------------------------------------------------------- #
# OCR
# --------------------------------------------------------------------------- #
def run_ocr(engine, gray: np.ndarray, scale: float = 2.0):
    big = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    result, _ = engine(big)
    boxes = []
    for item in result or []:
        box, txt, score = item[0], item[1], float(item[2])
        xs = [p[0] / scale for p in box]
        ys = [p[1] / scale for p in box]
        boxes.append({"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys),
                      "text": str(txt).strip(), "score": score})
    return boxes


def assign_lines(boxes, bands):
    lines = {i: [] for i in range(len(bands))}
    for b in boxes:
        if b["x1"] <= TEXT_LEFT or b["x0"] >= TEXT_RIGHT:
            continue
        if b["y1"] < TEXT_TOP or b["y0"] > TEXT_BOT:
            continue
        best, best_ov = None, 0.0
        for i, (a, c) in enumerate(bands):
            ov = min(b["y1"], c) - max(b["y0"], a)
            if ov > best_ov:
                best, best_ov = i, ov
        if best is not None and best_ov > 0:
            lines[best].append(b)
    for i in lines:
        lines[i].sort(key=lambda d: d["x0"])
    return lines


def read_nik(engine, gray, band, scale: float) -> str:
    a, b = band
    crop = gray[max(0, a - 5):min(gray.shape[0], b + 5), 150:TEXT_RIGHT]
    big = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    result, _ = engine(big)
    if not result:
        return ""
    return re.sub(r"\D", "", " ".join(str(it[1]) for it in result))


def read_gol(gray, band) -> str:
    """Golongan darah: satu-dua huruf di ujung kanan baris 5."""
    if not TESSERACT.exists():
        return ""
    import pytesseract
    os.environ.setdefault("TESSDATA_PREFIX", str(TESSDATA))
    pytesseract.pytesseract.tesseract_cmd = str(TESSERACT)

    a, b = band
    crop = gray[max(0, a - 8):min(gray.shape[0], b + 8), 452:518]
    best = ""
    for psm in (10, 7, 8):
        big = cv2.resize(crop, None, fx=8, fy=8, interpolation=cv2.INTER_CUBIC)
        _, big = cv2.threshold(big, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        txt = pytesseract.image_to_string(
            big, lang="ind",
            config=f'--oem 3 --psm {psm} -c tessedit_char_whitelist="ABO"').strip()
        cand = re.sub(r"[^ABO]", "", txt.upper())
        if cand in ("A", "B", "AB", "O"):
            return cand
        if cand and not best:
            best = cand
    return best


# --------------------------------------------------------------------------- #
# parsing satu citra
# --------------------------------------------------------------------------- #
def parse_image(engine, path: Path):
    gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    bands = text_bands(gray)
    boxes = run_ocr(engine, gray, 2.0)
    if len(bands) != 15:
        boxes = run_ocr(engine, gray, 3.0)

    lines = assign_lines(boxes, bands)
    bandtext = [" ".join(b["text"] for b in lines[i]) for i in range(len(bands))]

    row = {"file": path.name, "n_bands": len(bands)}
    if len(bands) != 15:
        row.update({k: "" for k in FIELDS})
        row.update({"nik_4x": "", "nik_6x": "", "min_score": 0.0})
        row["_bandtext"] = bandtext
        row["_glyphs"] = []
        return row

    row["provinsi"] = strip_label(bandtext[0], "PROVINSI")
    row["kota"] = strip_label(bandtext[1], "KOTA")

    # --- NIK: tiga pembacaan, suara terbanyak ---
    nik_2x = re.sub(r"\D", "", extract_value(bandtext[2], "NIK"))
    nik_4x = read_nik(engine, gray, bands[2], 4.0)
    nik_6x = read_nik(engine, gray, bands[2], 6.0)
    cands = [c for c in (nik_2x, nik_4x, nik_6x) if re.fullmatch(r"\d{16}", c)]
    if cands:
        counts = Counter(cands)
        top, n = counts.most_common(1)[0]
        if n >= 2:
            row["nik"] = top
        else:
            row["nik"] = nik_4x if re.fullmatch(r"\d{16}", nik_4x) else cands[0]
    else:
        row["nik"] = ""
    row["nik_4x"], row["nik_6x"] = nik_4x, nik_6x

    # --- Nama ---
    row["nama"] = extract_value(bandtext[3], "Nama")

    # --- Tempat / tanggal lahir ---
    ttl = extract_value(bandtext[4], "Tempat/Tgl Lahir")
    m = re.search(r"(\d{1,2})\s*[-./]\s*(\d{1,2})\s*[-./]\s*(\d{4})", ttl)
    if m:
        row["tanggal_lahir"] = "%02d-%02d-%s" % (int(m.group(1)), int(m.group(2)), m.group(3))
        row["tempat_lahir"] = clean(ttl[:m.start()]).rstrip(", ")
    else:
        row["tanggal_lahir"] = ""
        row["tempat_lahir"] = clean(ttl.split(",")[0])

    # --- Jenis kelamin + golongan darah ---
    jk_raw = extract_value(bandtext[5], "Jenis Kelamin")
    m = re.search(r"(?i)gol\s*\.?\s*darah\s*:?\s*([A-Za-z0-9]{1,2})", jk_raw)
    gol_text = ""
    if m:
        gol_text = m.group(1)
        jk_raw = jk_raw[:m.start()]
    else:
        jk_raw = re.sub(r"(?i)gol\s*\.?\s*darah\s*:?\s*$", "", jk_raw)
    gol = snap(gol_text.replace("0", "O"), GOL, 1) if gol_text else ""
    if gol not in GOL:
        gol = read_gol(gray, bands[5])
    row["gol_darah"] = gol if gol in GOL else ""
    row["jenis_kelamin"] = snap(clean(jk_raw), JK, 3)

    # --- sisanya ---
    row["alamat"] = extract_value(bandtext[6], "Alamat")
    rt = re.sub(r"\D", "", extract_value(bandtext[7], "RT/RW"))
    row["rt_rw"] = "%s/%s" % (rt[:3], rt[3:6]) if len(rt) >= 6 else ""
    row["kel_desa"] = extract_value(bandtext[8], "Kel/Desa")
    row["kecamatan"] = extract_value(bandtext[9], "Kecamatan")
    row["agama"] = snap(extract_value(bandtext[10], "Agama"), AGAMA, 2)
    row["status"] = snap(extract_value(bandtext[11], "Status Perkawinan"), STATUS, 2)
    row["pekerjaan"] = extract_value(bandtext[12], "Pekerjaan")
    row["kewarganegaraan"] = snap(extract_value(bandtext[13], "Kewarganegaraan"), WARGA, 1)
    row["berlaku"] = snap(extract_value(bandtext[14], "Berlaku Hingga"),
                          ["SEUMUR HIDUP"], 2)

    scores = [b["score"] for i, bl in lines.items() for b in bl if i >= 2]
    row["min_score"] = round(min(scores), 3) if scores else 0.0
    row["_bandtext"] = bandtext
    row["_glyphs"] = nik_glyph.extract_glyphs(gray, bands[2])
    return row


def validate(row) -> str:
    errs = []
    if not re.fullmatch(r"\d{16}", row["nik"] or ""):
        errs.append(f"nik({row['nik']})")
    if not re.fullmatch(r"\d{2}-\d{2}-\d{4}", row["tanggal_lahir"] or ""):
        errs.append(f"tgl({row['tanggal_lahir']})")
    if row["jenis_kelamin"] not in JK:
        errs.append(f"jk({row['jenis_kelamin']})")
    if row["gol_darah"] not in GOL:
        errs.append(f"gol({row['gol_darah']})")
    if not re.fullmatch(r"\d{3}/\d{3}", row["rt_rw"] or ""):
        errs.append(f"rt({row['rt_rw']})")
    if row["agama"] not in AGAMA:
        errs.append(f"agama({row['agama']})")
    if row["status"] not in STATUS:
        errs.append(f"status({row['status']})")
    if row["kewarganegaraan"] not in WARGA:
        errs.append(f"warga({row['kewarganegaraan']})")
    if row["berlaku"] != "SEUMUR HIDUP":
        errs.append(f"berlaku({row['berlaku']})")
    for k in ("provinsi", "kota", "nama", "alamat", "kel_desa", "kecamatan", "pekerjaan"):
        if len(row[k] or "") < 2:
            errs.append(f"{k}(kosong)")
    return ";".join(errs)


def canonical_text(row) -> str:
    return "\n".join([
        f"PROVINSI {row['provinsi']}",
        f"KOTA {row['kota']}",
        f"NIK : {row['nik']}",
        f"Nama : {row['nama']}",
        f"Tempat/Tgl Lahir : {row['tempat_lahir']}, {row['tanggal_lahir']}",
        f"Jenis Kelamin : {row['jenis_kelamin']} Gol. Darah : {row['gol_darah']}",
        f"Alamat : {row['alamat']}",
        f"RT/RW : {row['rt_rw']}",
        f"Kel/Desa : {row['kel_desa']}",
        f"Kecamatan : {row['kecamatan']}",
        f"Agama : {row['agama']}",
        f"Status Perkawinan : {row['status']}",
        f"Pekerjaan : {row['pekerjaan']}",
        f"Kewarganegaraan : {row['kewarganegaraan']}",
        f"Berlaku Hingga : {row['berlaku']}",
    ])


def main():
    from rapidocr_onnxruntime import RapidOCR

    GT_TEXT.mkdir(parents=True, exist_ok=True)
    GT_RAW.mkdir(parents=True, exist_ok=True)

    engine = RapidOCR()
    files = sorted(SRC_DIR.glob("*.png"))
    print(f"citra: {len(files)}")

    rows, t0 = [], time.time()
    for i, f in enumerate(files, 1):
        row = parse_image(engine, f)
        row["errors"] = validate(row)
        rows.append(row)
        if i % 20 == 0:
            print(f"  {i}/{len(files)}  ({time.time()-t0:.0f} s)")

    df = pd.DataFrame(rows)
    bandtexts = df.pop("_bandtext").tolist()
    glyphsets = df.pop("_glyphs").tolist()

    # ---- pass 2: verifikasi NIK dengan template glyph ----
    labeled = []
    for r, gl in zip(rows, glyphsets):
        nik = r["nik"]
        if len(gl) == 16 and re.fullmatch(r"\d{16}", nik or ""):
            labeled += list(zip(nik, gl))
    templates, counts, missing = nik_glyph.build_templates(labeled)
    print("\ntemplate digit dari %d sampel: %s" % (len(labeled),
          " ".join(f"{k}={counts[k]}" for k in sorted(counts))))
    if missing:
        print("  digit tanpa sampel:", missing)

    agree = disagree = fixed = 0
    for i, (r, gl) in enumerate(zip(rows, glyphsets)):
        txt, dist, margin = nik_glyph.read(gl, templates)
        r["nik_glyph"] = txt
        r["glyph_dist"] = round(dist, 2)
        valid_ocr = bool(re.fullmatch(r"\d{16}", r["nik"] or ""))
        valid_glyph = bool(re.fullmatch(r"\d{16}", txt or ""))
        if valid_ocr and valid_glyph and txt == r["nik"]:
            agree += 1
        elif valid_glyph and not valid_ocr:
            r["nik"] = txt
            fixed += 1
        elif valid_ocr and valid_glyph and txt != r["nik"]:
            disagree += 1
            r["_note"] = "nik_beda_glyph(%s)" % txt
        elif not valid_glyph:
            r["_note"] = "glyph(%d segmen)" % len(gl)

    print("  NIK cocok OCR vs glyph : %d/%d" % (agree, len(rows)))
    print("  NIK diperbaiki glyph   : %d" % fixed)
    print("  NIK bertentangan       : %d" % disagree)

    # validasi diulang setelah perbaikan NIK
    for r in rows:
        note = r.pop("_note", "")
        r["errors"] = ";".join(x for x in (validate(r), note) if x)

    df = pd.DataFrame(rows)

    for f, bt, r in zip(files, bandtexts, rows):
        (GT_TEXT / f.with_suffix(".txt").name).write_text(canonical_text(r), encoding="utf-8")
        (GT_RAW / f.with_suffix(".txt").name).write_text("\n".join(bt), encoding="utf-8")

    cols = ["file"] + FIELDS + ["nik_4x", "nik_6x", "nik_glyph", "glyph_dist",
                                "min_score", "n_bands", "errors"]
    df[cols].to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    bad = df[df["errors"] != ""]
    print("\nringkasan:")
    print("  baris 15       :", int((df["n_bands"] == 15).sum()), "/", len(df))
    print("  lolos validasi :", len(df) - len(bad), "/", len(df))
    print("  skor OCR min   : %.3f" % df["min_score"].min())
    if len(bad):
        print("\nperlu diperiksa:")
        for _, r in bad.iterrows():
            print(f"  {r['file']}: {r['errors']}")
    print(f"\nselesai dalam {time.time()-t0:.0f} s")
    return 0 if len(bad) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
