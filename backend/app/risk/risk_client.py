from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class RiskPlan:
    capital: float = 500
    target: float = 35000
    spy_price: float = 620
    risk_percent: float = 15
    daily_loss_percent: float = 3
    stop_distance: float = 0.45
    reward_multiple: float = 1.5
    win_rate: float = 48
    trades_per_day: int = 2
    start_date: date = date(2026, 5, 16)
    end_date: date = date(2026, 12, 31)


@dataclass(frozen=True)
class TradeCandidate:
    symbol: str
    side: str
    qty: float
    entry_price: float
    stop_price: float


@dataclass(frozen=True)
class AccountState:
    equity: float
    daily_loss: float = 0
    open_positions: int = 0


def trading_days_between(start_date: date, end_date: date) -> int:
    days = 0
    cursor = start_date

    while cursor <= end_date:
        if cursor.weekday() < 5:
            days += 1
        cursor += timedelta(days=1)

    return max(days, 1)


class RiskEngine:
    def calculate_plan(self, plan: RiskPlan) -> dict:
        capital = max(plan.capital, 1)
        target = max(plan.target, capital)
        trading_days = trading_days_between(plan.start_date, plan.end_date)
        growth_multiple = target / capital
        required_daily_return = (growth_multiple ** (1 / trading_days) - 1) * 100
        risk_dollars = capital * (plan.risk_percent / 100)
        daily_loss_limit = capital * (plan.daily_loss_percent / 100)
        stop_distance = max(plan.stop_distance, 0.01)
        shares = int(risk_dollars / stop_distance)
        notional = shares * plan.spy_price
        buying_power_multiple = notional / capital
        gross_win = risk_dollars * plan.reward_multiple
        expected_trade = (
            gross_win * (plan.win_rate / 100)
            - risk_dollars * (1 - plan.win_rate / 100)
        )
        automation_score = self._automation_score(
            risk_percent=plan.risk_percent,
            daily_loss_percent=plan.daily_loss_percent,
            buying_power_multiple=buying_power_multiple,
            expected_trade=expected_trade,
            required_daily_return=required_daily_return,
        )

        return {
            "trading_days": trading_days,
            "growth_multiple": growth_multiple,
            "required_daily_return_percent": required_daily_return,
            "risk_dollars": risk_dollars,
            "daily_loss_limit": daily_loss_limit,
            "shares": shares,
            "notional": notional,
            "buying_power_multiple": buying_power_multiple,
            "gross_win": gross_win,
            "expected_trade": expected_trade,
            "expected_day": expected_trade * plan.trades_per_day,
            "max_losing_trades": int(daily_loss_limit / risk_dollars)
            if risk_dollars > 0
            else 0,
            "automation_score": automation_score,
            "stance": self.automation_stance(automation_score),
        }

    def validate_trade(
        self,
        account: AccountState,
        trade: TradeCandidate,
        risk_percent: float = 1,
        daily_loss_percent: float = 3,
        max_open_positions: int = 1,
    ) -> dict:
        max_trade_loss = account.equity * (risk_percent / 100)
        daily_loss_limit = account.equity * (daily_loss_percent / 100)
        stop_distance = abs(trade.entry_price - trade.stop_price)
        planned_loss = stop_distance * trade.qty
        reasons = []

        if trade.symbol.upper() != "SPY":
            reasons.append("Only SPY trades are enabled for this strategy.")
        if trade.side.upper() not in {"BUY", "SELL"}:
            reasons.append("Trade side must be BUY or SELL.")
        if trade.qty <= 0:
            reasons.append("Quantity must be greater than zero.")
        if stop_distance <= 0:
            reasons.append("Stop price must be different from entry price.")
        if planned_loss > max_trade_loss:
            reasons.append("Planned stop loss exceeds per-trade risk limit.")
        if account.daily_loss + planned_loss > daily_loss_limit:
            reasons.append("Trade would breach the daily loss limit.")
        if account.open_positions >= max_open_positions:
            reasons.append("Maximum open position limit has been reached.")

        return {
            "approved": len(reasons) == 0,
            "planned_loss": planned_loss,
            "max_trade_loss": max_trade_loss,
            "daily_loss_limit": daily_loss_limit,
            "remaining_daily_loss": max(daily_loss_limit - account.daily_loss, 0),
            "reasons": reasons,
        }

    @staticmethod
    def automation_stance(score: int) -> str:
        if score >= 75:
            return "Paper-trade ready"
        if score >= 50:
            return "Needs constraints"
        return "Do not automate live"

    @staticmethod
    def _automation_score(
        risk_percent: float,
        daily_loss_percent: float,
        buying_power_multiple: float,
        expected_trade: float,
        required_daily_return: float,
    ) -> int:
        return (
            (25 if risk_percent <= 1 else 0)
            + (25 if daily_loss_percent <= 3 else 0)
            + (20 if buying_power_multiple <= 1 else 10 if buying_power_multiple <= 4 else 0)
            + (15 if expected_trade > 0 else 0)
            + (15 if required_daily_return <= 1 else 7 if required_daily_return <= 3 else 0)
        )
