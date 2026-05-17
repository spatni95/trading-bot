MOMENTUM_SCALP_PRESET = {
    "id": "momentum_scalp",
    "label": "Momentum scalp (enter with move, exit at % profit)",
    "description": (
        "Enter when 3 candles push with volume above/below VWAP. "
        "Exit when option premium gains hit your target (10%, 15%, or 20%)."
    ),
    "capital": 500,
    "target_capital": 700,
    "instrument": "options",
    "option_structure": "debit_spread",
    "strategy": "momentum_scalp",
    "risk_percent": 1,
    "reward_multiple": 1.5,
    "opening_minutes": 5,
    "session_minutes": 60,
    "target_delta": 0.4,
    "spread_width": 2,
    "option_dte": 0,
    "max_contracts": 1,
    "max_leverage": 4,
    "profit_target_percent": 15,
    "premium_stop_percent": 30,
}

BEGINNER_OPTIONS_PRESET = {
    "id": "beginner_options",
    "label": "Beginner options (recommended)",
    "description": (
        "Defined-risk debit spreads on SPY during the first hour. "
        "Sized for roughly 1% account risk per trade targeting $500 to $700 per month."
    ),
    "capital": 500,
    "target_capital": 700,
    "instrument": "options",
    "option_structure": "debit_spread",
    "strategy": "combo_confluence",
    "risk_percent": 1,
    "reward_multiple": 1.5,
    "opening_minutes": 5,
    "session_minutes": 60,
    "target_delta": 0.4,
    "spread_width": 2,
    "option_dte": 0,
    "max_contracts": 1,
    "max_leverage": 4,
}

PARAMETER_GUIDE = [
    {
        "name": "Risk per trade (%)",
        "plain": "How much of your account you lose if one trade hits its stop.",
        "beginner_value": "1%",
        "example": "On $500, 1% = $5 max loss per trade.",
    },
    {
        "name": "One-month target",
        "plain": "Research goal only — not a guarantee.",
        "beginner_value": "$700",
        "example": "$500 to $700 is +40% in a month (ambitious but more realistic than tripling).",
    },
    {
        "name": "Reward multiple",
        "plain": "How much you aim to win vs what you risk on the underlying move.",
        "beginner_value": "1.5",
        "example": "Risk $1 on SPY structure → target $1.50 profit.",
    },
    {
        "name": "Opening range (minutes)",
        "plain": "How long after 9:30 ET to measure the high/low before trading breakouts.",
        "beginner_value": "5",
        "example": "First 5 minutes = classic SPY opening range.",
    },
    {
        "name": "Trading window (minutes)",
        "plain": "How long you allow entries and manage trades after the open.",
        "beginner_value": "60",
        "example": "Trade only 9:30–10:30 ET; flat options before theta hurts you.",
    },
    {
        "name": "Delta",
        "plain": "How much the option moves per $1 move in SPY (approx.).",
        "beginner_value": "0.40",
        "example": "0.40 ≈ slightly out-of-the-money; balances cost and sensitivity.",
    },
    {
        "name": "Spread width ($)",
        "plain": "Distance between strikes on a debit spread — caps profit and loss.",
        "beginner_value": "$2",
        "example": "On $500, a $2 wide spread keeps max loss small (often under $100).",
    },
    {
        "name": "Structure",
        "plain": "Debit spread = limited loss (better for small accounts). Long option = full premium at risk.",
        "beginner_value": "Debit spread",
        "example": "Start with debit spreads until paper results are stable.",
    },
    {
        "name": "Profit target (%)",
        "plain": "Take profit when your option premium is up by this percent (momentum scalp).",
        "beginner_value": "15%",
        "example": "Paid $1.00 debit → exit near $1.15 premium (+15%). Try 10% (faster) or 20% (slower).",
    },
]
