from datetime import date, datetime, timedelta

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.app.backtesting.orb_backtester import ORBBacktestConfig, run_orb_backtest
from backend.app.backtesting.presets import (
    BEGINNER_OPTIONS_PRESET,
    MOMENTUM_SCALP_PRESET,
    PARAMETER_GUIDE,
)
from backend.app.broker.alpaca_client import (
    BrokerConfigurationError,
    get_paper_account,
    submit_paper_bracket_order,
)
from backend.app.broker.alpaca_options_client import describe_options_order
from backend.app.risk.options_risk import (
    OptionsAccountState,
    OptionsRiskEngine,
    OptionsTradeCandidate,
)
from backend.app.risk.risk_client import (
    AccountState,
    RiskEngine,
    RiskPlan,
    TradeCandidate,
)
from backend.app.strategies.options_mapper import OptionsTradePlan, map_orb_signal_to_options
from backend.app.strategies.orb_strategy import Candle, ORBStrategy
from backend.app.websocket.websocket import router as websocket_router


app = FastAPI(
    title="SPY Intraday Trading Bot API",
    description="Risk-first APIs for SPY first-hour stock and options intraday workflows.",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:5175",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
    ],
    allow_origin_regex=r"http://(127\.0\.0\.1|localhost):51[0-9]{2}",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(websocket_router)

risk_engine = RiskEngine()
options_risk_engine = OptionsRiskEngine()
orb_strategy = ORBStrategy(opening_candle_count=5)


class RiskPlanRequest(BaseModel):
    capital: float = Field(default=500, gt=0)
    target: float = Field(default=1500, gt=0)
    spy_price: float = Field(default=620, gt=0)
    risk_percent: float = Field(default=1, ge=0.1, le=10)
    daily_loss_percent: float = Field(default=3, ge=0.1, le=20)
    stop_distance: float = Field(default=0.45, gt=0)
    reward_multiple: float = Field(default=1.5, gt=0)
    win_rate: float = Field(default=48, ge=0, le=100)
    trades_per_day: int = Field(default=2, ge=1, le=20)
    start_date: date = Field(default=date(2026, 5, 16))
    end_date: date = Field(default=date(2026, 12, 31))


class CandleRequest(BaseModel):
    timestamp: datetime
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)
    volume: float = Field(default=0, ge=0)


class ORBSignalRequest(BaseModel):
    candles: list[CandleRequest] = Field(min_length=1)


class TradeValidationRequest(BaseModel):
    equity: float = Field(default=500, gt=0)
    daily_loss: float = Field(default=0, ge=0)
    open_positions: int = Field(default=0, ge=0)
    symbol: str = Field(default="SPY", min_length=1)
    side: str = Field(default="BUY", min_length=1)
    qty: float = Field(gt=0)
    entry_price: float = Field(gt=0)
    stop_price: float = Field(gt=0)
    risk_percent: float = Field(default=1, ge=0.1, le=10)
    daily_loss_percent: float = Field(default=3, ge=0.1, le=20)
    max_open_positions: int = Field(default=1, ge=1, le=10)


class PaperOrderRequest(BaseModel):
    symbol: str = Field(default="SPY", min_length=1)
    side: str = Field(default="BUY", pattern="^(BUY|SELL)$")
    qty: float = Field(gt=0)
    entry_price: float = Field(gt=0)
    stop_price: float = Field(gt=0)
    take_profit_price: float = Field(gt=0)
    equity: float = Field(default=500, gt=0)
    daily_loss: float = Field(default=0, ge=0)
    open_positions: int = Field(default=0, ge=0)
    risk_percent: float = Field(default=1, ge=0.1, le=10)
    daily_loss_percent: float = Field(default=3, ge=0.1, le=20)
    confirm_paper_order: bool = False


class BacktestRequest(BaseModel):
    symbol: str = Field(default="SPY", min_length=1)
    start_date: date = Field(default_factory=lambda: date.today() - timedelta(days=30))
    end_date: date = Field(default_factory=date.today)
    capital: float = Field(default=500, gt=0)
    target_capital: float = Field(default=700, gt=0)
    risk_percent: float = Field(default=1, ge=0.1, le=100)
    opening_minutes: int = Field(default=5, ge=1, le=30)
    session_minutes: int = Field(default=60, ge=10, le=120)
    reward_multiple: float = Field(default=1.5, gt=0, le=10)
    max_leverage: float = Field(default=4, ge=1, le=4)
    strategy: str = Field(default="combo_confluence")
    min_win_rate: float = Field(default=0, ge=0, le=100)
    instrument: str = Field(default="options", pattern="^(stock|options)$")
    option_structure: str = Field(default="debit_spread", pattern="^(debit_spread|long_option)$")
    target_delta: float = Field(default=0.4, ge=0.2, le=0.6)
    spread_width: float = Field(default=2.0, ge=0.5, le=10)
    option_dte: int = Field(default=0, ge=0, le=5)
    premium_slippage_pct: float = Field(default=0.05, ge=0, le=0.25)
    theta_decay_per_minute: float = Field(default=0.002, ge=0, le=0.02)
    max_contracts: int = Field(default=1, ge=1, le=10)
    profit_target_percent: float = Field(default=15, ge=5, le=50)
    premium_stop_percent: float = Field(default=30, ge=10, le=100)


class OptionsSignalRequest(BaseModel):
    candles: list[CandleRequest] = Field(min_length=1)
    equity: float = Field(default=500, gt=0)
    structure: str = Field(default="debit_spread", pattern="^(debit_spread|long_option)$")
    target_delta: float = Field(default=0.4, ge=0.2, le=0.6)
    spread_width: float = Field(default=2.0, ge=0.5, le=10)
    option_dte: int = Field(default=0, ge=0, le=5)
    risk_percent: float = Field(default=1, ge=0.1, le=10)
    reward_multiple: float = Field(default=1.5, gt=0, le=10)
    max_contracts: int = Field(default=2, ge=1, le=10)


class OptionsValidationRequest(BaseModel):
    equity: float = Field(default=500, gt=0)
    daily_loss: float = Field(default=0, ge=0)
    open_positions: int = Field(default=0, ge=0)
    symbol: str = Field(default="SPY", min_length=1)
    contracts: int = Field(gt=0)
    max_loss: float = Field(gt=0)
    structure: str = Field(default="debit_spread", pattern="^(debit_spread|long_option)$")
    risk_percent: float = Field(default=1, ge=0.1, le=10)
    daily_loss_percent: float = Field(default=3, ge=0.1, le=20)
    max_contracts: int = Field(default=2, ge=1, le=10)


@app.get("/")
async def root():
    return {
        "status": "Trading Bot Running",
        "mode": "paper-first",
        "supported_symbol": "SPY",
        "instruments": ["stock", "options"],
    }


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/backtest/presets")
async def backtest_presets():
    return {
        "recommended": BEGINNER_OPTIONS_PRESET,
        "momentum_scalp": MOMENTUM_SCALP_PRESET,
        "parameter_guide": PARAMETER_GUIDE,
        "monthly_goal_example": {
            "start": 500,
            "target": 700,
            "required_return_percent": 40,
            "note": "Backtests show what happened historically; they do not promise future results.",
        },
    }


@app.post("/backtest/compare")
async def compare_strategies(payload: BacktestRequest):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="end_date must be after start_date.")

    strategies = [
        "combo_confluence",
        "orb_vwap_trend",
        "vwap_pullback",
        "orb_breakout",
        "range_reversal",
    ]
    results = []

    try:
        for strategy in strategies:
            result = run_orb_backtest(
                _backtest_config_from_request(payload, strategy=strategy)
            )
            results.append(_comparison_row(strategy, result))

        for target in (10, 15, 20):
            result = run_orb_backtest(
                _backtest_config_from_request(
                    payload,
                    strategy="momentum_scalp",
                    profit_target_percent=target,
                )
            )
            results.append(
                _comparison_row(
                    f"momentum_scalp_{target}pct",
                    result,
                    label=f"Momentum scalp @ {target}% premium exit",
                )
            )

        ranked = sorted(results, key=lambda row: row["ending_capital"], reverse=True)
        return {
            "symbol": payload.symbol.upper(),
            "instrument": payload.instrument,
            "start_date": payload.start_date.isoformat(),
            "end_date": payload.end_date.isoformat(),
            "starting_capital": payload.capital,
            "target_capital": payload.target_capital,
            "results": ranked,
            "best": ranked[0] if ranked else None,
            "summary": "Compared ORB strategies plus momentum scalp at 10%, 15%, and 20% premium exits.",
        }
    except BrokerConfigurationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Compare backtest failed: {exc}") from exc


def _backtest_config_from_request(
    payload: BacktestRequest,
    *,
    strategy: str | None = None,
    profit_target_percent: float | None = None,
) -> ORBBacktestConfig:
    return ORBBacktestConfig(
        symbol=payload.symbol,
        start_date=payload.start_date,
        end_date=payload.end_date,
        capital=payload.capital,
        target_capital=payload.target_capital,
        risk_percent=payload.risk_percent,
        opening_minutes=payload.opening_minutes,
        session_minutes=payload.session_minutes,
        reward_multiple=payload.reward_multiple,
        max_leverage=payload.max_leverage,
        strategy=strategy or payload.strategy,
        min_win_rate=payload.min_win_rate,
        instrument=payload.instrument,
        option_structure=payload.option_structure,
        target_delta=payload.target_delta,
        spread_width=payload.spread_width,
        option_dte=payload.option_dte,
        premium_slippage_pct=payload.premium_slippage_pct,
        theta_decay_per_minute=payload.theta_decay_per_minute,
        max_contracts=payload.max_contracts,
        profit_target_percent=profit_target_percent or payload.profit_target_percent,
        premium_stop_percent=payload.premium_stop_percent,
    )


def _comparison_row(
    strategy_key: str,
    result: dict,
    label: str | None = None,
) -> dict:
    return {
        "strategy_key": strategy_key,
        "strategy": label or result.get("strategy"),
        "ending_capital": result.get("ending_capital"),
        "pnl": result.get("pnl"),
        "return_percent": result.get("return_percent"),
        "target_reached": result.get("target_reached"),
        "trade_count": result.get("trade_count"),
        "win_rate": result.get("win_rate"),
        "max_drawdown_percent": result.get("max_drawdown_percent"),
        "profit_target_percent": result.get("profit_target_percent"),
    }


@app.get("/bot/rules")
async def bot_rules():
    return {
        "symbol": "SPY",
        "session": "first hour after US market open",
        "strategy": "opening range breakout",
        "live_trading": "disabled until paper-trading proves positive expectancy",
        "instruments": {
            "stock": "Share bracket orders on SPY breakouts.",
            "options": "0-1 DTE calls/puts or debit spreads mapped from ORB signals.",
        },
        "risk_rules": [
            "Risk no more than 1% of equity per trade.",
            "Stop trading after 3% daily drawdown.",
            "Use bracket orders with a hard stop for stocks.",
            "For options, size by max premium at risk (debit x 100 x contracts).",
            "Allow one open SPY position at a time.",
            "Flat options by end of first-hour window.",
            "Reject trades that need forced leverage for the configured account.",
        ],
    }


@app.get("/broker/paper-account")
async def paper_account():
    try:
        return get_paper_account()
    except BrokerConfigurationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Alpaca account request failed: {exc}") from exc


@app.post("/risk/spy-plan")
async def calculate_spy_plan(plan: RiskPlanRequest):
    return risk_engine.calculate_plan(
        RiskPlan(
            capital=plan.capital,
            target=plan.target,
            spy_price=plan.spy_price,
            risk_percent=plan.risk_percent,
            daily_loss_percent=plan.daily_loss_percent,
            stop_distance=plan.stop_distance,
            reward_multiple=plan.reward_multiple,
            win_rate=plan.win_rate,
            trades_per_day=plan.trades_per_day,
            start_date=plan.start_date,
            end_date=plan.end_date,
        )
    )


@app.post("/strategy/options/signal")
async def generate_options_signal(payload: OptionsSignalRequest):
    candles = [
        Candle(
            timestamp=candle.timestamp,
            open=candle.open,
            high=candle.high,
            low=candle.low,
            close=candle.close,
            volume=candle.volume,
        )
        for candle in payload.candles
    ]
    signal = orb_strategy.generate_signal(candles)
    mapped = map_orb_signal_to_options(
        signal,
        payload.equity,
        structure=payload.structure,
        target_delta=payload.target_delta,
        spread_width=payload.spread_width,
        option_dte=payload.option_dte,
        risk_percent=payload.risk_percent,
        reward_multiple=payload.reward_multiple,
        max_contracts=payload.max_contracts,
    )
    response = {"signal": signal, **mapped}
    if mapped["approved"] and mapped["plan"]:
        response["order_description"] = describe_options_order(
            OptionsTradePlan(**mapped["plan"])
        )
    return response


@app.post("/trade/validate-options")
async def validate_options_trade(payload: OptionsValidationRequest):
    return options_risk_engine.validate_trade(
        account=OptionsAccountState(
            equity=payload.equity,
            daily_loss=payload.daily_loss,
            open_positions=payload.open_positions,
        ),
        trade=OptionsTradeCandidate(
            symbol=payload.symbol,
            contracts=payload.contracts,
            max_loss=payload.max_loss,
            structure=payload.structure,
        ),
        risk_percent=payload.risk_percent,
        daily_loss_percent=payload.daily_loss_percent,
        max_contracts=payload.max_contracts,
    )


@app.post("/strategy/orb/signal")
async def generate_orb_signal(payload: ORBSignalRequest):
    candles = [
        Candle(
            timestamp=candle.timestamp,
            open=candle.open,
            high=candle.high,
            low=candle.low,
            close=candle.close,
            volume=candle.volume,
        )
        for candle in payload.candles
    ]
    return orb_strategy.generate_signal(candles)


@app.post("/trade/validate")
async def validate_trade(payload: TradeValidationRequest):
    return risk_engine.validate_trade(
        account=AccountState(
            equity=payload.equity,
            daily_loss=payload.daily_loss,
            open_positions=payload.open_positions,
        ),
        trade=TradeCandidate(
            symbol=payload.symbol,
            side=payload.side,
            qty=payload.qty,
            entry_price=payload.entry_price,
            stop_price=payload.stop_price,
        ),
        risk_percent=payload.risk_percent,
        daily_loss_percent=payload.daily_loss_percent,
        max_open_positions=payload.max_open_positions,
    )


@app.post("/broker/paper-order")
async def paper_order(payload: PaperOrderRequest):
    validation = risk_engine.validate_trade(
        account=AccountState(
            equity=payload.equity,
            daily_loss=payload.daily_loss,
            open_positions=payload.open_positions,
        ),
        trade=TradeCandidate(
            symbol=payload.symbol,
            side=payload.side,
            qty=payload.qty,
            entry_price=payload.entry_price,
            stop_price=payload.stop_price,
        ),
        risk_percent=payload.risk_percent,
        daily_loss_percent=payload.daily_loss_percent,
        max_open_positions=1,
    )

    if not validation["approved"]:
        raise HTTPException(status_code=400, detail=validation)
    if not payload.confirm_paper_order:
        return {
            "submitted": False,
            "paper": True,
            "message": "Set confirm_paper_order=true to submit this paper order.",
            "validation": validation,
        }

    try:
        order = submit_paper_bracket_order(
            symbol=payload.symbol,
            side=payload.side,
            qty=payload.qty,
            stop_price=payload.stop_price,
            take_profit_price=payload.take_profit_price,
        )
        return {"submitted": True, "order": order, "validation": validation}
    except BrokerConfigurationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Alpaca order failed: {exc}") from exc


@app.post("/backtest/orb")
async def backtest_orb(payload: BacktestRequest):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="end_date must be after start_date.")

    try:
        return run_orb_backtest(_backtest_config_from_request(payload))
    except BrokerConfigurationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Backtest data request failed: {exc}") from exc
