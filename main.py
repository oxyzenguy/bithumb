import os
import sys
import time

# 프로젝트 루트 경로 주입
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 설정/모듈 임포트
from config.settings import Settings

# 실거래 관련 (live 패키지 필요)
from live.exchange import ExchangeClient
from live.live_trader import LiveTrader


def run_live():
    """
    실거래 진입점: 거래소 API 래퍼 + LiveTrader 사용
    """
    print("=" * 70)
    print("실거래 모드 시작")
    print("=" * 70)

    required = ["API_KEY", "API_SECRET", "BASE_URL", "TRADING_MARKET"]
    for key in required:
        if not getattr(Settings, key, None):
            print(f"Settings.{key} 누락")
            return

    exch = ExchangeClient(
        api_key=Settings.API_KEY,
        api_secret=Settings.API_SECRET,
        base_url=Settings.BASE_URL,
        sandbox=getattr(Settings, "SANDBOX", False),
    )

    trader = LiveTrader(exch, Settings)
    trader.bootstrap()
    print("Live trader started")

    poll = getattr(Settings, "LIVE_POLL_INTERVAL_SEC", 5)
    try:
        while True:
            trader.on_tick()
            time.sleep(poll)
    except KeyboardInterrupt:
        print("Stopped by user")
    except Exception as e:
        print(f"Live loop error: {e}")


def main():
    """
    실거래만 실행 (백테스트 경로 제거)
    """
    run_live()


if __name__ == "__main__":
    main()