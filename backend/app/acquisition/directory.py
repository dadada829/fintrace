"""Deployment-owned issuer directory; API clients provide only a strong key."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from pydantic import model_validator

from app.acquisition.contracts import FrozenModel, IssuerKey, IssuerRecord
from app.errors import ValidationError


class IssuerDirectory(FrozenModel):
    version: Literal["acquisition-issuer-directory-v1"] = "acquisition-issuer-directory-v1"
    records: tuple[IssuerRecord, ...]

    @model_validator(mode="after")
    def unique_keys(self) -> IssuerDirectory:
        keys = [(r.issuer.namespace, r.issuer.value) for r in self.records]
        if len(set(keys)) != len(keys):
            raise ValueError("获取主体目录存在重复强标识")
        return self

    @classmethod
    def load(cls, path: Path, expected: str) -> IssuerDirectory:
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("获取主体目录摘要不一致")
        return cls.model_validate_json(raw)

    def resolve(self, key: IssuerKey) -> IssuerRecord:
        for record in self.records:
            if record.issuer == key:
                return record
        raise ValidationError("主体尚未登记到获取目录，请先登记官方主体记录")
