# api/account.py

import requests
from config.settings import Settings


class AccountAPI:
    """
    계정 잔고 조회 및 주문 가능 정보 조회
    """

    def __init__(self, auth):
        """
        :param auth: BithumbAuth 인스턴스
        """
        self.auth = auth
        self.base_url = Settings.BASE_URL

    def get_accounts(self):
        """
        전체 계좌 조회
        :return: 보유 중인 자산 정보 리스트
        """
        url = f"{self.base_url}/v1/accounts"
        headers = self.auth.get_headers()

        try:
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            accounts = response.json()
            return accounts
        except requests.exceptions.RequestException as e:
            print(f"❌ 계좌 조회 실패: {e}")
            return None

    def get_balance(self, currency=None):
        """
        특정 화폐의 잔고 조회 (편의 메서드)
        :param currency: 화폐 코드 (예: 'KRW', 'BTC', 'SOL')
        :return: 해당 화폐의 계좌 정보
        """
        accounts = self.get_accounts()
        if not accounts:
            return None

        if currency:
            # 특정 화폐만 필터링
            for account in accounts:
                if account['currency'] == currency:
                    return account
            return None
        else:
            # 전체 잔고 반환
            return accounts

    def get_order_chance(self, market):
        """
        마켓별 주문 가능 정보 조회
        :param market: 마켓 ID (예: 'KRW-BTC', 'KRW-SOL')
        :return: 주문 가능 정보
        """
        url = f"{self.base_url}/v1/orders/chance"
        query_params = {'market': market}
        headers = self.auth.get_headers(query_params)

        try:
            response = requests.get(url, headers=headers, params=query_params, timeout=10)
            response.raise_for_status()
            order_chance = response.json()
            return order_chance
        except requests.exceptions.RequestException as e:
            print(f"❌ 주문 가능 정보 조회 실패: {e}")
            return None

    def print_balance_summary(self):
        """
        잔고 요약 출력 (디버깅용)
        """
        accounts = self.get_accounts()
        if not accounts:
            print("잔고 정보를 가져올 수 없습니다.")
            return

        print("\n" + "=" * 60)
        print("💰 계좌 잔고 현황")
        print("=" * 60)
        for account in accounts:
            balance = float(account['balance'])
            locked = float(account['locked'])
            total = balance + locked

            if total > 0:  # 잔고가 있는 것만 출력
                currency = account['currency']
                avg_buy_price = account.get('avg_buy_price', '0')
                print(f"\n[{currency}]")
                print(f"  주문가능: {balance:,.8f}")
                print(f"  주문중: {locked:,.8f}")
                print(f"  총보유: {total:,.8f}")
                if float(avg_buy_price) > 0:
                    print(f"  매수평균가: {float(avg_buy_price):,.2f}")
        print("=" * 60)


# 독립 실행 예시
if __name__ == "__main__":
    from config.settings import Settings
    from api.auth import BithumbAuth

    Settings.validate()
    auth = BithumbAuth(Settings.ACCESS_KEY, Settings.SECRET_KEY)
    account_api = AccountAPI(auth)

    # 전체 계좌 조회
    print("📊 전체 계좌 조회 테스트")
    account_api.print_balance_summary()

    # KRW 잔고만 조회
    print("\n💵 KRW 잔고 조회")
    krw_balance = account_api.get_balance('KRW')
    if krw_balance:
        print(f"주문가능: {float(krw_balance['balance']):,.0f}원")

    # 주문 가능 정보 조회
    print(f"\n📈 {Settings.TRADING_MARKET} 주문 가능 정보 조회")
    order_chance = account_api.get_order_chance(Settings.TRADING_MARKET)
    if order_chance:
        print(f"매수 수수료: {float(order_chance['bid_fee']) * 100:.2f}%")
        print(f"매도 수수료: {float(order_chance['ask_fee']) * 100:.2f}%")
        print(f"최소 주문금액: {float(order_chance['market']['bid']['min_total']):,.0f}원")
