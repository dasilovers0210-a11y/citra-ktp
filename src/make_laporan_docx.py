"""Buat dua berkas .docx: laporan pelaksanaan dan naskah Hasil dan Pembahasan.

Sumber angka: out/metrics/*.csv (hasil eksekusi kedua notebook).
Gambar: out/figures/*.png yang sudah dihasilkan notebook 02.
"""
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(r"C:\HomeWork\PCD\UAS")
MET = ROOT / "out" / "metrics"
FIG = ROOT / "out" / "figures"
OUT = ROOT / "laporan"
OUT.mkdir(parents=True, exist_ok=True)

CER = pd.read_csv(MET / "cer_ringkasan.csv")
FIELD = pd.read_csv(MET / "ketepatan_field.csv")
WIL = pd.read_csv(MET / "uji_wilcoxon.csv")
MESIN = pd.read_csv(MET / "perbandingan_mesin.csv")
PSNR = pd.read_csv(MET / "cer_vs_psnr.csv")
RING = pd.read_csv(MET / "ringkasan_ocr.csv")

DOCX_LAPORAN = OUT / "Laporan_Pelaksanaan_Penelitian.docx"
DOCX_ARTIKEL = OUT / "Hasil_dan_Pembahasan_Untuk_Artikel.docx"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def new_doc():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(2.0)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    for st in ("Heading 1", "Heading 2", "Heading 3"):
        s = doc.styles[st]
        s.font.name = "Times New Roman"
        s.font.color.rgb = RGBColor(0, 0, 0)
    doc.styles["Heading 1"].font.size = Pt(14)
    doc.styles["Heading 2"].font.size = Pt(12)
    doc.styles["Heading 3"].font.size = Pt(11)
    return doc


def para(doc, text, indent=True, size=11, bold=False, italic=False, align=None):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if indent:
        p.paragraph_format.first_line_indent = Cm(1.0)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(size)
    r.bold = bold
    r.italic = italic
    return p


def heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for r in p.runs:
        r.font.name = "Times New Roman"
        r.font.color.rgb = RGBColor(0, 0, 0)
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(6)
    return p


def bullets(doc, items, size=11):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(it)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
    return None


def caption(doc, text, above=False, bold=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4 if above else 0)
    p.paragraph_format.space_after = Pt(4 if not above else 2)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(9)
    r.bold = bold or above
    return p


def table(doc, headers, rows, caption_text, widths=None, font_size=9):
    caption(doc, caption_text, above=True, bold=True)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.autofit = True
    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        r = cell.paragraphs[0].add_run(str(h))
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.name = "Times New Roman"
            r.font.size = Pt(font_size)
            cells[i].paragraphs[0].alignment = (
                WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(doc, name, caption_text, width_cm=15.5):
    path = FIG / name
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(doc, caption_text)
    return p


def title_block(doc, title, subtitle, meta):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(16)
    r.font.name = "Times New Roman"

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    r = p.add_run(subtitle)
    r.font.size = Pt(12)
    r.italic = True
    r.font.name = "Times New Roman"

    for line in meta:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(line)
        r.font.size = Pt(10)
        r.font.name = "Times New Roman"


def fmt(v, digits=2):
    return f"{v:.{digits}f}".replace(".", ",")


# =========================================================================== #
# 1. LAPORAN PELAKSANAAN
# =========================================================================== #
d = new_doc()
title_block(
    d,
    "Laporan Pelaksanaan Penelitian",
    "Evaluasi Prapemrosesan Citra Dokumen Dukcapil dan Binarisasi Otsu–Sauvola untuk OCR Berdasarkan CER",
    ["Program Studi / Mata Kuliah: UAS — Pengolahan Citra Digital",
     "Periode: November 2026",
     " Lokasi berkas: C:\\HomeWork\\PCD\\UAS"],
)

heading(d, "1. Ringkasan Eksekutif", 1)
para(d, "Laporan ini mendokumentasikan seluruh pekerjaan yang telah dilakukan untuk membangun "
       "pipeline penelitian lengkap: pengadaan dan simulator degradasi dataset, pembuatan ground truth "
       "secara otomatis, prapemrosesan citra, binarisasi Otsu dan Sauvola, ekstraksi teks dengan OCR, "
       "serta evaluasi Character Error Rate (CER). Seluruh proses diimplementasikan dalam dua notebook "
       "Jupyter yang sudah dieksekusi dengan keluaran tersimpan, sehingga dapat diaudit ulang.")
para(d, "Capaian utama: 100 pasang citra bersih–terdegradasi; ground truth 100/100 lolos validasi "
       "dengan NIK terverifikasi oleh dua metode independen; tujuh skenario pengujian yang meliputi "
       "desain faktorial prapemrosesan × binarisasi ditambah kontrol citra bersih; dan perbandingan "
       "lintas mesin OCR. CER terbaik diperoleh pada skenario prapemrosesan tanpa binarisasi, yaitu "
       f"{fmt(CER.loc[CER.skenario == 'Pra-pemrosesan', 'CER rata-rata (%)'].iloc[0])}%, "
       "sedangkan citra mentah menghasilkan "
       f"{fmt(CER.loc[CER.skenario == 'Mentah (terdegradasi)', 'CER rata-rata (%)'].iloc[0])}% "
       "dan citra bersih sebagai batas atas "
       f"{fmt(CER.loc[CER.skenario == 'Bersih (kontrol)', 'CER rata-rata (%)'].iloc[0])}%.")

heading(d, "2. Keadaan Awal dan Permasalahan", 1)
para(d, "Sebelum pekerjaan dimulai, naskah artikel berupa template Jicom memiliki beberapa "
       "kekurangan: bagian Hasil dan Kesimpulan masih berisi teks placeholder; Subbab 2.2.3 "
       "(Pengurangan Bayangan) merupakan salinan persis Subbab 2.2.2 (Koreksi Pencahayaan); "
       "penomoran beberapa judul tidak konsisten; serta tabel karakteristik dataset menyatakan "
       "bahwa ground truth diperoleh melalui transkripsi manual. Transkripsi manual untuk 100 citra "
       "tidak efisien dan rawan salah, khususnya karena nilai pada KTP dicetak dengan font dot-matrix "
       "yang sulit dibaca.")
bullets(d, [
    "Tesseract tidak dapat membaca NIK dot-matrix secara andal, sehingga tidak mungkin dijadikan "
    "satu-satunya sumber ground truth.",
    "Instalasi Tesseract resmi terhalang User Account Control (UAC); akhirnya dipasang tanpa hak "
    "admin melalui micromamba/conda-forge.",
    "Dataset Kaggle hanya berisi citra, tanpa berkas label.",
])

heading(d, "3. Ringkasan Tahapan Pengerjaan", 1)
table(d,
      ["No", "Tahapan", "Masukan", "Keluaran", "Status"],
      [
          [1, "Audit naskah", "Template .docx", "Daftar masalah struktur dan konten", "Selesai"],
          [2, "Simulasi degradasi", "100 KTP bersih (Kaggle)", "dataset/degraded/ + metadata", "Selesai"],
          [3, "Ground truth otomatis", "Citra bersih", "ground_truth.csv + gt_text/", "Selesai, 100/100 valid"],
          [4, "Prapemrosesan", "Citra terdegradasi", "corrected/ + ablasi PSNR", "Selesai"],
          [5, "Binarisasi", "Hasil prapemrosesan & citra mentah", "bin_otsu/, bin_sauvola/", "Selesai"],
          [6, "OCR + CER", "GT + tujuh skenario", "out/metrics/*.csv + ocr_text/", "Selesai"],
          [7, "Pemeriksaan lintas mesin", "Skenario yang sama", "perbandingan_mesin.csv", "Selesai"],
          [8, "Dokumentasi", "Seluruh hasil", "Dua notebook + README + dua .docx", "Selesai"],
      ],
      "Tabel 1. Tahapan pengerjaan dan artefak yang dihasilkan",
      widths=[1.0, 3.2, 3.6, 4.5, 2.7], font_size=8)

heading(d, "4. Dataset dan Simulasi Degradasi", 1)
para(d, "Dataset sumber adalah 100 citra KTP dummy Indonesia berformat PNG dari Kaggle "
       "(hafidprasetyawan/dummy-image-ktp-indonesia). Seluruh citra memiliki resolusi 720 × 463 piksel. "
       "Karena dataset tidak disertai label, citra bersih dipakai sebagai referensi piksel untuk PSNR "
       "sekaligus sebagai sumber pembuatan ground truth. Versi terdegradasi dibangkitkan dari citra "
       "yang sama dengan nama file identik, sehingga pasangan citra dapat dibandingkan satu-satu.")
para(d, "Simulasi degradasi diimplementasikan pada src/degradation.py dengan seed deterministik "
       "42 + indeks citra. Satu tingkat keparahan (s1) dipakai agar desain tetap terkendali. "
       "Parameter aktual tiap citra tersimpan di dataset/metadata_degraded.csv.")
table(d,
      ["Tahap degradasi", "Model", "Rentang parameter"],
      [
          ["Pencahayaan tidak merata", "Gradien linear dua arah + hotspot Gaussian",
           "Amplitudo 0,22; hotspot 0,25–0,45; σ 150–260 px"],
          ["Bayangan objek", "Pita poligon dari satu sisi, mask di-blur",
           "Lebar 35–60% sisi; intensitas sisa 0,45–0,65; blur σ 16–24"],
          ["Kemiringan", "Rotasi terhadap pusat citra", "2,5°–7,0°, arah acak (rata-rata 4,94°)"],
          ["Blur optik", "Gaussian", "σ 0,8–1,4"],
          ["Derau sensor", "Gaussian aditif", "σ 3–6"],
      ],
      "Tabel 2. Parameter simulasi degradasi (tingkat s1)",
      widths=[3.8, 5.4, 5.8], font_size=8)

heading(d, "5. Ground Truth Otomatis", 1)
para(d, "Ground truth dibangun oleh src/make_ground_truth.py tanpa transkripsi manual. Prosedurnya "
       "diawali dengan deteksi 15 baris teks memakai profil proyeksi, lalu pengenalan teks dengan "
       "RapidOCR. Kotak hasil OCR dikelompokkan ke baris, dan nilai dipisahkan dari label pada titik dua. "
       "Nilai yang mengalami salah baca satu huruf diselaraskan dengan himpunan nilai sah seperti "
       "KAWIN, WNI, SEUMUR HIDUP, BUDDHA, dan KATHOLIK.")
para(d, "Karena NIK 16 digit merupakan field paling kritis sekaligus paling sulit, NIK dibaca tiga "
       "kali pada skala 2x, 4x, dan 6x lalu diambil suara terbanyak. Hasilnya diverifikasi dengan "
       "pembacaan independen berbasis template glyph (src/nik_glyph.py) yang sama sekali tidak "
       "memakai mesin OCR. Validasi format dilakukan ulang setelah perbaikan NIK.")
table(d,
      ["Pemeriksaan mutu", "Hasil"],
      [
          ["Jumlah citra dengan 15 baris terdeteksi", "100/100"],
          ["Lolos seluruh aturan validasi field", "100/100"],
          ["NIK unik dan panjangnya 16 digit", "100/100"],
          ["NIK sama antara OCR dan template glyph", "99/100"],
          ["NIK diperbaiki oleh template glyph", "1 (ktp_090)"],
          ["NIK saling bertentangan", "0"],
          ["Skor kepercayaan OCR terendah", "0,510"],
      ],
      "Tabel 3. Hasil pemeriksaan mutu ground truth",
      widths=[10.5, 4.5], font_size=9)
para(d, "Dua perbaikan penting dilakukan saat peninjauan mutu: (i) ejaan pada kartu adalah BUDDHA "
       "dan KATHOLIK, bukan BUDHA/KATOLIK; dan (ii) 21 provinsi serta satu kota masih menyimpan "
       "label di dalam nilainya karena OCR menempelkan label ke kata berikutnya (misalnya "
       "PROVINSISULAWESI SELATAN). Kasus kedua meningkatkan CER secara buatan dan sudah diperbaiki "
       "dengan membuang awalan label sebelum teks kanonik dibentuk.")

heading(d, "6. Prapemrosesan dan Binarisasi", 1)
para(d, "Urutan prapemrosesan ditetapkan sebagai grayscale → koreksi pencahayaan → penghapusan "
       "bayangan → deskewing → binarisasi. Koreksi pencahayaan memakai permukaan kuadrat, sedangkan "
       "penghapusan bayangan memakai estimasi latar lokal berambang; kedua tahap sengaja berbeda agar "
       "tahap bayangan tidak menduplikasi tahap pencahayaan. Deskewing memakai varians profil proyeksi "
       "dan rotasi dengan interpolasi.")
para(d, "PSNR dihitung setelah registrasi geometri memakai cv2.findTransformECC dengan model "
       "MOTION_EUCLIDEAN, karena rotasi menggeser posisi piksel. ROI yang dipakai adalah "
       "(20, 400, 5, 525) agar foto dan tepi bingkai tidak ikut dihitung.")
table(d,
      ["Kondisi", "PSNR rata-rata (dB)", "Catatan"],
      [
          ["Citra terdegradasi (masukan)", fmt(9.307), "Awal pipeline"],
          ["+ koreksi pencahayaan", fmt(9.910), "Perbaikan kecil"],
          ["+ penghapusan bayangan", fmt(11.084), "Kontras area gelap naik"],
          ["+ deskewing (pipeline penuh)", fmt(17.447), "Kontribusi terbesar: +6,36 dB"],
          ["Citra bersih (kontrol)", fmt(35.84, 2), "Acuan; tidak dirotasi"],
          ["AKURASI DESKEWING", "0,067°", "MAE sudut; rotasi diterapkan 100/100 citra"],
      ],
      "Tabel 4. Ablasi PSNR dan akurasi deskewing (n = 100)",
      widths=[5.2, 3.4, 6.4], font_size=9)
para(d, "Pemeriksaan kualitas menunjukkan bahwa deskewing pada citra mentah gagal (MAE 3,86°, maksimum "
       "16,26°), sedangkan setelah koreksi intensitas MAE turun menjadi 0,067°. Ini menjadi bukti "
       "urutan: perbaikan intensitas harus mendahului estimasi sudut. Binarisasi Otsu memakai ambang "
       "global, sedangkan Sauvola memakai ambang lokal dengan window 25, k = 0,20, dan r = 128.")

heading(d, "7. Desain Percobaan OCR dan CER", 1)
para(d, "Desain faktorial 2 × 3 menguji dua kondisi prapemrosesan (tanpa dan dengan) terhadap tiga "
       "kondisi binarisasi (tanpa binarisasi, Otsu, Sauvola), sehingga menghasilkan enam skenario. "
       "Satu skenario tambahan memakai citra bersih sebagai batas atas. Tesseract dikonfigurasi "
       "seragam pada semua skenario: bahasa Indonesia (ind), OEM 3, PSM 6, pembesaran 2x, tanpa "
       "padding, dan ROI y = 15–415, x = 0–515. Konfigurasi ini dipilih dari uji awal 12 kombinasi.")
para(d, "CER dihitung dari jarak edit karakter yang dinormalisasi panjang teks acuan, "
       "CER = (S + D + I)/N. Teks acuan dan hasil OCR diubah ke huruf besar dan seluruh karakter "
       "selain huruf serta angka dibuang. Pemilihan ini disengaja karena spasi tidak dapat dipulihkan "
       "secara andal dari font dot-matrix; penilaian difokuskan pada ketepatan karakter. Sebagai "
       "tambahan diukur ketepatan field NIK, tanggal lahir, dan RT/RW. Uji Wilcoxon signed-rank "
       "dipakai untuk menguji konsistensi perbedaan antarcitra.")

heading(d, "8. Hasil Utama", 1)
cer_rows = []
for _, r in CER.iterrows():
    cer_rows.append([r["skenario"], fmt(r["CER rata-rata (%)"]), fmt(r["median (%)"]),
                     fmt(r["std (%)"]), fmt(r["min (%)"]), fmt(r["maks (%)"]), int(r["n"])])
table(d, ["Skenario", "Rata-rata (%)", "Median (%)", "Std (%)", "Min (%)", "Maks (%)", "n"],
      cer_rows, "Tabel 5. Statistik CER per skenario (Tesseract, n = 100 per skenario)",
      widths=[4.6, 2.0, 2.0, 1.8, 1.8, 1.8, 1.0], font_size=8)

field_rows = [[r["skenario"], fmt(r["NIK tepat (%)"], 1), fmt(r["Tanggal lahir tepat (%)"], 1),
               fmt(r["RT/RW tepat (%)"], 1)] for _, r in FIELD.iterrows()]
table(d, ["Skenario", "NIK tepat (%)", "Tanggal lahir tepat (%)", "RT/RW tepat (%)"],
      field_rows, "Tabel 6. Ketepatan field kunci (n = 100)",
      widths=[5.5, 3.0, 3.6, 2.9], font_size=8)

wil_rows = [[r["perbandingan"], fmt(r["CER A (%)"]), fmt(r["CER B (%)"]),
             fmt(r["selisih (poin %)"]), f"{r['p-value']:.2g}", r["lebih baik"]]
            for _, r in WIL.iterrows()]
table(d, ["Perbandingan", "CER A (%)", "CER B (%)", "Selisih", "p-value", "Lebih baik"],
      wil_rows, "Tabel 7. Hasil uji Wilcoxon signed-rank",
      widths=[5.4, 1.9, 1.9, 1.7, 2.0, 2.2], font_size=8)

mesin_rows = [[r["skenario"], fmt(r["Tesseract (%)"]), fmt(r["RapidOCR (%)"]),
               fmt(r["selisih (poin %)"])] for _, r in MESIN.iterrows()]
table(d, ["Skenario", "Tesseract (%)", "RapidOCR (%)", "Selisih (poin %)"],
      mesin_rows, "Tabel 8. Perbandingan dua mesin OCR pada skenario yang sama",
      widths=[5.5, 3.0, 3.0, 3.5], font_size=8)

para(d, "Secara ringkas, prapemrosesan menurunkan CER sebesar 60,17 poin dibanding citra mentah "
       "(p = 3,9 × 10⁻¹⁸), sedangkan penambahan Otsu dan Sauvola setelah prapemrosesan masing-masing "
       "menaikkan CER sebesar 6,08 dan 6,14 poin (p < 10⁻¹⁶). Selisih prapemrosesan terhadap citra "
       "bersih hanya 0,66 poin. Pemeriksaan lintas mesin mengonfirmasi arah pengaruh prapemrosesan "
       "dan bahaya binarisasi tambahan, tetapi tidak mengonfirmasi keunggulan Sauvola pada citra mentah.")

heading(d, "9. Artefak dan Reproduksi", 1)
bullets(d, [
    "notebooks/01_prapemrosesan.ipynb — 38 sel, 23 sel kode, 0 error; menghasilkan out/preprocessed/ "
    "dan out/figures/01–09*.png.",
    "notebooks/02_ocr_dan_cer.ipynb — 34 sel, 18 sel kode, 0 error; menghasilkan out/metrics/*.csv, "
    "out/ocr_text*/, dan out/figures/10–16*.png.",
    "src/degradation.py, src/make_ground_truth.py, src/nik_glyph.py — generator deterministik.",
    "dataset/ground_truth.csv, dataset/gt_text/, dataset/gt_raw/ — label dan jejak audit.",
    "dataset/README.md — dokumentasi dataset, ground truth, dan hasil.",
    "laporan/Laporan_Pelaksanaan_Penelitian.docx dan "
    "laporan/Hasil_dan_Pembahasan_Untuk_Artikel.docx — dokumen ini dan naskah artikel.",
])
para(d, "Urutan regenerasi: jalankan python src/degradation.py, python src/make_ground_truth.py, "
       "lalu eksekusi kedua notebook secara berurutan. Variabel lingkungan yang diperlukan: "
       "PYTHONIOENCODING=utf-8 dan TESSDATA_PREFIX pointing ke .tools/tesseract/share/tessdata. "
       "Lingkungan: Python 3.14.7, OpenCV 5.0.0.93, NumPy 2.5.3, pandas 3.0.6, "
       "matplotlib 3.11.2, SciPy 1.18.1, pytesseract 0.3.13, RapidOCR, rapidfuzz, "
       "Tesseract 5.5.4 dengan model ind.")

heading(d, "10. Kendala dan Penyelesaian", 1)
table(d,
      ["Kendala", "Dampak", "Penyelesaian"],
      [
          ["Instalasi Tesseract resmi ditolak UAC (0x800704c7)", "OCR tidak dapat dijalankan",
           "Instalasi tanpa admin via micromamba/conda-forge"],
          ["NIK dot-matrix gagal dibaca Tesseract", "Ground truth tidak dapat berasal dari Tesseract",
           "RapidOCR + tiga skala + verifikasi template glyph"],
          ["RapidOCR gagal total pada ktp_090", "Satu NIK kosong",
           "Template glyph memulihkan 9101119396719714"],
          ["Label menempel pada nilai provinsi/kota", "CER menggelembung pada 22 citra",
           "Pembuangan awalan label sebelum teks kanonik"],
          ["Kesalahan format agama (BUDHA/KATOLIK)", "Ground truth tidak sesuai kartu",
           "Snapping ke ejaan kartu: BUDDHA, KATHOLIK"],
          ["Metrik field memakai batas digit berlebih", "RT/RW bersih terbaca 0%",
           "Pencocokan digit pada baris yang memuat label field"],
          ["§2.2.3 naskah menyalin §2.2.2", "Konten metode ganda",
           "Perlu diperbaiki saat integrasi naskah (lihat docx artikel)"],
      ],
      "Tabel 9. Kendala teknis dan tindakan perbaikan",
      widths=[4.8, 4.6, 5.6], font_size=8)

heading(d, "11. Catatan Integrasi ke Artikel", 1)
bullets(d, [
    "Teks pada Tabel 1 naskah lama (“Transkripsi manual (ground truth)”) harus diganti menjadi "
    "“Ground truth otomatis (RapidOCR + verifikasi template glyph)”.",
    "Isi Subbab 2.2.3 harus ditulis ulang dengan pendekatan penghapusan bayangan berbasis latar lokal, "
    "bukan menyalin Koreksi Pencahayaan.",
    "Skenario pengujian pada naskah perlu diperluas dari tiga menjadi tujuh agar mencakup kondisi "
    "mentah dan kontrol bersih; desain ini sudah dijelaskan di Subbab 7 laporan ini.",
    "Bagian Hasil dan Pembahasan siap diambil dari berkas Hasil_dan_Pembahasan_Untuk_Artikel.docx. "
    "Bagian Kesimpulan dapat dirangkum dari temuan utama pada Subbab 8 laporan ini.",
])
d.save(DOCX_LAPORAN)
print("ditulis:", DOCX_LAPORAN)


# =========================================================================== #
# 2. NASKAH HASIL DAN PEMBAHASAN
# =========================================================================== #
a = new_doc()
para(a, "BAGIAN NASKAH — SIAP DISISIPKAN KE ARTIKEL", indent=False, size=9,
     italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
heading(a, "Hasil dan Pembahasan", 1)

heading(a, "3.1 Karakteristik Data dan Ground Truth", 2)
para(a, "Penelitian menggunakan 100 citra KTP dummy Indonesia berformat PNG dengan resolusi "
       "720 × 463 piksel. Seluruh citra dipasangkan dengan versi terdegradasi yang dibangkitkan "
       "secara deterministik dari citra yang sama, sehingga perbandingan kualitas dapat dilakukan "
       "tanpa referensi tambahan. Degradasi yang disimulasikan mencakup pencahayaan tidak merata, "
       "bayangan objek, kemiringan, blur optik, dan derau Gaussian.")
para(a, "Tidak seperti prosedur transkripsi manual yang semula direncanakan, ground truth pada "
       "penelitian ini dibangun secara otomatis. Pembacaan awal dilakukan dengan RapidOCR, lalu nilai "
       "diselaraskan dengan format yang sah. NIK, sebagai field paling kritis, dibaca pada tiga skala "
       "dan diverifikasi silang menggunakan template glyph yang dibangun dari digit-digit terlabel. "
       "Prosedur ini menghasilkan 100 citra yang seluruhnya lolos validasi format, dengan 100 NIK "
       "unik berpanjang 16 digit. Dari 100 NIK, 99 sama antara pembacaan OCR dan template glyph, "
       "satu diperbaiki oleh template glyph, dan tidak ditemukan kontradiksi.")
table(a, ["Pemeriksaan", "Hasil"],
      [["Citra dengan 15 baris teks terdeteksi", "100/100"],
       ["Lolos validasi format seluruh field", "100/100"],
       ["NIK unik, 16 digit", "100/100"],
       ["Kesesuaian OCR–template glyph", "99/100"],
       ["NIK diperbaiki template glyph", "1"],
       ["Kontradiksi NIK", "0"]],
      "Tabel 3. Hasil validasi ground truth otomatis",
      widths=[10.5, 4.5], font_size=9)

heading(a, "3.2 Kualitas Citra Hasil Prapemrosesan", 2)
para(a, "Kualitas citra dievaluasi dengan PSNR setelah registrasi geometri menggunakan "
       "cv2.findTransformECC. Rerata PSNR meningkat dari 9,31 dB pada citra terdegradasi menjadi "
       "9,91 dB setelah koreksi pencahayaan, 11,08 dB setelah penghapusan bayangan, dan 17,45 dB "
       "setelah deskewing. Dengan demikian, tahap deskewing memberikan kontribusi terbesar, yaitu "
       "6,36 dB. Akurasi estimasi sudut mencapai MAE 0,067° dengan rotasi diterapkan pada seluruh "
       "citra terdegradasi, sedangkan pada citra bersih tidak ada rotasi yang diperlukan. "
       "Hasil ini menegaskan pentingnya mengoreksi intensitas terlebih dahulu: saat diterapkan "
       "langsung pada citra mentah, estimator kemiringan menghasilkan MAE 3,86°.")
table(a, ["Kondisi", "PSNR rerata (dB)", "Keterangan"],
      [["Citra terdegradasi", fmt(9.307), "Masukan awal"],
       ["+ koreksi pencahayaan", fmt(9.910), "Distribusi intensitas lebih merata"],
       ["+ penghapusan bayangan", fmt(11.084), "Kontras area bayangan membaik"],
       ["+ deskewing", fmt(17.447), "Kontribusi terbesar"],
       ["Citra bersih (kontrol)", fmt(35.84), "Batas atas kualitas piksel"]],
      "Tabel 4. Ablasi PSNR pada 100 citra berpasangan",
      widths=[5.0, 3.4, 6.6], font_size=9)

heading(a, "3.3 Pengaruh Prapemrosesan dan Binarisasi terhadap CER", 2)
para(a, "Tabel 5 menyajikan CER untuk tujuh skenario pengujian. Skenario prapemrosesan tanpa "
       "binarisasi menghasilkan CER terendah, yaitu 3,51%, sedangkan citra terdegradasi tanpa "
       "pengolahan menghasilkan 63,69%. Penambahan binarisasi setelah prapemrosesan justru "
       "menaikkan CER menjadi 9,60% untuk Otsu dan 9,65% untuk Sauvola. Selisih antara pipeline "
       "dan citra bersih sebagai batas atas hanya 0,66 poin, yang berarti sebagian besar kerusakan "
       "akibat degradasi berhasil dipulihkan.")
table(a, ["Skenario", "Rata-rata (%)", "Median (%)", "Std (%)", "RapidOCR (%)"],
      [[r["skenario"], fmt(r["CER rata-rata (%)"]), fmt(r["median (%)"]),
        fmt(r["std (%)"]),
        fmt(MESIN.loc[MESIN.skenario == r["skenario"], "RapidOCR (%)"].iloc[0])]
       for _, r in CER.iterrows()],
      "Tabel 5. Perbandingan CER pada tujuh skenario pengujian (n = 100 per skenario)",
      widths=[5.4, 2.5, 2.5, 2.2, 2.7], font_size=8)
figure(a, "12_cer_skenario.png",
       "Gambar 3. Sebaran dan rata-rata CER per skenario pengujian (n = 100).")
para(a, "Pada citra yang belum dikoreksi, Otsu menghasilkan CER 65,02%, sedikit lebih buruk daripada "
       "tanpa binarisasi. Sauvola menurunkan CER menjadi 15,31%, menunjukkan keunggulan ambang lokal "
       "ketika pencahayaan sangat tidak merata. Meskipun demikian, hasil ini masih jauh lebih buruk "
       "daripada pipeline prapemrosesan tanpa binarisasi. Perbaikan yang diperoleh Sauvola juga tidak "
       "bertahan pada pengujian lintas mesin, sebagaimana dibahas pada Subbab 3.6.")

heading(a, "3.4 Ketepatan Field Kunci", 2)
para(a, "CER menggambarkan kesalahan pada seluruh teks, tetapi pada dokumen identitas beberapa field "
       "memiliki kepentingan lebih tinggi. Sebuah field dinyatakan tepat apabila seluruh digitnya "
       "muncul berurutan pada baris hasil OCR yang memuat label field tersebut. Tabel 6 menunjukkan "
       "bahwa ketepatan tanggal lahir mencapai 92% pada skenario prapemrosesan dan 100% pada citra "
       "bersih, sedangkan ketepatan RT/RW berturut-turut 49% dan 91%.")
table(a, ["Skenario", "NIK (%)", "Tanggal lahir (%)", "RT/RW (%)"],
      [[r["skenario"], fmt(r["NIK tepat (%)"], 1), fmt(r["Tanggal lahir tepat (%)"], 1),
        fmt(r["RT/RW tepat (%)"], 1)] for _, r in FIELD.iterrows()],
      "Tabel 6. Ketepatan field kunci pada hasil OCR (n = 100)",
      widths=[5.6, 2.8, 3.6, 3.0], font_size=8)
figure(a, "13_ketepatan_field.png",
       "Gambar 4. Ketepatan NIK, tanggal lahir, dan RT/RW pada setiap skenario.")
para(a, "Ketepatan NIK tetap rendah, yaitu 7% pada skenario prapemrosesan dan 2% pada citra bersih. "
       "Nilai ini bukan kegagalan prapemrosesan, melainkan konsekuensi dari font dot-matrix pada "
       "nilai KTP yang memang sulit dibaca Tesseract. Hal ini juga menjelaskan mengapa ground truth "
       "tidak mungkin dibangun hanya dengan Tesseract.")

heading(a, "3.5 Uji Signifikansi", 2)
para(a, "Uji Wilcoxon signed-rank digunakan karena distribusi CER per citra tidak normal. Hasil "
       "uji pada Tabel 7 menunjukkan bahwa penurunan CER akibat prapemrosesan sangat signifikan "
       "(p = 3,9 × 10⁻¹⁸). Sebaliknya, penambahan Otsu maupun Sauvola setelah prapemrosesan "
       "meningkatkan CER secara signifikan. Perbedaan antara Otsu dan Sauvola pada citra yang sudah "
       "dikoreksi tidak signifikan (p = 0,445). Meskipun selisih pipeline dengan citra bersih hanya "
       "0,66 poin, perbedaan tersebut tetap signifikan secara statistik (p = 0,030).")
table(a, ["Perbandingan", "CER A (%)", "CER B (%)", "Selisih", "p-value"],
      [[r["perbandingan"], fmt(r["CER A (%)"]), fmt(r["CER B (%)"]),
        fmt(r["selisih (poin %)"]), f"{r['p-value']:.2g}"] for _, r in WIL.iterrows()],
      "Tabel 7. Hasil uji Wilcoxon signed-rank antarskenario",
      widths=[6.4, 2.2, 2.2, 2.0, 2.2], font_size=8)

heading(a, "3.6 Pemeriksaan Lintas Mesin", 2)
para(a, "Untuk memastikan kesimpulan tidak bergantung pada satu mesin, seluruh skenario diuji ulang "
       "dengan RapidOCR, yang memiliki arsitektur deteksi dan pengenalan teks berbasis jaringan "
       "saraf. Tabel 5 dan Gambar 5 menunjukkan bahwa prapemrosesan tetap memberikan CER terendah "
       "(1,39%), sedangkan penambahan Otsu dan Sauvola setelah prapemrosesan kembali menaikkan CER "
       "masing-masing menjadi 32,88% dan 22,15%. Dengan demikian, dua temuan utama bersifat "
       "konsisten lintas mesin: prapemrosesan adalah perlakuan penentu, dan binarisasi tambahan "
       "merugikan setelah koreksi citra.")
figure(a, "16_lintas_mesin.png",
       "Gambar 5. Perbandingan CER Tesseract dan RapidOCR pada skenario yang sama.")
para(a, "Di sisi lain, keunggulan Sauvola pada citra mentah tidak bertahan: Sauvola menurunkan CER "
       "Tesseract menjadi 15,31%, tetapi justru menaikkan CER RapidOCR menjadi 35,17% dibandingkan "
       "kondisi tanpa binarisasi (27,68%). Temuan ini menunjukkan bahwa interaksi antara algoritma "
       "binarisasi dan mesin OCR tidak dapat diabaikan; perbaikan yang terlihat pada satu mesin "
       "tidak serta-merta bersifat umum.")

heading(a, "3.7 Hubungan antara PSNR dan CER", 2)
para(a, "Penelitian ini juga menguji apakah PSNR dapat dipakai sebagai pengganti CER. "
       "Korelasi Spearman antara PSNR dan CER pada citra mentah adalah −0,50 (p < 0,001), "
       "sedangkan setelah prapemrosesan korelasi turun menjadi −0,19 dan tidak signifikan "
       "(p = 0,064). Artinya, semakin mirip citra secara piksel belum tentu semakin mudah dibaca "
       "oleh OCR setelah tahap koreksi. PSNR lebih tepat diposisikan sebagai metrik pendukung "
       "untuk ablasi citra, bukan sebagai prediktor kualitas ekstraksi teks.")
table(a, ["Skenario", "Spearman rho", "p-value", "Simpulan"],
      [["Citra terdegradasi", fmt(PSNR.iloc[0]["rho"], 3),
        f"{PSNR.iloc[0]['p-value']:.2g}", "Korelasi sedang, signifikan"],
       ["Setelah prapemrosesan", fmt(PSNR.iloc[1]["rho"], 3),
        f"{PSNR.iloc[1]['p-value']:.2g}", "Lemah, tidak signifikan"]],
      "Tabel 8. Korelasi PSNR dengan CER",
      widths=[4.6, 2.8, 2.8, 4.8], font_size=9)
figure(a, "14_cer_vs_psnr.png",
       "Gambar 6. Hubungan antara PSNR dan CER sebelum serta sesudah prapemrosesan.")

heading(a, "3.8 Pembahasan", 2)
para(a, "Penurunan CER yang sangat besar dapat dijelaskan oleh tiga sumber kerusakan yang ditangani "
       "secara berurutan. Pencahayaan tidak merata dan bayangan menurunkan kontras lokal sehingga "
       "karakter dan latar menjadi sulit dibedakan; keduanya menjadi fokus berbagai pendekatan "
       "restorasi dokumen [2], [5], [7]. Kemiringan menggeser baris teks dan mengganggu segmentasi "
       "karakter, sehingga koreksi orientasi menjadi tahap penting sebelum pengenalan [6]. Dalam "
       "penelitian ini, deskewing menyumbang kenaikan PSNR terbesar sekaligus memperbaiki keterbacaan "
       "secara dramatis.")
para(a, "Keunggulan pipeline tanpa binarisasi konsisten dengan cara kerja mesin OCR modern yang "
       "melakukan normalisasi dan pembinarisasian adaptif secara internal. Mengubah citra kelabu "
       "menjadi hitam–putih sebelum OCR menghilangkan informasi pinggiran karakter (anti-aliasing) "
       "yang membantu pemisahan antarhuruf. Hal ini menjelaskan mengapa Otsu dan Sauvola, meskipun "
       "sering digunakan sebagai tahap standar pada pipeline dokumen [10], [11], justru menaikkan CER "
       "setelah prapemrosesan. Penelitian sebelumnya pada KTP Indonesia lebih banyak berfokus pada "
       "peningkatan mutu citra sebelum Tesseract [12], [13], [16] dan umumnya tidak memisahkan "
       "pengaruh prapemrosesan dari pengaruh binarisasi secara faktorial.")
para(a, "Perbedaan perilaku binarisasi pada citra mentah memberi gambaran yang lebih rinci. Otsu "
       "menggunakan satu ambang global sehingga area gelap akibat bayangan tenggelam bersama teks; "
       "Sauvola menyesuaikan ambang secara lokal sehingga lebih tahan terhadap variasi pencahayaan. "
       "Akan tetapi, keunggulan Sauvola ternyata hanya tampak pada Tesseract. Ketika diuji dengan "
       "RapidOCR, binarisasi lokal justru merugikan. Hal ini mengingatkan bahwa evaluasi binarisasi "
       "sebaiknya tidak dibatasi pada satu mesin OCR.")
para(a, "Aspek yang perlu dicatat adalah rendahnya ketepatan NIK pada Tesseract, termasuk pada citra "
       "bersih. Hal ini bersumber dari font dot-matrix pada nilai KTP, bukan dari kualitas pipeline. "
       "Oleh karena itu, penggunaan Tesseract sebagai pembangun ground truth tidak memungkinkan; "
       "pembacaan dengan mesin lain yang dilengkapi verifikasi template glyph menjadi alternatif "
       "yang lebih andal. Di sisi lain, ketepatan tanggal lahir dan RT/RW meningkat tajam setelah "
       "prapemrosesan, selaras dengan penurunan CER.")
para(a, "Terakhir, ketidaksesuaian antara PSNR dan CER setelah prapemrosesan menunjukkan bahwa "
       "metrik kualitas citra dan metrik keterbacaan teks menangkap aspek yang berbeda. PSNR tetap "
       "berguna untuk mengukur keberhasilan tiap tahap restorasi, tetapi keputusan akhir tentang "
       "mutu pipeline sebaiknya didasarkan pada CER dan ketepatan field.")

heading(a, "3.9 Keterbatasan", 2)
bullets(a, [
    "Data bersifat sintetis dengan satu tingkat degradasi; hasil perlu diverifikasi kembali pada "
    "citra KTP yang dipotret langsung di lapangan.",
    "Ground truth dibangun dari citra bersih secara otomatis, sehingga CER citra bersih tidak nol "
    "dan berfungsi sebagai batas bawah praktis.",
    "CER dihitung tanpa spasi dan tanda baca karena jarak antarkata tidak dapat dipulihkan secara "
    "andal dari font dot-matrix.",
    "Kedua mesin OCR yang diuji sama-sama berbasis jaringan saraf; mesin dengan pendekatan klasik "
    "dapat menunjukkan perilaku berbeda pada skenario binarisasi.",
])
a.save(DOCX_ARTIKEL)
print("ditulis:", DOCX_ARTIKEL)
