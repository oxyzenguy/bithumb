# backtest/simulator.py

import pandas as pd
from strategy.trading_logic import TradingStrategy

class TradingSimulator:
    """
    그리드 전략 시뮬레이터 (첨부 코드와 체결/평단/수수료 규칙 일치)
    """
    def __init__(self, candle_data, initial_capital, unit_size,
                 fee_rate=0.0004, buy_gap=0.03, steps=3, take_profit=0.008):
        self.candle_data = candle_data.copy()
        self.initial_capital = initial_capital
        self.unit_size = unit_size

        self.fee_rate = fee_rate
        self.strategy = TradingStrategy(buy_gap_percent=buy_gap, steps=steps)
        self.take_profit = take_profit

        # 상태
        self.krw = initial_capital
        self.coin = 0.0
        self.avg = 0.0

        # 주문
        self.pending_buys = []     # [{'price': int, 'volume': float}]
        self.pending_sell = None    # {'price': int, 'volume': float}

        # 기록
        self.history = []
        self.portfolio = []

        # 통계
        self.total_trades = 0
        self.win_trades = 0
        self.lose_trades = 0
        self.total_profit = 0.0

    def simulate(self):
        print("=" * 70)
        print(
            "🚀 백테스트 시작 "
            f"(체결/평단/수수료 일치, "
            f"{self.take_profit * 100:.2f}% TP, "
            f"{self.strategy.buy_gap_percent * 100:.1f}% 간격·"
            f"{self.strategy.steps}단계)"
        )
        print("=" * 70)
        print(f"총 캔들 수: {len(self.candle_data)}개")
        print(f"수수료율: {self.fee_rate*100:.2f}%, 매도이익: {self.take_profit*100:.2f}%, 매수간격: {self.strategy.buy_gap_percent*100:.1f}%, 단계: {self.strategy.steps}")

        for idx, row in self.candle_data.iterrows():
            date = row['candle_date_time_kst']
            high = float(row['high_price'])
            low = float(row['low_price'])
            close = float(row['trade_price'])

            # 1) 체결
            self._fill_orders(high, low, date)

            # 2) 전략 수행
            self._run_logic(close)

            # 3) 기록
            pv = self.krw + self.coin*close
            self.portfolio.append({
                'date': date,
                'krw': self.krw,
                'coin': self.coin,
                'avg_price': self.avg,
                'current_price': close,
                'portfolio_value': pv,
                'pending_buy': len(self.pending_buys),
                'pending_sell': 1 if self.pending_sell else 0
            })

            if (idx+1) % max(1, len(self.candle_data)//10) == 0:
                print(f"진행률: {((idx+1)/len(self.candle_data))*100:.0f}% | 시간: {date} | PV: {pv:,.0f}원 | avg:{self.avg:,.0f}")

        print("\n✅ 백테스트 완료")
        return self._to_df()

    def _fill_orders(self, high, low, date):
        # 매수 체결: 저가 <= 지정가 (첨부 로직과 동일)
        filled = []
        for od in self.pending_buys:
            if low <= od['price']:
                cost = od['price'] * od['volume']
                fee = cost * self.fee_rate
                total = cost + fee
                if self.krw >= total:
                    old_coin, old_avg = self.coin, self.avg
                    self.krw -= total
                    self.coin += od['volume']
                    # 가중평균 평단
                    if old_coin > 0:
                        self.avg = ((old_avg * old_coin) + total) / self.coin
                    else:
                        self.avg = total / od['volume']
                    filled.append(od)
        for od in filled:
            self.pending_buys.remove(od)

        # 매도 체결: 고가 >= 지정가 (첨부 로직과 동일)
        if self.pending_sell and high >= self.pending_sell['price']:
            price = self.pending_sell['price']
            vol = self.pending_sell['volume']
            revenue = price * vol
            fee = revenue * self.fee_rate
            net = revenue - fee

            cost = self.avg * vol
            profit = net - cost

            self.krw += net
            self.coin -= vol
            self.total_profit += profit
            self.total_trades += 1
            self.win_trades += 1 if profit > 0 else 0
            self.lose_trades += 1 if profit <= 0 else 0

            # 전량 매도 시 평단 리셋
            if self.coin <= 1e-9:
                self.coin = 0.0
                self.avg = 0.0

            self.pending_sell = None

    def _run_logic(self, close):
        buy_cnt = len(self.pending_buys)
        has_sell = 1 if self.pending_sell else 0

        # Case 1: 정상 (매도 1, 매수 3) → 대기
        if has_sell == 1 and buy_cnt == self.strategy.steps:
            return

        # Case 2: 매도 0 → 사이클 리셋
        if has_sell == 0:
            self.pending_buys.clear()

            # 시장가 매수 1Unit (수수료 반영)
            if self.krw >= self.unit_size:
                fee = self.unit_size * self.fee_rate
                net_amt = self.unit_size - fee
                vol = net_amt / close

                old_coin, old_avg = self.coin, self.avg
                self.krw -= self.unit_size
                self.coin += vol
                if old_coin > 0:
                    self.avg = ((old_avg * old_coin) + self.unit_size) / self.coin
                else:
                    self.avg = self.unit_size / vol

            # 매도 주문 (평단 + 0.8%)
            if self.coin > 0:
                sell_price = round(self.avg * (1 + self.take_profit))
                self.pending_sell = {'price': sell_price, 'volume': self.coin}

            # 매수 주문 3개 (평단 기준 3% 간격)
            buy_prices = self.strategy.calculate_buy_prices(avg_buy_price=self.avg)
            for p in buy_prices:
                if self.krw >= self.unit_size:
                    vol = (self.unit_size * (1 - self.fee_rate)) / p
                    self.pending_buys.append({'price': p, 'volume': vol})

        # Case 3: 매도 1, 매수 ≤ 2 → 보충
        elif has_sell == 1 and buy_cnt <= self.strategy.steps - 1:
            # 매도 가격 재설정 (평단 + 0.8%)
            self.pending_sell = None
            if self.coin > 0:
                sell_price = round(self.avg * (1 + self.take_profit))
                self.pending_sell = {'price': sell_price, 'volume': self.coin}

            # 부족한 매수 주문 보충
            add_prices = self.strategy.calculate_buy_prices(
                pending_buy_orders=self.pending_buys
            )
            for p in add_prices:
                if self.krw >= self.unit_size:
                    vol = (self.unit_size * (1 - self.fee_rate)) / p
                    self.pending_buys.append({'price': p, 'volume': vol})

    def _to_df(self):
        df = pd.DataFrame(self.portfolio)
        if df.empty:
            return df
        df['return_pct'] = (df['portfolio_value'] - self.initial_capital) / self.initial_capital * 100
        df['daily_return_pct'] = df['portfolio_value'].pct_change() * 100
        df['cummax'] = df['portfolio_value'].cummax()
        df['drawdown'] = (df['portfolio_value'] - df['cummax']) / df['cummax'] * 100
        return df
