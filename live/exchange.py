# live/exchange.py

from __future__ import annotations

import requests
from typing import Optional, Dict, Any, List

from config.settings import Settings
from api.auth import BithumbAuth
from api.account import AccountAPI
from api.order import OrderAPI
from api.market import MarketAPI


def round_tick(price: float) -> float:
    """
    임시 대응: KRW-SOL 주문 가격을 100원 단위로 내림 적용.
    향후 실제 마켓 호가 테이블로 대체 권장.
    """
    p = float(price)
    step = 100.0
    q = (int(p // step)) * step
    return float(q)


class ExchangeClient:
    """
    LiveTrader용 거래소 어댑터. api/* 호출 위임.
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str, sandbox: bool = False):
        Settings.BASE_URL = base_url.rstrip("/")
        self.sandbox = sandbox
        self.auth = BithumbAuth(api_key, api_secret)
        self.account = AccountAPI(self.auth)
        self.order = OrderAPI(self.auth)
        self.market = MarketAPI(self.auth)

    # 잔고
    def get_balance(self, currency: Optional[str] = None):
        accounts = self.account.get_balance(None if currency is None else currency)  # [attached_file:2]
        if accounts is None:
            return None
        if currency:
            return accounts
        mapped: Dict[str, Dict[str, Any]] = {}
        if isinstance(accounts, list):
            for acc in accounts:
                if isinstance(acc, dict) and acc.get("currency"):
                    mapped[acc["currency"]] = acc
        elif isinstance(accounts, dict) and "currency" in accounts:
            mapped[accounts["currency"]] = accounts
        else:
            return accounts
        return mapped  # [attached_file:2]

    def get_order_chance(self, market: str):
        return self.account.get_order_chance(market)  # [attached_file:2]

    # 시세
    def get_ticker(self, market: str):
        url = f"{Settings.BASE_URL}/v1/ticker"
        params = {"markets": market}
        try:
            res = requests.get(url, params=params, timeout=5)
            res.raise_for_status()
            data = res.json()
            if isinstance(data, list) and data:
                price = float(data[0].get("trade_price") or data[0].get("price") or 0)
            elif isinstance(data, dict):
                price = float(data.get("trade_price") or data.get("price") or 0)
            else:
                raise ValueError("Empty ticker response")
            return {"market": market, "price": price}
        except requests.RequestException as e:
            print(f"❌ 티커 조회 실패: {e}")
            return None

    # 내부 유틸
    def _safe_id(self, res: Any) -> Optional[str]:
        if not isinstance(res, dict):
            return None
        return res.get("uuid") or res.get("order_id") or res.get("id")

    # 주문
    def place_market_buy(self, market: str, krw_amount: float) -> Dict[str, Any]:
        try:
            res = self.order.create_order(market, side='bid', volume=None, price=krw_amount, ord_type='price')  # [attached_file:5]
            return {"id": self._safe_id(res), "raw": res}
        except Exception as e:
            print(f"❌ place_market_buy 실패: {e}")
            return {"id": None, "error": str(e)}

    def place_limit_buy(self, market: str, price: float, volume: float) -> Dict[str, Any]:
        price = round_tick(price)
        try:
            res = self.order.create_order(market, side='bid', volume=volume, price=price, ord_type='limit')  # [attached_file:5]
            return {"id": self._safe_id(res), "raw": res}
        except Exception as e:
            print(f"❌ place_limit_buy 실패: {e}")
            return {"id": None, "error": str(e)}

    def place_limit_sell(self, market: str, price: float, volume: float) -> Dict[str, Any]:
        price = round_tick(price)
        try:
            res = self.order.create_order(market, side='ask', volume=volume, price=price, ord_type='limit')  # [attached_file:5]
            return {"id": self._safe_id(res), "raw": res}
        except Exception as e:
            print(f"❌ place_limit_sell 실패: {e}")
            return {"id": None, "error": str(e)}

    def cancel_order(self, market: str, order_id: str) -> Dict[str, Any]:
        try:
            res = self.order.cancel_order(order_id)  # [attached_file:5]
            return {"id": order_id, "status": (res.get("state") or res.get("status")), "raw": res}
        except Exception as e:
            print(f"❌ cancel_order 실패: {e}")
            return {"id": order_id, "error": str(e)}

    def get_open_orders(self, market: str) -> List[Dict[str, Any]]:
        try:
            raw = self.order.get_pending_orders(market) if hasattr(self.order, "get_pending_orders") else self.market.get_pending_orders(market)  # [attached_file:5][attached_file:4]
        except Exception as e:
            print(f"❌ get_open_orders 실패: {e}")
            return []
        items: List[Dict[str, Any]] = []
        if not raw:
            return items
        for od in raw:
            items.append({
                "id": od.get("uuid") or od.get("order_id") or od.get("id"),
                "price": float(od.get("price") or 0),
                "volume": float(od.get("volume") or od.get("remaining_volume") or 0),
                "side": od.get("side"),
            })
        return items

    def get_order(self, order_id: str) -> Dict[str, Any]:
        try:
            return self.order.get_order(order_id)  # [attached_file:5]
        except Exception as e:
            print(f"❌ get_order 실패: {e}")
            return {}

    def get_fills(self, market: str, order_id: str) -> List[Dict[str, float]]:
        try:
            if hasattr(self.order, "get_order_trades"):
                trades = self.order.get_order_trades(order_id)  # (가정) [attached_file:5]
            else:
                detail = self.order.get_order(order_id)  # [attached_file:5]
                trades = detail.get("trades") or detail.get("fills") or []
        except Exception as e:
            print(f"❌ get_fills 실패: {e}")
            trades = []

        fills: List[Dict[str, float]] = []
        for t in trades or []:
            try:
                price = float(t.get("price") or 0)
                vol = float(t.get("volume") or t.get("executed_volume") or 0)
            except Exception:
                price, vol = 0.0, 0.0
            if vol > 0:
                fills.append({"price": price, "volume": vol})
        return fills
