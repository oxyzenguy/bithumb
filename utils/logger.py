# utils/logger.py

import logging
from config.settings import Settings


def setup_logger(name="TradingBot"):
    """
    로거 설정
    :param name: 로거 이름
    :return: Logger 인스턴스
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, Settings.LOG_LEVEL))

    # 콘솔 핸들러
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG)

    # 포맷 설정
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    console_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    return logger


# 독립 실행 예시
if __name__ == "__main__":
    logger = setup_logger()
    logger.info("✅ 로거 설정 완료")
