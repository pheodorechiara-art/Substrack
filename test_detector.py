"""Uji fungsi dasar Substrack (sesuai tabel Aktivitas 6).

Jalankan:  python test_detector.py
"""
import sys

import detector as dt

DF = dt.muat_data_simulasi()
HASIL = dt.analisis_lengkap(DF)


def baris(nama):
    return HASIL[HASIL["kunci"] == nama.lower()].iloc[0]


def tes_1_input_langganan():
    assert dt.validasi_input("Disney+", 79000, "2026-11-01", "Bulanan") == []
    b = dt.buat_baris("Disney+", 79000, "2026-11-01", "Bulanan")
    assert len(b) == 1 and b.iloc[0]["status_data"] == dt.LABEL_MANUAL
    gabungan = dt.analisis_lengkap(dt.gabungkan(DF, b))
    assert "disney+" in set(gabungan["kunci"])  # tersimpan & terdeteksi dari input pengguna


def tes_2_format_rupiah():
    assert dt.format_rupiah(186000) == "Rp 186.000"
    assert dt.format_selisih(36000) == "+Rp 36.000"
    assert dt.format_selisih(-10000) == "-Rp 10.000"


def tes_3_pembayaran_berulang():
    harapan = {"netflix", "spotify", "cloud storage", "fitness app", "productivity suite"}
    assert set(HASIL["kunci"]) == harapan
    assert "warung makan sederhana" not in set(HASIL["kunci"])  # bukan pola tetap
    assert baris("Netflix")["frekuensi"] == "Bulanan"


def tes_4_kenaikan_harga():
    r = baris("Netflix")
    assert r["status"] == "NAIK" and r["selisih"] == 36000


def tes_5_penurunan_harga():
    r = baris("Cloud Storage")
    assert r["status"] == "TURUN" and r["selisih"] == -10000


def tes_6_grafik_riwayat():
    riwayat = dt.data_riwayat(DF, "Netflix")
    assert len(riwayat) == 6
    assert riwayat["tanggal"].is_monotonic_increasing
    assert riwayat["nominal"].iloc[0] == 150000 and riwayat["nominal"].iloc[-1] == 186000


def tes_7_data_kosong_atau_tidak_lengkap():
    assert len(dt.validasi_input("", 0, None, "Bulanan")) == 3
    assert len(dt.validasi_input("Netflix", 0, "2026-11-01", "Bulanan")) == 1
    assert len(dt.validasi_input("  ", 50000, "2026-11-01", "Bulanan")) == 1


def tes_8_penandaan_data_simulasi():
    assert (DF["status_data"] == dt.LABEL_SIMULASI).all()


TES = [
    ("1. Input data langganan", tes_1_input_langganan),
    ("2. Format nominal rupiah", tes_2_format_rupiah),
    ("3. Identifikasi pembayaran berulang", tes_3_pembayaran_berulang),
    ("4. Deteksi kenaikan harga", tes_4_kenaikan_harga),
    ("5. Deteksi penurunan harga", tes_5_penurunan_harga),
    ("6. Data untuk grafik riwayat biaya", tes_6_grafik_riwayat),
    ("7. Data kosong / tidak lengkap", tes_7_data_kosong_atau_tidak_lengkap),
    ("8. Penandaan data simulasi", tes_8_penandaan_data_simulasi),
]

if __name__ == "__main__":
    gagal = 0
    for nama, fungsi in TES:
        try:
            fungsi()
            print(f"LULUS  {nama}")
        except AssertionError as e:
            gagal += 1
            print(f"GAGAL  {nama} {e}")
    print(f"\n{len(TES) - gagal}/{len(TES)} pengujian lulus")
    sys.exit(1 if gagal else 0)
