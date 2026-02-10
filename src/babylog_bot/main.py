from __future__ import annotations

import asyncio
import logging

from .bot import BabyLogBot
from .config import RuntimeConfig


async def _main() -> None:
    logging.basicConfig(level=logging.INFO)
    cfg = RuntimeConfig.from_env()
    bot = BabyLogBot(cfg)
    await bot.start()


def main() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    main()
