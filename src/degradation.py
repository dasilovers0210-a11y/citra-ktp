#!/usr/bin/env python3
"""
Simulasi degradasi citra KTP dummy (tahap konstruksi dataset).

Citra KTP bersih (archive/) dipakai sebagai REFERENSI. Dari citra bersih
dibangkitkan satu versi terdegradasi yang menyerupai hasil pemotretan
telepon genggam, mencakup:
  1. pencahayaan tidak merata (gradien linear + hotspot Gaussian)
  2. bayangan objek (poligon lembut, multiplikatif)
  3. kemiringan dokumen (rotasi)
  4. blur optik (Gaussian)
  5. derau sensor (Gaussian)

Semua parameter acak dibangkitkan dari seed tetap per citra sehingga hasil
dapat direproduksi penuh. Parameter disimpan ke CSV agar tahap evaluasi
(PSNR, akurasi deskewing) dapat memakai nilai acuan yang sebenarnya.

Contoh pemakaian:
    python src/degradation.py --input archive --output dataset/degraded \
        --meta dataset/metadata_degraded.csv \
        --preview out/preview/degradation_contact_sheet.png
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# Konfigurasi tingkat keparahan
# ---------------------------------------------------------------------------
# Satu tingkat (s1) sesuai kesepakatan: cukup berat untuk memunculkan efek
# pencahayaan, bayangan, dan kemiringan, tetapi teks masih terbaca mata.
SEVERITY = {
    "s1": {
        "illum_linear": 0.22,          # amplitudo gradien (fraksi intensitas)
        "hotspot_amp": (0.25, 0.45),   # penguatan hotspot Gaussian
        "hotspot_sigma": (150.0, 260.0),
        "shadow_extent": (0.35, 0.60),  # lebar pita bayangan (fraksi sisi)
        "shadow_factor": (0.45, 0.65),  # sisa intensitas di area bayangan
        "shadow_blur": (16.0, 24.0),    # kelembutan tepi bayangan
        "skew_deg": (2.5, 7.0),         # besar sudut kemiringan
        "blur_sigma": (0.8, 1.4),
        "noise_sigma": (3.0, 6.0),
    }
}

# ROI teks (y0, y1, x0, x1) pada kanvas 720x463.
# Dipakai pada tahap evaluasi agar area foto dan tanda tangan tidak ikut
# dihitung saat PSNR dibandingkan dengan citra referensi.
TEXT_ROI = (20, 400, 5, 525)


def build_illumination_field(h: int, w: int, rng: np.random.Generator,
                             cfg: dict) -> tuple[np.ndarray, dict]:
    """Membentuk field pencahayaan multiplikatif.

    field = 1 + ax*xn + ay*yn + A*exp(-d^2 / 2*sigma^2)
    dengan xn, yn adalah koordinat ternormalisasi pada rentang [-0.5, 0.5].
    """
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = x / max(w - 1, 1) - 0.5
    yn = y / max(h - 1, 1) - 0.5

    # Arah gradien acak; setidaknya satu sisi menjadi lebih gelap.
    theta = rng.uniform(0.0, 2.0 * np.pi)
    amp = cfg["illum_linear"] * rng.uniform(0.7, 1.0)
    ax = float(amp * np.cos(theta))
    ay = float(amp * np.sin(theta))

    field = 1.0 + ax * (2.0 * xn) + ay * (2.0 * yn)

    # Hotspot: sumber cahaya lokal yang membuat satu area jauh lebih terang.
    hs_amp = float(rng.uniform(*cfg["hotspot_amp"]))
    hs_sigma = float(rng.uniform(*cfg["hotspot_sigma"]))
    cx = float(rng.uniform(0.10, 0.90) * w)
    cy = float(rng.uniform(0.10, 0.90) * h)
    field += hs_amp * np.exp(-(((x - cx) ** 2 + (y - cy) ** 2) / (2.0 * hs_sigma ** 2)))

    field = np.clip(field, 0.40, 1.65).astype(np.float32)

    info = {
        "illum_ax": round(ax, 4),
        "illum_ay": round(ay, 4),
        "hotspot_amp": round(hs_amp, 4),
        "hotspot_sigma": round(hs_sigma, 2),
        "hotspot_cx": round(cx, 2),
        "hotspot_cy": round(cy, 2),
        "illum_min": round(float(field.min()), 4),
        "illum_max": round(float(field.max()), 4),
    }
    return field, info


def make_shadow_mask(h: int, w: int, rng: np.random.Generator,
                     cfg: dict) -> tuple[np.ndarray, dict]:
    """Membuat mask bayangan lembut berisi pita dari salah satu sisi citra."""
    extent = float(rng.uniform(*cfg["shadow_extent"]))
    side = int(rng.integers(0, 4))  # 0=kiri, 1=kanan, 2=atas, 3=bawah

    if side in (0, 1):
        d = extent * w
        x0, x1 = (0.0, d) if side == 0 else (w - d, float(w))
        quad = [(x0, 0.0), (x1, 0.0), (x1, float(h)), (x0, float(h))]
        jitter = 0.10 * w
    else:
        d = extent * h
        y0, y1 = (0.0, d) if side == 2 else (h - d, float(h))
        quad = [(0.0, y0), (float(w), y0), (float(w), y1), (0.0, y1)]
        jitter = 0.10 * h

    pts = []
    for px, py in quad:
        pts.append([
            float(np.clip(px + rng.uniform(-jitter, jitter), 0, w - 1)),
            float(np.clip(py + rng.uniform(-jitter, jitter), 0, h - 1)),
        ])
    pts_np = np.array(pts, dtype=np.int32)

    mask = np.zeros((h, w), dtype=np.uint8)
    cv2.fillConvexPoly(mask, pts_np, 255)

    blur = float(rng.uniform(*cfg["shadow_blur"]))
    mask = cv2.GaussianBlur(mask, (0, 0), blur)
    alpha = (mask.astype(np.float32) / 255.0)[..., None]

    factor = float(rng.uniform(*cfg["shadow_factor"]))
    info = {
        "shadow_side": ["left", "right", "top", "bottom"][side],
        "shadow_extent": round(extent, 4),
        "shadow_factor": round(factor, 4),
        "shadow_blur": round(blur, 2),
        "shadow_polygon": json.dumps(pts_np.tolist()),
    }
    return alpha * (1.0 - factor), info


def degrade(img: np.ndarray, rng: np.random.Generator,
            cfg: dict) -> tuple[np.ndarray, dict]:
    """Menerapkan seluruh degradasi secara berurutan."""
    h, w = img.shape[:2]
    info: dict = {}

    # 1. pencahayaan tidak merata
    field, illum_info = build_illumination_field(h, w, rng, cfg)
    out = np.clip(img.astype(np.float32) * field[..., None], 0, 255)
    info.update(illum_info)

    # 2. bayangan objek
    shadow_alpha, shadow_info = make_shadow_mask(h, w, rng, cfg)
    out = out * (1.0 - shadow_alpha)
    info.update(shadow_info)

    out = np.clip(out, 0, 255).astype(np.uint8)

    # 3. kemiringan dokumen (border replicate: pinggir kartu dianggap
    #    berlanjut keluar bingkai, sehingga tidak muncul pita warna asing)
    angle = float(rng.uniform(*cfg["skew_deg"])) * float(rng.choice([-1.0, 1.0]))
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle, 1.0)
    out = cv2.warpAffine(out, M, (w, h), flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE)
    info["skew_deg"] = round(angle, 4)

    # 4. blur optik
    blur_sigma = float(rng.uniform(*cfg["blur_sigma"]))
    out = cv2.GaussianBlur(out, (0, 0), blur_sigma)
    info["blur_sigma"] = round(blur_sigma, 3)

    # 5. derau sensor
    noise_sigma = float(rng.uniform(*cfg["noise_sigma"]))
    noise = rng.normal(0.0, noise_sigma, out.shape).astype(np.float32)
    out = np.clip(out.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    info["noise_sigma"] = round(noise_sigma, 3)

    return out, info


def build_contact_sheet(pairs: list[tuple[Path, Path]], dst: Path,
                        scale: float = 0.5) -> None:
    """Menyusun lembar perbandingan bersih (kiri) vs terdegradasi (kanan)."""
    rows = []
    for clean_p, deg_p in pairs:
        clean = cv2.imread(str(clean_p))
        deg = cv2.imread(str(deg_p))
        if clean is None or deg is None:
            continue
        clean = cv2.resize(clean, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        deg = cv2.resize(deg, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

        h, w = clean.shape[:2]
        strip = np.full((26, w * 2, 3), 255, dtype=np.uint8)
        cv2.putText(strip, f"BERSIH  {clean_p.name}", (6, 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
        cv2.putText(strip, f"TERDEGRADASI  {deg_p.name}", (w + 6, 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)

        row = np.vstack([strip, np.hstack([clean, deg])])
        rows.append(row)
        rows.append(np.full((6, w * 2, 3), 255, dtype=np.uint8))

    if not rows:
        return
    sheet = np.vstack(rows[:-1])
    dst.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst), sheet)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bangkitkan citra KTP terdegradasi dari citra bersih.")
    parser.add_argument("--input", default="archive",
                        help="Folder citra KTP bersih (referensi).")
    parser.add_argument("--output", default="dataset/degraded",
                        help="Folder citra terdegradasi.")
    parser.add_argument("--meta", default="dataset/metadata_degraded.csv",
                        help="Path CSV metadata degradasi.")
    parser.add_argument("--severity", default="s1", choices=sorted(SEVERITY),
                        help="Tingkat keparahan degradasi.")
    parser.add_argument("--seed", type=int, default=42,
                        help="Seed dasar; seed citra ke-i = seed + i.")
    parser.add_argument("--limit", type=int, default=0,
                        help="Batasi jumlah citra (0 = semua).")
    parser.add_argument("--preview", default="out/preview/degradation_contact_sheet.png",
                        help="Path lembar perbandingan (kosongkan untuk melewati).")
    args = parser.parse_args()

    in_dir = Path(args.input)
    out_dir = Path(args.output)
    meta_path = Path(args.meta)
    out_dir.mkdir(parents=True, exist_ok=True)
    meta_path.parent.mkdir(parents=True, exist_ok=True)

    files = sorted(in_dir.glob("*.png"))
    if args.limit > 0:
        files = files[: args.limit]
    if not files:
        raise SystemExit(f"Tidak ada citra PNG di {in_dir}")

    cfg = SEVERITY[args.severity]
    rows: list[dict] = []
    pairs: list[tuple[Path, Path]] = []

    for idx, src in enumerate(files):
        seed = args.seed + idx
        img = cv2.imread(str(src))
        if img is None:
            print(f"[LEWATI] gagal membaca {src}")
            continue

        rng = np.random.default_rng(seed)
        deg, info = degrade(img, rng, cfg)

        dst = out_dir / src.name
        cv2.imwrite(str(dst), deg)

        row = {"file": src.name, "clean_path": str(src), "degraded_path": str(dst),
               "seed": seed, "severity": args.severity}
        row.update(info)
        rows.append(row)
        pairs.append((src, dst))

        if (idx + 1) % 20 == 0 or idx + 1 == len(files):
            print(f"  {idx + 1}/{len(files)} citra diproses")

    fieldnames = ["file", "clean_path", "degraded_path", "seed", "severity",
                  "illum_ax", "illum_ay", "illum_min", "illum_max",
                  "hotspot_amp", "hotspot_sigma", "hotspot_cx", "hotspot_cy",
                  "shadow_side", "shadow_extent", "shadow_factor", "shadow_blur",
                  "shadow_polygon", "skew_deg", "blur_sigma", "noise_sigma"]
    with meta_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    if args.preview:
        step = max(1, len(pairs) // 5)
        sample = pairs[::step][:5]
        build_contact_sheet(sample, Path(args.preview))

    angles = np.array([abs(r["skew_deg"]) for r in rows], dtype=float)
    print(f"\nSelesai: {len(rows)} citra -> {out_dir}")
    print(f"Metadata : {meta_path}")
    print(f"Sudut    : rata-rata {angles.mean():.2f} deg "
          f"(min {angles.min():.2f}, max {angles.max():.2f})")
    if args.preview:
        print(f"Pratinjau: {args.preview}")


if __name__ == "__main__":
    main()
