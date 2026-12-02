"""Logika inti Substrack (Hidden Fees Detector).

Dipisah dari tampilan (app.py) supaya mudah diuji (lihat test_detector.py).
Semua hasil deteksi bersifat INDIKASI, bukan kepastian mutlak.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

LABEL_SIMULASI = "SIMULASI"
LABEL_MANUAL = "INPUT MANUAL"

KOLOM_TRANSAKSI = ["tanggal", "merchant", "deskripsi", "nominal", "status_data", "frekuensi"]
KOLOM_WAJIB_CSV = ["tanggal", "merchant", "deskripsi", "nominal", "status_data"]

# Jarak antar pembayaran (hari) dan toleransinya untuk tiap frekuensi.
FREKUENSI = {"Mingguan": 7, "Bulanan": 30, "Tahunan": 365}
TOLERANSI = {"Mingguan": 2, "Bulanan": 5, "Tahunan": 15}
# Pengali untuk mengubah nominal per periode menjadi estimasi per bulan.
KALI_PER_BULAN = {"Mingguan": 52 / 12, "Bulanan": 1.0, "Tahunan": 1 / 12}


# ---------------------------------------------------------------- format
def format_rupiah(nilai: float) -> str:
    """186000 -> 'Rp 186.000'."""
    teks = f"{abs(int(round(nilai))):,}".replace(",", ".")
    return ("-" if nilai < 0 else "") + "Rp " + teks


def format_selisih(nilai: float) -> str:
    """36000 -> '+Rp 36.000', -10000 -> '-Rp 10.000'."""
    if nilai > 0:
        return "+" + format_rupiah(nilai)
    return format_rupiah(nilai)


# ----------------------------------------------------------------- data
def kosong() -> pd.DataFrame:
    return pd.DataFrame(columns=KOLOM_TRANSAKSI)


def gabungkan(*frames: pd.DataFrame) -> pd.DataFrame:
    """Gabungkan beberapa tabel transaksi (frame kosong diabaikan)."""
    terisi = [f for f in frames if f is not None and not f.empty]
    if not terisi:
        return kosong()
    return pd.concat(terisi, ignore_index=True)


def muat_data_simulasi(path: str | Path | None = None) -> pd.DataFrame:
    """Baca data transaksi contoh (CSV). Tidak berisi data pribadi sungguhan."""
    path = Path(path) if path else Path(__file__).with_name("data_simulasi.csv")
    d = pd.read_csv(path)
    hilang = [k for k in KOLOM_WAJIB_CSV if k not in d.columns]
    if hilang:
        raise ValueError(f"Kolom CSV belum lengkap: {', '.join(hilang)}")
    d["tanggal"] = pd.to_datetime(d["tanggal"])
    d["nominal"] = pd.to_numeric(d["nominal"])
    d["frekuensi"] = None
    return d[KOLOM_TRANSAKSI]


def validasi_input(merchant, nominal, tanggal, frekuensi) -> list[str]:
    """Kembalikan daftar pesan kesalahan (kosong = data valid)."""
    galat = []
    if merchant is None or not str(merchant).strip():
        galat.append("Nama layanan atau merchant wajib diisi.")
    if nominal is None or nominal <= 0:
        galat.append("Nominal biaya harus lebih dari 0.")
    if tanggal is None:
        galat.append("Tanggal pembayaran wajib diisi.")
    if frekuensi not in FREKUENSI:
        galat.append("Frekuensi pembayaran tidak valid.")
    return galat


def buat_baris(merchant: str, nominal: float, tanggal, frekuensi: str) -> pd.DataFrame:
    """Ubah input manual menjadi satu baris transaksi (diberi label INPUT MANUAL)."""
    nama = merchant.strip()
    return pd.DataFrame(
        [{
            "tanggal": pd.Timestamp(tanggal),
            "merchant": nama,
            "deskripsi": f"Input manual: {nama} ({frekuensi.lower()})",
            "nominal": float(nominal),
            "status_data": LABEL_MANUAL,
            "frekuensi": frekuensi,
        }],
        columns=KOLOM_TRANSAKSI,
    )


def _siapkan(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["tanggal"] = pd.to_datetime(d["tanggal"])
    d["nominal"] = pd.to_numeric(d["nominal"])
    d["kunci"] = d["merchant"].astype(str).str.strip().str.lower()
    if "frekuensi" not in d.columns:
        d["frekuensi"] = None
    return d.sort_values("tanggal").reset_index(drop=True)


def data_riwayat(df: pd.DataFrame, merchant: str) -> pd.DataFrame:
    """Riwayat biaya satu merchant, urut tanggal (untuk grafik)."""
    d = _siapkan(df)
    return d[d["kunci"] == merchant.strip().lower()][["tanggal", "nominal", "status_data"]]


# --------------------------------------------------- pembayaran berulang
def _tebak_frekuensi(interval_hari: list[float]):
    """Cocokkan median jarak antar pembayaran dengan frekuensi yang dikenal.

    Mengembalikan (nama_frekuensi | None, proporsi_interval_yang_cocok).
    """
    if not interval_hari:
        return None, 0.0
    median = float(pd.Series(interval_hari).median())
    for nama, hari in FREKUENSI.items():
        tol = TOLERANSI[nama]
        if abs(median - hari) <= tol:
            cocok = sum(abs(i - hari) <= tol for i in interval_hari) / len(interval_hari)
            return nama, cocok
    return None, 0.0


KOLOM_BERULANG = ["kunci", "merchant", "frekuensi", "jumlah_transaksi",
                  "interval_median", "dasar", "keyakinan"]


def identifikasi_pembayaran_berulang(
    df: pd.DataFrame, min_kemunculan: int = 3, ambang_kecocokan: float = 0.7
) -> pd.DataFrame:
    """Tandai merchant yang berpotensi berlangganan.

    Aturan:
    1. Merchant sama muncul >= min_kemunculan kali DAN jarak antar pembayaran
       konsisten dengan mingguan/bulanan/tahunan -> terdeteksi dari pola tanggal.
    2. Jika tidak, tetapi pengguna menyatakan frekuensi saat input manual
       -> dicatat sebagai langganan berdasarkan input pengguna.
    """
    d = _siapkan(df)
    hasil = []
    for kunci, g in d.groupby("kunci", sort=False):
        interval = g["tanggal"].diff().dt.days.dropna().tolist()
        frek, cocok = _tebak_frekuensi(interval)
        deklarasi = g["frekuensi"].dropna()

        if len(g) >= min_kemunculan and frek and cocok >= ambang_kecocokan:
            dasar = "Pola tanggal"
            keyakinan = "Tinggi" if (cocok >= 0.9 and len(g) >= 4) else "Sedang"
        elif len(deklarasi) > 0 and deklarasi.iloc[-1] in FREKUENSI:
            frek = deklarasi.iloc[-1]
            dasar = "Frekuensi dari pengguna"
            keyakinan = "Input pengguna"
        else:
            continue

        hasil.append({
            "kunci": kunci,
            "merchant": g["merchant"].iloc[-1],
            "frekuensi": frek,
            "jumlah_transaksi": len(g),
            "interval_median": float(pd.Series(interval).median()) if interval else None,
            "dasar": dasar,
            "keyakinan": keyakinan,
        })
    return pd.DataFrame(hasil, columns=KOLOM_BERULANG)


# -------------------------------------------------------- perubahan harga
KOLOM_HARGA = ["kunci", "nominal_awal", "nominal_terbaru", "selisih", "persen",
               "status", "jumlah_perubahan", "tanggal_perubahan_terakhir"]


def analisis_perubahan_harga(df: pd.DataFrame, berulang: pd.DataFrame) -> pd.DataFrame:
    """Bandingkan nominal awal vs terbaru untuk tiap langganan terdeteksi."""
    d = _siapkan(df)
    hasil = []
    for kunci in berulang["kunci"]:
        g = d[d["kunci"] == kunci]
        nominal = g["nominal"].tolist()
        tanggal = g["tanggal"].tolist()
        awal, terbaru = nominal[0], nominal[-1]
        idx_ubah = [i for i in range(1, len(nominal)) if nominal[i] != nominal[i - 1]]
        selisih = terbaru - awal

        if len(nominal) < 2:
            status = "BELUM CUKUP DATA"
        elif selisih > 0:
            status = "NAIK"
        elif selisih < 0:
            status = "TURUN"
        else:
            status = "TETAP"

        hasil.append({
            "kunci": kunci,
            "nominal_awal": awal,
            "nominal_terbaru": terbaru,
            "selisih": selisih,
            "persen": (selisih / awal * 100) if awal else 0.0,
            "status": status,
            "jumlah_perubahan": len(idx_ubah),
            "tanggal_perubahan_terakhir": tanggal[idx_ubah[-1]] if idx_ubah else pd.NaT,
        })
    return pd.DataFrame(hasil, columns=KOLOM_HARGA)


def analisis_lengkap(df: pd.DataFrame, min_kemunculan: int = 3) -> pd.DataFrame:
    """Gabungan: langganan terdeteksi + perubahan harga + estimasi pengeluaran."""
    if df is None or df.empty:
        return pd.DataFrame(columns=KOLOM_BERULANG + KOLOM_HARGA[1:] +
                            ["estimasi_bulanan", "selisih_bulanan"])
    berulang = identifikasi_pembayaran_berulang(df, min_kemunculan)
    harga = analisis_perubahan_harga(df, berulang)
    hasil = berulang.merge(harga, on="kunci")
    kali = hasil["frekuensi"].map(KALI_PER_BULAN)
    hasil["estimasi_bulanan"] = hasil["nominal_terbaru"] * kali
    hasil["selisih_bulanan"] = hasil["selisih"] * kali
    return hasil
