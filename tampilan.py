"""Komponen tampilan Substrack: CSS, HTML baris langganan, dan grafik.

Meniru gaya dashboard HTML (hitam-putih, font Sora + JetBrains Mono).
Tidak mengimpor Streamlit, jadi bisa diuji terpisah.
"""
from __future__ import annotations

import html

import plotly.graph_objects as go

import detector as dt

# Catatan: tidak boleh ada baris kosong di dalam CSS ini (Markdown akan memotong blok HTML).
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400&family=Sora:wght@200;300;400&display=swap');
:root{--dim:rgba(255,255,255,.62);--dimmer:rgba(255,255,255,.42);--line:rgba(255,255,255,.14);--mono:'JetBrains Mono',ui-monospace,Menlo,Consolas,monospace;--disp:'Sora','Helvetica Neue',Arial,sans-serif}
.stApp{background:#000;color:#fff;font-family:var(--disp)}
[data-testid="stHeader"]{background:transparent}
#MainMenu,footer{visibility:hidden}
.block-container{max-width:1100px;padding:2.5rem 2rem 6rem}
[data-testid="stSidebar"]{background:#050505;border-right:1px solid var(--line)}
.sx-kicker{font-family:var(--mono);font-size:10px;letter-spacing:.16em;color:var(--dimmer);text-transform:uppercase}
.sx-title{margin:12px 0 0;padding-bottom:30px;border-bottom:1px solid var(--line);font-weight:200;font-size:clamp(44px,6vw,80px);line-height:1;letter-spacing:.02em}
.sx-status{padding:20px 0;border-bottom:1px solid var(--line);font-family:var(--mono);font-size:10px;letter-spacing:.12em;color:var(--dimmer);text-transform:uppercase}
.sx-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0 30px;border-bottom:1px solid var(--line);margin-bottom:35px}
.sx-stat{padding:24px 0}
.sx-stat span{display:block;font-family:var(--mono);font-size:9px;letter-spacing:.14em;color:var(--dimmer);text-transform:uppercase}
.sx-stat b{display:block;margin-top:10px;font-family:var(--mono);font-weight:400;font-size:clamp(15px,1.4vw,20px)}
.sx-row{display:grid;grid-template-columns:minmax(160px,1fr) minmax(100px,auto) auto;gap:10px 30px;align-items:center;padding:26px 0 6px;border-top:1px solid var(--line)}
.sx-name{font-weight:300;font-size:clamp(17px,1.4vw,22px)}
.sx-meta{font-family:var(--mono);font-size:9px;letter-spacing:.12em;color:var(--dimmer);text-transform:uppercase}
.sx-price{font-family:var(--mono);font-size:clamp(11px,.9vw,14px);white-space:nowrap}
.sx-sub{grid-column:1/-1;font-family:var(--mono);font-size:9px;letter-spacing:.08em;color:var(--dim)}
.sx-desc{margin-top:6px;font-family:var(--mono);font-size:10px;line-height:1.7;color:var(--dim)}
.sx-end{border-top:1px solid var(--line);margin-bottom:40px}
[data-testid="stExpander"]{border:0;background:transparent}
[data-testid="stExpander"] details{border:0 !important;background:transparent}
[data-testid="stExpander"] summary{padding:6px 0}
[data-testid="stExpander"] summary p{font-family:var(--mono);font-size:10px;letter-spacing:.15em;text-transform:uppercase;color:var(--dimmer)}
@media (max-width:720px){.sx-row{grid-template-columns:1fr auto}.sx-meta{display:none}}
</style>"""


def rp(nilai: float) -> str:
    """Rupiah gaya dashboard HTML: Rp186.000."""
    return dt.format_rupiah(nilai).replace("Rp ", "Rp")


def selisih_rp(nilai: float) -> str:
    return dt.format_selisih(nilai).replace("Rp ", "Rp")


def teks_perubahan(r: dict) -> str:
    if r["status"] == "NAIK":
        return f"▲ NAIK {selisih_rp(r['selisih'])} ({r['persen']:+.1f}%)"
    if r["status"] == "TURUN":
        return f"▼ TURUN {selisih_rp(r['selisih'])} ({r['persen']:+.1f}%)"
    if r["status"] == "TETAP":
        return "— TETAP"
    return "BELUM CUKUP DATA"


def html_stat(item: list[tuple[str, str]]) -> str:
    isi = "".join(
        f'<div class="sx-stat"><span>{html.escape(label)}</span><b>{html.escape(nilai)}</b></div>'
        for label, nilai in item
    )
    return f'<div class="sx-stats">{isi}</div>'


def html_baris(r: dict) -> str:
    """Satu baris langganan (satu baris teks, tanpa baris kosong)."""
    nama = html.escape(str(r["merchant"]))
    meta = html.escape(f"{r['frekuensi']} · {r['keyakinan']}")
    return (
        '<div class="sx-row">'
        f'<div class="sx-name">{nama}</div>'
        f'<div class="sx-meta">{meta}</div>'
        f'<div class="sx-price">{rp(r["nominal_terbaru"])}</div>'
        f'<div class="sx-sub">CURRENT FEE / {rp(r["nominal_terbaru"])} &nbsp;·&nbsp; {teks_perubahan(r)}</div>'
        "</div>"
    )


def html_deskripsi(r: dict) -> str:
    nama = html.escape(str(r["merchant"]))
    if r["status"] == "NAIK":
        kata = f"naik {rp(abs(r['selisih']))}"
    elif r["status"] == "TURUN":
        kata = f"turun {rp(abs(r['selisih']))}"
    elif r["status"] == "TETAP":
        kata = "tetap pada biaya yang sama"
    else:
        kata = "belum punya cukup riwayat untuk dibandingkan"
    teks = (
        f"{nama} {kata}: {rp(r['nominal_awal'])} menjadi {rp(r['nominal_terbaru'])}, "
        f"dengan {r['jumlah_perubahan']} kali perubahan harga. "
        "Hasil deteksi bersifat indikasi, bukan kepastian mutlak."
    )
    return f'<div class="sx-desc">{teks}</div>'


def label_grafik(riwayat) -> str:
    awal, akhir = riwayat["tanggal"].min(), riwayat["tanggal"].max()
    return f"FEE HISTORY / {awal:%b} — {akhir:%b}".upper()


def buat_grafik(riwayat) -> go.Figure:
    """Garis putih dengan titik, latar hitam, seperti grafik di dashboard HTML."""
    x = list(riwayat["tanggal"])
    y = [float(v) for v in riwayat["nominal"]]
    bawah, atas = min(y), max(y)
    rentang = [bawah * 0.8, atas * 1.1] if atas > bawah else [0, atas * 1.2]

    fig = go.Figure(go.Scatter(
        x=x, y=y, mode="lines+markers",
        line=dict(color="#ffffff", width=2),
        marker=dict(color="#ffffff", size=8),
        hovertemplate="%{x|%d %b %Y}<br>Rp%{y:,.0f}<extra></extra>",
    ))
    fig.update_layout(
        height=260, margin=dict(l=10, r=10, t=10, b=10), showlegend=False,
        paper_bgcolor="#000000", plot_bgcolor="#000000",
        font=dict(family="JetBrains Mono, monospace", size=10, color="rgba(255,255,255,0.6)"),
        hoverlabel=dict(bgcolor="#111111", font_color="#ffffff"),
    )
    sumbu_x = dict(showgrid=False, zeroline=False, linecolor="rgba(255,255,255,0.26)")
    if len(x) <= 12:
        sumbu_x.update(tickvals=x, ticktext=[d.strftime("%b").upper() for d in x])
    fig.update_xaxes(**sumbu_x)
    fig.update_yaxes(
        showgrid=True, gridcolor="rgba(255,255,255,0.07)", zeroline=False,
        linecolor="rgba(255,255,255,0.26)", tickprefix="Rp", separatethousands=True,
        range=rentang, automargin=True,
    )
    return fig
