import pytest
from crawler import sanitize_content


def test_sanitize_replaces_img_tags():
    text = '看看这个 <img src="x.jpg"> 很酷'
    result = sanitize_content(text)
    assert "[img]" in result
    assert "<img" not in result


def test_sanitize_replaces_video_tags():
    text = '视频 <video src="x.mp4">'
    result = sanitize_content(text)
    assert "[video]" in result


def test_sanitize_removes_urls():
    text = "阅读 https://example.com/article"
    result = sanitize_content(text)
    assert "[link]" not in result
    assert "https://" not in result


def test_sanitize_mixed_content():
    text = '图片: <img src="a.jpg"> 和视频: <video src="b.mp4"> 和链接 https://x.com'
    result = sanitize_content(text)
    assert result == "图片: [img] 和视频: [video] 和链接"


def test_sanitize_plain_text_unchanged():
    text = "今天天气真好"
    result = sanitize_content(text)
    assert result == "今天天气真好"


def test_sanitize_empty_string():
    assert sanitize_content("") == ""


def test_sanitize_url_broken_across_lines():
    """URL 被换行打断时仍能正确移除。"""
    text = "优惠码 http://\ntrendspider.com"
    result = sanitize_content(text)
    assert "[link]" not in result
    assert "http://" not in result
    assert "trendspider.com" not in result


def test_sanitize_https_url_broken_across_lines():
    """HTTPS URL 被换行打断时仍能正确移除。"""
    text = "详情 https://\nexample.com/page"
    result = sanitize_content(text)
    assert "[link]" not in result
    assert "https://" not in result
