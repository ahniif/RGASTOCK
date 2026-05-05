def synthesize_analysis(mos, f_score, z_score_status, trend_status, momentum_status, current_price, intrinsic_value, support, resistance):
    """
    Synthesize all data to provide final recommendation, risk level, and target prices.
    """
    # 1. Valuation Status
    if mos > 30:
        valuation_status = "Sangat Undervalued"
        val_score = 5
    elif mos > 10:
        valuation_status = "Undervalued"
        val_score = 4
    elif mos > -10:
        valuation_status = "Fairly Valued"
        val_score = 3
    elif mos > -30:
        valuation_status = "Overvalued"
        val_score = 2
    else:
        valuation_status = "Sangat Overvalued"
        val_score = 1

    # 2. Risk Level (Based on Health & Valuation Margin)
    risk_score = 0
    if f_score < 4: risk_score += 2
    if z_score_status == "Bahaya (Distress Zone)": risk_score += 2
    if val_score <= 2: risk_score += 1

    if risk_score >= 3:
        risk_level = "Tinggi (High Risk)"
    elif risk_score >= 1:
        risk_level = "Menengah (Medium Risk)"
    else:
        risk_level = "Rendah (Low Risk)"

    # 3. Final Recommendation (Combines Valuation, Health, and Technical)
    # Buy requires good valuation, decent health, and not strong downtrend
    if val_score >= 4 and f_score >= 4 and trend_status != "Downtrend" and z_score_status != "Bahaya (Distress Zone)":
        if momentum_status in ["Positif", "Sangat Positif (Bullish)"] and val_score == 5:
            recommendation = "Strong Buy"
        else:
            recommendation = "Buy"
    elif val_score <= 2 or (trend_status == "Downtrend" and momentum_status == "Sangat Negatif (Bearish)"):
        if val_score == 1 and f_score < 4:
            recommendation = "Strong Sell"
        else:
            recommendation = "Sell"
    else:
        recommendation = "Hold"

    # 4. Target Prices
    # Ideal Buy Price: We want some margin from current, or near support if it's already undervalued.
    if valuation_status in ["Sangat Undervalued", "Undervalued"]:
        # Try to buy near support
        ideal_buy = min(current_price * 0.95, support * 1.02) if support > 0 else current_price * 0.9
    else:
        # Require margin of safety from intrinsic
        ideal_buy = intrinsic_value * 0.8

    # Ideal Sell Price: Near intrinsic or technical resistance
    ideal_sell = max(intrinsic_value, resistance * 0.98) if resistance > 0 else intrinsic_value * 1.2

    return {
        "valuation_status": valuation_status,
        "risk_level": risk_level,
        "recommendation": recommendation,
        "ideal_buy_price": ideal_buy,
        "ideal_sell_price": ideal_sell
    }
