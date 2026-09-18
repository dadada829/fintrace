"""测试包。

加 __init__.py 是为了让 mypy 能把 tests 当包处理（否则 conftest.py 会被
以 "conftest" 和 "tests.conftest" 两个模块名重复发现而报错），同时也让
测试里的 `from tests.conftest import ...` 与 mypy/pytest 的解析保持一致。
"""
