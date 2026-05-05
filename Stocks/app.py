import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import yfinance as yf
import numpy as np
from modules import fundamental, health, technical, synthesis, swing_trade

st.set_page_config(page_title="Ahli Saham AI", layout="wide", page_icon="📈")

# ── Fetch & auto-fill ──────────────────────────────────────────────────────────
def fetch_stock_data(ticker_code: str) -> dict:
    """Ambil data saham dari Yahoo Finance (IDX = ticker + .JK)"""
    symbol = ticker_code.upper().strip()
    if not symbol.endswith(".JK"):
        symbol += ".JK"
    try:
        stk  = yf.Ticker(symbol)
        info = stk.info
        hist = stk.history(period="1y")

        def safe(key, default=0.0):
            v = info.get(key)
            return float(v) if v is not None else default

        price      = safe("currentPrice") or safe("regularMarketPrice", 0.0)
        shares_out = safe("sharesOutstanding", 0.0) / 1e9   # → miliar lembar
        pe_ratio   = safe("trailingPE", 0.0)
        pbv_ratio  = safe("priceToBook", 0.0)
        eps        = safe("trailingEps", 0.0)
        bvps       = safe("bookValue", 0.0)
        total_assets = safe("totalAssets", 0.0) / 1e9
        total_liab   = safe("totalDebt",   0.0) / 1e9
        ebitda       = safe("ebitda",      0.0) / 1e9
        # FIX: key yang benar adalah 'retainedEarnings', bukan 'retainedEarningsValue'
        ret_earnings = safe("retainedEarnings", 0.0) / 1e9

        # FIX: Ambil FCF dengan fallback berlapis
        # 1) Coba dari info dulu
        fcf_raw = info.get("freeCashflow")
        fcf = float(fcf_raw) / 1e9 if fcf_raw is not None else 0.0

        # 2) Fallback: hitung manual dari cashflow statement
        if fcf == 0.0:
            try:
                cf = stk.cashflow  # DataFrame; kolom = tanggal, index = item
                if cf is not None and not cf.empty:
                    # Cari Operating Cash Flow
                    ocf_keys = ["Operating Cash Flow", "Total Cash From Operating Activities",
                                "Cash Flow From Continuing Operating Activities"]
                    cfo = 0.0
                    for k in ocf_keys:
                        if k in cf.index:
                            val = cf.loc[k].iloc[0]
                            if val is not None and not np.isnan(val):
                                cfo = float(val)
                                break

                    # Cari Capital Expenditure
                    capex_keys = ["Capital Expenditure", "Capital Expenditures",
                                  "Purchase Of Plant And Equipment"]
                    capex = 0.0
                    for k in capex_keys:
                        if k in cf.index:
                            val = cf.loc[k].iloc[0]
                            if val is not None and not np.isnan(val):
                                capex = float(val)
                                break

                    # FCF = CFO - |CapEx|
                    if cfo != 0.0:
                        fcf = (cfo - abs(capex)) / 1e9  # → miliar Rp
            except Exception:
                pass  # Biarkan FCF = 0.0 jika semua fallback gagal

        # Technical dari data historis
        if not hist.empty:
            close = hist["Close"]
            ma20  = float(close.rolling(20).mean().iloc[-1])
            ma50  = float(close.rolling(50).mean().iloc[-1])
            ma200 = float(close.rolling(min(200, len(close))).mean().iloc[-1])
            delta = close.diff()
            gain  = delta.clip(lower=0).rolling(14).mean()
            loss  = (-delta.clip(upper=0)).rolling(14).mean()
            rs    = gain / loss
            rsi   = float((100 - 100 / (1 + rs)).iloc[-1])
            support    = float(close.tail(60).min())
            resistance = float(close.tail(60).max())
            # Working capital: current assets - current liabilities
            working_cap = safe("totalCurrentAssets", 0.0) / 1e9 - safe("totalCurrentLiabilities", 0.0) / 1e9
        else:
            ma20 = ma50 = ma200 = price
            rsi  = 50.0
            support = resistance = price
            working_cap = 0.0

        return dict(
            success=True,
            price=price, shares_out=shares_out,
            pe_ratio=pe_ratio, pbv_ratio=pbv_ratio,
            eps=eps, bvps=bvps, fcf=fcf,
            total_assets=total_assets, total_liab=total_liab,
            ebit=ebitda, ret_earnings=ret_earnings,
            working_cap=working_cap,
            ma20=ma20, ma50=ma50, ma200=ma200,
            rsi=rsi, support=support, resistance=resistance,
        )
    except Exception as e:
        return dict(success=False, error=str(e))


def _init_state(key, default):
    if key not in st.session_state:
        st.session_state[key] = default


def init_single_defaults():
    defaults = dict(
        s_price=10000.0, s_shares=100.0, s_fcf=50000.0,
        s_g15=10.0, s_g610=5.0, s_tg=2.5, s_dr=10.0,
        s_eps=500.0, s_bvps=3000.0, s_pe=20.0, s_ipe=15.0,
        s_pbv=3.3, s_ipbv=2.0, s_ta=100000.0, s_tl=40000.0,
        s_wc=20000.0, s_re=50000.0, s_ebit=15000.0,
        s_ma20=9800.0, s_ma50=9500.0, s_ma200=8800.0,
        s_rsi=55.0, s_sup=9500.0, s_res=10500.0,
    )
    for k, v in defaults.items():
        _init_state(k, v)

# ── Gauge helper ───────────────────────────────────────────────────────────────
def create_gauge_chart(value, title, min_val, max_val, invert_colors=False):
    r = max_val - min_val
    if invert_colors:
        steps = [
            {'range': [min_val, min_val+r*0.33], 'color': "lightgreen"},
            {'range': [min_val+r*0.33, min_val+r*0.66], 'color': "yellow"},
            {'range': [min_val+r*0.66, max_val], 'color': "salmon"},
        ]
    else:
        steps = [
            {'range': [min_val, min_val+r*0.33], 'color': "salmon"},
            {'range': [min_val+r*0.33, min_val+r*0.66], 'color': "yellow"},
            {'range': [min_val+r*0.66, max_val], 'color': "lightgreen"},
        ]
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=value, title={'text': title},
        gauge={'axis': {'range': [min_val, max_val]}, 'bar': {'color': "darkblue"}, 'steps': steps}
    ))
    fig.update_layout(height=250, margin=dict(l=20, r=20, t=50, b=20))
    return fig

# ── Halaman Analisis Tunggal ───────────────────────────────────────────────────
def single_stock_analysis():
    init_single_defaults()

    st.header("Analisis Saham Tunggal")
    st.write("Masukkan parameter dari Stockbit untuk mendapatkan analisis mendalam.")

    # ── Ticker + Fetch Row ────────────────────────────────────────────────────
    fc1, fc2, fc3 = st.columns([2, 1, 5])
    with fc1:
        ticker = st.text_input("Kode Saham", "BBCA",
                               help="Masukkan kode ticker saham IDX, contoh: BBCA, ASII, TLKM")
    with fc2:
        st.markdown("<br>", unsafe_allow_html=True)
        fetch_btn = st.button("🔄 Fetch Data", use_container_width=True,
                              help="Ambil data otomatis dari Yahoo Finance")
    with fc3:
        fetch_placeholder = st.empty()

    if fetch_btn:
        with st.spinner(f"Mengambil data {ticker.upper()}..."):
            data = fetch_stock_data(ticker)
        if data["success"]:
            # Update session_state → semua input ikut berubah
            st.session_state.s_price  = max(1.0,  data["price"])
            st.session_state.s_shares = max(0.1,  data["shares_out"])
            st.session_state.s_fcf    = data["fcf"]
            st.session_state.s_eps    = data["eps"]
            st.session_state.s_bvps   = data["bvps"]
            st.session_state.s_pe     = max(0.0,  data["pe_ratio"])
            st.session_state.s_pbv    = max(0.0,  data["pbv_ratio"])
            st.session_state.s_ta     = max(1.0,  data["total_assets"])
            st.session_state.s_tl     = max(1.0,  data["total_liab"])
            st.session_state.s_wc     = data["working_cap"]
            st.session_state.s_re     = data["ret_earnings"]
            st.session_state.s_ebit   = data["ebit"]
            st.session_state.s_ma20   = data["ma20"]
            st.session_state.s_ma50   = data["ma50"]
            st.session_state.s_ma200  = data["ma200"]
            st.session_state.s_rsi    = min(100.0, max(0.0, data["rsi"]))
            st.session_state.s_sup    = data["support"]
            st.session_state.s_res    = data["resistance"]
            # Peringatan jika data krusial masih 0 (Yahoo Finance tidak tersedia)
            missing = []
            if data["fcf"] == 0.0:  missing.append("FCF")
            if data["eps"] == 0.0:  missing.append("EPS")
            if data["bvps"] == 0.0: missing.append("BVPS")
            if missing:
                fetch_placeholder.warning(
                    f"✅ Data **{ticker.upper()}** berhasil diambil, namun beberapa nilai tidak tersedia "
                    f"di Yahoo Finance: **{', '.join(missing)}**. "
                    "Silakan isi manual dari Stockbit/laporan keuangan. "
                    "DCF hanya akurat jika FCF diisi dengan benar."
                )
            else:
                fetch_placeholder.success(f"✅ Data **{ticker.upper()}** berhasil diambil! Periksa & sesuaikan nilai jika perlu.")
        else:
            fetch_placeholder.error(f"❌ Gagal fetch data: {data.get('error','Unknown error')}. Pastikan kode emiten benar.")

    st.markdown("---")
    col1, col2, col3 = st.columns(3)

    # ── Col 1: Fundamental ────────────────────────────────────────────────────
    with col1:
        st.subheader("📊 Fundamental & Valuasi")
        current_price = st.number_input("Harga Saat Ini (Rp)", min_value=1.0, step=100.0,
                                        key="s_price", help="Harga saham penutupan terakhir.")
        shares_out    = st.number_input("Jumlah Saham Beredar (Miliar Lembar)", min_value=0.1,
                                        key="s_shares", help="Total lembar saham beredar dalam miliar.")

        st.markdown("---")
        st.markdown("**Input DCF (Discounted Cash Flow)**")
        fcf        = st.number_input("Free Cash Flow (FCF) TTM (Miliar Rp)", key="s_fcf",
                                     help="Arus kas bebas trailing 12 bulan terakhir.")
        growth_1_5 = st.number_input("Est. Pertumbuhan (Tahun 1-5) %", key="s_g15")
        growth_6_10= st.number_input("Est. Pertumbuhan (Tahun 6-10) %", key="s_g610")
        term_growth= st.number_input("Terminal Growth Rate %", key="s_tg",
                                     help="Pertumbuhan jangka panjang (biasanya setara inflasi).")
        discount_rate = st.number_input("Discount Rate (WACC) %", key="s_dr")

        st.markdown("---")
        st.markdown("**Input Komparatif & Graham**")
        eps        = st.number_input("EPS (Earning Per Share) Annualized", key="s_eps")
        bvps       = st.number_input("BVPS (Book Value Per Share)", key="s_bvps")
        pe_ratio   = st.number_input("PE Ratio", key="s_pe")
        industry_pe= st.number_input("Rata-rata PE Industri", key="s_ipe")
        pbv_ratio  = st.number_input("PBV Ratio", key="s_pbv")
        industry_pbv = st.number_input("Rata-rata PBV Industri", key="s_ipbv")

    # ── Col 2: Kesehatan ──────────────────────────────────────────────────────
    with col2:
        st.subheader("🏥 Kesehatan Keuangan")
        st.markdown("**Input Altman Z-Score**")
        total_assets = st.number_input("Total Aset (Miliar Rp)", min_value=1.0, key="s_ta")
        total_liab   = st.number_input("Total Liabilitas (Miliar Rp)", min_value=1.0, key="s_tl")
        working_cap  = st.number_input("Modal Kerja / Working Capital (Miliar Rp)", key="s_wc")
        ret_earnings = st.number_input("Saldo Laba / Retained Earnings (Miliar Rp)", key="s_re")
        ebit         = st.number_input("EBIT (Miliar Rp)", key="s_ebit")
        market_cap   = current_price * shares_out
        st.info(f"Market Cap Terhitung: {market_cap:,.0f} Miliar Rp")

        st.markdown("---")
        st.markdown("**Input Piotroski F-Score (Ceklis Jika Ya)**")
        st.write("Centang jika kondisi terpenuhi di laporan keuangan terakhir:")
        roa_pos    = st.checkbox("ROA Positif?", value=True)
        cfo_pos    = st.checkbox("CFO Positif?", value=True)
        roa_up     = st.checkbox("ROA Meningkat?", value=True)
        cfo_gt_roa = st.checkbox("CFO > Net Income?", value=True)
        debt_down  = st.checkbox("Utang Jangka Panjang Turun?", value=True)
        cr_up      = st.checkbox("Current Ratio Meningkat?", value=True)
        no_dilution= st.checkbox("Tidak Ada Dilusi Saham?", value=True)
        margin_up  = st.checkbox("Gross Margin Meningkat?", value=True)
        turnover_up= st.checkbox("Asset Turnover Meningkat?", value=True)

    # ── Col 3: Teknikal ───────────────────────────────────────────────────────
    with col3:
        st.subheader("📈 Analisis Teknikal")
        ma20  = st.number_input("Moving Average 20 (MA20)",  key="s_ma20")
        ma50  = st.number_input("Moving Average 50 (MA50)",  key="s_ma50")
        ma200 = st.number_input("Moving Average 200 (MA200)", key="s_ma200")

        st.markdown("---")
        rsi = st.number_input("RSI (14)", min_value=0.0, max_value=100.0, key="s_rsi",
                              help="<30 Oversold, >70 Overbought.")
        macd_cross = st.selectbox(
            "MACD Signal Cross",
            options=[1, 0, -1],
            format_func=lambda x: "Bullish Crossover (1)" if x==1 else ("Bearish Crossover (-1)" if x==-1 else "Tidak Ada Cross (0)"),
            index=0
        )
        st.markdown("---")
        support    = st.number_input("Support Terdekat",    key="s_sup")
        resistance = st.number_input("Resistance Terdekat", key="s_res")

    # ── Tombol Analisis ───────────────────────────────────────────────────────
    if st.button("🚀 Analisis Sekarang", use_container_width=True):
        with st.spinner("Menghitung parameter..."):
            dcf_value = fundamental.calculate_dcf(fcf, growth_1_5, growth_6_10, term_growth, discount_rate, shares_out)
            graham_val= fundamental.calculate_graham_number(eps, bvps)
            mos       = fundamental.calculate_margin_of_safety(current_price, dcf_value)

            z_score, z_status = health.calculate_altman_z_score(
                working_cap, ret_earnings, ebit, market_cap, total_assets, total_liab)

            f_score_inputs = [roa_pos, cfo_pos, roa_up, cfo_gt_roa, debt_down, cr_up, no_dilution, margin_up, turnover_up]
            f_score = sum(1 for x in f_score_inputs if x)
            if f_score >= 7: f_status = "Sangat Sehat"
            elif f_score >= 4: f_status = "Cukup Sehat"
            else: f_status = "Tidak Sehat / Berisiko"

            trend = technical.analyze_trend(current_price, ma20, ma50, ma200)
            momentum_overall, rsi_stat, macd_stat = technical.analyze_momentum(rsi, macd_cross)

            final_res = synthesis.synthesize_analysis(
                mos, f_score, z_status, trend, momentum_overall,
                current_price, dcf_value, support, resistance)

        st.markdown("---")
        st.header(f"Hasil Analisis: {ticker.upper()}")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Status Valuasi",  final_res['valuation_status'])
        m2.metric("Tingkat Risiko",  final_res['risk_level'])
        m3.metric("Rekomendasi",     final_res['recommendation'])
        m4.metric("Harga Saat Ini",  f"Rp {current_price:,.0f}")

        st.success(
            f"**Strategi Trading/Investasi:**\n"
            f"- 🎯 Harga Beli Ideal: **Rp {final_res['ideal_buy_price']:,.0f}**\n"
            f"- 🎯 Harga Jual / Target: **Rp {final_res['ideal_sell_price']:,.0f}**"
        )

        st.markdown("### Detail Metrik")
        tab1, tab2, tab3 = st.tabs(["Valuasi Fundamental", "Kesehatan Finansial", "Indikator Teknikal"])

        with tab1:
            c1, c2 = st.columns(2)
            with c1:
                if dcf_value <= 0:
                    st.warning(
                        "⚠️ **Nilai Intrinsik DCF = 0 atau tidak valid.** "
                        "Ini terjadi karena FCF = 0 (data tidak tersedia dari Yahoo Finance). "
                        "Silakan isi nilai FCF secara manual dari Stockbit atau laporan keuangan emiten."
                    )
                    st.write(f"- **Nilai Intrinsik (DCF):** Tidak dapat dihitung (FCF = 0)")
                    st.write(f"- **Margin of Safety:** N/A")
                else:
                    st.write(f"- **Nilai Intrinsik (DCF):** Rp {dcf_value:,.2f}")
                    st.write(f"- **Margin of Safety:** {mos:,.2f}%")
                st.write(f"- **Graham Number:** Rp {graham_val:,.2f}")
                st.write(f"- **Valuasi Relatif (PE):** {pe_ratio} vs Industri {industry_pe}")
                st.write(f"- **Valuasi Relatif (PBV):** {pbv_ratio} vs Industri {industry_pbv}")
            with c2:
                disp_mos = max(-100, min(100, mos))
                st.plotly_chart(create_gauge_chart(disp_mos, "Margin of Safety (%)", -50, 100), use_container_width=True)

        with tab2:
            c1, c2 = st.columns(2)
            with c1:
                st.write(f"- **Piotroski F-Score:** {f_score} / 9 ({f_status})")
                st.plotly_chart(create_gauge_chart(f_score, "F-Score", 0, 9), use_container_width=True)
            with c2:
                st.write(f"- **Altman Z-Score:** {z_score:,.2f} ({z_status})")
                st.plotly_chart(create_gauge_chart(z_score, "Z-Score (Z'')", 0, 5), use_container_width=True)

        with tab3:
            st.write(f"- **Tren Saat Ini:** {trend}")
            st.write(f"- **Momentum Keseluruhan:** {momentum_overall}")
            st.write(f"- **RSI (14):** {rsi} ({rsi_stat})")
            st.write(f"- **MACD:** {macd_stat}")
            st.write(f"- **Support:** Rp {support:,.0f} | **Resistance:** Rp {resistance:,.0f}")


# ── Halaman Perbandingan ───────────────────────────────────────────────────────
def comparison_analysis():
    st.header("Perbandingan Saham (Stock Comparison)")
    st.write("Bandingkan dua saham berdampingan secara cepat berdasarkan input manual.")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Saham A")
        ticker_a = st.text_input("Kode Saham A", "BBCA", key="t_a")
        price_a  = st.number_input("Harga A",   value=10000.0, key="p_a")
        eps_a    = st.number_input("EPS A",      value=500.0,   key="eps_a")
        pe_a     = st.number_input("PE A",       value=20.0,    key="pe_a")
        pbv_a    = st.number_input("PBV A",      value=3.3,     key="pbv_a")
        fscore_a = st.slider("Estimasi Piotroski F-Score A (0-9)", 0, 9, 8, key="fs_a")

    with col2:
        st.subheader("Saham B")
        ticker_b = st.text_input("Kode Saham B", "BBRI", key="t_b")
        price_b  = st.number_input("Harga B",   value=5000.0,  key="p_b")
        eps_b    = st.number_input("EPS B",      value=400.0,   key="eps_b")
        pe_b     = st.number_input("PE B",       value=12.5,    key="pe_b")
        pbv_b    = st.number_input("PBV B",      value=2.5,     key="pbv_b")
        fscore_b = st.slider("Estimasi Piotroski F-Score B (0-9)", 0, 9, 7, key="fs_b")

    if st.button("⚖️ Bandingkan", use_container_width=True):
        st.markdown("---")
        st.subheader("Tabel Perbandingan")
        data = {
            "Metrik": ["Harga", "EPS", "PE Ratio", "PBV Ratio", "Piotroski F-Score"],
            ticker_a: [price_a, eps_a, pe_a, pbv_a, fscore_a],
            ticker_b: [price_b, eps_b, pe_b, pbv_b, fscore_b],
        }
        st.dataframe(pd.DataFrame(data), use_container_width=True)

        st.subheader("Kesimpulan Cepat")
        if pe_a < pe_b and fscore_a >= fscore_b:
            st.success(f"**{ticker_a}** tampak lebih menarik secara valuasi (PE lebih rendah) dan kesehatan finansial setara atau lebih baik.")
        elif pe_b < pe_a and fscore_b >= fscore_a:
            st.success(f"**{ticker_b}** tampak lebih menarik secara valuasi (PE lebih rendah) dan kesehatan finansial setara atau lebih baik.")
        else:
            st.info("Keduanya memiliki keunggulan masing-masing. Pertimbangkan metrik pertumbuhan dan analisis teknikal lebih lanjut.")


# ── Halaman Swing Trade ───────────────────────────────────────────────────────
def swing_trade_analysis():
    st.header("🏹 Analisis Swing Trade Mendalam")
    st.write("Analisis teknikal mendalam untuk swing trading: timing entry pagi/sore, scoring, risk management, dan konfluensi multi-timeframe.")

    # ── Fetch Data ────────────────────────────────────────────────────────────
    fc1, fc2, fc3 = st.columns([2, 1, 5])
    with fc1:
        sw_ticker = st.text_input("Kode Saham", "BBCA", key="sw_ticker")
    with fc2:
        st.markdown("<br>", unsafe_allow_html=True)
        sw_fetch = st.button("🔄 Fetch", key="sw_fetch_btn", use_container_width=True)
    with fc3:
        sw_placeholder = st.empty()

    # ── Init session state ────────────────────────────────────────────────────
    for k, v in [
        ("sw_price", 10000.0), ("sw_ma20", 9800.0), ("sw_ma50", 9500.0), ("sw_ma200", 8800.0),
        ("sw_rsi", 45.0), ("sw_sup", 9500.0), ("sw_res", 10500.0),
        ("sw_open", 9950.0), ("sw_high", 10100.0), ("sw_low", 9900.0),
        ("sw_prev_open", 9800.0), ("sw_prev_close", 9750.0),
        ("sw_vol", 15.0), ("sw_avg_vol", 10.0),
        ("sw_weekly_rsi", 55.0), ("sw_capital", 10000000.0), ("sw_risk_pct", 2.0),
    ]:
        if k not in st.session_state:
            st.session_state[k] = v

    if sw_fetch:
        with st.spinner(f"Mengambil data {sw_ticker.upper()}..."):
            data = fetch_stock_data(sw_ticker)
        if data["success"]:
            st.session_state.sw_price   = max(1.0, data["price"])
            st.session_state.sw_ma20    = data["ma20"]
            st.session_state.sw_ma50    = data["ma50"]
            st.session_state.sw_ma200   = data["ma200"]
            st.session_state.sw_rsi     = min(100.0, max(0.0, data["rsi"]))
            st.session_state.sw_sup     = data["support"]
            st.session_state.sw_res     = data["resistance"]
            sw_placeholder.success(f"✅ Data **{sw_ticker.upper()}** berhasil diambil!")
        else:
            sw_placeholder.error(f"❌ Gagal: {data.get('error','Unknown')}")

    st.markdown("---")

    # ── Input Panel ───────────────────────────────────────────────────────────
    col1, col2, col3 = st.columns(3)

    with col1:
        st.subheader("📊 Data Harga & Indikator")
        sw_price      = st.number_input("Harga Penutupan (Rp)", min_value=1.0, step=50.0, key="sw_price")
        sw_open       = st.number_input("Harga Open Hari Ini",  min_value=1.0, step=50.0, key="sw_open")
        sw_high       = st.number_input("Harga High Hari Ini",  min_value=1.0, step=50.0, key="sw_high")
        sw_low        = st.number_input("Harga Low Hari Ini",   min_value=1.0, step=50.0, key="sw_low")
        sw_prev_open  = st.number_input("Open Hari Kemarin",    min_value=1.0, step=50.0, key="sw_prev_open")
        sw_prev_close = st.number_input("Close Hari Kemarin",   min_value=1.0, step=50.0, key="sw_prev_close")

    with col2:
        st.subheader("📈 Moving Average & Oscillator")
        sw_ma20  = st.number_input("MA 20",  key="sw_ma20")
        sw_ma50  = st.number_input("MA 50",  key="sw_ma50")
        sw_ma200 = st.number_input("MA 200", key="sw_ma200")
        sw_rsi   = st.number_input("RSI (14)", min_value=0.0, max_value=100.0, key="sw_rsi")
        sw_macd  = st.selectbox("MACD Cross", [1, 0, -1],
                                format_func=lambda x: "Bullish (1)" if x==1 else ("Bearish (-1)" if x==-1 else "Netral (0)"),
                                key="sw_macd")
        sw_weekly_rsi = st.number_input("RSI Weekly (estimasi)", 0.0, 100.0, key="sw_weekly_rsi")
        sw_monthly_bull = st.checkbox("Harga di Atas MA200 Monthly?", value=True, key="sw_monthly_bull")

    with col3:
        st.subheader("📦 Volume & Risk Management")
        sw_vol     = st.number_input("Volume Hari Ini (Juta lembar)", min_value=0.0, key="sw_vol")
        sw_avg_vol = st.number_input("Rata-rata Volume 20 Hari (Juta)", min_value=0.1, key="sw_avg_vol")
        sw_sup     = st.number_input("Support Terdekat", min_value=1.0, key="sw_sup")
        sw_res     = st.number_input("Resistance Terdekat", min_value=1.0, key="sw_res")
        st.markdown("---")
        sw_capital  = st.number_input("Modal Trading (Rp)", min_value=100000.0, step=500000.0, key="sw_capital",
                                      help="Total modal yang akan digunakan untuk perhitungan position sizing")
        sw_risk_pct = st.number_input("Risiko Per Trade (%)", min_value=0.5, max_value=10.0,
                                      step=0.5, key="sw_risk_pct",
                                      help="Berapa % modal yang rela hilang dalam satu trade (biasanya 1-3%)")

    # ── Analisis ──────────────────────────────────────────────────────────────
    if st.button("🏹 Analisis Swing Trade Sekarang", use_container_width=True, key="sw_analyze"):
        with st.spinner("Menghitung analisis mendalam..."):

            # Derived values
            vol_ratio = sw_vol / sw_avg_vol if sw_avg_vol > 0 else 1.0
            vol_status, vol_ratio_val = swing_trade.analyze_volume(
                [sw_avg_vol] * 20, sw_vol
            )

            stoch_k = swing_trade.calculate_stochastic(
                [sw_high] * 14, [sw_low] * 14, [sw_price] * 14
            )
            # Use ma20 as bb_mid proxy for simple bb position
            bb_upper, bb_mid, bb_lower = swing_trade.calculate_bollinger_bands(
                [sw_ma20 * (1 + 0.005 * i * (-1 if i % 2 == 0 else 1)) for i in range(20)]
            )
            # Determine BB position from price vs ma20 and estimated bands
            price_range = sw_res - sw_sup if sw_res > sw_sup else sw_price * 0.1
            bb_upper_est = sw_ma20 + price_range * 0.3
            bb_lower_est = sw_ma20 - price_range * 0.3
            if sw_price <= bb_lower_est:
                bb_pos = "lower"
            elif sw_price >= bb_upper_est:
                bb_pos = "upper"
            else:
                bb_pos = "middle"

            candle_name, candle_bias = swing_trade.detect_candlestick_pattern(
                sw_open, sw_high, sw_low, sw_price, sw_prev_open, sw_prev_close
            )

            # VWAP proxy: typical price of today
            vwap_est = (sw_high + sw_low + sw_price) / 3
            price_vs_vwap = "above" if sw_price >= vwap_est else "below"

            atr_est = (sw_high - sw_low)  # single day ATR proxy

            trend = technical.analyze_trend(sw_price, sw_ma20, sw_ma50, sw_ma200)

            # Swing Score
            rrr_prelim = (sw_res - sw_price) / max(sw_price - sw_sup, 1)
            sw_score, sw_label, sw_detail = swing_trade.calculate_swing_score(
                rsi=sw_rsi,
                stoch_k=stoch_k,
                macd_cross=sw_macd,
                bb_position=bb_pos,
                volume_ratio=vol_ratio_val,
                trend=trend,
                candle_bias=candle_bias,
                price_vs_vwap=price_vs_vwap,
                rrr=rrr_prelim,
            )

            # Entry Timing
            timing = swing_trade.get_entry_timing_advice(
                rsi=sw_rsi,
                stoch_k=stoch_k,
                macd_cross=sw_macd,
                bb_position=bb_pos,
                volume_ratio=vol_ratio_val,
                candle_bias=candle_bias,
                swing_score=sw_score,
                trend=trend,
            )

            # Risk Management
            risk = swing_trade.calculate_swing_risk(
                current_price=sw_price,
                support=sw_sup,
                resistance=sw_res,
                atr=atr_est,
                capital=sw_capital,
                risk_pct=sw_risk_pct,
            )

            # Multi-Timeframe
            mtf_signal, mtf_conf, mtf_detail = swing_trade.multi_timeframe_signal(
                daily_trend=trend,
                weekly_rsi=sw_weekly_rsi,
                monthly_above_ma=sw_monthly_bull,
            )

        # ── Hasil ─────────────────────────────────────────────────────────────
        st.markdown("---")
        st.header(f"📋 Hasil Analisis Swing Trade: {sw_ticker.upper()}")

        # Summary metrics
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Swing Score", f"{sw_score}/100")
        m2.metric("Tren Harian", trend)
        m3.metric("RSI", f"{sw_rsi:.1f}")
        m4.metric("Stochastic %K", f"{stoch_k:.1f}")
        m5.metric("Pola Candle", candle_name.split(" ")[0])

        st.info(f"**Setup:** {sw_label}")
        st.success(f"**Konfluensi Multi-Timeframe:** {mtf_signal} (Keyakinan: {mtf_conf})")

        # Detail tabs
        tab1, tab2, tab3, tab4 = st.tabs([
            "🏹 Swing Score", "🕐 Timing Entry", "💰 Risk Management", "🔭 Multi-Timeframe"
        ])

        # ── Tab 1: Swing Score ─────────────────────────────────────────────────
        with tab1:
            col_g, col_d = st.columns([1, 2])
            with col_g:
                fig_sw = go.Figure(go.Indicator(
                    mode="gauge+number",
                    value=sw_score,
                    title={"text": "Swing Trade Score"},
                    gauge={
                        "axis": {"range": [0, 100]},
                        "bar": {"color": "darkblue"},
                        "steps": [
                            {"range": [0, 35],   "color": "#ff4b4b"},
                            {"range": [35, 55],  "color": "#ffa500"},
                            {"range": [55, 75],  "color": "#9acd32"},
                            {"range": [75, 100], "color": "#00c853"},
                        ],
                        "threshold": {"line": {"color": "red", "width": 4}, "thickness": 0.75, "value": 55},
                    }
                ))
                fig_sw.update_layout(height=300, margin=dict(l=20, r=20, t=50, b=20))
                st.plotly_chart(fig_sw, use_container_width=True)
            with col_d:
                st.markdown("### Breakdown Skor per Komponen")
                for comp, desc in sw_detail.items():
                    pts_str = desc.split("→")[-1].strip()
                    pts_val = int(pts_str.replace("+", "")) if pts_str.replace("+", "").isdigit() else 0
                    color = "🟢" if pts_val >= 10 else ("🟡" if pts_val >= 5 else "🔴")
                    st.write(f"{color} **{comp}**: {desc}")
                st.markdown("---")
                st.write(f"**Candlestick Terdeteksi:** {candle_name}")
                st.write(f"**Volume:** {vol_status} (Ratio: {vol_ratio_val:.2f}x)")
                st.write(f"**Bollinger Band Position:** {'Lower Band (Oversold)' if bb_pos=='lower' else ('Upper Band (Overbought)' if bb_pos=='upper' else 'Middle Band')}")
                st.write(f"**VWAP:** Harga {'di atas' if price_vs_vwap=='above' else 'di bawah'} VWAP ({vwap_est:,.0f})")

        # ── Tab 2: Timing Entry ────────────────────────────────────────────────
        with tab2:
            st.markdown(f"### ⏰ Waktu Entry Terbaik: {timing['waktu_terbaik']}")
            st.info(timing['alasan_utama'])

            col_p, col_s = st.columns(2)

            with col_p:
                st.markdown("#### 🌅 Sinyal Entry PAGI (09:00–10:30 WIB)")
                st.markdown(f"**Skor Pagi: {timing['pagi_score']}**")
                for sig in timing['pagi_signals']:
                    st.write(sig)
                st.markdown("**Strategi & Taktik Pagi:**")
                for s in timing['strategi_pagi']:
                    st.write(s)

            with col_s:
                st.markdown("#### 🌆 Sinyal Entry SORE (14:30–15:50 WIB)")
                st.markdown(f"**Skor Sore: {timing['sore_score']}**")
                for sig in timing['sore_signals']:
                    st.write(sig)
                st.markdown("**Strategi & Taktik Sore:**")
                for s in timing['strategi_sore']:
                    st.write(s)

            st.markdown("---")
            st.markdown("#### 💡 Taktik Averaging / Cicil Beli")
            for t in timing['taktik_averaging']:
                st.write(t)

            st.markdown("---")
            st.markdown("#### 📅 Panduan Sesi Trading IDX")
            sesi_df = pd.DataFrame({
                "Sesi": ["Pre-Opening", "Sesi 1 Pagi", "Istirahat", "Sesi 2 Sore", "Post-Market"],
                "Waktu WIB": ["08:45–09:00", "09:00–12:00", "12:00–13:30", "13:30–15:49", "15:50–16:00"],
                "Karakteristik": [
                    "Antrian beli/jual masuk — lihat imbalance bid/ask",
                    "Volatilitas tinggi — gap fill, breakout awal",
                    "Volume rendah — hindari entry besar",
                    "Akumulasi institusi — volume sering naik jelang closing",
                    "Penentuan harga ARA/ARB — pantau closing price",
                ],
                "Rekomendasi": [
                    "Pantau saja, jangan order dulu",
                    "Beli setelah 09:10 jika sinyal bagus",
                    "Hold atau tunggu",
                    "Entry untuk overnight hold",
                    "Jangan order baru",
                ]
            })
            st.dataframe(sesi_df, use_container_width=True)

        # ── Tab 3: Risk Management ─────────────────────────────────────────────
        with tab3:
            st.markdown("### 💰 Manajemen Risiko Swing Trade")

            r1, r2, r3 = st.columns(3)
            r1.metric("Stop Loss", f"Rp {risk['stop_loss']:,.0f}",
                      delta=f"-Rp {sw_price - risk['stop_loss']:,.0f} dari harga", delta_color="inverse")
            r2.metric("Take Profit 1 (Konservatif)", f"Rp {risk['take_profit_1']:,.0f}",
                      delta=f"+Rp {risk['take_profit_1'] - sw_price:,.0f}")
            r3.metric("Take Profit 2 (Optimis)", f"Rp {risk['take_profit_2']:,.0f}",
                      delta=f"+Rp {risk['take_profit_2'] - sw_price:,.0f}")

            r4, r5, r6 = st.columns(3)
            r4.metric("Risk/Reward Ratio", f"1 : {risk['rrr']}",
                      help="Idealnya ≥ 1:2 untuk swing trade")
            r5.metric("Trailing Stop", f"Rp {risk['trailing_stop']:,.0f}")
            r6.metric("ATR Harian", f"Rp {risk['atr']:,.0f}")

            st.markdown("---")
            st.markdown("### 📦 Position Sizing")
            p1, p2, p3, p4 = st.columns(4)
            p1.metric("Jumlah Lot", f"{risk['lot_size']} lot")
            p2.metric("Jumlah Saham", f"{risk['shares']:,} lembar")
            p3.metric("Total Modal Dipakai", f"Rp {risk['total_modal']:,.0f}")
            p4.metric("Maks Kerugian", f"Rp {risk['max_loss']:,.0f}",
                      delta=f"-{sw_risk_pct:.1f}% modal", delta_color="inverse")

            st.markdown("---")
            st.markdown("### 📐 Aturan Swing Trade")
            rules = [
                "🔒 **Patuhi Stop Loss** — jangan pindahkan SL lebih bawah saat harga turun",
                "📈 **Trailing Stop** — naikkan SL mengikuti harga saat profit sudah 1.5x ATR",
                "🎯 **Partial Profit** — jual 50% di TP1, biarkan sisanya jalan ke TP2",
                f"⏳ **Holding Period** — swing trade ideal 3–10 hari trading",
                "🚫 **Jangan Averaging Down** lebih dari 1x jika SL sudah tertembus",
                "📰 **Pantau Katalis** — laporan keuangan, dividen, atau berita sektoral bisa mengubah arah",
            ]
            for r in rules:
                st.write(r)

        # ── Tab 4: Multi-Timeframe ─────────────────────────────────────────────
        with tab4:
            st.markdown("### 🔭 Konfluensi Multi-Timeframe")
            st.markdown(f"#### {mtf_signal}")
            st.write(f"Tingkat Keyakinan: **{mtf_conf}**")
            st.markdown("**Detail per Timeframe:**")
            for d in mtf_detail:
                st.write(d)

            st.markdown("---")
            st.markdown("### 📊 Tabel Konfluensi")
            tf_df = pd.DataFrame({
                "Timeframe": ["Daily", "Weekly", "Monthly"],
                "Indikator": ["MA20/50/200 + RSI Daily", f"RSI Weekly ({sw_weekly_rsi:.0f})", "Posisi vs MA Monthly"],
                "Kondisi": [
                    trend,
                    "Bullish" if sw_weekly_rsi < 60 else "Waspada",
                    "Bullish" if sw_monthly_bull else "Bearish",
                ],
                "Bobot": ["Utama (40%)", "Menengah (35%)", "Latar (25%)"],
                "Status": [
                    "✅" if "Uptrend" in trend else "⚠️",
                    "✅" if sw_weekly_rsi < 60 else "❌",
                    "✅" if sw_monthly_bull else "❌",
                ]
            })
            st.dataframe(tf_df, use_container_width=True)

            st.markdown("---")
            st.markdown("### 💡 Prinsip Konfluensi Timeframe")
            principles = [
                "**Monthly** menentukan tren besar — jangan lawan tren monthly",
                "**Weekly** menentukan momentum menengah — entry di saat weekly RSI belum overbought",
                "**Daily** sebagai timing entry spesifik — cari pola candlestick + volume konfirmasi",
                "Konfluensi 3 timeframe = probabilitas trade berhasil jauh lebih tinggi",
                "Jika monthly bearish tapi daily bullish → itu hanya bounce/koreksi, bukan swing trade",
            ]
            for p in principles:
                st.write(f"📌 {p}")


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    st.sidebar.title("Navigasi")
    choice = st.sidebar.radio("Pilih Mode:", ["Analisis Tunggal", "Perbandingan Saham", "🏹 Swing Trade"])
    st.sidebar.markdown("---")
    st.sidebar.info(
        "Aplikasi **Ahli Saham AI** membantu Anda menilai nilai intrinsik "
        "dan kelayakan investasi berdasarkan parameter Stockbit."
    )

    if choice == "Analisis Tunggal":
        single_stock_analysis()
    elif choice == "Perbandingan Saham":
        comparison_analysis()
    elif choice == "🏹 Swing Trade":
        swing_trade_analysis()

if __name__ == "__main__":
    main()
