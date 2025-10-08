# api/auth.py

import jwt
import hashlib
import uuid
from urllib.parse import urlencode, unquote
import time


class BithumbAuth:
    """
    빗썸 API JWT 인증 클래스
    """

    def __init__(self, access_key, secret_key):
        """
        :param access_key: 빗썸 Access Key
        :param secret_key: 빗썸 Secret Key
        """
        self.access_key = access_key
        self.secret_key = secret_key

    def _generate_query_hash(self, query_string):
        """
        쿼리 문자열 해시 생성
        :param query_string: URL 쿼리 문자열
        :return: SHA512 해시
        """
        m = hashlib.sha512()
        m.update(query_string.encode())
        return m.hexdigest()

    def generate_token(self, query_params=None):
        """
        JWT 인증 토큰 생성
        :param query_params: 쿼리 파라미터 딕셔너리
        :return: Authorization 헤더 값
        """
        payload = {
            'access_key': self.access_key,
            'nonce': str(uuid.uuid4()),
            'timestamp': int(time.time() * 1000)
        }

        # 쿼리 파라미터가 있는 경우 해시 추가
        if query_params:
            query_string = unquote(urlencode(query_params, doseq=True))
            m = hashlib.sha512()
            m.update(query_string.encode())
            query_hash = m.hexdigest()
            payload['query_hash'] = query_hash
            payload['query_hash_alg'] = 'SHA512'

        # JWT 토큰 생성
        jwt_token = jwt.encode(payload, self.secret_key, algorithm='HS256')
        return f'Bearer {jwt_token}'

    def get_headers(self, query_params=None):
        """
        API 요청용 헤더 생성
        :param query_params: 쿼리 파라미터 딕셔너리
        :return: 헤더 딕셔너리
        """
        return {
            'Authorization': self.generate_token(query_params),
            'Content-Type': 'application/json'
        }


# 독립 실행 예시
if __name__ == "__main__":
    from config.settings import Settings

    Settings.validate()
    auth = BithumbAuth(Settings.ACCESS_KEY, Settings.SECRET_KEY)

    # 테스트: 쿼리 파라미터 없는 경우
    headers1 = auth.get_headers()
    print("✅ 기본 헤더 생성 완료")
    print(f"Authorization: {headers1['Authorization'][:50]}...")

    # 테스트: 쿼리 파라미터 있는 경우
    headers2 = auth.get_headers({'market': 'KRW-BTC'})
    print("✅ 쿼리 헤더 생성 완료")
