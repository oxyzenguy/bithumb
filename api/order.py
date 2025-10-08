# api/order.py

import requests
from config.settings import Settings


class OrderAPI:
    """
    주문 생성, 조회, 취소 API
    """

    def __init__(self, auth):
        """
        :param auth: BithumbAuth 인스턴스
        """
        self.auth = auth
        self.base_url = Settings.BASE_URL

    def create_order(self, market, side, volume, price, ord_type='limit'):
        """
        주문 생성
        :param market: 마켓 코드 (예: 'KRW-SOL')
        :param side: 주문 종류 ('bid': 매수, 'ask': 매도)
        :param volume: 주문 수량 (지정가, 시장가 매도 시)
        :param price: 주문 가격 (지정가, 시장가 매수 시)
        :param ord_type: 주문 타입 ('limit': 지정가, 'price': 시장가 매수, 'market': 시장가 매도)
        :return: 주문 결과
        """
        url = f"{self.base_url}/v1/orders"

        # 요청 바디 구성
        body = {
            'market': market,
            'side': side,
            'ord_type': ord_type
        }

        # 주문 타입에 따라 필수 파라미터 추가
        if ord_type == 'limit':
            # 지정가: volume, price 필수
            body['volume'] = str(volume)
            body['price'] = str(price)
        elif ord_type == 'price':
            # 시장가 매수: price(총 매수 금액) 필수
            body['price'] = str(price)
        elif ord_type == 'market':
            # 시장가 매도: volume 필수
            body['volume'] = str(volume)

        headers = self.auth.get_headers(body)

        try:
            response = requests.post(url, headers=headers, json=body, timeout=10)
            response.raise_for_status()
            order_result = response.json()
            return order_result
        except requests.exceptions.RequestException as e:
            print(f"❌ 주문 생성 실패: {e}")
            if hasattr(e.response, 'text'):
                print(f"상세: {e.response.text}")
            return None

    def get_order(self, uuid):
        """
        개별 주문 조회
        :param uuid: 주문 UUID
        :return: 주문 상세 정보
        """
        url = f"{self.base_url}/v1/order"
        query_params = {'uuid': uuid}
        headers = self.auth.get_headers(query_params)

        try:
            response = requests.get(url, headers=headers, params=query_params, timeout=10)
            response.raise_for_status()
            order = response.json()
            return order
        except requests.exceptions.RequestException as e:
            print(f"❌ 주문 조회 실패: {e}")
            return None

    def get_orders(self, market=None, state='wait', limit=100, page=1, order_by='desc'):
        """
        주문 리스트 조회
        :param market: 마켓 ID (선택)
        :param state: 주문 상태 ('wait': 체결 대기, 'done': 완료, 'cancel': 취소)
        :param limit: 개수 제한 (최대 100)
        :param page: 페이지 번호
        :param order_by: 정렬 방식 ('asc': 오름차순, 'desc': 내림차순)
        :return: 주문 목록
        """
        url = f"{self.base_url}/v1/orders"
        query_params = {
            'state': state,
            'limit': limit,
            'page': page,
            'order_by': order_by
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
            print(f"❌ 주문 목록 조회 실패: {e}")
            return None

    def cancel_order(self, uuid):
        """
        주문 취소
        :param uuid: 취소할 주문의 UUID
        :return: 취소 결과
        """
        url = f"{self.base_url}/v1/order"
        query_params = {'uuid': uuid}
        headers = self.auth.get_headers(query_params)

        try:
            response = requests.delete(url, headers=headers, params=query_params, timeout=10)
            response.raise_for_status()
            cancel_result = response.json()
            return cancel_result
        except requests.exceptions.RequestException as e:
            print(f"❌ 주문 취소 실패: {e}")
            return None

    def get_pending_orders(self, market=None):
        """
        체결 대기 주문 목록 조회 (편의 메서드)
        :param market: 마켓 ID (선택)
        :return: 체결 대기 중인 주문 목록
        """
        return self.get_orders(market=market, state='wait')

    def cancel_all_orders(self, market=None):
        """
        모든 체결 대기 주문 취소 (편의 메서드)
        :param market: 마켓 ID (선택, 없으면 전체)
        :return: 취소된 주문 수
        """
        pending_orders = self.get_pending_orders(market)
        if not pending_orders:
            print("취소할 주문이 없습니다.")
            return 0

        cancel_count = 0
        for order in pending_orders:
            result = self.cancel_order(order['uuid'])
            if result:
                cancel_count += 1
                print(f"✅ 주문 취소: {order['market']} {order['side']} {order['volume']}")

        return cancel_count


# 독립 실행 예시
if __name__ == "__main__":
    from config.settings import Settings
    from api.auth import BithumbAuth

    Settings.validate()
    auth = BithumbAuth(Settings.ACCESS_KEY, Settings.SECRET_KEY)
    order_api = OrderAPI(auth)

    # 체결 대기 주문 조회
    print(f"📋 {Settings.TRADING_MARKET} 체결 대기 주문 조회")
    pending = order_api.get_pending_orders(Settings.TRADING_MARKET)
    if pending:
        print(f"대기 중인 주문: {len(pending)}건")
        for order in pending[:3]:  # 최근 3개만 출력
            print(f"  - {order['side']} {order['volume']} @ {order['price']}")
    else:
        print("대기 중인 주문 없음")

    # 완료된 주문 조회
    print(f"\n✅ 최근 완료된 주문 조회")
    done_orders = order_api.get_orders(market=Settings.TRADING_MARKET, state='done', limit=5)
    if done_orders:
        print(f"완료된 주문: {len(done_orders)}건")
