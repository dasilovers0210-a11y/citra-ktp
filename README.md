# Prapemrosesan Citra KTP untuk Meningkatkan Akurasi OCR — Eksperimen Faktorial (Tesseract)

Tugas UAS Pengolahan Citra Digital. Proyek ini menguji seberapa besar **prapemrosesan citra** (koreksi pencahayaan, penghilangan bayangan, *deskewing*) dan **binarisasi** (Otsu vs Sauvola) memperbaiki hasil **OCR Tesseract** pada citra KTP yang terdegradasi.

## Ringkasan Eksperimen

100 citra KTP bersih didegradasi secara sintetis (pencahayaan tidak merata, *hotspot*, bayangan, rotasi/skew, blur, derau). Tiap citra diproses dalam **7 skenario**, lalu dibaca dengan Tesseract dan dibandingkan dengan *ground truth*.

| Skenario | Keterangan |
|---|---|
| `mentah` | Citra terdegradasi (grayscale), tanpa proses |
| `mentah_otsu` / `mentah_sauvola` | Terdegradasi + binarisasi Otsu / Sauvola |
| `pra` | Prapemrosesan lengkap (tanpa binarisasi) |
| `pra_otsu` / `pra_sauvola` | Prapemrosesan + binarisasi Otsu / Sauvola |
| `bersih` | Citra asli tanpa degradasi (kontrol) |

**Pipeline prapemrosesan:** grayscale → koreksi pencahayaan (permukaan kuadratik) → penghilangan bayangan (estimasi latar lokal + gerbang) → *deskewing* (profil proyeksi) → (opsional) binarisasi.

## Hasil Utama (n = 100)

| Skenario | PSNR (dB) | CER rata-rata (%) | NIK tepat (%) | Tgl. lahir tepat (%) | RT/RW tepat (%) |
|---|---:|---:|---:|---:|---:|
| Mentah (terdegradasi) | 9,69 | 63,69 | 0 | 24 | 15 |
| Mentah + Otsu | 4,26 | 65,02 | 0 | 8 | 2 |
| Mentah + Sauvola | 9,89 | 15,31 | 0 | 13 | 9 |
| **Prapemrosesan** | **17,45** | **3,51** | 7 | 92 | 49 |
| Prapemrosesan + Otsu | 13,55 | 9,60 | 1 | 24 | 10 |
| Prapemrosesan + Sauvola | 14,18 | 9,65 | 1 | 17 | 15 |
| Bersih (kontrol) | – | 2,85 | 2 | 100 | 91 |

Temuan penting:
- Prapemrosesan menurunkan CER dari **63,69% menjadi 3,51%** (turun 60,17 poin, Wilcoxon p < 0,001), mendekati citra bersih (2,85%).
- Akurasi *deskewing*: MAE sudut **0,067°** (maks 0,253°).
- Binarisasi **setelah** prapemrosesan justru menaikkan CER ~6 poin; Otsu dan Sauvola tidak berbeda nyata (p = 0,445).
- Korelasi Spearman PSNR vs CER bernilai negatif pada semua skenario (makin tinggi PSNR, makin rendah CER).

## Struktur Repositori

```
Citra KTP/
├── notebooks/
│   ├── 01_prapemrosesan.ipynb                  # pipeline prapemrosesan + evaluasi PSNR
│   └── 02_eksperimen_faktorial_tesseract.ipynb # OCR 7 skenario, CER, uji statistik
├── archive/        # 100 citra KTP bersih (referensi)
├── dataset/
│   ├── degraded/                 # 100 citra terdegradasi
│   ├── gt_text/                  # teks ground truth per citra
│   ├── ground_truth.csv
│   └── metadata_degraded.csv     # parameter degradasi per citra
├── out/            # hasil: figures/, metrics/, ocr_text/ (dibuat otomatis)
├── laporan/        # naskah laporan
├── src/
└── README.md
```

> Notebook mendeteksi root proyek otomatis: jika dijalankan dari folder `notebooks/`, root = folder induknya.

## Kebutuhan Sistem

- Python 3.10+
- **Tesseract OCR** + data bahasa Indonesia (`ind.traineddata`)
- Paket Python:

```
opencv-python
numpy
pandas
matplotlib
scipy
rapidfuzz
pytesseract
jupyter
```

## Cara Menjalankan

1. **Clone repositori**
   ```bash
   git clone https://github.com/dasilovers0210-a11y/citra-ktp.git
   cd citra-ktp
   ```
2. **Buat virtual environment dan pasang paket**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Windows
   # source .venv/bin/activate     # Linux/macOS
   pip install opencv-python numpy pandas matplotlib scipy rapidfuzz pytesseract jupyter
   ```
3. **Pasang Tesseract.** Notebook 02 memakai Tesseract portabel di dalam proyek:
   ```
   .tools/tesseract/Library/bin/tesseract.exe
   .tools/tesseract/share/tessdata/ind.traineddata
   ```
   Folder `.tools/` tidak diunggah ke GitHub. Pasang Tesseract sendiri (mis. `conda install -c conda-forge tesseract`, atau installer UB-Mannheim di Windows), unduh `ind.traineddata` dari [tessdata](https://github.com/tesseract-ocr/tessdata), lalu ubah variabel `TESSERACT` dan `TESSDATA` di sel pertama notebook 02 agar menunjuk ke lokasi Anda.
4. **Jalankan notebook berurutan** dari folder `notebooks/`:
   1. `01_prapemrosesan.ipynb` (±2 menit)
   2. `02_eksperimen_faktorial_tesseract.ipynb` (±9 menit: prapemrosesan ±4,5 menit + OCR ±4 menit)
5. Hasil tersimpan di `out/` (grafik, tabel metrik CSV, teks OCR).

## Metrik & Uji Statistik

- **PSNR** terhadap citra bersih (setelah registrasi ECC)
- **CER** (*Character Error Rate*) berbasis jarak Levenshtein (`rapidfuzz`)
- Akurasi per-field: NIK, tanggal lahir, RT/RW
- **Wilcoxon signed-rank** (perbandingan berpasangan antar skenario)
- **Spearman** (hubungan PSNR dengan CER)

Konfigurasi Tesseract: `--oem 3 --psm 6`, bahasa `ind`, citra diperbesar 2×.

## Catatan Data

Pastikan data pada `archive/` dan `dataset/` adalah **KTP contoh/sintetis**, bukan KTP asli. Jika berisi data pribadi sungguhan, jangan unggah ke repositori publik.

## Penulis

- Andi Mappasoko RD
- Samy Zakwan Syahlan
- Dinda Ayu Miriam Alamsyah
