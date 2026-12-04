"""控制台 + 按天文件日志。"""
import logging
import os
from datetime import datetime

from config.read_config import config

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ROOT_LOGGER_NAME = "pytest_project"
_configured = False


def _configure_root():
    """初始化控制台和文件日志。"""
    global _configured
    if _configured:
        return

    root_logger = logging.getLogger(ROOT_LOGGER_NAME)
    root_logger.setLevel(_get_level())

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 控制台输出
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root_logger.addHandler(console)

    # 文件输出：按天切分，文件名即日期
    log_dir = os.path.join(BASE_DIR, "logs")
    os.makedirs(log_dir, exist_ok=True)
    file_handler = logging.FileHandler(
        os.path.join(log_dir, f"{datetime.now().strftime('%Y-%m-%d')}.log"),
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    root_logger.addHandler(file_handler)

    # 不再向 root 传播，避免第三方库/框架重复打印
    root_logger.propagate = False
    _configured = True


def _get_level():
    
    name = str(config.get("log", "level", default="INFO")).upper()
    return getattr(logging, name, logging.INFO)


def get_logger(name="test"):
    """返回业务 logger。"""
    _configure_root()
    return logging.getLogger(f"{ROOT_LOGGER_NAME}.{name}")
