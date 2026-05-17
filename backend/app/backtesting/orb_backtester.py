from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from alpaca.data.enums import DataFeed
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

from backend.app.broker.alpaca_client import get_historical_data_client
from backend.app.strategies.options_mapper import estimate_debit


EASTERN = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")

STRATEGY_NAMES = {
    "combo_confluence": "Disciplined Combo: ORB + VWAP + Momentum",
    "orb_breakout": "Opening Range Breakout",
    "orb_vwap_trend": "ORB + VWAP Trend Filter",
    "vwap_pullback": "VWAP Pullback",
    "range_reversal": "Opening Range Reversal",
    "momentum_scalp": "Momentum Scalp (premium % target)",
}


@dataclass(frozen=True)
class ORBBacktestConfig:
    symbol: str = "SPY"
    start_date: date = date(2026, 4, 16)
    end_date: date = date(2026, 5, 16)
    capital: float = 500
    target_capital: float = 1500
    risk_percent: float = 1
    opening_minutes: int = 5
    session_minutes: int = 60
    reward_multiple: float = 1.5
    max_leverage: float = 4
    strategy: str = "combo_confluence"
    min_win_rate: float = 0
    instrument: str = "stock"
    option_structure: str = "debit_spread"
    target_delta: float = 0.4
    spread_width: float = 2.0
    option_dte: int = 0
    premium_slippage_pct: float = 0.05
    theta_decay_per_minute: float = 0.002
    max_contracts: int = 2
    profit_target_percent: float = 15
    premium_stop_percent: float = 30


def run_orb_backtest(config: ORBBacktestConfig) -> dict:
    bars = _fetch_minute_bars(config)
    if not bars:
        return _empty_result(config, "No minute bars returned for the selected date range.")

    if config.strategy == "optimizer":
        return _run_optimizer(config, bars)

    return _run_single_strategy(config, bars)


def _run_optimizer(config: ORBBacktestConfig, bars: list[dict]) -> dict:
    candidates = []
    strategies = [
        "combo_confluence",
        "orb_vwap_trend",
        "vwap_pullback",
        "orb_breakout",
        "range_reversal",
    ]
    opening_windows = sorted({config.opening_minutes, 5, 10, 15})
    rewards = sorted({config.reward_multiple, 1, 1.5, 2, 2.5})

    for strategy in strategies:
        for opening_minutes in opening_windows:
            for reward_multiple in rewards:
                if opening_minutes >= config.session_minutes:
                    continue
                candidate_config = replace(
                    config,
                    strategy=strategy,
                    opening_minutes=opening_minutes,
                    reward_multiple=reward_multiple,
                )
                result = _run_single_strategy(candidate_config, bars)
                candidates.append(result)

    eligible = [
        result for result in candidates if result["win_rate"] >= config.min_win_rate
    ] or candidates
    best = max(
        eligible,
        key=lambda result: (
            result["ending_capital"],
            result["win_rate"],
            -result["max_drawdown_percent"],
            result["trade_count"],
        ),
    )
    best["optimizer_candidates"] = [
        {
            "strategy": result["strategy"],
            "opening_minutes": result["opening_minutes"],
            "reward_multiple": result["reward_multiple"],
            "ending_capital": result["ending_capital"],
            "pnl": result["pnl"],
            "win_rate": result["win_rate"],
            "max_drawdown_percent": result["max_drawdown_percent"],
            "trade_count": result["trade_count"],
        }
        for result in sorted(
            candidates,
            key=lambda result: result["ending_capital"],
            reverse=True,
        )[:10]
    ]
    best["summary"] = (
        "Optimizer selected the highest ending capital among disciplined actual-data "
        "strategy variants. Treat this as a backtest, not a forecast."
    )
    return best


def _run_single_strategy(config: ORBBacktestConfig, bars: list[dict]) -> dict:
    equity = config.capital
    peak_equity = config.capital
    max_drawdown = 0
    trades = []
    grouped = _group_by_session(bars, config.session_minutes)

    for session_date in sorted(grouped):
        session_bars = grouped[session_date]
        trade = _simulate_session(session_date, session_bars, equity, config)
        if not trade:
            continue

        equity += trade["pnl"]
        peak_equity = max(peak_equity, equity)
        if peak_equity > 0:
            max_drawdown = max(max_drawdown, (peak_equity - equity) / peak_equity)
        trade["equity_after"] = round(equity, 2)
        trades.append(trade)

    wins = [trade for trade in trades if trade["pnl"] > 0]
    losses = [trade for trade in trades if trade["pnl"] < 0]
    pnl = equity - config.capital

    instrument_label = "SPY options" if config.instrument == "options" else "SPY shares"

    return {
        "symbol": config.symbol.upper(),
        "instrument": config.instrument,
        "instrument_label": instrument_label,
        "option_structure": config.option_structure if config.instrument == "options" else None,
        "strategy": STRATEGY_NAMES.get(config.strategy, config.strategy),
        "strategy_key": config.strategy,
        "start_date": config.start_date.isoformat(),
        "end_date": config.end_date.isoformat(),
        "starting_capital": round(config.capital, 2),
        "target_capital": round(config.target_capital, 2),
        "ending_capital": round(equity, 2),
        "target_reached": equity >= config.target_capital,
        "pnl": round(pnl, 2),
        "return_percent": round((pnl / config.capital) * 100, 2),
        "trade_count": len(trades),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round((len(wins) / len(trades)) * 100, 2) if trades else 0,
        "average_trade": round(pnl / len(trades), 2) if trades else 0,
        "max_drawdown_percent": round(max_drawdown * 100, 2),
        "risk_percent": config.risk_percent,
        "opening_minutes": config.opening_minutes,
        "session_minutes": config.session_minutes,
        "reward_multiple": config.reward_multiple,
        "max_leverage": config.max_leverage,
        "target_delta": config.target_delta,
        "spread_width": config.spread_width,
        "option_dte": config.option_dte,
        "profit_target_percent": config.profit_target_percent,
        "trades": trades,
        "summary": (
            "Backtest uses actual one-minute historical SPY bars with options premium simulation."
            if config.instrument == "options"
            else "Backtest uses actual one-minute historical SPY bars."
        ),
    }


def _empty_result(config: ORBBacktestConfig, summary: str) -> dict:
    return {
        "symbol": config.symbol.upper(),
        "strategy": STRATEGY_NAMES.get(config.strategy, config.strategy),
        "start_date": config.start_date.isoformat(),
        "end_date": config.end_date.isoformat(),
        "starting_capital": config.capital,
        "target_capital": config.target_capital,
        "ending_capital": config.capital,
        "target_reached": False,
        "pnl": 0,
        "return_percent": 0,
        "trade_count": 0,
        "wins": 0,
        "losses": 0,
        "win_rate": 0,
        "average_trade": 0,
        "max_drawdown_percent": 0,
        "trades": [],
        "summary": summary,
    }


def _fetch_minute_bars(config: ORBBacktestConfig) -> list[dict]:
    start = datetime.combine(config.start_date, time(9, 30), EASTERN).astimezone(UTC)
    end = datetime.combine(config.end_date + timedelta(days=1), time(0, 0), EASTERN)
    end = end.astimezone(UTC)

    request = StockBarsRequest(
        symbol_or_symbols=config.symbol.upper(),
        timeframe=TimeFrame.Minute,
        start=start,
        end=end,
        feed=DataFeed.IEX,
    )
    response = get_historical_data_client().get_stock_bars(request)
    data_frame = response.df

    if data_frame is None or data_frame.empty:
        return []

    if "symbol" in data_frame.index.names:
        data_frame = data_frame.xs(config.symbol.upper(), level="symbol")

    bars = []
    for timestamp, row in data_frame.iterrows():
        bar_time = timestamp.to_pydatetime()
        if bar_time.tzinfo is None:
            bar_time = bar_time.replace(tzinfo=UTC)
        bar_time = bar_time.astimezone(EASTERN)
        volume = float(row["volume"]) if "volume" in row else 0
        bars.append(
            {
                "timestamp": bar_time,
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": volume,
            }
        )

    return bars


def _group_by_session(bars: list[dict], session_minutes: int) -> dict[date, list[dict]]:
    grouped = {}

    for bar in bars:
        timestamp = bar["timestamp"]
        session_open = datetime.combine(timestamp.date(), time(9, 30), EASTERN)
        session_close = session_open + timedelta(minutes=session_minutes)
        if session_open <= timestamp < session_close:
            grouped.setdefault(timestamp.date(), []).append(bar)

    for session_bars in grouped.values():
        _add_vwap(session_bars)

    return grouped


def _add_vwap(bars: list[dict]) -> None:
    cumulative_price_volume = 0
    cumulative_volume = 0

    for bar in bars:
        typical_price = (bar["high"] + bar["low"] + bar["close"]) / 3
        volume = max(bar.get("volume", 0), 1)
        cumulative_price_volume += typical_price * volume
        cumulative_volume += volume
        bar["vwap"] = cumulative_price_volume / cumulative_volume


def _simulate_session(
    session_date: date,
    bars: list[dict],
    equity: float,
    config: ORBBacktestConfig,
) -> dict | None:
    if len(bars) <= config.opening_minutes:
        return None

    opening_range = bars[: config.opening_minutes]
    trade_window = bars[config.opening_minutes : config.session_minutes]
    opening_high = max(bar["high"] for bar in opening_range)
    opening_low = min(bar["low"] for bar in opening_range)
    opening_mid = (opening_high + opening_low) / 2

    if config.strategy == "orb_breakout":
        return _simulate_orb_breakout(
            session_date, trade_window, opening_high, opening_low, equity, config
        )
    if config.strategy == "combo_confluence":
        return _simulate_combo_confluence(
            session_date,
            bars,
            trade_window,
            opening_high,
            opening_low,
            opening_mid,
            equity,
            config,
        )
    if config.strategy == "orb_vwap_trend":
        return _simulate_orb_vwap_trend(
            session_date, trade_window, opening_high, opening_low, opening_mid, equity, config
        )
    if config.strategy == "vwap_pullback":
        return _simulate_vwap_pullback(
            session_date, trade_window, opening_high, opening_low, equity, config
        )
    if config.strategy == "range_reversal":
        return _simulate_range_reversal(
            session_date, trade_window, opening_high, opening_low, opening_mid, equity, config
        )
    if config.strategy == "momentum_scalp":
        return _simulate_momentum_scalp(
            session_date, trade_window, opening_high, opening_low, equity, config
        )

    return None


def _simulate_combo_confluence(
    session_date: date,
    session_bars: list[dict],
    trade_window: list[dict],
    opening_high: float,
    opening_low: float,
    opening_mid: float,
    equity: float,
    config: ORBBacktestConfig,
) -> dict | None:
    opening_width = opening_high - opening_low
    if opening_width <= 0:
        return None

    session_open = session_bars[0]["open"]
    max_range_percent = 0.012
    if opening_width / session_open > max_range_percent:
        return None

    for index, bar in enumerate(trade_window):
        recent = trade_window[max(0, index - 2) : index + 1]
        momentum_up = len(recent) >= 3 and recent[-1]["close"] > recent[0]["close"]
        momentum_down = len(recent) >= 3 and recent[-1]["close"] < recent[0]["close"]
        vwap_rising = len(recent) >= 3 and recent[-1]["vwap"] >= recent[0]["vwap"]
        vwap_falling = len(recent) >= 3 and recent[-1]["vwap"] <= recent[0]["vwap"]
        above_vwap = bar["close"] > bar["vwap"] > opening_mid
        below_vwap = bar["close"] < bar["vwap"] < opening_mid
        bullish_break = bar["high"] > opening_high and bar["close"] > opening_high
        bearish_break = bar["low"] < opening_low and bar["close"] < opening_low

        if bullish_break and above_vwap and momentum_up and vwap_rising:
            stop_price = max(opening_low, bar["vwap"] - opening_width * 0.35)
            return _simulate_long(
                session_date,
                trade_window[index:],
                bar["close"],
                stop_price,
                equity,
                config,
                "combo_orb_vwap_momentum_long",
            )

        if bearish_break and below_vwap and momentum_down and vwap_falling:
            stop_price = min(opening_high, bar["vwap"] + opening_width * 0.35)
            return _simulate_short(
                session_date,
                trade_window[index:],
                bar["close"],
                stop_price,
                equity,
                config,
                "combo_orb_vwap_momentum_short",
            )

    return None


def _simulate_orb_breakout(
    session_date: date,
    trade_window: list[dict],
    opening_high: float,
    opening_low: float,
    equity: float,
    config: ORBBacktestConfig,
) -> dict | None:
    for index, bar in enumerate(trade_window):
        if bar["high"] > opening_high:
            return _simulate_long(
                session_date,
                trade_window[index:],
                opening_high,
                opening_low,
                equity,
                config,
                "opening_range_breakout",
            )
        if bar["low"] < opening_low:
            return _simulate_short(
                session_date,
                trade_window[index:],
                opening_low,
                opening_high,
                equity,
                config,
                "opening_range_breakdown",
            )
    return None


def _simulate_orb_vwap_trend(
    session_date: date,
    trade_window: list[dict],
    opening_high: float,
    opening_low: float,
    opening_mid: float,
    equity: float,
    config: ORBBacktestConfig,
) -> dict | None:
    for index, bar in enumerate(trade_window):
        if bar["high"] > opening_high and bar["close"] > bar["vwap"] > opening_mid:
            return _simulate_long(
                session_date,
                trade_window[index:],
                opening_high,
                max(opening_low, bar["vwap"] - 0.05),
                equity,
                config,
                "orb_vwap_long",
            )
        if bar["low"] < opening_low and bar["close"] < bar["vwap"] < opening_mid:
            return _simulate_short(
                session_date,
                trade_window[index:],
                opening_low,
                min(opening_high, bar["vwap"] + 0.05),
                equity,
                config,
                "orb_vwap_short",
            )
    return None


def _simulate_vwap_pullback(
    session_date: date,
    trade_window: list[dict],
    opening_high: float,
    opening_low: float,
    equity: float,
    config: ORBBacktestConfig,
) -> dict | None:
    long_breakout_seen = False
    short_breakdown_seen = False

    for index, bar in enumerate(trade_window):
        long_breakout_seen = long_breakout_seen or bar["high"] > opening_high
        short_breakdown_seen = short_breakdown_seen or bar["low"] < opening_low

        if long_breakout_seen and bar["low"] <= bar["vwap"] <= bar["close"]:
            stop_price = min(opening_low, bar["vwap"] - 0.08)
            return _simulate_long(
                session_date,
                trade_window[index:],
                bar["close"],
                stop_price,
                equity,
                config,
                "vwap_pullback_long",
            )

        if short_breakdown_seen and bar["high"] >= bar["vwap"] >= bar["close"]:
            stop_price = max(opening_high, bar["vwap"] + 0.08)
            return _simulate_short(
                session_date,
                trade_window[index:],
                bar["close"],
                stop_price,
                equity,
                config,
                "vwap_pullback_short",
            )

    return None


def _simulate_range_reversal(
    session_date: date,
    trade_window: list[dict],
    opening_high: float,
    opening_low: float,
    opening_mid: float,
    equity: float,
    config: ORBBacktestConfig,
) -> dict | None:
    failed_high = False
    failed_low = False

    for index, bar in enumerate(trade_window):
        failed_high = failed_high or bar["high"] > opening_high
        failed_low = failed_low or bar["low"] < opening_low

        if failed_high and bar["close"] < opening_high and bar["close"] < bar["vwap"]:
            return _simulate_short(
                session_date,
                trade_window[index:],
                bar["close"],
                max(opening_high, bar["high"]),
                equity,
                config,
                "failed_breakout_short",
                target_override=opening_mid,
            )

        if failed_low and bar["close"] > opening_low and bar["close"] > bar["vwap"]:
            return _simulate_long(
                session_date,
                trade_window[index:],
                bar["close"],
                min(opening_low, bar["low"]),
                equity,
                config,
                "failed_breakdown_long",
                target_override=opening_mid,
            )

    return None


def _simulate_long(
    session_date: date,
    remaining_bars: list[dict],
    entry_price: float,
    stop_price: float,
    equity: float,
    config: ORBBacktestConfig,
    setup: str,
    target_override: float | None = None,
) -> dict | None:
    if config.instrument == "options":
        return _simulate_long_options(
            session_date,
            remaining_bars,
            entry_price,
            stop_price,
            equity,
            config,
            setup,
            target_override,
        )

    risk_per_share = max(entry_price - stop_price, 0.01)
    qty = _position_size(equity, entry_price, risk_per_share, config)
    if qty <= 0:
        return None
    target_price = target_override or entry_price + risk_per_share * config.reward_multiple
    exit_price = remaining_bars[-1]["close"]
    exit_reason = "session_close"

    for bar in remaining_bars:
        if bar["low"] <= stop_price:
            exit_price = stop_price
            exit_reason = "stop"
            break
        if bar["high"] >= target_price:
            exit_price = target_price
            exit_reason = "target"
            break

    pnl = (exit_price - entry_price) * qty
    return _trade_result(session_date, "BUY", setup, qty, entry_price, stop_price, target_price, exit_price, exit_reason, pnl)


def _simulate_short(
    session_date: date,
    remaining_bars: list[dict],
    entry_price: float,
    stop_price: float,
    equity: float,
    config: ORBBacktestConfig,
    setup: str,
    target_override: float | None = None,
) -> dict | None:
    if config.instrument == "options":
        return _simulate_short_options(
            session_date,
            remaining_bars,
            entry_price,
            stop_price,
            equity,
            config,
            setup,
            target_override,
        )

    risk_per_share = max(stop_price - entry_price, 0.01)
    qty = _position_size(equity, entry_price, risk_per_share, config)
    if qty <= 0:
        return None
    target_price = target_override or entry_price - risk_per_share * config.reward_multiple
    exit_price = remaining_bars[-1]["close"]
    exit_reason = "session_close"

    for bar in remaining_bars:
        if bar["high"] >= stop_price:
            exit_price = stop_price
            exit_reason = "stop"
            break
        if bar["low"] <= target_price:
            exit_price = target_price
            exit_reason = "target"
            break

    pnl = (entry_price - exit_price) * qty
    return _trade_result(session_date, "SELL", setup, qty, entry_price, stop_price, target_price, exit_price, exit_reason, pnl)


def _simulate_momentum_scalp(
    session_date: date,
    trade_window: list[dict],
    opening_high: float,
    opening_low: float,
    equity: float,
    config: ORBBacktestConfig,
) -> dict | None:
    if len(trade_window) < 3:
        return None

    for index in range(2, len(trade_window)):
        bar = trade_window[index]
        prior = trade_window[index - 1]
        prior2 = trade_window[index - 2]
        momentum_up = (
            bar["close"] > bar["open"]
            and bar["close"] > prior["close"] > prior2["close"]
            and bar["close"] > bar["vwap"]
        )
        momentum_down = (
            bar["close"] < bar["open"]
            and bar["close"] < prior["close"] < prior2["close"]
            and bar["close"] < bar["vwap"]
        )

        if momentum_up:
            stop_price = max(opening_low, bar["vwap"] - 0.12)
            return _simulate_momentum_options_exit(
                session_date,
                trade_window[index:],
                bar["close"],
                stop_price,
                equity,
                config,
                bullish=True,
                setup="momentum_scalp_long",
            )

        if momentum_down:
            stop_price = min(opening_high, bar["vwap"] + 0.12)
            return _simulate_momentum_options_exit(
                session_date,
                trade_window[index:],
                bar["close"],
                stop_price,
                equity,
                config,
                bullish=False,
                setup="momentum_scalp_short",
            )

    return None


def _simulate_momentum_options_exit(
    session_date: date,
    remaining_bars: list[dict],
    entry_price: float,
    stop_price: float,
    equity: float,
    config: ORBBacktestConfig,
    *,
    bullish: bool,
    setup: str,
) -> dict | None:
    active_config = (
        config if config.instrument == "options" else replace(config, instrument="options")
    )

    resolved = _resolve_options_position(equity, entry_price, active_config)
    if not resolved or not remaining_bars:
        return None

    contracts, debit = resolved
    premium_cost = debit * 100 * contracts
    profit_goal = premium_cost * (active_config.profit_target_percent / 100)
    stop_floor = -premium_cost * (active_config.premium_stop_percent / 100)

    exit_price = remaining_bars[-1]["close"]
    exit_reason = "session_close"
    exit_pnl = 0.0
    minutes_held = len(remaining_bars)

    for index, bar in enumerate(remaining_bars):
        check_price = bar["high"] if bullish else bar["low"]
        stop_check = bar["low"] if bullish else bar["high"]
        minutes_held = index + 1

        pnl_at_check = _options_pnl(
            bullish=bullish,
            entry_underlying=entry_price,
            exit_underlying=check_price,
            contracts=contracts,
            config=active_config,
            minutes_held=minutes_held,
            debit_override=debit,
        )
        if pnl_at_check >= profit_goal:
            exit_price = check_price
            exit_reason = f"profit_{int(active_config.profit_target_percent)}pct"
            exit_pnl = pnl_at_check
            break

        pnl_at_stop = _options_pnl(
            bullish=bullish,
            entry_underlying=entry_price,
            exit_underlying=stop_check,
            contracts=contracts,
            config=active_config,
            minutes_held=minutes_held,
            debit_override=debit,
        )
        if pnl_at_stop <= stop_floor:
            exit_price = stop_check
            exit_reason = "premium_stop"
            exit_pnl = pnl_at_stop
            break

        if bullish and bar["low"] <= stop_price:
            exit_price = stop_price
            exit_reason = "underlying_stop"
            exit_pnl = _options_pnl(
                bullish=True,
                entry_underlying=entry_price,
                exit_underlying=exit_price,
                contracts=contracts,
                config=active_config,
                minutes_held=minutes_held,
                debit_override=debit,
            )
            break
        if not bullish and bar["high"] >= stop_price:
            exit_price = stop_price
            exit_reason = "underlying_stop"
            exit_pnl = _options_pnl(
                bullish=False,
                entry_underlying=entry_price,
                exit_underlying=exit_price,
                contracts=contracts,
                config=active_config,
                minutes_held=minutes_held,
                debit_override=debit,
            )
            break

    if exit_reason == "session_close":
        exit_pnl = _options_pnl(
            bullish=bullish,
            entry_underlying=entry_price,
            exit_underlying=exit_price,
            contracts=contracts,
            config=active_config,
            minutes_held=minutes_held,
            debit_override=debit,
        )

    target_premium = debit * (1 + active_config.profit_target_percent / 100)
    return _options_trade_result(
        session_date,
        "CALL" if bullish else "PUT",
        setup,
        contracts,
        entry_price,
        stop_price,
        target_premium,
        exit_price,
        exit_reason,
        exit_pnl,
        debit,
        active_config,
        profit_target_percent=active_config.profit_target_percent,
    )


def _resolve_options_position(
    equity: float,
    entry_price: float,
    config: ORBBacktestConfig,
) -> tuple[int, float] | None:
    debit = estimate_debit(
        entry_price,
        config.option_structure,
        config.target_delta,
        config.spread_width,
        config.option_dte,
    )
    risk_budget = equity * (config.risk_percent / 100)
    if risk_budget <= 0:
        return None

    max_loss_per_contract = debit * 100
    if max_loss_per_contract > risk_budget:
        debit = risk_budget / 100
        max_loss_per_contract = debit * 100

    if max_loss_per_contract <= 0:
        return None

    contracts = max(int(risk_budget / max_loss_per_contract), 1)

    contracts = min(max(contracts, 0), config.max_contracts)
    if contracts <= 0:
        return None

    return contracts, debit


def _options_contracts(equity: float, entry_price: float, config: ORBBacktestConfig) -> int:
    resolved = _resolve_options_position(equity, entry_price, config)
    return resolved[0] if resolved else 0


def _options_pnl(
    *,
    bullish: bool,
    entry_underlying: float,
    exit_underlying: float,
    contracts: int,
    config: ORBBacktestConfig,
    minutes_held: int,
    debit_override: float | None = None,
) -> float:
    move = exit_underlying - entry_underlying if bullish else entry_underlying - exit_underlying
    delta = config.target_delta
    if config.option_structure == "debit_spread":
        delta *= 0.65

    debit = debit_override or estimate_debit(
        entry_underlying,
        config.option_structure,
        config.target_delta,
        config.spread_width,
        config.option_dte,
    )
    gross = move * delta * 100 * contracts
    slippage = debit * 100 * contracts * config.premium_slippage_pct
    theta = debit * 100 * contracts * config.theta_decay_per_minute * minutes_held
    pnl = gross - slippage - theta

    if config.option_structure == "debit_spread":
        max_loss = debit * 100 * contracts
        max_gain = max(config.spread_width - debit, 0) * 100 * contracts
        pnl = max(-max_loss, min(pnl, max_gain))

    return pnl


def _simulate_long_options(
    session_date: date,
    remaining_bars: list[dict],
    entry_price: float,
    stop_price: float,
    equity: float,
    config: ORBBacktestConfig,
    setup: str,
    target_override: float | None = None,
) -> dict | None:
    contracts = _options_contracts(equity, entry_price, config)
    if contracts <= 0:
        return None

    risk_per_share = max(entry_price - stop_price, 0.01)
    target_price = target_override or entry_price + risk_per_share * config.reward_multiple
    exit_price = remaining_bars[-1]["close"]
    exit_reason = "session_close"
    minutes_held = len(remaining_bars)

    for index, bar in enumerate(remaining_bars):
        if bar["low"] <= stop_price:
            exit_price = stop_price
            exit_reason = "stop"
            minutes_held = index + 1
            break
        if bar["high"] >= target_price:
            exit_price = target_price
            exit_reason = "target"
            minutes_held = index + 1
            break

    pnl = _options_pnl(
        bullish=True,
        entry_underlying=entry_price,
        exit_underlying=exit_price,
        contracts=contracts,
        config=config,
        minutes_held=minutes_held,
    )
    debit = estimate_debit(
        entry_price,
        config.option_structure,
        config.target_delta,
        config.spread_width,
        config.option_dte,
    )
    return _options_trade_result(
        session_date,
        "CALL",
        setup,
        contracts,
        entry_price,
        stop_price,
        target_price,
        exit_price,
        exit_reason,
        pnl,
        debit,
        config,
    )


def _simulate_short_options(
    session_date: date,
    remaining_bars: list[dict],
    entry_price: float,
    stop_price: float,
    equity: float,
    config: ORBBacktestConfig,
    setup: str,
    target_override: float | None = None,
) -> dict | None:
    contracts = _options_contracts(equity, entry_price, config)
    if contracts <= 0:
        return None

    risk_per_share = max(stop_price - entry_price, 0.01)
    target_price = target_override or entry_price - risk_per_share * config.reward_multiple
    exit_price = remaining_bars[-1]["close"]
    exit_reason = "session_close"
    minutes_held = len(remaining_bars)

    for index, bar in enumerate(remaining_bars):
        if bar["high"] >= stop_price:
            exit_price = stop_price
            exit_reason = "stop"
            minutes_held = index + 1
            break
        if bar["low"] <= target_price:
            exit_price = target_price
            exit_reason = "target"
            minutes_held = index + 1
            break

    pnl = _options_pnl(
        bullish=False,
        entry_underlying=entry_price,
        exit_underlying=exit_price,
        contracts=contracts,
        config=config,
        minutes_held=minutes_held,
    )
    debit = estimate_debit(
        entry_price,
        config.option_structure,
        config.target_delta,
        config.spread_width,
        config.option_dte,
    )
    return _options_trade_result(
        session_date,
        "PUT",
        setup,
        contracts,
        entry_price,
        stop_price,
        target_price,
        exit_price,
        exit_reason,
        pnl,
        debit,
        config,
    )


def _options_trade_result(
    session_date: date,
    option_side: str,
    setup: str,
    contracts: int,
    entry_price: float,
    stop_price: float,
    target_price: float,
    exit_price: float,
    exit_reason: str,
    pnl: float,
    debit: float,
    config: ORBBacktestConfig,
    profit_target_percent: float | None = None,
) -> dict:
    max_loss = debit * 100 * contracts
    max_gain = (
        max(config.spread_width - debit, 0) * 100 * contracts
        if config.option_structure == "debit_spread"
        else max_loss * config.reward_multiple
    )
    return {
        "date": session_date.isoformat(),
        "side": option_side,
        "setup": setup,
        "qty": contracts,
        "contracts": contracts,
        "structure": config.option_structure,
        "entry_debit": round(debit, 2),
        "entry_price": round(entry_price, 2),
        "stop_price": round(stop_price, 2),
        "target_price": round(target_price, 2),
        "exit_price": round(exit_price, 2),
        "exit_reason": exit_reason,
        "planned_risk": round(max_loss, 2),
        "planned_reward": round(max_gain, 2),
        "pnl": round(pnl, 2),
        "profit_target_percent": profit_target_percent,
    }


def _position_size(
    equity: float,
    entry_price: float,
    risk_per_share: float,
    config: ORBBacktestConfig,
) -> int:
    risk_budget = equity * (config.risk_percent / 100)
    risk_qty = int(risk_budget / risk_per_share)
    leverage_qty = int((equity * config.max_leverage) / entry_price)
    return max(min(risk_qty, leverage_qty), 0)


def _trade_result(
    session_date: date,
    side: str,
    setup: str,
    qty: int,
    entry_price: float,
    stop_price: float,
    target_price: float,
    exit_price: float,
    exit_reason: str,
    pnl: float,
) -> dict:
    planned_risk = abs(entry_price - stop_price) * qty
    planned_reward = abs(target_price - entry_price) * qty
    return {
        "date": session_date.isoformat(),
        "side": side,
        "setup": setup,
        "qty": qty,
        "entry_price": round(entry_price, 2),
        "stop_price": round(stop_price, 2),
        "target_price": round(target_price, 2),
        "exit_price": round(exit_price, 2),
        "exit_reason": exit_reason,
        "planned_risk": round(planned_risk, 2),
        "planned_reward": round(planned_reward, 2),
        "pnl": round(pnl, 2),
    }
