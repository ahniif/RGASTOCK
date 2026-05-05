def calculate_altman_z_score(working_capital, retained_earnings, ebit, market_value_equity, total_assets, total_liabilities):
    """
    Calculate Altman Z-Score to predict bankruptcy risk (for non-financial companies).
    Formula: Z = 1.2(X1) + 1.4(X2) + 3.3(X3) + 0.6(X4) + 1.0(X5)
    X1 = Working Capital / Total Assets
    X2 = Retained Earnings / Total Assets
    X3 = EBIT / Total Assets
    X4 = Market Value of Equity / Total Liabilities
    X5 = Sales / Total Assets (Optional/Simplified here by assuming 1.0 weight for manufacturing, 
         but for a general model, we'll use the 4-variable model for non-manufacturing if Sales is missing, 
         or just standard 5-variable. Let's use the standard 4-variable for emerging markets / general purpose if sales isn't input).
         
    Let's use the emerging market model (Z'' Score) which is more robust across sectors:
    Z'' = 6.56(X1) + 3.26(X2) + 6.72(X3) + 1.05(X4)
    """
    if total_assets <= 0 or total_liabilities <= 0:
        return 0, "N/A"

    x1 = working_capital / total_assets
    x2 = retained_earnings / total_assets
    x3 = ebit / total_assets
    x4 = market_value_equity / total_liabilities

    z_score = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4

    # Interpretation for Emerging Markets Z'' Score
    if z_score > 2.6:
        status = "Aman (Safe Zone)"
    elif 1.1 <= z_score <= 2.6:
        status = "Waspada (Grey Zone)"
    else:
        status = "Bahaya (Distress Zone)"

    return z_score, status

def calculate_piotroski_f_score(roa, cfo, roa_prev, cfo_vs_roa, 
                                long_term_debt_change, current_ratio_change, shares_change, 
                                gross_margin_change, asset_turnover_change):
    """
    Calculate Piotroski F-Score (0-9).
    Inputs are mostly boolean (True/False or 1/0) based on condition checks.
    """
    score = 0
    
    # Profitability
    if roa > 0: score += 1
    if cfo > 0: score += 1
    if roa > roa_prev: score += 1
    if cfo_vs_roa: score += 1 # CFO > Net Income (or CFO/Total Assets > ROA)

    # Leverage, Liquidity and Source of Funds
    if long_term_debt_change <= 0: score += 1 # Debt decreased or same
    if current_ratio_change > 0: score += 1 # Liquidity improved
    if shares_change <= 0: score += 1 # No new shares issued

    # Operating Efficiency
    if gross_margin_change > 0: score += 1
    if asset_turnover_change > 0: score += 1

    # Interpretation
    if score >= 7:
        status = "Sangat Sehat"
    elif score >= 4:
        status = "Cukup Sehat"
    else:
        status = "Tidak Sehat / Berisiko"

    return score, status
