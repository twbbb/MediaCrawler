from unittest.mock import AsyncMock

import pytest

import config
from media_platform.douyin.client import DouYinClient
from media_platform.douyin.core import DouYinCrawler


@pytest.mark.asyncio
@pytest.mark.parametrize("limit, expected_count, expected_pages", [(5, 5, 1), (20, 20, 2), (50, 36, 2)])
async def test_creator_limit_bounds_details_comments_and_pagination(
    monkeypatch, limit, expected_count, expected_pages
):
    monkeypatch.setattr(config, "DY_CREATOR_ID_LIST", ["MS4wLjABAAAA_test_creator"])
    monkeypatch.setattr(config, "CRAWLER_MAX_NOTES_COUNT", limit)
    client = DouYinClient(headers={"User-Agent": "test"}, playwright_page=None, cookie_dict={})
    client.get_user_info = AsyncMock(return_value={})
    client.get_user_aweme_posts = AsyncMock(side_effect=[
        {"has_more": 1, "max_cursor": "next", "aweme_list": [{"aweme_id": str(i)} for i in range(18)]},
        {"has_more": 0, "max_cursor": "end", "aweme_list": [{"aweme_id": str(i)} for i in range(18, 36)]},
    ])
    crawler = DouYinCrawler()
    crawler.dy_client = client
    crawler.fetch_creator_video_detail = AsyncMock()
    crawler.batch_get_note_comments = AsyncMock()

    await crawler.get_creators_and_videos()

    processed = [item for call in crawler.fetch_creator_video_detail.await_args_list for item in call.args[0]]
    assert [item["aweme_id"] for item in processed] == [str(i) for i in range(expected_count)]
    crawler.batch_get_note_comments.assert_awaited_once_with([str(i) for i in range(expected_count)])
    assert client.get_user_aweme_posts.await_count == expected_pages


@pytest.mark.asyncio
async def test_direct_all_posts_call_keeps_unlimited_default():
    client = DouYinClient(headers={"User-Agent": "test"}, playwright_page=None, cookie_dict={})
    client.get_user_aweme_posts = AsyncMock(side_effect=[
        {"has_more": 1, "max_cursor": "next", "aweme_list": [{"aweme_id": "1"}]},
        {"has_more": 0, "aweme_list": [{"aweme_id": "2"}]},
    ])

    result = await client.get_all_user_aweme_posts("test-creator")

    assert [item["aweme_id"] for item in result] == ["1", "2"]
