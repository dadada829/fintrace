"""config.yaml 加载。

错误处理原则：配置文件读不到/写错了，必须给出"人能直接照着修"的信息
（文件路径 + 具体字段 + 期望类型），而不是抛一个裸的 Pydantic ValidationError。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from app.config.models import ConfigFile
from app.errors import ConfigError


def load_config_file(path: str | Path) -> ConfigFile:
    """从 YAML 文件加载静态配置。文件不存在时返回全默认值（配置是可选的覆盖）。"""
    file_path = Path(path)
    if not file_path.exists():
        return ConfigFile()

    try:
        raw_text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(
            f"配置文件无法读取：{file_path}",
            details={"path": str(file_path), "reason": str(exc)},
        ) from exc

    try:
        parsed: Any = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise ConfigError(
            f"配置文件 YAML 语法错误：{file_path}",
            details={"path": str(file_path), "reason": str(exc)},
        ) from exc

    if parsed is None:
        return ConfigFile()
    if not isinstance(parsed, dict):
        raise ConfigError(
            f"配置文件根节点必须是对象（mapping）：{file_path}",
            details={"path": str(file_path), "actual_type": type(parsed).__name__},
        )

    try:
        return ConfigFile.model_validate(parsed)
    except ValidationError as exc:
        raise ConfigError(
            f"配置文件字段校验失败：{file_path}",
            details={
                "path": str(file_path),
                # 只保留定位信息，不回显 value（配置里可能有内网地址等敏感信息）
                "issues": [
                    {
                        "loc": [str(part) for part in err["loc"]],
                        "type": err["type"],
                        "msg": err["msg"],
                    }
                    for err in exc.errors()
                ],
            },
        ) from exc


def dump_config_file(config: ConfigFile) -> dict[str, Any]:
    """转成可 JSON/YAML 序列化的 dict（供 /meta/config 展示）。"""
    return config.model_dump(mode="json")
