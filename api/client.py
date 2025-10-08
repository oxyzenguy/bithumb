# api/client.py

import requests
import pandas as pd
from datetime import datetime, timedelta


class BithumbCandleClient:
    """
    빗썸 캔들 데이터 수집 클라이언트 (일봉/분봉)
    """

    def __init__(self, market="KRW-SOL"):
        """
        :param market: 마켓 코드 (예: KRW-SOL)
        """
        self.market = market
        self.base_url = "https://api.bithumb.com/v1/candles"

    def fetch_candles(self, start_date, end_date, interval='days'):
        """
        특정 기간의 캔들 데이터를 모두 불러옴
        :param start_date: 시작일 'YYYY-MM-DD'
        :param end_date: 종료일 'YYYY-MM-DD'
        :param interval: 'days' (일봉), 'minutes/1' (1분봉), 'minutes/5' (5분봉)
        :return: pandas DataFrame
        """
        if interval == 'days':
            url = f"{self.base_url}/days"
        elif interval.startswith('minutes'):
            unit = interval.split('/')[1] if '/' in interval else '1'
            url = f"{self.base_url}/minutes/{unit}"
        else:
            raise ValueError(f"지원하지 않는 interval: {interval}")

        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
        cur_to = end_dt.strftime("%Y-%m-%dT%H:%M:%S")

        result = []
        headers = {"accept": "application/json"}
        request_count = 0
        max_requests = 500  # 안전장치

        print(f"  API 요청 시작... (최대 {max_requests}회)")

        while request_count < max_requests:
            params = {
                "market": self.market,
                "to": cur_to,
                "count": 200
            }

            try:
                res = requests.get(url, headers=headers, params=params, timeout=10)
                res.raise_for_status()
                data = res.json()

                if not isinstance(data, list) or len(data) == 0:
                    break

                candles = pd.DataFrame(data)

                # ⭐ 날짜 포맷 명시 (경고 해결)
                candles["candle_date_time_kst"] = pd.to_datetime(
                    candles["candle_date_time_kst"],
                    format='ISO8601',
                    errors='coerce'
                )

                # 숫자 타입 변환
                numeric_columns = ['opening_price', 'high_price', 'low_price', 'trade_price']
                for col in numeric_columns:
                    if col in candles.columns:
                        candles[col] = pd.to_numeric(candles[col], errors='coerce')

                candles = candles[candles["candle_date_time_kst"] >= start_dt]

                if len(candles) > 0:
                    result.append(candles)

                oldest_date = pd.to_datetime(data[-1]["candle_date_time_kst"])
                if oldest_date <= start_dt:
                    break

                cur_to = (oldest_date - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%S")
                request_count += 1

                # ⭐ 진행 상황 표시
                if request_count % 10 == 0:
                    total_collected = sum(len(df) for df in result)
                    print(f"    요청 {request_count}회 | 수집: {total_collected}개 캔들")

            except requests.exceptions.RequestException as e:
                print(f"  ❌ API 요청 중 오류 발생: {e}")
                break

        if result:
            print(f"  데이터 병합 중...")
            full_df = pd.concat(result, ignore_index=True)
            full_df = full_df.sort_values("candle_date_time_kst").reset_index(drop=True)
            full_df = full_df[
                (full_df["candle_date_time_kst"] >= start_dt) &
                (full_df["candle_date_time_kst"] <= end_dt)
                ]

            # 중복 제거
            full_df = full_df.drop_duplicates(subset=['candle_date_time_kst'], keep='first')

            print(f"  정리 완료: {len(full_df)}개 캔들")
            return full_df
        else:
            return pd.DataFrame()


# 독립 실행 예시
if __name__ == "__main__":
    from datetime import datetime, timedelta

    client = BithumbCandleClient(market="KRW-SOL")
    end_date = datetime.now()
    start_date = end_date - timedelta(days=3)

    print("=" * 70)
    print("5분봉 데이터 테스트 (최근 3일)")
    print("=" * 70)
    df_5min = client.fetch_candles(
        start_date.strftime('%Y-%m-%d'),
        end_date.strftime('%Y-%m-%d'),
        interval='minutes/5'
    )
    print(f"\n최종 수집: {len(df_5min)}개")
    print(df_5min[['candle_date_time_kst', 'trade_price']].head(10))
