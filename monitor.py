import asyncio
import json
import os
from pathlib import Path

import httpx
from mercapi import Mercapi

raw_keywords = os.environ.get("MERCARI_KEYWORD", "你的关键词")
# 支持英文逗号、中文逗号分隔
KEYWORDS = [k.strip() for k in raw_keywords.replace("，", ",").split(",") if k.strip()]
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
    notified = 0
    total_found = 0

    for kw in KEYWORDS:
        try:
            try:
                results = await m.search(
                    kw,
                    price_max=PRICE_MAX,
                    sort="created_time",
                )
            except TypeError:
                # 兼容 mercapi 某些版本不支持参数的情况
                results = await m.search(kw)
        except Exception as e:
            print(f"搜索 [{kw}] 失败: {e}")
            await asyncio.sleep(2)
            continue

        total_found += len(results.items)

        for item in results.items:
            if item.id in seen:
                continue
            if item.price is None or item.price > PRICE_MAX:
                continue

            url = f"https://jp.mercari.com/item/{item.id}"
            notify(item.name, item.price, url)
            seen.add(item.id)
            notified += 1

        # 每个词之间停 2 秒，降低被 Mercari 风控的概率
        await asyncio.sleep(2)

    save_seen(seen)
    print(f"检查完成：共 {len(KEYWORDS)} 个词，发现 {total_found} 条，新通知 {notified} 条")


if __name__ == "__main__":
    asyncio.run(main())
