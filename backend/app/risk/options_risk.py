from dataclasses import dataclass


@dataclass(frozen=True)
class OptionsAccountState:
    equity: float
    daily_loss: float = 0
    open_positions: int = 0


@dataclass(frozen=True)
class OptionsTradeCandidate:
    symbol: str
    contracts: int
    max_loss: float
    structure: str


class OptionsRiskEngine:
    def validate_trade(
        self,
        account: OptionsAccountState,
        trade: OptionsTradeCandidate,
        risk_percent: float = 1.0,
        daily_loss_percent: float = 3.0,
        max_open_positions: int = 1,
        max_contracts: int = 2,
    ) -> dict:
        max_trade_loss = account.equity * (risk_percent / 100)
        daily_loss_limit = account.equity * (daily_loss_percent / 100)
        reasons = []

        if trade.symbol.upper() != "SPY":
            reasons.append("Only SPY options are enabled.")
        if trade.contracts <= 0:
            reasons.append("Contract count must be greater than zero.")
        if trade.contracts > max_contracts:
            reasons.append(f"Contract count exceeds max of {max_contracts}.")
        if trade.max_loss <= 0:
            reasons.append("Max loss must be greater than zero.")
        if trade.structure not in {"debit_spread", "long_option"}:
            reasons.append("Structure must be debit_spread or long_option.")
        if trade.max_loss > max_trade_loss:
            reasons.append("Max loss exceeds per-trade risk limit.")
        if account.daily_loss + trade.max_loss > daily_loss_limit:
            reasons.append("Trade would breach the daily loss limit.")
        if account.open_positions >= max_open_positions:
            reasons.append("Maximum open position limit reached.")

        return {
            "approved": len(reasons) == 0,
            "max_trade_loss": round(max_trade_loss, 2),
            "daily_loss_limit": round(daily_loss_limit, 2),
            "remaining_daily_loss": round(max(daily_loss_limit - account.daily_loss, 0), 2),
            "reasons": reasons,
        }
