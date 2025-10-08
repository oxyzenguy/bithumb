# strategy/trading_logic.py

class TradingStrategy:
    """
    그리드 전략 파라미터
    """
    def __init__(self, buy_gap_percent=0.02, steps=7):
        """
        :param buy_gap_percent: 매수 간격 (기본 3% = 0.03)  ← 0.04로 바꾸면 4%
        :param steps: 매수 단계 수 (기본 3단계)
        """
        self.buy_gap_percent = buy_gap_percent
        self.steps = max(1, int(steps))

    def calculate_buy_prices(self, avg_buy_price=None, pending_buy_orders=None):
        """
        Case 3: avg_buy_price 기준으로 self.steps 단계 생성
        Case 4: 미체결 매수 기준으로 부족분 단계 생성
        """
        buy_prices = []

        # Case 3: 평단 기준
        if avg_buy_price is not None and avg_buy_price > 0:
            base = avg_buy_price
            cur = base * (1 - self.buy_gap_percent)
            for _ in range(self.steps):
                buy_prices.append(round(cur))
                cur *= (1 - self.buy_gap_percent)
            return buy_prices

        # Case 4: 미체결 매수 기반
        if pending_buy_orders:
            existing = sorted([float(o['price']) for o in pending_buy_orders])
            # 부족 단계 수 계산
            needed = max(0, self.steps - len(existing))
            cur = existing[0] if existing else None
            for _ in range(needed):
                cur = cur * (1 - self.buy_gap_percent)
                buy_prices.append(round(cur))
            return buy_prices

        return buy_prices

    def calculate_sell_price(self, avg_buy_price, profit_margin=0.006):
        """
        매도 가격: 평단 × (1 + 0.8%)  ← 필요시 0.005(0.5%)로
        """
        return round(avg_buy_price * (1 + profit_margin))
