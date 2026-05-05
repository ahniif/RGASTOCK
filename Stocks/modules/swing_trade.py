"""
Modul Analisis Swing Trade Mendalam
Mencakup: timing beli pagi/sore, scoring, risk management, multi-timeframe
"""

import numpy as np


# ── Bollinger Bands ────────────────────────────────────────────────────────────
def calculate_bollinger_bands(close_prices: list, period: int = 20, std_dev: float = 2.0):
    """Hitung Bollinger Bands. Return (upper, middle, lower)."""
    arr = np.array(close_prices, dtype=float)
    if len(arr) < period:
        mid = float(np.mean(arr))
        return mid, mid, mid
    mid = float(np.mean(arr[-period:]))
    std = float(np.std(arr[-period:], ddof=1))
    return mid + std_dev * std, mid, mid - std_dev * std


# ── Volume Analysis ────────────────────────────────────────────────────────────
def analyze_volume(volumes: list, current_vol: float):
    """Bandingkan volume hari ini vs rata-rata 20 hari."""
    if not volumes or len(volumes) < 5:
        return "Data volume tidak cukup", 1.0
    avg_vol = float(np.mean(volumes[-20:]))
    ratio = current_vol / avg_vol if avg_vol > 0 else 1.0
    if ratio >= 2.0:
        status = "Volume Sangat Tinggi (Breakout Konfirmasi)"
    elif ratio >= 1.5:
        status = "Volume Tinggi (Momentum Kuat)"
    elif ratio >= 0.8:
        status = "Volume Normal"
    else:
        status = "Volume Rendah (Hati-hati, Kurang Likuid)"
    return status, round(ratio, 2)


# ── Candlestick Pattern ────────────────────────────────────────────────────────
def detect_candlestick_pattern(open_: float, high: float, low: float, close: float,
                                prev_open: float, prev_close: float):
    """Deteksi pola candlestick dasar. Return (pattern_name, bias)."""
    body = abs(close - open_)
    upper_wick = high - max(close, open_)
    lower_wick = min(close, open_) - low
    total_range = high - low if high != low else 0.001

    # Bullish Engulfing
    if prev_close < prev_open and close > open_ and close > prev_open and open_ < prev_close:
        return "Bullish Engulfing 🟢", "bullish"
    # Bearish Engulfing
    if prev_close > prev_open and close < open_ and close < prev_open and open_ > prev_close:
        return "Bearish Engulfing 🔴", "bearish"
    # Hammer
    if lower_wick >= 2 * body and upper_wick <= 0.3 * body and close > open_:
        return "Hammer 🔨 (Bullish)", "bullish"
    # Shooting Star
    if upper_wick >= 2 * body and lower_wick <= 0.3 * body and close < open_:
        return "Shooting Star ⭐ (Bearish)", "bearish"
    # Doji
    if body / total_range < 0.1:
        return "Doji ⚖️ (Tidak Pasti)", "neutral"
    # Strong Bullish
    if close > open_ and body / total_range > 0.7:
        return "Marubozu Bullish 🟩", "bullish"
    # Strong Bearish
    if close < open_ and body / total_range > 0.7:
        return "Marubozu Bearish 🟥", "bearish"

    return "Tidak Ada Pola Signifikan", "neutral"


# ── VWAP Proxy ─────────────────────────────────────────────────────────────────
def estimate_vwap(highs: list, lows: list, closes: list, volumes: list):
    """Estimasi VWAP dari data historis (proxy harian)."""
    if not highs or len(highs) < 2:
        return closes[-1] if closes else 0.0
    typical = [(h + l + c) / 3 for h, l, c in zip(highs[-10:], lows[-10:], closes[-10:])]
    vols = volumes[-10:] if len(volumes) >= 10 else volumes
    if len(vols) < len(typical):
        typical = typical[-len(vols):]
    pv = sum(t * v for t, v in zip(typical, vols))
    tv = sum(vols)
    return pv / tv if tv > 0 else closes[-1]


# ── ATR (Average True Range) ───────────────────────────────────────────────────
def calculate_atr(highs: list, lows: list, closes: list, period: int = 14):
    """Hitung ATR untuk stop loss dinamis."""
    if len(highs) < 2:
        return 0.0
    trs = []
    for i in range(1, min(len(highs), period + 1)):
        hl = highs[i] - lows[i]
        hc = abs(highs[i] - closes[i - 1])
        lc = abs(lows[i] - closes[i - 1])
        trs.append(max(hl, hc, lc))
    return float(np.mean(trs)) if trs else 0.0


# ── Stochastic Oscillator ──────────────────────────────────────────────────────
def calculate_stochastic(highs: list, lows: list, closes: list, k_period: int = 14):
    """Hitung %K Stochastic."""
    if len(closes) < k_period:
        return 50.0
    h = max(highs[-k_period:])
    l = min(lows[-k_period:])
    c = closes[-1]
    if h == l:
        return 50.0
    return round(((c - l) / (h - l)) * 100, 2)


# ── Swing Trade Score Card ─────────────────────────────────────────────────────
def calculate_swing_score(
    rsi: float,
    stoch_k: float,
    macd_cross: int,          # 1=bullish, -1=bearish, 0=neutral
    bb_position: str,         # 'lower', 'middle', 'upper'
    volume_ratio: float,
    trend: str,
    candle_bias: str,
    price_vs_vwap: str,       # 'above', 'below'
    rrr: float,               # Risk Reward Ratio
):
    """
    Hitung skor swing trade 0-100.
    Return (score, label, detail_dict)
    """
    detail = {}
    score = 0

    # 1. RSI (20 poin)
    if rsi < 30:
        pts = 20
        detail["RSI"] = f"Oversold ({rsi:.1f}) → +{pts}"
    elif 30 <= rsi < 45:
        pts = 15
        detail["RSI"] = f"Murah / Potensi Rebound ({rsi:.1f}) → +{pts}"
    elif 45 <= rsi < 60:
        pts = 10
        detail["RSI"] = f"Netral-Bullish ({rsi:.1f}) → +{pts}"
    elif 60 <= rsi < 70:
        pts = 5
        detail["RSI"] = f"Bullish tapi Waspada ({rsi:.1f}) → +{pts}"
    else:
        pts = 0
        detail["RSI"] = f"Overbought ({rsi:.1f}) → +{pts}"
    score += pts

    # 2. Stochastic (15 poin)
    if stoch_k < 20:
        pts = 15
        detail["Stochastic %K"] = f"Oversold ({stoch_k:.1f}) → +{pts}"
    elif stoch_k < 40:
        pts = 10
        detail["Stochastic %K"] = f"Zona Beli ({stoch_k:.1f}) → +{pts}"
    elif stoch_k < 60:
        pts = 5
        detail["Stochastic %K"] = f"Netral ({stoch_k:.1f}) → +{pts}"
    else:
        pts = 0
        detail["Stochastic %K"] = f"Overbought ({stoch_k:.1f}) → +{pts}"
    score += pts

    # 3. MACD (15 poin)
    if macd_cross == 1:
        pts = 15
        detail["MACD"] = f"Bullish Crossover → +{pts}"
    elif macd_cross == 0:
        pts = 5
        detail["MACD"] = f"Netral → +{pts}"
    else:
        pts = 0
        detail["MACD"] = f"Bearish Crossover → +{pts}"
    score += pts

    # 4. Bollinger Band Position (15 poin)
    if bb_position == "lower":
        pts = 15
        detail["Bollinger Band"] = f"Di Lower Band (Oversold Area) → +{pts}"
    elif bb_position == "middle":
        pts = 8
        detail["Bollinger Band"] = f"Di Middle Band (Netral) → +{pts}"
    else:
        pts = 0
        detail["Bollinger Band"] = f"Di Upper Band (Jenuh Beli) → +{pts}"
    score += pts

    # 5. Volume (10 poin)
    if volume_ratio >= 1.5:
        pts = 10
        detail["Volume"] = f"Tinggi ({volume_ratio:.1f}x avg) → +{pts}"
    elif volume_ratio >= 0.8:
        pts = 5
        detail["Volume"] = f"Normal ({volume_ratio:.1f}x avg) → +{pts}"
    else:
        pts = 0
        detail["Volume"] = f"Rendah ({volume_ratio:.1f}x avg) → +{pts}"
    score += pts

    # 6. Trend (10 poin)
    if "Uptrend" in trend:
        pts = 10
        detail["Trend"] = f"{trend} → +{pts}"
    elif "Sideways" in trend:
        pts = 5
        detail["Trend"] = f"{trend} → +{pts}"
    else:
        pts = 0
        detail["Trend"] = f"{trend} (Kontra-trend) → +{pts}"
    score += pts

    # 7. Candlestick (10 poin)
    if candle_bias == "bullish":
        pts = 10
        detail["Candlestick"] = f"Pola Bullish → +{pts}"
    elif candle_bias == "neutral":
        pts = 5
        detail["Candlestick"] = f"Pola Netral → +{pts}"
    else:
        pts = 0
        detail["Candlestick"] = f"Pola Bearish → +{pts}"
    score += pts

    # 8. VWAP (5 poin)
    if price_vs_vwap == "above":
        pts = 5
        detail["VWAP"] = f"Harga di Atas VWAP → +{pts}"
    else:
        pts = 0
        detail["VWAP"] = f"Harga di Bawah VWAP → +{pts}"
    score += pts

    # Label
    if score >= 75:
        label = "🔥 Setup Sangat Kuat — Potensi Entry Tinggi"
    elif score >= 55:
        label = "✅ Setup Baik — Pertimbangkan Entry"
    elif score >= 35:
        label = "⚠️ Setup Lemah — Tunggu Konfirmasi"
    else:
        label = "❌ Jangan Entry — Risiko Tinggi"

    return score, label, detail


# ── Morning vs Afternoon Entry Logic ──────────────────────────────────────────
def get_entry_timing_advice(
    rsi: float,
    stoch_k: float,
    macd_cross: int,
    bb_position: str,
    volume_ratio: float,
    candle_bias: str,
    swing_score: int,
    trend: str,
):
    """
    Analisis mendalam: kapan entry pagi vs sore.
    Return dict dengan rekomendasi waktu, alasan, dan strategi.
    """
    advice = {}

    # ── Strategi Beli Pagi (09:00 - 10:30 WIB) ──
    pagi_signals = []
    pagi_score = 0

    # Pagi ideal: rebound dari overnight sell-off, gap down fill, breakout opening
    if rsi < 40:
        pagi_signals.append("✅ RSI rendah → kemungkinan gap down atau tekanan jual semalam, siap rebound pagi")
        pagi_score += 3
    if stoch_k < 25:
        pagi_signals.append("✅ Stochastic oversold → sinyal balik arah kuat saat opening bell")
        pagi_score += 2
    if candle_bias == "bullish":
        pagi_signals.append("✅ Pola candlestick bullish kemarin → momentum terbawa ke opening")
        pagi_score += 2
    if macd_cross == 1:
        pagi_signals.append("✅ MACD bullish crossover → konfirmasi tren naik saat pre-market")
        pagi_score += 2
    if bb_position == "lower":
        pagi_signals.append("✅ Harga di lower Bollinger Band → potensi mean reversion saat pembukaan")
        pagi_score += 2
    if "Uptrend" in trend:
        pagi_signals.append("✅ Tren utama naik → buy on dip saat opening efektif")
        pagi_score += 1

    if not pagi_signals:
        pagi_signals.append("⚠️ Tidak ada sinyal kuat untuk entry pagi — pantau dulu 15-30 menit setelah buka")

    # ── Strategi Beli Sore (14:30 - 15:50 WIB) ──
    sore_signals = []
    sore_score = 0

    # Sore ideal: akumulasi institusional, konfirmasi arah hari, closing strength
    if volume_ratio >= 1.3:
        sore_signals.append("✅ Volume tinggi → akumulasi institusional biasanya terjadi menjelang closing")
        sore_score += 3
    if rsi >= 45 and rsi <= 65:
        sore_signals.append("✅ RSI zona sehat (45-65) → closing strength, aman entry untuk hold overnight")
        sore_score += 2
    if stoch_k >= 40 and stoch_k <= 70:
        sore_signals.append("✅ Stochastic mid-range → saham tidak jenuh, potensi naik besok pagi")
        sore_score += 2
    if candle_bias == "bullish":
        sore_signals.append("✅ Body candle positif → closing strength, besok pagi cenderung gap up")
        sore_score += 2
    if bb_position in ["middle", "lower"]:
        sore_signals.append("✅ Harga belum di upper BB → masih ada ruang untuk naik")
        sore_score += 1
    if macd_cross == 1:
        sore_signals.append("✅ MACD bullish → tren harian terkonfirmasi, aman hold malam")
        sore_score += 2

    if not sore_signals:
        sore_signals.append("⚠️ Tidak ada sinyal kuat untuk entry sore — waspadai distribusi institusional")

    # ── Keputusan Waktu Entry ──
    if pagi_score > sore_score:
        waktu_terbaik = "🌅 PAGI (09:00–10:30 WIB)"
        alasan_utama = "Kondisi teknikal mendukung rebound/gap up saat opening. Entry pagi memberikan R/R lebih baik."
    elif sore_score > pagi_score:
        waktu_terbaik = "🌆 SORE (14:30–15:50 WIB)"
        alasan_utama = "Volume dan momentum menunjukkan akumulasi. Entry sore untuk memanfaatkan closing strength & potensi gap up besok."
    else:
        waktu_terbaik = "⚖️ PAGI & SORE SETARA"
        alasan_utama = "Kedua waktu memiliki kekuatan sinyal yang sama. Bagi posisi: 50% pagi, 50% sore (averaging)."

    # ── Strategi Spesifik ──
    strategi_pagi = [
        "📌 Pantau pre-opening 08:45–09:00: perhatikan queue bid/ask ratio",
        "📌 Entry setelah 09:10 — hindari volatilitas 10 menit pertama",
        "📌 Jika opening gap down tapi volume rendah → kemungkinan false breakdown, tunggu",
        "📌 Jika opening gap up dengan volume > 1.5x → konfirmasi bullish, entry di pullback pertama",
        "📌 Gunakan harga support sebagai stop loss awal",
    ]

    strategi_sore = [
        "📌 Pantau dari pukul 14:00: perhatikan apakah harga mulai naik dengan volume meningkat",
        "📌 Entry ideal 14:30–15:30 sebelum rush closing order masuk",
        "📌 Jika candle 30 menit terakhir membentuk bullish → hold overnight",
        "📌 Waspadai 'window dressing' oleh institusi jelang akhir bulan/kuartal",
        "📌 Pastikan spread bid/ask wajar — hindari entry jika spread > 1%",
    ]

    # ── Taktik Averaging ──
    taktik_avg = []
    if swing_score >= 55:
        taktik_avg = [
            "💰 Alokasi modal: Entry pertama 40% di pagi, tambah 30% di sore jika konfirmasi",
            "💰 Sisakan 30% untuk averaging down jika harga turun ke support",
        ]
    else:
        taktik_avg = [
            "💰 Gunakan modal lebih kecil (max 20-30% dari alokasi) — setup belum ideal",
            "💰 Prioritaskan wait & see, entry hanya jika ada konfirmasi volume & pattern",
        ]

    advice = {
        "waktu_terbaik": waktu_terbaik,
        "alasan_utama": alasan_utama,
        "pagi_score": pagi_score,
        "sore_score": sore_score,
        "pagi_signals": pagi_signals,
        "sore_signals": sore_signals,
        "strategi_pagi": strategi_pagi,
        "strategi_sore": strategi_sore,
        "taktik_averaging": taktik_avg,
    }

    return advice


# ── Risk Management ────────────────────────────────────────────────────────────
def calculate_swing_risk(
    current_price: float,
    support: float,
    resistance: float,
    atr: float,
    capital: float = 10_000_000,
    risk_pct: float = 2.0,
):
    """
    Hitung stop loss, take profit, position size berdasarkan ATR dan support.
    Return dict lengkap manajemen risiko.
    """
    # Stop Loss: lebih ketat dari support atau 1.5x ATR
    sl_support = support * 0.99 if support > 0 else current_price * 0.95
    sl_atr = current_price - (1.5 * atr) if atr > 0 else current_price * 0.95
    stop_loss = max(sl_support, sl_atr)  # pakai yang lebih ketat (lebih tinggi)

    # Take Profit: ke resistance atau 2x ATR
    tp_resistance = resistance * 0.99 if resistance > current_price else current_price * 1.1
    tp_atr = current_price + (3 * atr) if atr > 0 else current_price * 1.1
    take_profit_1 = min(tp_resistance, tp_atr)    # TP1 konservatif
    take_profit_2 = max(tp_resistance, tp_atr)    # TP2 optimis

    # Risk per share
    risk_per_share = current_price - stop_loss
    if risk_per_share <= 0:
        risk_per_share = current_price * 0.05

    # Position Sizing berdasarkan % risiko dari kapital
    max_loss_rp = capital * (risk_pct / 100)
    lot_size = max(1, int((max_loss_rp / risk_per_share) / 100))  # dalam lot (1 lot = 100 saham)
    shares = lot_size * 100
    total_modal = shares * current_price

    # RRR
    reward = take_profit_1 - current_price
    risk = current_price - stop_loss
    rrr = round(reward / risk, 2) if risk > 0 else 0

    # Trailing Stop saran
    trailing_stop = current_price - atr if atr > 0 else stop_loss

    return {
        "stop_loss": round(stop_loss, 0),
        "take_profit_1": round(take_profit_1, 0),
        "take_profit_2": round(take_profit_2, 0),
        "risk_per_share": round(risk_per_share, 0),
        "lot_size": lot_size,
        "shares": shares,
        "total_modal": round(total_modal, 0),
        "max_loss": round(max_loss_rp, 0),
        "rrr": rrr,
        "trailing_stop": round(trailing_stop, 0),
        "atr": round(atr, 0),
    }


# ── Multi-Timeframe Signal ─────────────────────────────────────────────────────
def multi_timeframe_signal(
    daily_trend: str,
    weekly_rsi: float,
    monthly_above_ma: bool,
):
    """
    Sinyal konfluensi multi-timeframe untuk swing trade.
    Return (signal, confidence, detail)
    """
    score = 0
    detail = []

    # Daily
    if "Uptrend" in daily_trend:
        score += 3
        detail.append("✅ Daily: Uptrend terkonfirmasi")
    elif "Sideways" in daily_trend:
        score += 1
        detail.append("⚠️ Daily: Sideways — range trading")
    else:
        detail.append("❌ Daily: Downtrend — hindari buy")

    # Weekly RSI
    if weekly_rsi < 50:
        score += 2
        detail.append(f"✅ Weekly RSI {weekly_rsi:.0f} — masih ada ruang naik jangka menengah")
    elif weekly_rsi < 70:
        score += 1
        detail.append(f"⚠️ Weekly RSI {weekly_rsi:.0f} — hati-hati overbought mingguan")
    else:
        detail.append(f"❌ Weekly RSI {weekly_rsi:.0f} — overbought weekly, risiko koreksi besar")

    # Monthly
    if monthly_above_ma:
        score += 2
        detail.append("✅ Monthly: Harga di atas MA — tren jangka panjang bullish")
    else:
        detail.append("❌ Monthly: Harga di bawah MA — tren jangka panjang negatif")

    if score >= 6:
        signal = "🟢 KONFLUENSI KUAT — Semua Timeframe Bullish"
        confidence = "Tinggi"
    elif score >= 3:
        signal = "🟡 KONFLUENSI SEDANG — Sebagian Timeframe Mendukung"
        confidence = "Sedang"
    else:
        signal = "🔴 KONFLUENSI LEMAH — Jangan Masuk Posisi"
        confidence = "Rendah"

    return signal, confidence, detail
