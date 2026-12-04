"""读取 data/ 下的 yaml 文件。"""
import os

import yaml

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_yaml(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_test_data(rel_path):
    full_path = os.path.join(BASE_DIR, "data", rel_path)
    return read_yaml(full_path)
