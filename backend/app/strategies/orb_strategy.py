from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0


class ORBStrategy:
    def __init__(self, opening_candle_count: int = 5):
        self.opening_candle_count = opening_candle_count

    def generate_signal(self, candles: list[Candle]) -> dict:
        if len(candles) <= self.opening_candle_count:
            return self._hold("Not enough candles after the opening range.")

        opening_candles = candles[: self.opening_candle_count]
        opening_high = max(candle.high for candle in opening_candles)
        opening_low = min(candle.low for candle in opening_candles)
        latest = candles[-1]

        if latest.close > opening_high:
            return {
                "signal": "BUY",
                "reason": "Latest close broke above the opening range high.",
                "opening_high": opening_high,
                "opening_low": opening_low,
                "trigger_price": latest.close,
                "stop_price": opening_low,
                "risk_per_share": latest.close - opening_low,
            }

        if latest.close < opening_low:
            return {
                "signal": "SELL",
                "reason": "Latest close broke below the opening range low.",
                "opening_high": opening_high,
                "opening_low": opening_low,
                "trigger_price": latest.close,
                "stop_price": opening_high,
                "risk_per_share": opening_high - latest.close,
            }

        return {
            "signal": "HOLD",
            "reason": "Latest close is still inside the opening range.",
            "opening_high": opening_high,
            "opening_low": opening_low,
            "trigger_price": latest.close,
            "stop_price": None,
            "risk_per_share": 0,
        }

    @staticmethod
    def _hold(reason: str) -> dict:
        return {
            "signal": "HOLD",
            "reason": reason,
            "opening_high": None,
            "opening_low": None,
            "trigger_price": None,
            "stop_price": None,
            "risk_per_share": 0,
        }
