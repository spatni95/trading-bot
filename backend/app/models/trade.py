from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String

from backend.app.database.db import Base


class Trade(Base):
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(16), nullable=False, index=True)
    side = Column(String(8), nullable=False)
    qty = Column(Float, nullable=False)
    entry_price = Column(Float, nullable=False)
    stop_price = Column(Float)
    exit_price = Column(Float)
    pnl = Column(Float, default=0)
    status = Column(String(24), default="PLANNED", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
