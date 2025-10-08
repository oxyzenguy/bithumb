# api/market.py

import requests
from config.settings import Settings


class MarketAPI:
    """
    체결 대기 주문 목록 및 시장 정보 조회
    (OrderAPI의 get_pending_orders와 중복되므로 추가 시장 정보 기능 포함)
    """

    def __init__(self, auth):
        """
        :param auth: BithumbAuth 인스턴스
        """
        self.auth = auth
        self.base_url = Settings.BASE_URL

    def get_pending_orders(self, market=None):
        """
        체결 대기 중인 주문 목록 조회
        :param market: 마켓 코드 (선택)
        :return: 대기 중 주문 목록
        """
        url = f"{self.base_url}/v1/orders"
        query_params = {
            'state': 'wait',
            'limit': 100,
            'order_by': 'desc'
        }

        if market:
            query_params['market'] = market

        headers = self.auth.get_headers(query_params)

        try:
            response = requests.get(url, headers=headers, params=query_params, timeout=10)
            response.raise_for_status()
            orders = response.json()
            return orders
        except requests.exceptions.RequestException as e:
            print(f"❌ 체결 대기 주문 조회 실패: {e}")
            return None

    def print_pending_summary(self, market=None):
        """
        체결 대기 주문 요약 출력 (디버깅용)
        :param market: 마켓 코드 (선택)
        """
        orders = self.get_pending_orders(market)
        if not orders:
            print("체결 대기 중인 주문이 없습니다.")
            return

        print("\n" + "=" * 60)
        print("⏳ 체결 대기 주문 현황")
        print("=" * 60)

        for order in orders:
            side_text = "매수" if order['side'] == 'bid' else "매도"
            print(f"\n[{order['market']}] {side_text}")
            print(f"  UUID: {order['uuid']}")
            print(f"  수량: {order['volume']} (남은 수량: {order['remaining_volume']})")
            print(f"  가격: {float(order['price']):,.0f}")
            print(f"  상태: {order['state']}")
            print(f"  생성시간: {order['created_at']}")

        print("=" * 60)


# 독립 실행 예시
if __name__ == "__main__":
    from config.settings import Settings
    from api.auth import BithumbAuth

    Settings.validate()
    auth = BithumbAuth(Settings.ACCESS_KEY, Settings.SECRET_KEY)
    market_api = MarketAPI(auth)

    # 체결 대기 주문 요약 출력
    market_api.print_pending_summary(Settings.TRADING_MARKET)
