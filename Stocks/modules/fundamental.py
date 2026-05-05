import math

def calculate_dcf(fcf, growth_rate_1_to_5, growth_rate_6_to_10, terminal_growth_rate, discount_rate, shares_outstanding):
    """
    Calculate Intrinsic Value using Discounted Cash Flow (DCF).
    """
    if shares_outstanding <= 0 or discount_rate <= 0:
        return 0

    # Convert percentages to decimals
    g1 = growth_rate_1_to_5 / 100
    g2 = growth_rate_6_to_10 / 100
    tg = terminal_growth_rate / 100
    r = discount_rate / 100

    present_value = 0
    projected_fcf = fcf

    # Years 1-5
    for i in range(1, 6):
        projected_fcf *= (1 + g1)
        present_value += projected_fcf / ((1 + r) ** i)

    # Years 6-10
    for i in range(6, 11):
        projected_fcf *= (1 + g2)
        present_value += projected_fcf / ((1 + r) ** i)

    # Terminal Value
    terminal_value = (projected_fcf * (1 + tg)) / (r - tg) if r > tg else 0
    present_terminal_value = terminal_value / ((1 + r) ** 10)

    total_intrinsic_value = present_value + present_terminal_value
    intrinsic_value_per_share = total_intrinsic_value / shares_outstanding

    return intrinsic_value_per_share

def calculate_graham_number(eps, bvps):
    """
    Calculate Benjamin Graham Number.
    Formula: sqrt(22.5 * EPS * BVPS)
    """
    if eps <= 0 or bvps <= 0:
        return 0
    return math.sqrt(22.5 * eps * bvps)

def calculate_peter_lynch_fair_value(eps, growth_rate, dividend_yield=0):
    """
    Calculate Peter Lynch Fair Value based on PEG ratio.
    Fair Value = EPS * (Growth Rate + Dividend Yield)
    """
    if eps <= 0:
        return 0
    return eps * (growth_rate + dividend_yield)

def relative_valuation_score(pe, pbv, industry_pe, industry_pbv):
    """
    Simple score (0-100) based on how the stock compares to industry.
    Higher score means more undervalued compared to industry.
    """
    score = 50 # Base score

    if pe > 0 and industry_pe > 0:
        if pe < industry_pe * 0.8:
            score += 25
        elif pe < industry_pe:
            score += 10
        elif pe > industry_pe * 1.2:
            score -= 25
        elif pe > industry_pe:
            score -= 10

    if pbv > 0 and industry_pbv > 0:
        if pbv < industry_pbv * 0.8:
            score += 25
        elif pbv < industry_pbv:
            score += 10
        elif pbv > industry_pbv * 1.2:
            score -= 25
        elif pbv > industry_pbv:
            score -= 10

    return max(0, min(100, score))

def calculate_margin_of_safety(current_price, intrinsic_value):
    """
    Calculate Margin of Safety (MoS) percentage.
    """
    if intrinsic_value <= 0:
        return -100 # Extremely overvalued
    mos = ((intrinsic_value - current_price) / intrinsic_value) * 100
    return mos
