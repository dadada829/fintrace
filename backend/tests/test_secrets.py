r"""密钥与敏感文件的仓库防线测试。

这一组守的是"密钥不要进 Git"这条底线。它的存在有两个具体原因：

**1. 代价不可逆。** 密钥一旦 push，就已经进了远端历史与可能的索引缓存；
即便随后 force-push 删除，也无法确认没有被抓取。唯一的补救是轮换密钥。
所以在提交前拦住远比事后补救便宜。

**2. 检查命令本身会失灵，而失灵的检查比没有检查更危险。**
本文件的第一版就是反面教材，两个坑都真实踩到：

- 用 `grep -r --exclude-dir=...` 扫工作区：**静默漏掉了 `.env`**
  （本机 `grep` 实为 ugrep 7.8.4，`-r` 与 `--exclude-dir` 组合行为与 GNU grep 不一致）
- 改用 `git grep` 后仍然漏：**`git grep` 没有 revision 参数时只搜"已跟踪文件"**，
  而本仓库当时还没有第一个 commit，索引为空 → 它什么都没搜就返回"无命中"，
  测试变成恒真的空断言

因此现在统一用 `git ls-files --cached --others --exclude-standard` 取
"**git 会追踪的全部文件**"（已跟踪 + 未跟踪且未被忽略），它与索引状态无关，
无论有没有 commit 都成立。下面还包含一个自检用例，确保扫描器本身不会退化成空操作。

**3. "什么是密钥"只能有一处定义。**（2026-09-18 复核实测到的第二个真实缺口）
本文件原来自己写了一份模式 `sk-[A-Za-z0-9]{20,}`，而脱敏层写的是
`sk-[A-Za-z0-9_\-]{8,}` —— 扫描侧更窄，因为它不允许连字符。于是
`sk-proj-…` / `sk-svcacct-…` 这类**现行** OpenAI 密钥：

    仓库防线检出：[]（一个字符都不报）      脱敏层输出：key=[REDACTED]

同一个字符串，一个认为"这是密钥"，另一个认为"不是"。而脱敏工作正常又会让人
以为"防线整体有效"。所以现在两处共用 `redaction.SECRET_SHAPE_RE`，
并由 `TestBothDefencesAgreeOnTheSameString` 把"两道防线判断一致"钉死。
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.observability.redaction import SECRET_SHAPE_RE

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"

# 密钥形态与脱敏层共用同一处定义（见模块 docstring 第 3 点）。
# 绝不要在这里另写一份：两份定义一旦漂移，漏检是静默的。
SECRET_PATTERN = SECRET_SHAPE_RE

# 占位值特征：单一字符重复（sk-xxxx）、含明显占位词。
# 不排除它们会导致 `.env.example` 被误报，而"检查报假警"的结局通常是
# 有人把整条检查注释掉 —— 比不检查更糟。
# "fixture" 是项目约定：测试里需要"看起来像密钥"的样本时，必须带 fixture 标记
# （例如 sk-fixtureA1b2C3d4E5f6）。这样既能让脱敏正则被真实地测到，
# 又不会让本扫描器把测试夹具误报成泄漏。约定比逐个文件开白名单更好维护。
PLACEHOLDER_HINTS = (
    "xxx",
    "your",
    "example",
    "placeholder",
    "changeme",
    "redacted",
    "fixture",
)

_MAX_SCAN_BYTES = 1_000_000
_SKIP_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".pdf",
    ".zip",
    ".gz",
    ".whl",
    ".pyc",
    ".ico",
    ".woff",
    ".woff2",
    ".ttf",
    ".so",
    ".dll",
    ".exe",
}


# 显式解析 git 的可执行路径，而不是依赖 PATH（ruff S607）。
# PATH 里可能存在与 git 同名的可执行文件，测试辅助函数不该有这种不确定性。
GIT = shutil.which("git") or "git"


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    # ruff 的 S603 在此为误报：args 全部来自本文件内的硬编码字面量，
    # 不存在外部输入参与命令构造（这一点由调用点可审阅确认）。
    return subprocess.run(  # noqa: S603
        [GIT, *args], cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8", check=False
    )


def _in_git_repo() -> bool:
    return _git("rev-parse", "--is-inside-work-tree").returncode == 0


def _trackable_files() -> list[Path]:
    """git 会追踪的全部文件（已跟踪 + 未跟踪但未被忽略）。

    这是"提交时会带上什么"的权威集合，且不依赖索引里是否已有内容 ——
    这正是 `git grep` 做不到的地方（仓库还没有首个 commit 时它一个文件都搜不到）。
    """
    result = _git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    assert result.returncode == 0, f"git ls-files 失败：{result.stderr}"
    return [REPO_ROOT / p for p in result.stdout.split("\0") if p]


def is_placeholder(value: str) -> bool:
    """判断是否为占位值而非真实密钥。"""
    lowered = value.lower()
    if any(hint in lowered for hint in PLACEHOLDER_HINTS):
        return True
    # sk-xxxxxxxx / sk-00000000：去掉前缀后只有一种字符
    body = value[3:] if value.startswith("sk-") else value
    return len(set(body)) <= 1


def find_secrets_in(text: str) -> list[str]:
    """在文本中找出疑似真实密钥（排除占位值）。"""
    return [match for match in SECRET_PATTERN.findall(text) if not is_placeholder(match)]


pytestmark = pytest.mark.skipif(
    not _in_git_repo(), reason="不在 git 仓库中（例如源码导出包），跳过仓库防线检查"
)


class TestScannerItselfWorks:
    """自检：确保扫描器不会退化成"永远通过"。

    没有这一组，上面两个真实踩过的坑（grep 漏文件、git grep 空索引）在改坏之后
    依然会显示"全部通过"。**校验器的可信度必须先被校验。**
    """

    def test_trackable_files_is_not_empty(self):
        files = _trackable_files()
        assert len(files) > 20, (
            f"只取到 {len(files)} 个文件，集合明显不完整 —— 此时下面的泄漏检查会变成空断言"
        )
        assert any(f.name == "main.py" for f in files), "未取到 backend/app/main.py"

    def test_detects_realistic_key(self):
        # 样本在运行时拼接，文件里不出现完整的密钥字面量。
        # 原因：本文件自己也在被扫描的集合里 —— 直接写完整样本会被自己扫到，
        # 于是要么测试失败，要么为了让它通过而放松扫描规则（后者等于自废检查）。
        # 拼接是这类"扫描器自检"的标准做法。
        realistic = "sk-" + "Zq7Wm2Xr9Kp4Ld1Nv6Yt3"
        assert find_secrets_in(f"API_KEY={realistic}") == [realistic]

    def test_detects_hyphenated_key(self):
        """R-08：连字符型密钥（sk-proj-… / sk-svcacct-…）必须被检出。

        这一条就是那个漏检本身：旧的扫描模式不允许连字符，于是现行 OpenAI
        密钥格式在这道防线上完全隐形 —— 而它在脱敏层是会被打码的，
        正是这种"一半在工作"最容易被当成"整体有效"。
        """
        proj = "sk-" + "proj-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6"
        svcacct = "sk-" + "svcacct-" + "Zq7Wm2Xr9Kp4Ld1Nv6Yt3"
        assert find_secrets_in(f"OPENAI_API_KEY={proj}") == [proj]
        assert find_secrets_in(f"OPENAI_API_KEY={svcacct}") == [svcacct]

    def test_fixture_prefix_is_not_reported(self):
        """fixture 约定是假阳性的唯一抑制手段，必须确认它仍然生效。"""
        for placeholder in (
            "sk-fixtureA1b2C3d4E5f6G7h8",
            "sk-fixture-super-secret-value-0123456789",
            "sk-proj-fixture-0123456789",
        ):
            assert find_secrets_in(f"KEY={placeholder}") == [], (
                f"带 fixture 标记的样本 {placeholder!r} 被误报，"
                "说明用例要么该改样本命名、要么抑制逻辑坏了"
            )

    def test_ignores_placeholders(self):
        for placeholder in (
            "sk-xxxxxxxxxxxxxxxxxxxxxxxx",
            "sk-0000000000000000000000",
            "sk-your-key-here-aaaaaaaaaa",
            "sk-REPLACEDREDACTED000000",
        ):
            assert find_secrets_in(f"KEY={placeholder}") == [], (
                f"占位值 {placeholder!r} 被误判为真实密钥，说明排除逻辑失效"
            )

    def test_detects_aws_key(self):
        # 同 test_detects_realistic_key：AWS key 格式固定，无法用 fixture 标记区分，
        # 所以只能靠运行时拼接让文件里不出现完整字面量
        aws_key = "AKIA" + "3KQ7ZP2NXLMWV4TB"
        assert find_secrets_in(aws_key) == [aws_key]


class TestBothDefencesAgreeOnTheSameString:
    """R-08 的核心断言：脱敏层与仓库扫描必须对同一个字符串给出同样的判断。

    两道防线回答的是同一个问题（"这串字符是不是密钥"），答案不一致就一定会
    在某一边漏检；而漏检的那一边恰好是最不容易被发现的（仓库扫描的输出是
    "无命中"，与"一切干净"长得一模一样）。
    """

    SAMPLES = (
        "sk-" + "proj-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6",
        "sk-" + "Zq7Wm2Xr9Kp4Ld1Nv6Yt3",
        "AKIA" + "3KQ7ZP2NXLMWV4TB",
    )

    def test_scanner_and_redactor_share_one_definition(self):
        from app.observability.redaction import SECRET_SHAPE_RE, redact_text

        assert SECRET_PATTERN is SECRET_SHAPE_RE, (
            "仓库扫描必须直接复用脱敏层的模式对象，而不是复制一份等价表达式 —— "
            "复制会随时间漂移，而漂移的表现是静默漏检"
        )
        for key in self.SAMPLES:
            assert find_secrets_in(f"X={key}") == [key], f"仓库防线漏检：{key}"
            assert key not in redact_text(f"X={key}"), f"脱敏层漏检：{key}"


class TestSecretsStayOutOfGit:
    def test_env_file_is_gitignored(self):
        """`.env` 必须被忽略 —— 它是唯一存放真实密钥的地方。"""
        result = _git("check-ignore", "-v", "backend/.env")
        assert result.returncode == 0, (
            "backend/.env 未被 .gitignore 忽略！真实密钥会被提交进版本历史。"
        )
        assert ".env" in result.stdout

    def test_runtime_artifacts_are_gitignored(self):
        """运行期数据（备份、原始 PDF、页面图）不应入库。"""
        for path in ("backend/var/", "backend/.venv/"):
            assert _git("check-ignore", "-q", path).returncode == 0, f"{path} 未被忽略"

    def test_env_file_not_in_trackable_set(self):
        """`.env` 不能出现在"git 会追踪的文件"里。

        这条比 `check-ignore` 更强：`check-ignore` 只说明"现在会被忽略"，
        但如果文件在加入 .gitignore **之前**已经 `git add` 过，
        gitignore 对它无效（git 会继续跟踪已跟踪的文件）。
        直接检查可追踪集合能同时覆盖这两种情形。
        """
        names = {str(f.relative_to(REPO_ROOT)).replace("\\", "/") for f in _trackable_files()}
        assert "backend/.env" not in names, (
            "backend/.env 会进入版本控制！若它已被跟踪，需执行 git rm --cached backend/.env"
        )
        assert not any(n.startswith("backend/var/") for n in names), (
            "backend/var/ 下的运行期产物会进入版本控制"
        )

    def test_no_real_key_in_trackable_files(self):
        """扫描"git 会追踪的全部文件"，不应出现真实密钥。"""
        findings: list[str] = []
        for path in _trackable_files():
            if path.suffix.lower() in _SKIP_SUFFIXES:
                continue
            try:
                if path.stat().st_size > _MAX_SCAN_BYTES:
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for hit in find_secrets_in(text):
                findings.append(f"{path.relative_to(REPO_ROOT)}: {hit}")

        assert findings == [], (
            "以下受版本控制的文件中出现疑似真实密钥：\n  "
            + "\n  ".join(findings)
            + "\n请移到 backend/.env（已被忽略），并轮换该密钥。"
        )

    def test_settings_and_config_have_no_deployment_credentials(self):
        """受跟踪的配置文件里不允许出现"带密码且指向非本机"的 DSN。

        用模式匹配而不是硬编码某个具体地址：硬编码只能挡住"我已经知道的那个地址"，
        而这条规则应当拦住**任何**真实部署地址（换环境后依然有效）。
        与此同时，指向 127.0.0.1 / localhost 的占位 DSN 是允许的 —— 那正是
        settings.py 里刻意保留的 fail-fast 占位值。
        """
        credentialed = re.compile(r"://[^:@/\s]+:[^@/\s]+@(?!127\.0\.0\.1|localhost)")
        for relative in ("backend/app/config/settings.py", "backend/config.yaml"):
            text = (REPO_ROOT / relative).read_text(encoding="utf-8")
            hits = credentialed.findall(text)
            assert hits == [], (
                f"{relative} 出现指向非本机、且带密码的连接串：{hits}。"
                "真实部署地址与密码只应放在 backend/.env（已被忽略）"
            )

    def test_placeholder_defaults_point_at_localhost(self):
        """反向确认：settings.py 的默认值确实指向本机占位地址。

        没有这条，"上面那个检查通过"也可能是因为默认值被改成了别的形态，
        而不是因为它真的安全。
        """
        from app.config.settings import DEFAULT_DATABASE_URL, DEFAULT_REDIS_URL

        assert "127.0.0.1" in DEFAULT_DATABASE_URL
        assert "127.0.0.1" in DEFAULT_REDIS_URL

    def test_env_example_contains_only_placeholders(self):
        """模板文件里只能是占位值。"""
        example = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8")
        assert find_secrets_in(example) == [], ".env.example 中疑似真实密钥，模板必须只放占位值"
