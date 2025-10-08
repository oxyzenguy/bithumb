import pandas as pd
import numpy as np

class BacktestAnalyzer:
    """
    백테스트 결과 분석 및 리포트 생성
    """
    def __init__(self, result_df, initial_capital, simulator):
        self.result_df = result_df
        self.initial_capital = initial_capital
        self.simulator = simulator

    def print_summary(self):
        """
        백테스트 결과 요약 출력
        """
        final_value = self.result_df['portfolio_value'].iloc[-1]
        total_return = ((final_value - self.initial_capital) / self.initial_capital) * 100
        max_drawdown = self.result_df['drawdown'].min()

        # ⭐ 실제 거래 일수 계산 (날짜 차이로 계산)
        first_date = self.result_df['date'].iloc[0]
        last_date = self.result_df['date'].iloc[-1]
        actual_days = (last_date - first_date).days + 1

        # 총 캔들 수
        total_candles = len(self.result_df)

        # 샤프 비율 계산
        returns = self.result_df['daily_return_pct'].dropna()
        sharpe_ratio = (returns.mean() / returns.std()) * np.sqrt(252) if returns.std() > 0 else 0

        print("\n" + "=" * 70)
        print("📊 백테스트 결과 요약")
        print("=" * 70)

        print(f"\n[기본 정보]")
        print(f"  백테스트 기간: {first_date.strftime('%Y-%m-%d')} ~ {last_date.strftime('%Y-%m-%d')}")
        print(f"  실제 일수: {actual_days}일")  # ⭐ 수정
        print(f"  총 캔들 수: {total_candles}개")  # ⭐ 추가

        # ⭐ 캔들 간격 추정
        if total_candles > 1:
            time_diff = (last_date - first_date).total_seconds() / 60  # 분 단위
            avg_interval = time_diff / (total_candles - 1)
            if avg_interval < 2:
                interval_text = "1분봉"
            elif avg_interval < 10:
                interval_text = "5분봉"
            elif avg_interval < 20:
                interval_text = "15분봉"
            elif avg_interval < 100:
                interval_text = "1시간봉"
            else:
                interval_text = "일봉"
            print(f"  캔들 간격: {interval_text} (추정)")

        print(f"\n[수익 분석]")
        print(f"  초기 자본: {self.initial_capital:,.0f}원")
        print(f"  최종 자산: {final_value:,.0f}원")
        print(f"  총 수익: {final_value - self.initial_capital:,.0f}원")
        print(f"  수익률: {total_return:+.2f}%")

        # ⭐ 연환산 수익률 추가
        if actual_days > 0:
            annual_return = (total_return / actual_days) * 365
            print(f"  연환산 수익률: {annual_return:+.2f}%")

        # ⭐ 월환산 수익률 추가
        if actual_days > 0:
            monthly_return = (total_return / actual_days) * 30
            print(f"  월환산 수익률: {monthly_return:+.2f}%")

        print(f"\n[거래 통계]")
        print(f"  총 거래 횟수: {self.simulator.total_trades}회")
        print(f"  승리 거래: {self.simulator.win_trades}회")
        print(f"  손실 거래: {self.simulator.lose_trades}회")

        if self.simulator.total_trades > 0:
            win_rate = (self.simulator.win_trades / self.simulator.total_trades) * 100
            print(f"  승률: {win_rate:.2f}%")

            # ⭐ 평균 거래당 수익 추가
            avg_profit = self.simulator.total_profit / self.simulator.total_trades
            print(f"  평균 거래당 수익: {avg_profit:,.0f}원")

            # ⭐ 일평균 거래 횟수 추가
            if actual_days > 0:
                trades_per_day = self.simulator.total_trades / actual_days
                print(f"  일평균 거래 횟수: {trades_per_day:.1f}회")

        print(f"\n[리스크 지표]")
        print(f"  최대 낙폭(MDD): {max_drawdown:.2f}%")
        print(f"  샤프 비율: {sharpe_ratio:.2f}")
        print(f"  변동성(캔들별): {returns.std():.2f}%")

        print(f"\n[포트폴리오 현황]")
        print(f"  최종 KRW 잔고: {self.result_df['krw'].iloc[-1]:,.0f}원")

        final_coin = self.result_df['coin'].iloc[-1]
        final_price = self.result_df['current_price'].iloc[-1]
        final_coin_value = final_coin * final_price

        print(f"  최종 코인 보유량: {final_coin:.8f}")
        print(f"  최종 코인 가치: {final_coin_value:,.0f}원")  # ⭐ 추가

        if self.result_df['avg_price'].iloc[-1] > 0:
            print(f"  평균 매수 단가: {self.result_df['avg_price'].iloc[-1]:,.0f}원")

        # ⭐ 자본 활용도 추가
        if self.result_df['avg_price'].iloc[-1] > 0:
            invested_amount = final_coin * self.result_df['avg_price'].iloc[-1]
            capital_usage = (invested_amount / self.initial_capital) * 100
            print(f"  자본 활용도: {capital_usage:.2f}%")

        print("=" * 70)
    def _calc_sharpe(self, df, rf=0.0):
        # 캔들별 수익률을 일간으로 환산하지 않고 샘플 Sharpe(단순) 예시
        ret = df["daily_return_pct"].dropna() / 100.0
        if ret.empty or ret.std() == 0:
            return 0.0
        return (ret.mean() - rf) / ret.std()

    def get_summary_dict(self):
        final_value = float(self.result_df["portfolio_value"].iloc[-1])
        return_pct = float((final_value / self.initial_capital - 1) * 100)
        mdd = float(self.result_df["drawdown"].min()) if "drawdown" in self.result_df.columns else None
        sharpe = float(self._calc_sharpe(self.result_df))
        trades = int(getattr(self.simulator, "total_trades", 0))

        return {
            "final_value": final_value,
            "return_pct": return_pct,
            "mdd": mdd,
            "sharpe": sharpe,
            "trades": trades,
        }
    def save_to_excel(self, filename="backtest_result.xlsx"):
        """
        백테스트 결과를 엑셀로 저장
        :param filename: 저장할 파일명
        """
        final_value = self.result_df['portfolio_value'].iloc[-1]
        total_return = ((final_value - self.initial_capital) / self.initial_capital) * 100
        max_drawdown = self.result_df['drawdown'].min()

        # ⭐ 실제 거래 일수 계산
        first_date = self.result_df['date'].iloc[0]
        last_date = self.result_df['date'].iloc[-1]
        actual_days = (last_date - first_date).days + 1

        # ⭐ 연환산 수익률
        annual_return = (total_return / actual_days) * 365 if actual_days > 0 else 0

        # ⭐ 자본 활용도
        final_coin = self.result_df['coin'].iloc[-1]
        final_coin_value = final_coin * self.result_df['current_price'].iloc[-1]
        if self.result_df['avg_price'].iloc[-1] > 0:
            invested_amount = final_coin * self.result_df['avg_price'].iloc[-1]
            capital_usage = (invested_amount / self.initial_capital) * 100
        else:
            capital_usage = 0

        # ⭐ 평균 거래당 수익
        avg_profit_per_trade = self.simulator.total_profit / self.simulator.total_trades if self.simulator.total_trades > 0 else 0

        # 요약 정보
        summary_data = {
            '항목': [
                '백테스트 기간',
                '실제 거래 일수',
                '총 캔들 수',
                '초기 자본',
                '최종 자산',
                '총 수익',
                '수익률(%)',
                '연환산 수익률(%)',
                '총 거래 횟수',
                '승리 거래',
                '손실 거래',
                '승률(%)',
                '평균 거래당 수익',
                '일평균 거래 횟수',
                '최대 낙폭(MDD %)',
                '샤프 비율',
                '최종 KRW 잔고',
                '최종 코인 보유량',
                '최종 코인 가치',
                '평균 매수 단가',
                '자본 활용도(%)'
            ],
            '값': [
                f"{first_date.strftime('%Y-%m-%d')} ~ {last_date.strftime('%Y-%m-%d')}",
                actual_days,
                len(self.result_df),
                f"{self.initial_capital:,.0f}원",
                f"{final_value:,.0f}원",
                f"{final_value - self.initial_capital:,.0f}원",
                f"{total_return:.2f}%",
                f"{annual_return:.2f}%",
                self.simulator.total_trades,
                self.simulator.win_trades,
                self.simulator.lose_trades,
                f"{(self.simulator.win_trades / self.simulator.total_trades * 100):.2f}%" if self.simulator.total_trades > 0 else "0.00%",
                f"{avg_profit_per_trade:,.0f}원",
                f"{self.simulator.total_trades / actual_days:.1f}회" if actual_days > 0 else "0.0회",
                f"{max_drawdown:.2f}%",
                f"{(self.result_df['daily_return_pct'].dropna().mean() / self.result_df['daily_return_pct'].dropna().std() * np.sqrt(252)):.2f}" if
                self.result_df['daily_return_pct'].dropna().std() > 0 else "0.00",
                f"{self.result_df['krw'].iloc[-1]:,.0f}원",
                f"{final_coin:.8f}",
                f"{final_coin_value:,.0f}원",
                f"{self.result_df['avg_price'].iloc[-1]:,.0f}원" if self.result_df['avg_price'].iloc[-1] > 0 else "0원",
                f"{capital_usage:.2f}%"
            ]
        }
        summary_df = pd.DataFrame(summary_data)

        # 일별 상세 데이터
        detail_df = self.result_df.copy()
        detail_df['날짜'] = detail_df['date'].dt.strftime('%Y-%m-%d %H:%M')
        detail_df['코인가치'] = detail_df['coin'] * detail_df['current_price']

        detail_df = detail_df[[
            '날짜', 'krw', 'coin', '코인가치', 'avg_price', 'current_price',
            'portfolio_value', 'return_pct', 'daily_return_pct',
            'drawdown', 'pending_buy', 'pending_sell'
        ]].rename(columns={
            'krw': 'KRW잔고',
            'coin': '코인보유량',
            '코인가치': '코인가치',
            'avg_price': '평균매수가',
            'current_price': '현재가',
            'portfolio_value': '포트폴리오가치',
            'return_pct': '누적수익률(%)',
            'daily_return_pct': '캔들수익률(%)',
            'drawdown': '낙폭(%)',
            'pending_buy': '미체결매수',
            'pending_sell': '미체결매도'
        })

        # 소수점 정리
        detail_df['KRW잔고'] = detail_df['KRW잔고'].round(0)
        detail_df['코인보유량'] = detail_df['코인보유량'].round(8)
        detail_df['코인가치'] = detail_df['코인가치'].round(0)
        detail_df['평균매수가'] = detail_df['평균매수가'].round(0)
        detail_df['현재가'] = detail_df['현재가'].round(0)
        detail_df['포트폴리오가치'] = detail_df['포트폴리오가치'].round(0)
        detail_df['누적수익률(%)'] = detail_df['누적수익률(%)'].round(2)
        detail_df['캔들수익률(%)'] = detail_df['캔들수익률(%)'].round(2)
        detail_df['낙폭(%)'] = detail_df['낙폭(%)'].round(2)

        # 엑셀 저장
        with pd.ExcelWriter(filename, engine='openpyxl') as writer:
            summary_df.to_excel(writer, sheet_name='요약', index=False)
            detail_df.to_excel(writer, sheet_name='상세', index=False)

        print(f"\n✅ 백테스트 결과가 '{filename}' 파일로 저장되었습니다.")


# 독립 실행 예시
if __name__ == "__main__":
    print("분석기 모듈 로드 완료")
