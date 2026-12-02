"""Pembacaan NIK berbasis template glyph (independen dari mesin OCR).

Font NIK bersifat monospace dan konsisten di seluruh dataset, sehingga:
1. Baris NIK dipotong menjadi 16 glyph dengan profil proyeksi kolom.
2. Dari citra yang NIK-nya sudah lolos validasi, dibangun template rata-rata
   untuk setiap digit 0-9.
3. Setiap glyph diklasifikasikan ke template terdekat (jarak Hamming).

Modul ini dipakai sebagai pembacaan kedua untuk memverifikasi hasil OCR.
"""
from __future__ import annotations

import cv2
import numpy as np

GH, GW = 24, 16          # kanvas normalisasi glyph


def _segments(proj, gap: int = 2, min_w: int = 3):
    mask = proj > 0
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
                    if b - a >= min_w:
                        out.append((a, b))
                    start, empty = None, 0
    if start is not None and len(mask) - start >= min_w:
        out.append((start, len(mask)))
    return out


def extract_glyphs(gray, band, x0: int = 150, x1: int = 512, pad: int = 5):
    """Potong baris NIK menjadi daftar glyph (urut kiri ke kanan)."""
    a, b = band
    crop = gray[max(0, a - pad):min(gray.shape[0], b + pad), x0:x1]
    bw = cv2.threshold(crop, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]

    glyphs = []
    for (s, e) in _segments(bw.sum(axis=0)):
        sub = bw[:, s:e]
        rows = np.where(sub.sum(axis=1) > 0)[0]
        if rows.size == 0:
            continue
        g = sub[rows.min():rows.max() + 1]
        if g.shape[0] < 12 or g.shape[1] < 3:
            continue
        glyphs.append(g)

    if not glyphs:
        return []
    hmax = max(g.shape[0] for g in glyphs)
    # digit selalu setinggi penuh; titik dua dan sisa tanda baca jauh lebih pendek
    glyphs = [g for g in glyphs if g.shape[0] >= 0.75 * hmax and g.shape[1] >= 4]
    if len(glyphs) > 16:
        keep = sorted(sorted(range(len(glyphs)),
                             key=lambda i: glyphs[i].shape[0], reverse=True)[:16])
        glyphs = [glyphs[i] for i in keep]
    return glyphs


def normalize(g) -> np.ndarray:
    r = cv2.resize(g, (GW, GH), interpolation=cv2.INTER_AREA)
    return (r >= 127).astype(np.float32).ravel()


def build_templates(labeled_glyphs):
    """labeled_glyphs: iterable (digit_char, gray_glyph) -> 10 template 0/1."""
    acc = {str(d): np.zeros(GH * GW, np.float32) for d in range(10)}
    cnt = {str(d): 0 for d in range(10)}
    for label, g in labeled_glyphs:
        if label not in acc:
            continue
        acc[label] += normalize(g)
        cnt[label] += 1

    templates, missing = {}, []
    for d in range(10):
        k = str(d)
        if cnt[k] == 0:
            missing.append(k)
            continue
        templates[k] = (acc[k] / cnt[k] >= 0.5).astype(np.float32)
    return templates, cnt, missing


def read(glyphs, templates):
    """Kembalikan (teks, jarak rata-rata, margin rata-rata)."""
    if len(glyphs) != 16 or not templates:
        return "", float("nan"), float("nan")
    keys = list(templates)
    text, dists, margins = [], [], []
    for g in glyphs:
        v = normalize(g)
        d = np.array([np.count_nonzero(templates[k] != v) for k in keys], float)
        order = np.argsort(d)
        text.append(keys[order[0]])
        dists.append(d[order[0]])
        margins.append((d[order[1]] - d[order[0]]) if len(order) > 1 else 0.0)
    return "".join(text), float(np.mean(dists)), float(np.mean(margins))
