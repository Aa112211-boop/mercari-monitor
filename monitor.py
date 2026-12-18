import asyncio
import json
import os
from pathlib import Path

import httpx
from mercapi import Mercapi

KEYWORD = os.environ.get("MERCARI_KEYWORD", "你的关键词")
PRICE_MAX = int(os.environ.get("MERCARI_PRICE_MAX", "3000"))
SPT = os.environ["WXPUSHER_SPT"]
SEEN_FILE = Path("seen_ids.json")


def load_seen() -> set:
    if SEEN_FILE.exists():
        return set(json.loads(SEEN_FILE.read_text()))
    return set()


def save_seen(ids: set):
    SEEN_FILE.write_text(json.dumps(sorted(ids), ensure_ascii=False, indent=2))


def notify(name: str, price: int, url: str):
    content = f"🔔 新低价\n{name}\n¥{price:,}\n{url}"
    resp = httpx.post(
        "https://wxpusher.zjiecode.com/api/send/message/simple-push",
        json={
            "content": content,
            "summary": f"新低价：{name}",
            "contentType": 1,
            "spt": SPT,
        },
        timeout=15,
    )
    body = resp.json()
    if body.get("code") != 1000:
        print(f"推送失败: {body}")


async def main():
    seen = load_seen()
    m = Mercapi()

    results = await m.search(
        KEYWORD,
        price_max=PRICE_MAX,
        sort="created_time",
    )

    notified = 0
    for item in results.items:
        if item.id in seen:
            continue
        if item.price is None or item.price > PRICE_MAX:
            continue

        url = f"https://jp.mercari.com/item/{item.id}"
        notify(item.name, item.price, url)
        seen.add(item.id)
        notified += 1

    save_seen(seen)
    print(f"检查完成：发现 {len(results.items)} 条，新通知 {notified} 条")


if __name__ == "__main__":
    asyncio.run(main())
