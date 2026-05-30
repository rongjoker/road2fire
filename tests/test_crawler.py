import pytest
from crawler import sanitize_content


def test_sanitize_替换img标签():
    text = '看看这个 <img src="x.jpg"> 很酷'
    result = sanitize_content(text)
    assert "[img]" in result
    assert "<img" not in result


def test_sanitize_替换video标签():
    text = '视频 <video src="x.mp4">'
    result = sanitize_content(text)
    assert "[video]" in result


def test_sanitize_替换URL():
    text = "阅读 https://example.com/article"
    result = sanitize_content(text)
    assert "[link]" in result
    assert "https://" not in result


def test_sanitize_混合内容():
    text = '图片: <img src="a.jpg"> 和视频: <video src="b.mp4"> 和链接 https://x.com'
    result = sanitize_content(text)
    assert result == "图片: [img] 和视频: [video] 和链接 [link]"


def test_sanitize_纯文本不变():
    text = "今天天气真好"
    result = sanitize_content(text)
    assert result == "今天天气真好"


def test_sanitize_空字符串():
    assert sanitize_content("") == ""
