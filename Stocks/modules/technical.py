def analyze_trend(current_price, ma20, ma50, ma200):
    """
    Analyze stock trend based on Moving Averages.
    """
    score = 0
    if current_price > ma20: score += 1
    if current_price > ma50: score += 1
    if current_price > ma200: score += 1
    if ma50 > ma200: score += 2 # Golden cross / Uptrend condition

    if score >= 4:
        return "Strong Uptrend"
    elif score >= 2:
        return "Uptrend / Sideways"
    else:
        return "Downtrend"

def analyze_momentum(rsi, macd_signal_cross):
    """
    Analyze momentum based on RSI and MACD.
    macd_signal_cross: 1 (Bullish Cross), -1 (Bearish Cross), 0 (Neutral)
    """
    momentum_score = 0
    
    # RSI
    if rsi < 30:
        rsi_status = "Oversold (Potensi Rebound)"
        momentum_score += 2
    elif rsi > 70:
        rsi_status = "Overbought (Potensi Koreksi)"
        momentum_score -= 2
    elif 50 < rsi <= 70:
        rsi_status = "Bullish Momentum"
        momentum_score += 1
    else:
        rsi_status = "Bearish Momentum"
        momentum_score -= 1

    # MACD
    if macd_signal_cross == 1:
        macd_status = "Bullish Crossover"
        momentum_score += 2
    elif macd_signal_cross == -1:
        macd_status = "Bearish Crossover"
        momentum_score -= 2
    else:
        macd_status = "Neutral / Tidak Ada Cross"

    # Synthesis Momentum
    if momentum_score >= 3:
        overall = "Sangat Positif (Bullish)"
    elif momentum_score > 0:
        overall = "Positif"
    elif momentum_score < -1:
        overall = "Sangat Negatif (Bearish)"
    else:
        overall = "Netral / Negatif"

    return overall, rsi_status, macd_status

def support_resistance_analysis(current_price, support, resistance):
    """
    Analyze reward to risk ratio based on nearest S/R.
    """
    if support >= current_price or resistance <= current_price:
        return "Invalid S/R inputs", 0

    risk = current_price - support
    reward = resistance - current_price

    reward_risk_ratio = reward / risk if risk > 0 else 0

    return reward_risk_ratio
