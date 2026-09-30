"""真实事件循环探针：记录 Timeout.expired 与 deadline 时钟比较的差异。"""

from __future__ import annotations

import asyncio


async def probe() -> None:
    loop = asyncio.get_running_loop()
    early = 0
    for index in range(20):
        deadline = loop.time() + 0.05
        timeout = asyncio.timeout_at(deadline)
        try:
            async with timeout:
                await asyncio.sleep(0.5)
        except TimeoutError:
            delta = loop.time() - deadline
            early += delta < 0
            print(f"case={index + 1} expired={timeout.expired()} delta_ms={delta * 1000:.3f}")
    print(f"expired_before_clock_deadline={early}/20")


if __name__ == "__main__":
    asyncio.run(probe())
