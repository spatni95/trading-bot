import os
from functools import lru_cache
from pathlib import Path

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderClass, OrderSide, TimeInForce
from alpaca.trading.requests import (
    MarketOrderRequest,
    StopLossRequest,
    TakeProfitRequest,
)


def _load_env_file() -> None:
    env_path = Path(__file__).resolve().parents[3] / ".env"
    try:
        from dotenv import load_dotenv

        load_dotenv(env_path)
        return
    except ModuleNotFoundError:
        pass

    if not env_path.exists():
        return

    for line in env_path.read_text().splitlines():
        if not line or line.strip().startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file()


class BrokerConfigurationError(RuntimeError):
    pass


def _alpaca_credentials() -> tuple[str | None, str | None]:
    api_key = os.getenv("ALPACA_API_KEY") or os.getenv("APCA_API_KEY_ID")
    secret_key = os.getenv("ALPACA_SECRET_KEY") or os.getenv("APCA_API_SECRET_KEY")
    return api_key, secret_key


@lru_cache
def get_trading_client() -> TradingClient:
    api_key, secret_key = _alpaca_credentials()

    if not api_key or not secret_key:
        raise BrokerConfigurationError(
            "Set ALPACA_API_KEY/ALPACA_SECRET_KEY or APCA_API_KEY_ID/APCA_API_SECRET_KEY before connecting to Alpaca."
        )

    return TradingClient(api_key, secret_key, paper=True)


@lru_cache
def get_historical_data_client() -> StockHistoricalDataClient:
    api_key, secret_key = _alpaca_credentials()

    if not api_key or not secret_key:
        raise BrokerConfigurationError(
            "Set ALPACA_API_KEY/ALPACA_SECRET_KEY or APCA_API_KEY_ID/APCA_API_SECRET_KEY before requesting Alpaca data."
        )

    return StockHistoricalDataClient(api_key, secret_key)


def get_paper_account() -> dict:
    account = get_trading_client().get_account()
    return {
        "id": str(account.id),
        "status": account.status,
        "currency": account.currency,
        "equity": float(account.equity),
        "cash": float(account.cash),
        "buying_power": float(account.buying_power),
        "paper": True,
    }


def submit_paper_bracket_order(
    symbol: str,
    side: str,
    qty: float,
    stop_price: float,
    take_profit_price: float,
) -> dict:
    order_side = OrderSide.BUY if side.upper() == "BUY" else OrderSide.SELL
    order = MarketOrderRequest(
        symbol=symbol.upper(),
        qty=qty,
        side=order_side,
        time_in_force=TimeInForce.DAY,
        order_class=OrderClass.BRACKET,
        take_profit=TakeProfitRequest(limit_price=take_profit_price),
        stop_loss=StopLossRequest(stop_price=stop_price),
    )

    submitted = get_trading_client().submit_order(order)
    return {
        "id": str(submitted.id),
        "client_order_id": submitted.client_order_id,
        "symbol": submitted.symbol,
        "side": submitted.side,
        "qty": float(submitted.qty),
        "status": submitted.status,
        "order_class": submitted.order_class,
        "paper": True,
    }
