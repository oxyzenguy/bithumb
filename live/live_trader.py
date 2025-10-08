# live/live_trader.py
from datetime import datetime
from strategy.trading_logic import TradingStrategy
from utils.gspread_client import GSpreadClient
from config.settings import Settings

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

class LiveTrader:
    def __init__(self, exch, settings):
        self.exch = exch
        self.s = settings
        self.market = settings.TRADING_MARKET
        self.unit = settings.UNIT_SIZE
        self.fee = settings.FEE_RATE
        self.gap = settings.GRID_BUY_GAP  # 예: 0.02
        self.steps = settings.GRID_STEPS  # 예: 7
        self.tp = settings.GRID_TP        # 예: 0.006 (0.6%) 또는 0.005 (0.5%)

        self.krw = 0.0
        self.coin = 0.0
        self.avg = 0.0
        self.pending_buys = []
        self.pending_sell = None
        self.strat = TradingStrategy(self.gap, self.steps)

        # 반복 상태 억제 스냅샷
        self._last_log_state = None

        # 구글 시트 클라이언트 초기화
        self.gsheet = GSpreadClient(
            credential_path=Settings.GSPREAD_CREDENTIAL_PATH,
            sheet_name=Settings.GSPREAD_SHEET_NAME
        )

    def _state(self):
        return f"KRW={self.krw:,.0f}, COIN={self.coin:.8f}, AVG={self.avg:,.0f}, SELL={'Y' if self.pending_sell else 'N'}, BUYS={len(self.pending_buys)}"

    def _snapshot(self):
        return {
            "krw": round(self.krw, 2),
            "coin": round(self.coin, 8),
            "avg": round(self.avg, 2),
            "sell": bool(self.pending_sell),
            "buys": len(self.pending_buys),
        }

    def bootstrap(self):
        bal = self.exch.get_balance()
        if isinstance(bal, list):
            bal = {x.get("currency"): x for x in bal if isinstance(x, dict) and x.get("currency")}
        krw_info = bal.get("KRW", {}) if isinstance(bal, dict) else {}
        try:
            self.krw = float((krw_info.get("balance") or krw_info.get("available") or 0) or 0)
        except Exception:
            self.krw = 0.0
        print(f"[{now()}][BOOT] market={self.market}, unit={self.unit}, fee={self.fee}, gap={self.gap}, steps={self.steps}, tp={self.tp} | {self._state()}")

    def _rounded(self, price: float) -> int:
        """
        exchange에서 최종 라운딩을 하지만, 내부 중복 방지/비교를 위해 정수 가격 사용.
        100원 단위 라운딩이 exchange에 구현되어 있으므로 여기서는 int로 정규화.
        """
        try:
            return int(price)
        except Exception:
            return int(float(price) if price else 0)

    def _place_sell(self, price: float, volume: float, log_tag="SELL-PLACED"):
        od = self.exch.place_limit_sell(self.market, price, volume)
        if od.get("id"):
            self.pending_sell = {"id": od["id"], "price": price, "vol": volume}
            print(f"[{now()}][{log_tag}] price={self._rounded(price)}, vol={volume:.8f}, order_id={od['id']}")
        else:
            print(f"[{now()}][SELL-ERROR] failed to place sell at {self._rounded(price)}: {od.get('error')}")

    def _place_bid(self, price: float, vol: float, log_tag="BID-PLACED"):
        od = self.exch.place_limit_buy(self.market, price, vol)
        if od.get("id"):
            self.pending_buys.append({"id": od["id"], "price": self._rounded(price), "vol": vol})
            print(f"[{now()}][{log_tag}] price={self._rounded(price):,.0f}, vol={vol:.8f}, order_id={od['id']}")
        else:
            print(f"[{now()}][{log_tag.replace('PLACED','ERROR')}] failed at {self._rounded(price):,.0f}: {od.get('error')}")

    def _ensure_cycle(self):
        # 초기 사이클 구성
        if not self.pending_sell:
            if self.krw >= self.unit:
                print(f"[{now()}][BUY-TRY] market buy amount={self.unit}")
                od = self.exch.place_market_buy(self.market, self.unit)
                print(f"[{now()}][BUY-SENT] order_id={od.get('id')}")
                fills = self.exch.get_fills(self.market, od.get("id")) or []
                if not fills:
                    od_detail = self.exch.get_order(od.get("id"))
                    fills = (od_detail.get("trades") or od_detail.get("fills") or []) if isinstance(od_detail, dict) else []
                cost = sum(f.get("price", 0) * f.get("volume", 0) for f in fills)
                vol = sum(f.get("volume", 0) for f in fills)
                if vol > 0:
                    total = cost * (1 + self.fee)
                    prev = self.avg * self.coin
                    self.coin += vol
                    self.avg = (prev + total) / self.coin if self.coin > 0 else 0.0
                    self.krw -= total
                    print(f"[{now()}][BUY-FILLED] vol={vol:.8f}, cost={cost:,.0f}, total(fee)={total:,.0f} | {self._state()}")
                else:
                    print(f"[{now()}][BUY-PENDING] no fills yet; will recheck next tick")

            # 매도 1개 등록
            if self.coin > 0:
                sp = self.avg * (1 + self.tp)
                self._place_sell(sp, self.coin, log_tag="SELL-PLACED")

            # 하단 매수 steps개 등록
            self.pending_buys.clear()
            prices = self.strat.calculate_buy_prices(avg_buy_price=self.avg)
            seen = set()
            for p in prices:
                rp = self._rounded(p)
                if rp in seen:
                    continue
                seen.add(rp)
                if self.krw >= self.unit:
                    vol = (self.unit * (1 - self.fee)) / max(rp, 1)
                    self._place_bid(rp, vol, log_tag="BID-PLACED")
                else:
                    print(f"[{now()}][BID-SKIP] insufficient KRW for bid at {rp:,.0f}")

    def _reconcile(self):
        # 체결 반영
        open_orders = self.exch.get_open_orders(self.market) or []
        open_map = {od.get("id"): od for od in open_orders if od.get("id")}
        stay = []
        for od in self.pending_buys:
            if od["id"] not in open_map:
                fills = self.exch.get_fills(self.market, od["id"]) or []
                cost = sum(f.get("price", 0) * f.get("volume", 0) for f in fills)
                vol = sum(f.get("volume", 0) for f in fills)
                if vol > 0:
                    total = cost * (1 + self.fee)
                    prev = self.avg * self.coin
                    self.coin += vol
                    self.avg = (prev + total) / self.coin if self.coin > 0 else 0.0
                    self.krw -= total
                    print(f"[{now()}][RCN-BID-FILLED] id={od['id']}, vol={vol:.8f}, cost={cost:,.0f}, total={total:,.0f} | {self._state()}")
                    # 구글 시트에 기록
                    self.gsheet.add_row([
                        now(),
                        'BUY',
                        od['id'],
                        cost / vol if vol > 0 else 0,
                        vol,
                        total
                    ])
            else:
                stay.append(od)
        self.pending_buys = stay

        if self.pending_sell and self.pending_sell["id"] not in open_map:
            fills = self.exch.get_fills(self.market, self.pending_sell["id"]) or []
            revenue = sum(f.get("price", 0) * f.get("volume", 0) for f in fills)
            vol = sum(f.get("volume", 0) for f in fills)
            if vol > 0:
                fee = revenue * self.fee
                net = revenue - fee
                self.krw += net
                self.coin -= vol
                if self.coin <= 1e-8:
                    self.coin = 0.0
                    self.avg = 0.0
                print(f"[{now()}][RCN-ASK-FILLED] id={self.pending_sell['id']}, vol={vol:.8f}, revenue={revenue:,.0f}, net={net:,.0f} | {self._state()}")
                # 구글 시트에 기록
                self.gsheet.add_row([
                    now(),
                    'SELL',
                    self.pending_sell['id'],
                    revenue / vol if vol > 0 else 0,
                    vol,
                    net
                ])
            self.pending_sell = None

    def _rebalance(self):
        # 정상 상태: 매도 1개 + 매수 steps개
        if self.pending_sell and len(self.pending_buys) == self.steps:
            return

        # 매도 재조정: 평단/시장 변화에 따라 가격 갱신
        if self.coin > 0:
            new_sp = self.avg * (1 + self.tp)
            if self.pending_sell:
                cur_sp = float(self.pending_sell["price"])
                # 최소 100원 단위 이상 차이 날 때만 재조정(호가단위 기준)
                if abs(int(new_sp) - int(cur_sp)) >= 100:
                    self.exch.cancel_order(self.market, self.pending_sell["id"])
                    self._place_sell(new_sp, self.coin, log_tag="RBL-ASK-RESET")
            else:
                self._place_sell(new_sp, self.coin, log_tag="RBL-ASK-PLACED")

        # 부족한 매수 보충
        add_prices = self.strat.calculate_buy_prices(
            pending_buy_orders=[{"price": str(x["price"])} for x in self.pending_buys]
        )
        existing = {int(x["price"]) for x in self.pending_buys}
        for p in add_prices:
            rp = self._rounded(p)
            if rp in existing:
                continue
            if self.krw >= self.unit:
                vol = (self.unit * (1 - self.fee)) / max(rp, 1)
                self._place_bid(rp, vol, log_tag="RBL-BID-PLACED")

    def on_tick(self):
        before = self._snapshot()
        self._reconcile()
        self._rebalance()
        after = self._snapshot()
        if after != before:
            print(f"[{now()}][STATE] KRW={after['krw']:,.0f}, COIN={after['coin']:.8f}, AVG={after['avg']:,.0f}, SELL={'Y' if after['sell'] else 'N'}, BUYS={after['buys']}")
