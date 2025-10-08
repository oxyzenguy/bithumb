import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # 실거래/백테스트 전환
    USE_LIVE = os.getenv("USE_LIVE", "false").lower() == "true"
    BACKTEST_SWEEP = os.getenv("BACKTEST_SWEEP", "false").lower() == "true"

    # 거래소 접속 (.env에서 주입)
    API_KEY = os.getenv("API_KEY")
    API_SECRET = os.getenv("API_SECRET")
    BASE_URL = os.getenv("BASE_URL", "https://api.bithumb.com")
    SANDBOX = os.getenv("SANDBOX", "false").lower() == "true"

    # 거래 설정
    TRADING_MARKET = os.getenv("TRADING_MARKET", "KRW-SOL")
    TOTAL_INVESTMENT = int(float(os.getenv("TOTAL_INVESTMENT", 1_000_000)))
    UNIT_SIZE = float(os.getenv("UNIT_SIZE", 20000))       # 실거래는 소액 시작 권장
    FEE_RATE = float(os.getenv("FEE_RATE", 0.0004))

    # 전략 파라미터 (백테스트 최적값 반영)
    GRID_BUY_GAP = float(os.getenv("GRID_BUY_GAP", 0.02))
    GRID_STEPS = int(os.getenv("GRID_STEPS", 7))
    GRID_TP = float(os.getenv("GRID_TP", 0.006))

    # 구글 시트 설정
    GSPREAD_CREDENTIAL_PATH = os.getenv("GSPREAD_CREDENTIAL_PATH", "credentials.json")
    GSPREAD_SHEET_NAME = os.getenv("GSPREAD_SHEET_NAME", "trading_log")

    # 실거래 루프/리스크
    LIVE_POLL_INTERVAL_SEC = int(os.getenv("LIVE_POLL_INTERVAL_SEC", 5))
    DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"
    MAX_OPEN_ORDERS = int(os.getenv("MAX_OPEN_ORDERS", 8))
    MAX_NOTIONAL_PCT = float(os.getenv("MAX_NOTIONAL_PCT", 15.0))

    # 백테스트 스윕 후보(있는 경우)
    SWEEP_BUY_GAP_LIST = [float(x) for x in os.getenv("SWEEP_BUY_GAP_LIST", "0.02,0.025,0.03").split(",")]
    SWEEP_STEPS_LIST = [int(x) for x in os.getenv("SWEEP_STEPS_LIST", "5,6,7").split(",")]
    SWEEP_TP_LIST = [float(x) for x in os.getenv("SWEEP_TP_LIST", "0.004,0.005,0.006").split(",")]

    @classmethod
    def validate(cls):
        # 공통 유효성
        if cls.UNIT_SIZE <= 0:
            raise ValueError("UNIT_SIZE는 0보다 커야 합니다.")
        if cls.TOTAL_INVESTMENT < cls.UNIT_SIZE:
            raise ValueError("TOTAL_INVESTMENT가 UNIT_SIZE보다 작습니다.")
        # 실거래 모드에서만 API 키 검증
        if cls.USE_LIVE and (not cls.API_KEY or not cls.API_SECRET):
            raise ValueError("실거래 모드: API_KEY/API_SECRET가 설정되지 않았습니다. .env를 확인하세요.")

    @classmethod
    def get_unit_size(cls, market=None):
        return cls.UNIT_SIZE
