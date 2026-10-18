"""模板内容/变量与版本一起冻结；渲染不进行二次解释。"""

from __future__ import annotations

import hashlib
from typing import Any, Literal

from jinja2 import StrictUndefined, meta
from jinja2.sandbox import SandboxedEnvironment
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.workflow import PromptTemplate

DEFAULT_TEMPLATE_ID = "p4.fixture.state"
DEFAULT_TEMPLATE = (
    "协议夹具任务：{{ task }}\n主体：{{ subject }}\n期间：{{ periods }}\n文档：{{ documents }}"
)
DEFAULT_VARIABLES = ("documents", "periods", "subject", "task")


class TemplateSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    schema_version: Literal["prompt-template-v1"] = "prompt-template-v1"
    template_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    content: str = Field(min_length=1, max_length=32000)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    variables: tuple[str, ...]

    @model_validator(mode="after")
    def validate_content(self) -> TemplateSnapshot:
        if hashlib.sha256(self.content.encode()).hexdigest() != self.content_sha256:
            raise ValueError("模板内容 hash 不一致")
        environment = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False)
        names = meta.find_undeclared_variables(environment.parse(self.content))
        if len(set(self.variables)) != len(self.variables) or set(self.variables) != names:
            raise ValueError("模板登记变量与内容不一致")
        return self

    def render(self, values: dict[str, Any]) -> str:
        if set(values) != set(self.variables):
            raise ValueError("模板变量缺失或出现未登记变量")

        # 只接受 JSON 数据，禁止把带可调用方法的服务/配置对象放入模板上下文。
        def check(value: Any) -> None:
            if value is None or type(value) in (str, bool, int):
                return
            if isinstance(value, (list, tuple)):
                for child in value:
                    check(child)
                return
            if isinstance(value, dict) and all(type(key) is str for key in value):
                for child in value.values():
                    check(child)
                return
            raise ValueError("模板只允许 JSON 变量")

        check(values)
        environment = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False)
        rendered = environment.from_string(self.content).render(values)
        if len(rendered.encode()) > 131072:
            raise ValueError("渲染结果超过 128 KiB")
        return rendered


async def freeze_template(session: AsyncSession, template_id: str) -> TemplateSnapshot:
    row = await session.scalar(
        select(PromptTemplate).where(
            PromptTemplate.template_id == template_id, PromptTemplate.active.is_(True)
        )
    )
    if row is None:
        raise ValueError("模板尚未登记或未激活")
    return TemplateSnapshot(
        template_id=row.template_id,
        version=row.version,
        content=row.content,
        content_sha256=row.content_sha256,
        variables=tuple(row.variables),
    )


async def register_template(session: AsyncSession, snapshot: TemplateSnapshot) -> None:
    """管理侧事务调用；同版本同内容可重放，不静默覆盖内容或自动激活。"""
    row = await session.get(PromptTemplate, (snapshot.template_id, snapshot.version))
    if row is not None:
        if (
            row.content != snapshot.content
            or row.content_sha256 != snapshot.content_sha256
            or tuple(row.variables) != snapshot.variables
        ):
            raise ValueError("模板版本已存在且内容冲突")
        return
    session.add(
        PromptTemplate(
            template_id=snapshot.template_id,
            version=snapshot.version,
            content=snapshot.content,
            content_sha256=snapshot.content_sha256,
            variables=list(snapshot.variables),
            active=False,
        )
    )


async def activate_template(session: AsyncSession, template_id: str, version: int) -> None:
    """管理侧事务激活；序列化同模板竞争，冻结的旧运行不读取 active。"""
    await session.execute(
        text(
            "SELECT pg_advisory_xact_lock(hashtextextended("
            "current_schema() || ':prompt:' || :template_id, 0))"
        ),
        {"template_id": template_id},
    )
    row = await session.get(PromptTemplate, (template_id, version))
    if row is None:
        raise ValueError("待激活模板不存在")
    await session.execute(
        update(PromptTemplate).where(PromptTemplate.template_id == template_id).values(active=False)
    )
    await session.flush()
    row.active = True
