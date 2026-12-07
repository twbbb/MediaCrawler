from download_douyin_photo_posts import photo_items


def test_video_cover_is_excluded():
    post = {"aweme_id": "1", "video": {"cover": {"url_list": ["https://example.com/cover.jpg"]}}}
    assert photo_items(post) == []


def test_photo_order_is_preserved_and_live_video_is_excluded():
    post = {"aweme_id": "1", "images": [
        {"url_list": ["https://example.com/first.jpg"], "video": {"play_addr": {"url_list": ["https://example.com/live.mp4"]}}},
        {"url_list": ["https://example.com/second.webp"]},
    ]}
    items = photo_items(post)
    assert [(item.stem, item.url) for item in items] == [
        ("001", "https://example.com/first.jpg"),
        ("002", "https://example.com/second.webp"),
    ]
