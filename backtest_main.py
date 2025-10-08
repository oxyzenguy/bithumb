# backtest_main.py

import sys
import os
from datetime import datetime, timedelta
from itertools import product

project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from api.client import BithumbCandleClient
from backtest.simulator import TradingSimulator
from backtest.analyzer import BacktestAnalyzer
from config.settings import Settings


def run_grid_sweep(candle_data, initial_capital, unit_size,
                   fee_rate_list, buy_gap_list, steps_list, tp_list,
                   sort_by=("return_pct", "desc"), top_n=5):
    """
    파라미터 스윕을 수행하고 상위 top_n 결과를 반환한다.
    sort_by: ("metric", "asc"/"desc")
      - metric 예: "return_pct", "mdd", "sharpe", "trades"
    """
    results = []
    total = len(fee_rate_list) * len(buy_gap_list) * len(steps_list) * len(tp_list)
    print(f"\n🔁 파라미터 스윕 시작: 총 {total} 조합\n")

    for i, (fee, gap, steps, tp) in enumerate(product(fee_rate_list, buy_gap_list, steps_list, tp_list), 1):
        print(f"[{i}/{total}] fee:{fee:.4f} | gap:{gap*100:.1f}% | steps:{steps} | tp:{tp*100:.2f}%")

        simulator = TradingSimulator(
            candle_data=candle_data,
            initial_capital=initial_capital,
            unit_size=unit_size,
            fee_rate=fee,
            buy_gap=gap,
            steps=steps,
            take_profit=tp
        )
        df = simulator.simulate()
        if df is None or df.empty:
            print("  ⚠️ 결과 없음 - 스킵")
            continue

        analyzer = BacktestAnalyzer(df, initial_capital, simulator)
        summary = analyzer.get_summary_dict()  # {return_pct, mdd, sharpe, trades, final_value}

        # 위험가중 점수(선택): 수익률 − 0.5×|MDD|
        score = summary["return_pct"] - 0.5 * abs(summary["mdd"]) if summary.get("mdd") is not None else summary["return_pct"]

        results.append({
            "fee_rate": fee,
            "buy_gap": gap,
            "steps": steps,
            "take_profit": tp,
            "score": score,
            **summary
        })

    if not results:
        print("\n❌ 스윕 결과 없음")
        return []

    key, order = sort_by
    reverse = (order == "desc")
    ranked = sorted(results, key=lambda x: x.get(key, float("-inf")), reverse=reverse)

    print("\n🏆 상위 결과")
    for rank, r in enumerate(ranked[:top_n], 1):
        print(
            f"{rank}) gap:{r['buy_gap']*100:.1f}% | steps:{r['steps']} | tp:{r['take_profit']*100:.2f}% | "
            f"수익률:{r['return_pct']:+.2f}% | MDD:{r['mdd']:.2f}% | 샤프:{r['sharpe']:.2f} | 거래:{r['trades']} | "
            f"점수:{r['score']:+.2f}"
        )

    return ranked[:top_n]


def main():
    """
    백테스트 메인 실행 함수 (1년, 5분봉 고정 • 단일/스윕 실행 지원)
    """
    print("=" * 70)
    print("🧪 자동매매 전략 백테스트 (1년, 5분봉)")
    print("=" * 70)

    # 1) 설정
    market = Settings.TRADING_MARKET
    initial_capital = Settings.TOTAL_INVESTMENT
    unit_size = Settings.UNIT_SIZE

    end_date = datetime.now()
    start_date = end_date - timedelta(days=365)
    interval = "minutes/5"
    interval_text = "5분봉"

    print(f"\n[백테스트 설정]")
    print(f"  마켓: {market}")
    print(f"  초기 자본: {initial_capital:,}원")
    print(f"  1 Unit: {unit_size:,}원")
    print(f"  기간: {start_date.strftime('%Y-%m-%d')} ~ {end_date.strftime('%Y-%m-%d')} (1년)")
    print(f"  캔들 간격: {interval_text}")
    print(f"  예상 캔들 수: 약 105,000개 (365일 × 288개/일)")
    print(f"  예상 소요 시간: 조합 수와 머신 성능에 따라 증가")

    print("\n🚀 백테스트를 시작합니다...\n")

    # 2) 데이터 수집
    print("[1/3] 캔들 데이터 수집 중...")
    print("  (진행 상황이 표시되니 기다려 주세요)")
    try:
        client = BithumbCandleClient(market=market)
        candle_data = client.fetch_candles(
            start_date.strftime("%Y-%m-%d"),
            end_date.strftime("%Y-%m-%d"),
            interval=interval,
        )

        if candle_data.empty:
            print("❌ 캔들 데이터 수집 실패 - 데이터가 비어있습니다.")
            return

        print(f"\n✅ {len(candle_data)}개의 캔들 데이터 수집 완료")
        print(f"  기간: {candle_data['candle_date_time_kst'].iloc[0]} ~ {candle_data['candle_date_time_kst'].iloc[-1]}")
        print("\n📊 데이터 통계:")
        start_price = candle_data["opening_price"].iloc[0]
        last_price = candle_data["trade_price"].iloc[-1]
        price_change = ((last_price / start_price) - 1) * 100
        print(f"  시작가: {start_price:,.0f}원")
        print(f"  종료가: {last_price:,.0f}원")
        print(f"  가격 변화: {price_change:+.2f}%")
        print(f"  최고가: {candle_data['high_price'].max():,.0f}원")
        print(f"  최저가: {candle_data['low_price'].min():,.0f}원")

    except Exception as e:
        print(f"\n❌ 캔들 데이터 수집 중 오류: {e}")
        import traceback
        traceback.print_exc()
        return

    # 3) 시뮬레이션 (단일 실행 or 스윕)
    use_sweep = True  # ← 스윕 실행 ON/OFF

    if not use_sweep:
        print(f"\n[2/3] 시뮬레이션 실행 중 (단일)...")
        print(f"  (약 {len(candle_data)}개 캔들 처리)")
        try:
            simulator = TradingSimulator(
                candle_data=candle_data,
                initial_capital=initial_capital,
                unit_size=unit_size,
                fee_rate=0.0004,
                buy_gap=0.02,      # 2%
                steps=7,           # 7단계
                take_profit=0.005  # 0.5%
            )
            result_df = simulator.simulate()

            if result_df is None or result_df.empty:
                print("\n❌ 오류: 결과 데이터프레임이 비어있습니다")
                return

        except Exception as e:
            print(f"\n❌ 시뮬레이션 중 오류: {e}")
            import traceback
            traceback.print_exc()
            return

        # 4) 분석/저장
        print(f"\n[3/3] 결과 분석 중...")
        try:
            analyzer = BacktestAnalyzer(result_df, initial_capital, simulator)
            analyzer.print_summary()

            filename = f"backtest_{market}_5분봉_1년_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.xlsx"
            analyzer.save_to_excel(filename)

            print("\n" + "=" * 70)
            print("✨ 백테스트 완료")
            print("=" * 70)
            print(f"\n📁 결과 파일: {filename}")
            print("📊 Excel 파일을 열어서 상세 결과를 확인하세요")

        except Exception as e:
            print(f"\n❌ 결과 분석 중 오류: {e}")
            import traceback
            traceback.print_exc()

    else:
        print(f"\n[2/3] 시뮬레이션 실행 중 (파라미터 스윕)...")
        print(f"  (약 {len(candle_data)}개 캔들 × 조합 수)")
        try:
            # 스윕 후보 정의: 필요에 따라 범위를 늘리거나 줄이세요
            fee_rate_list = [0.0004]                   # 수수료 고정 또는 [0.0003, 0.0004]
            buy_gap_list = [0.02, 0.025, 0.03]         # 2.0% ~ 3.0%
            steps_list = [5, 6, 7]                     # 5~7 단계
            tp_list = [0.004, 0.005, 0.006]            # 0.4% ~ 0.6%

            top = run_grid_sweep(
                candle_data=candle_data,
                initial_capital=initial_capital,
                unit_size=unit_size,
                fee_rate_list=fee_rate_list,
                buy_gap_list=buy_gap_list,
                steps_list=steps_list,
                tp_list=tp_list,
                sort_by=("score", "desc"),  # 위험가중 점수 기준
                top_n=5
            )

            if not top:
                print("\n❌ 스윕 결과가 없어 종료합니다.")
                return

            # 최적 조합으로 재시뮬 + 저장
            best = top[0]
            print("\n✅ 최적 조합으로 재시뮬레이션 및 저장")
            simulator = TradingSimulator(
                candle_data=candle_data,
                initial_capital=initial_capital,
                unit_size=unit_size,
                fee_rate=best["fee_rate"],
                buy_gap=best["buy_gap"],
                steps=best["steps"],
                take_profit=best["take_profit"]
            )
            result_df = simulator.simulate()

            analyzer = BacktestAnalyzer(result_df, initial_capital, simulator)
            analyzer.print_summary()

            filename = (
                f"backtest_{market}_best_"
                f"gap{int(best['buy_gap']*1000)}_steps{best['steps']}_tp{int(best['take_profit']*10000)}_"
                f"{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.xlsx"
            )
            analyzer.save_to_excel(filename)
            print("\n" + "=" * 70)
            print("✨ 백테스트 완료 (스윕)")
            print("=" * 70)
            print(f"\n📁 최적 결과 파일: {filename}")
            print("📊 Excel 파일을 열어서 상세 결과를 확인하세요")

        except Exception as e:
            print(f"\n❌ 스윕 실행 중 오류: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()
