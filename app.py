"""Substrack - Hidden Fees Detector (prototipe Streamlit).

Jalankan:  streamlit run app.py
"""
import html
from datetime import date

import pandas as pd
import streamlit as st

import detector as dt
import tampilan as tp

st.set_page_config(page_title="Substrack", page_icon="💸", layout="wide")
st.markdown(tp.CSS, unsafe_allow_html=True)

# ------------------------------------------------------------------ state
if "simulasi" not in st.session_state:
    st.session_state.simulasi = dt.muat_data_simulasi()
if "manual" not in st.session_state:
    st.session_state.manual = dt.kosong()

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Substrack")
    sumber = st.radio("Sumber data", ["Data simulasi + input manual", "Hanya input manual"])
    min_kemunculan = st.slider(
        "Minimal transaksi untuk mendeteksi pola berulang", 2, 6, 3,
        help="Semakin kecil, semakin sensitif tetapi lebih mudah salah tebak.",
    )

    st.divider()
    st.subheader("Tambah langganan manual")
    with st.form("form_manual"):
        merchant = st.text_input("Nama layanan / merchant")
        nominal = st.number_input("Nominal biaya (IDR)", min_value=0, step=1000, value=0)
        tanggal = st.date_input("Tanggal pembayaran", value=date.today())
        frekuensi = st.selectbox("Frekuensi pembayaran", list(dt.FREKUENSI))
        kirim = st.form_submit_button("Tambahkan")

    if kirim:
        galat = dt.validasi_input(merchant, nominal, tanggal, frekuensi)
        if galat:
            for pesan in galat:
                st.error(pesan)
        else:
            baris = dt.buat_baris(merchant, nominal, tanggal, frekuensi)
            st.session_state.manual = dt.gabungkan(st.session_state.manual, baris)
            st.success(f"{merchant.strip()} ditambahkan.")

    if st.button("Hapus semua input manual"):
        st.session_state.manual = dt.kosong()

# ------------------------------------------------------------------- data
if sumber.startswith("Data simulasi"):
    df = dt.gabungkan(st.session_state.simulasi, st.session_state.manual)
else:
    df = st.session_state.manual

# ----------------------------------------------------------------- header
if df.empty:
    status = "BELUM ADA DATA"
else:
    label = " + ".join(sorted(set(df["status_data"])))
    if dt.LABEL_SIMULASI in set(df["status_data"]):
        label += " / BUKAN TRANSAKSI NYATA"
    status = f"{label} / {len(df)} TRANSAKSI"

st.markdown(
    '<div class="sx-kicker">SUBSTRACK / FEE MONITORING / IDR</div>'
    '<div class="sx-title">Subscriptions</div>'
    f'<div class="sx-status">{html.escape(status)}</div>',
    unsafe_allow_html=True,
)

if df.empty:
    st.info("Belum ada data. Tambahkan langganan lewat formulir di sidebar atau aktifkan data simulasi.")
    st.stop()

df["tanggal"] = pd.to_datetime(df["tanggal"])
hasil = dt.analisis_lengkap(df, min_kemunculan)

# ---------------------------------------------------------------- ringkasan
naik = hasil[hasil["status"] == "NAIK"]
tambahan = naik["selisih_bulanan"].sum() if not naik.empty else 0
total_bulan = hasil["estimasi_bulanan"].sum() if not hasil.empty else 0

st.markdown(
    tp.html_stat([
        ("Langganan terdeteksi", str(len(hasil))),
        ("Estimasi / bulan", tp.rp(total_bulan)),
        ("Estimasi / tahun", tp.rp(total_bulan * 12)),
        ("Tambahan / bulan akibat kenaikan", tp.rp(tambahan)),
    ]),
    unsafe_allow_html=True,
)

# ------------------------------------------------------- daftar langganan
if hasil.empty:
    st.info("Belum ada pembayaran berulang yang terdeteksi dari data ini.")
else:
    for r in hasil.to_dict("records"):
        st.markdown(tp.html_baris(r), unsafe_allow_html=True)
        riwayat = dt.data_riwayat(df, r["merchant"])
        with st.expander(tp.label_grafik(riwayat)):
            st.plotly_chart(
                tp.buat_grafik(riwayat), theme=None,
                config={"displayModeBar": False}, key="grafik_" + r["kunci"],
            )
            st.markdown(tp.html_deskripsi(r), unsafe_allow_html=True)
    st.markdown('<div class="sx-end"></div>', unsafe_allow_html=True)

# ---------------------------------------------------- data dan catatan
with st.expander("DATA TRANSAKSI"):
    d = df.sort_values("tanggal", ascending=False)
    kunci_berulang = set(hasil["kunci"]) if not hasil.empty else set()
    berulang = d["merchant"].str.strip().str.lower().isin(kunci_berulang)
    st.dataframe(
        pd.DataFrame({
            "Tanggal": d["tanggal"].dt.strftime("%d-%m-%Y"),
            "Merchant": d["merchant"],
            "Deskripsi": d["deskripsi"],
            "Nominal": d["nominal"].map(dt.format_rupiah),
            "Status data": d["status_data"],
            "Terindikasi berulang": berulang.map({True: "Ya", False: "Tidak"}),
        }),
        hide_index=True,
    )

with st.expander("CATATAN METODE"):
    st.markdown(
        """
**Deteksi pembayaran berulang**
1. Transaksi dikelompokkan berdasarkan nama merchant.
2. Dihitung jarak hari antar pembayaran. Jika konsisten dengan mingguan (±2 hari),
   bulanan (±5 hari), atau tahunan (±15 hari) dan jumlah transaksi memenuhi batas
   minimum, merchant ditandai sebagai pembayaran berulang.
3. Untuk input manual, frekuensi yang dipilih pengguna dipakai langsung.

**Deteksi perubahan harga**: nominal awal dibandingkan nominal terbaru;
selisih positif = NAIK, negatif = TURUN.

**Keterbatasan**: nama merchant harus konsisten, data nyata dari bank belum
diuji, dan langganan dengan sedikit riwayat bisa terlewat. Hasil bersifat
indikasi, bukan kepastian mutlak.
        """
    )
