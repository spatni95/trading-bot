from backend.app.strategies.options_mapper import OptionsTradePlan


def describe_options_order(plan: OptionsTradePlan) -> dict:
    long_leg = f"SPY {plan.option_dte}DTE {plan.side.upper()}"
    if plan.structure == "debit_spread":
        short_strike_offset = plan.spread_width
        structure_label = (
            f"{plan.side} debit spread (${plan.spread_width} wide, "
            f"~${plan.estimated_debit} debit)"
        )
    else:
        structure_label = f"Long {plan.side} (~${plan.estimated_debit} premium)"

    return {
        "symbol": plan.symbol,
        "structure": plan.structure,
        "side": plan.side,
        "contracts": plan.contracts,
        "structure_label": structure_label,
        "long_leg": long_leg,
        "estimated_debit": plan.estimated_debit,
        "max_loss": plan.max_loss,
        "underlying_entry": plan.underlying_entry,
        "underlying_stop": plan.underlying_stop,
        "underlying_target": plan.underlying_target,
        "paper_note": (
            "Multi-leg option orders require Alpaca options approval. "
            "Use this payload for manual paper entry until API legs are wired."
        ),
    }
