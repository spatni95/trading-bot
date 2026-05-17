from dataclasses import dataclass
from typing import Literal


OptionStructure = Literal["debit_spread", "long_option"]
OptionSide = Literal["call", "put"]


@dataclass(frozen=True)
class OptionsTradePlan:
    symbol: str
    structure: OptionStructure
    side: OptionSide
    contracts: int
    underlying_entry: float
    underlying_stop: float
    underlying_target: float
    estimated_debit: float
    max_loss: float
    target_profit: float
    target_delta: float
    spread_width: float
    option_dte: int
    setup: str
    reason: str


def estimate_debit(
    underlying: float,
    structure: OptionStructure,
    target_delta: float,
    spread_width: float,
    option_dte: int,
) -> float:
    long_premium = underlying * 0.0038 * (target_delta / 0.4) / max((option_dte + 1) ** 0.5, 1)
    long_premium = max(long_premium, 0.35)

    if structure == "long_option":
        return round(long_premium, 2)

    spread_factor = min(0.65, spread_width / 3)
    return round(max(long_premium * spread_factor, 0.25), 2)


def map_orb_signal_to_options(
    signal: dict,
    equity: float,
    *,
    structure: OptionStructure = "debit_spread",
    target_delta: float = 0.4,
    spread_width: float = 2.0,
    option_dte: int = 0,
    risk_percent: float = 1.0,
    reward_multiple: float = 1.5,
    max_contracts: int = 2,
) -> dict:
    orb_signal = signal.get("signal", "HOLD").upper()
    if orb_signal == "HOLD":
        return {
            "approved": False,
            "plan": None,
            "reasons": [signal.get("reason", "No directional ORB signal.")],
        }

    entry = float(signal["trigger_price"])
    stop = float(signal["stop_price"])
    risk_per_share = max(float(signal.get("risk_per_share", 0)), 0.01)
    target = (
        entry + risk_per_share * reward_multiple
        if orb_signal == "BUY"
        else entry - risk_per_share * reward_multiple
    )
    option_side: OptionSide = "call" if orb_signal == "BUY" else "put"

    debit = estimate_debit(entry, structure, target_delta, spread_width, option_dte)
    max_loss_per_contract = debit * 100
    risk_budget = equity * (risk_percent / 100)
    contracts = (
        min(max(int(risk_budget / max_loss_per_contract), 0), max_contracts)
        if max_loss_per_contract > 0
        else 0
    )

    if contracts <= 0:
        return {
            "approved": False,
            "plan": None,
            "reasons": ["Position size is zero at current risk settings."],
        }

    plan = OptionsTradePlan(
        symbol="SPY",
        structure=structure,
        side=option_side,
        contracts=contracts,
        underlying_entry=round(entry, 2),
        underlying_stop=round(stop, 2),
        underlying_target=round(target, 2),
        estimated_debit=debit,
        max_loss=round(max_loss_per_contract * contracts, 2),
        target_profit=round(max_loss_per_contract * reward_multiple * contracts, 2),
        target_delta=target_delta,
        spread_width=spread_width,
        option_dte=option_dte,
        setup=f"options_{structure}_{option_side}",
        reason=signal.get("reason", "ORB directional signal."),
    )

    return {
        "approved": True,
        "plan": {
            "symbol": plan.symbol,
            "structure": plan.structure,
            "side": plan.side,
            "contracts": plan.contracts,
            "underlying_entry": plan.underlying_entry,
            "underlying_stop": plan.underlying_stop,
            "underlying_target": plan.underlying_target,
            "estimated_debit": plan.estimated_debit,
            "max_loss": plan.max_loss,
            "target_profit": plan.target_profit,
            "target_delta": plan.target_delta,
            "spread_width": plan.spread_width,
            "option_dte": plan.option_dte,
            "setup": plan.setup,
            "reason": plan.reason,
        },
        "reasons": [],
    }
