import asyncio
import json
import os
from pathlib import Path

import httpx
from mercapi import Mercapi

raw_targets = os.environ.get("MERCARI_KEYWORD", "你的关键词:3000")
default_max = int(os.environ.get("MERCARI_PRICE_MAX", "3000"))
SPT = os.environ["WXPUSHER_SPT"]
SEEN_FILE = Path("seen_ids.json")


def parse_targets(raw: str):
    """解析 '词1:1000,词2:3000,词3' -> [(词1, 1000), (词2, 3000), (词3, default)]"""
    targets = []
    for part in raw.replace("，", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part or "：" in part:
            kw, p = part.replace("：", ":").rsplit(":", 1)
            kw = kw.strip()
            try:
                limit = int(p.strip())
            except ValueError:
                limit = default_max
        else:
            kw, limit = part, default_max
        if kw:
            targets.append((kw, limit))
    return targets


def load_seen() -> set:
    if SEEN_FILE.exists():
        return set(json.loads(SEEN_FILE.read_text()))
    return set()


def save_seen(ids: set):
    SEEN_FILE.write_text(json.dumps(sorted(ids), ensure_ascii=False, indent=2))


def notify(name: str, price: int, url: str, keyword: str, limit: int):
    content = f"🔔 新低价\n关键词：{keyword}（上限 ¥{limit:,}）\n{name}\n¥{price:,}\n{url}"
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
    targets = parse_targets(raw_targets)
    m = Mercapi()
    notified = 0
    total_found = 0

    for kw, limit in targets:
        try:
            try:
                results = await m.search(
                    kw,
                    price_max=limit,
                    sort="created_time",
                )
            except TypeError:
                results = await m.search(kw)
        except Exception as e:
            print(f"搜索 [{kw}] 失败: {e}")
            await asyncio.sleep(2)
            continue

        total_found += len(results.items)
        kw_notified = 0

        for item in results.items:
            if item.id in seen:
                continue
            if item.price is None or item.price > limit:
                continue

            url = f"https://jp.mercari.com/item/{item.id}"
            notify(item.name, item.price, url, kw, limit)
            seen.add(item.id)
            notified += 1
            kw_notified += 1

        print(f"关键词 [{kw}] 上限 ¥{limit:,}：发现 {len(results.items)} 条，新通知 {kw_notified} 条")
        await asyncio.sleep(2)

    save_seen(seen)
    print(f"检查完成：共 {len(targets)} 个词，发现 {total_found} 条，新通知 {notified} 条")


if __name__ == "__main__":
    asyncio.run(main())
