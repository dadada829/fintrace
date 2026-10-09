"""CentOS Python 2.7 运行脚本的现代类型接口；不改变 VM 可执行字节。"""

from typing import Any

access: Any
RESTORE_BACKUP: str

def restored_config(data: bytes) -> bytes: ...
def restored_keys(current: bytes, original: bytes, key_type: str, blob: str) -> bytes: ...
def restore() -> None: ...
