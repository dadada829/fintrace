"""25 种凭据形态 × 四条持久路径；全部是明确标记的非生产秘密。"""

from __future__ import annotations

SHAPES = (
    "password",
    "camel-key",
    "credential-map",
    "credential-list",
    "secret-map",
    "upper-key",
    "access-token",
    "bearer",
    "jwt",
    "postgres",
    "redis",
    "http-userinfo",
    "query",
    "encoded-query-key",
    "repeated-query",
    "fragment",
    "secret-key-name",
    "bearer-key-name",
    "deep-credential",
    "array-credential",
    "private-key",
    "signing-key",
    "cookie",
    "mixed-credential",
    "large-array",
)
ROUTES = ("direct-L0", "direct-L2", "receipt-L3", "cached-receipt-L2")


def record_fixture(index, route):
    name = f"{route}-{SHAPES[index]}"
    secret = f"fixture-plain-secret-{index:02d}-{route}"
    if index == 0:
        nested = {"password": secret}
    elif index == 1:
        nested = {"apiKey": secret}
    elif index == 2:
        nested = {"credentials": {"value": secret}}
    elif index == 3:
        nested = {"credentials": [{"value": secret}]}
    elif index == 4:
        nested = {"secrets": {"provider": secret}}
    elif index == 5:
        nested = {"CLIENT_SECRET": secret}
    elif index == 6:
        nested = {"accessToken": secret}
    elif index == 7:
        nested = {"message": f"Bearer {secret}"}
    elif index == 8:
        secret = f"eyJfixture{index:02d}.fixturePayload.fixtureSignature"
        nested = {"message": secret}
    elif index == 9:
        nested = {"url": f"postgresql+asyncpg://fixture:{secret}@localhost/db"}
    elif index == 10:
        nested = {"url": f"redis://:{secret}@localhost/0"}
    elif index == 11:
        nested = {"url": f"https://fixture:{secret}@example.invalid/result"}
    elif index == 12:
        nested = {"url": f"https://example.invalid/result?access_token={secret}&page=2"}
    elif index == 13:
        nested = {"url": f"https://example.invalid/result?%61pi%5Fkey={secret}&page=2"}
    elif index == 14:
        nested = {"url": f"https://example.invalid/?token={secret}&token={secret}&page=2"}
    elif index == 15:
        nested = {"url": f"https://example.invalid/#refresh_token={secret}&tab=2"}
    elif index == 16:
        secret = f"sk-fixture-secret-as-key-{index:02d}"
        nested = {secret: "configured"}
    elif index == 17:
        nested = {f"Bearer {secret}": "configured"}
    elif index == 18:
        nested = {"credentials": {"scope": {"leaf": {"value": secret}}}}
    elif index == 19:
        nested = [{"connection": {"credentials": {"value": secret}}}]
    elif index == 20:
        nested = {"privateKey": secret}
    elif index == 21:
        nested = {"signing_key": secret}
    elif index == 22:
        nested = {"cookie": secret}
    elif index == 23:
        nested = {"credentials": [{"nested": [secret, {"value": secret}]}]}
    else:
        nested = [{"position": i, "credentials": {"value": secret}} for i in range(120)]
    result = {
        "fixture_id": name,
        "metadata": nested,
        "amount": "123.45",
        "tokens_in": 7,
        "confidence": 0.875,
        "business_nested": {"a": {"b": {"c": {"d": {"value": "keep-business-value"}}}}},
    }
    if index % 2:
        result["large_business_text"] = "财务正文-keep-" * 3000
    return name, secret, result
