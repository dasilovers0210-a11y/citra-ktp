# Dataset Penelitian — Citra KTP Dummy (Berpasangan)

Dataset terdiri atas dua kelompok citra yang **berpasangan satu-satu** (nama file sama):

| Folder | Jumlah | Peran |
|---|---|---|
| `archive/` | 100 | Citra bersih (sumber Kaggle) — dipakai sebagai **referensi / ground truth piksel** untuk PSNR |
| `dataset/degraded/` | 100 | Versi terdegradasi hasil simulasi — dipakai sebagai **masukan pipeline** |

Pasangan `archive/ktp_001.png` ↔ `dataset/degraded/ktp_001.png` berasal dari citra yang sama,
sehingga PSNR dapat dihitung tanpa memerlukan citra referensi tambahan.

## Parameter degradasi (tingkat `s1`)

Dibangkitkan oleh `src/degradation.py`, seed per citra = `42 + indeks`, sehingga hasil
sepenuhnya deterministik (sudah diverifikasi: regenerasi menghasilkan piksel identik).

| Tahap | Model | Rentang |
|---|---|---|
| Pencahayaan tidak merata | gradien linear 2 arah + hotspot Gaussian | amplitudo 0,22; hotspot 0,25–0,45; σ 150–260 px |
| Bayangan objek | pita poligon dari satu sisi, mask di-blur | lebar 35–60% sisi; sisa intensitas 0,45–0,65; blur σ 16–24 |
| Kemiringan | rotasi terhadap pusat citra | 2,5°–7,0° (arah acak), rata-rata 4,94° |
| Blur optik | Gaussian | σ 0,8–1,4 |
| Derau sensor | Gaussian aditif | σ 3–6 |

Semua parameter aktual per citra tersimpan di `dataset/metadata_degraded.csv`,
termasuk `skew_deg` (sudut acuan untuk mengukur akurasi deskewing)
dan `shadow_polygon` (acuan kebenaran area bayangan).

## Karakteristik

- Resolusi tetap 720 × 463, format PNG (lossless, agar perbandingan piksel adil).
- Perbedaan intensitas (PSNR) sebelum koreksi: **9,3 dB** pada ROI teks.
  Kontribusi per jenis degradasi: skew ±10,6 dB, bayangan ±13,0 dB,
  pencahayaan ±20,9 dB, blur+derau ±20,8 dB.
- Teks masih terbaca mata, tetapi kontras pada area bayangan turun drastis —
  kondisi yang diharapkan memisahkan kinerja Otsu (global) dan Sauvola (lokal).

## ROI teks

`TEXT_ROI = (y0, y1, x0, x1) = (20, 400, 5, 525)`

Dipakai saat menghitung PSNR agar area foto, tanda tangan, dan tepi bingkai tidak
ikut dihitung. Untuk PSNR, citra hasil pengolahan **wajib diregistrasi** ke citra
referensi terlebih dahulu (`cv2.findTransformECC`, `MOTION_EUCLIDEAN`), karena rotasi
menggeser geometri.

Untuk OCR, dipakai ROI yang sedikit lebih ketat —
`OCR_ROI = (y0, y1, x0, x1) = (15, 415, 0, 515)` — agar garis bingkai dan area foto
tidak menghasilkan kotak teks palsu.

## Ground truth otomatis

Tidak ada transkripsi manual. `src/make_ground_truth.py` membangun label dari citra
**bersih** (`archive/`) melalui lima tahap:

1. Deteksi 15 baris teks dengan profil proyeksi (pola baris identik di seluruh dataset).
2. Pengenalan teks dengan **RapidOCR**; label dan nilai dipisahkan pada titik dua.
3. Penyelarasan nilai ke himpunan nilai sah (`KAWIN`, `WNI`, `SEUMUR HIDUP`,
   `BUDDHA`, `KATHOLIK`, …) agar salah baca satu huruf tidak merusak label.
4. **Verifikasi NIK dua metode**: suara terbanyak dari tiga pembacaan OCR (skala 2x,
   4x, 6x) dicocokkan dengan pembacaan berbasis *template glyph* (`src/nik_glyph.py`)
   yang tidak memakai mesin OCR sama sekali.
5. Validasi format setiap field (NIK 16 digit, tanggal `dd-mm-yyyy`, RT/RW `ddd/ddd`,
   dan sebagainya).

Hasil pemeriksaan mutu:

| Pemeriksaan | Hasil |
|---|---|
| Citra dengan 15 baris terdeteksi | 100/100 |
| Lolos seluruh aturan validasi | 100/100 |
| NIK unik sepanjang 16 digit | 100/100 |
| NIK cocok antara OCR dan template glyph | 99/100 |
| NIK diperbaiki oleh template glyph | 1 (`ktp_090`) |
| NIK yang saling bertentangan | 0 |

Berkas keluaran:

| Berkas | Isi |
|---|---|
| `dataset/ground_truth.csv` | 17 field + `nik_glyph`, `glyph_dist`, `min_score`, `errors` (UTF-8-SIG) |
| `dataset/gt_text/ktp_XXX.txt` | teks kanonik 15 baris — acuan perhitungan CER |
| `dataset/gt_raw/ktp_XXX.txt` | teks mentah OCR per baris — untuk audit |

## Hasil OCR dan CER

`notebooks/02_ocr_dan_cer.ipynb` menjalankan Tesseract (`-l ind --oem 3 --psm 6`,
pembesaran 2x) pada tujuh skenario, lalu menghitung CER setelah normalisasi
(huruf besar, hanya huruf/angka). Ringkasan n = 100:

| Skenario | CER Tesseract | CER RapidOCR |
|---|---|---|
| Mentah (terdegradasi) | 63,69% | 27,68% |
| Mentah + Otsu | 65,02% | 67,54% |
| Mentah + Sauvola | 15,31% | 35,17% |
| Prapemrosesan | **3,51%** | **1,39%** |
| Prapemrosesan + Otsu | 9,60% | 32,88% |
| Prapemrosesan + Sauvola | 9,65% | 22,15% |
| Bersih (kontrol) | 2,85% | 1,67% |

Keluaran: `out/metrics/*.csv` (CER per citra, ringkasan, ketepatan field, uji Wilcoxon,
korelasi PSNR–CER, perbandingan mesin), `out/ocr_text*/` (teks mentah untuk audit),
dan `out/figures/10`–`16*.png`.

## Prapemrosesan dan binarisasi

Prapemrosesan (koreksi pencahayaan, penghilangan bayangan, deskewing) dan binarisasi
diimplementasikan pada `notebooks/01_prapemrosesan.ipynb`. Notebook tersebut menghasilkan:

- `out/preprocessed/{corrected,bin_otsu,bin_sauvola}/` — 100 citra per folder
- `out/figures/01`–`09*.png` — gambar tahapan untuk laporan
- `out/metrics/*.csv` — tabel ablasi PSNR, kontrol, dan ringkasan

## Regenerasi dataset

```bash
python src/degradation.py
python src/make_ground_truth.py
```

Opsi `degradation.py`: `--severity s1`, `--seed 42`, `--limit N`,
`--preview out/preview/degradation_contact_sheet.png`.

## Laporan dan naskah artikel

Dua berkas Word tersedia di `laporan/`:

| Berkas | Isi |
|---|---|
| `Laporan_Pelaksanaan_Penelitian.docx` | laporan lengkap pekerjaan, kendala, artefak, dan cara reproduksi |
| `Hasil_dan_Pembahasan_Untuk_Artikel.docx` | bagian Hasil dan Pembahasan bergaya Jicom, lengkap dengan 6 tabel dan 4 gambar, siap disisipkan ke naskah |

Keduanya dibangun ulang dari CSV hasil eksperimen oleh `src/make_laporan_docx.py`.
