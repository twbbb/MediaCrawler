"""Download photo-post images through MediaCrawler using a manually opened browser."""

import argparse
import asyncio
import json
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright

import config
from media_downloader import MediaDownloader, MediaType
from media_platform.douyin.core import DouYinCrawler
from media_platform.douyin.help import parse_creator_info_from_url
from media_platform.douyin.media import build_media_items


def photo_items(post):
    if not post.get("images"):
        return []
    return [item for item in build_media_items(post) if item.media_type == MediaType.IMAGE and item.stem != "cover"]


async def download(args):
    creator_id = parse_creator_info_from_url(args.creator).sec_user_id
    config.DOWNLOAD_LIVE_PHOTO = False
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = {"creator_url": f"https://www.douyin.com/user/{creator_id}", "scan_complete": False, "posts_scanned": 0, "photo_posts": {}}
    manifest_path = args.output / "api-download-manifest.json"

    async with async_playwright() as playwright:
        browser = await playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{args.port}", timeout=10000)
        page = await browser.contexts[0].new_page()
        try:
            await page.goto(manifest["creator_url"], wait_until="domcontentloaded")
            crawler = DouYinCrawler()
            crawler.browser_context = browser.contexts[0]
            crawler.context_page = page
            client = await crawler.create_douyin_client(None)
            if not await client.pong(browser.contexts[0]):
                raise RuntimeError("Please log in to Douyin manually in this browser, then run again.")
            downloader = MediaDownloader("dy", base_dir=args.output, extra_headers=crawler._media_headers(), max_retries=1)
            cursor = ""
            seen_cursors = set()
            while True:
                response = await client.get_user_aweme_posts(creator_id, cursor)
                if response.get("status_code", 0) != 0 or not isinstance(response.get("aweme_list"), list):
                    raise RuntimeError("No valid post list returned; handle any login or verification manually.")
                posts = response["aweme_list"]
                if args.limit is not None:
                    posts = posts[:args.limit - manifest["posts_scanned"]]
                for post in posts:
                    manifest["posts_scanned"] += 1
                    items = photo_items(post)
                    if not items:
                        continue
                    if len(items) != len(post["images"]):
                        raise RuntimeError(f"Incomplete image URLs for post {post['aweme_id']}")
                    records = []
                    for item in items:
                        path = await downloader.download(item)
                        record = {"index": item.stem, "image_url": item.url, "path": str(path.relative_to(args.output)) if path else None}
                        if path:
                            with Image.open(path) as image:
                                image.verify()
                            with Image.open(path) as image:
                                record.update(format=image.format, width=image.width, height=image.height)
                        records.append(record)
                        await asyncio.sleep(0.5)
                    manifest["photo_posts"][post["aweme_id"]] = records
                    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(f"Post {post['aweme_id']}: {sum(r['path'] is not None for r in records)}/{len(items)} images", flush=True)
                    await asyncio.sleep(2)
                if not response.get("has_more"):
                    manifest["scan_complete"] = True
                    break
                if args.limit is not None and manifest["posts_scanned"] >= args.limit:
                    break
                cursor = str(response.get("max_cursor", ""))
                if not cursor or cursor in seen_cursors:
                    raise RuntimeError("Pagination cursor did not advance; scan is incomplete.")
                seen_cursors.add(cursor)
                await asyncio.sleep(2)
        finally:
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            await page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--creator", required=True, help="Douyin creator URL or sec_user_id")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--port", type=int, default=9222)
    parser.add_argument("--limit", type=int, help="Maximum posts for a smoke test; omit for the complete profile")
    arguments = parser.parse_args()
    if arguments.limit is not None and arguments.limit < 1:
        parser.error("--limit must be positive")
    asyncio.run(download(arguments))
