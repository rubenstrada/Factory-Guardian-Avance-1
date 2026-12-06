from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=M7lc1UVf-VE&t=90s&list=ignored",
    "https://youtu.be/M7lc1UVf-VE?si=ignored",
    "https://m.youtube.com/shorts/M7lc1UVf-VE",
    "https://www.youtube.com/live/M7lc1UVf-VE",
    "https://www.youtube-nocookie.com/embed/M7lc1UVf-VE",
])
def test_reference_uses_official_player_with_selected_range(url):
    from web.youtube import youtube_reference

    reference = youtube_reference(url, "1:20", "1:35")
    embed = urlsplit(reference.embed_url)
    assert embed.netloc == "www.youtube.com"
    assert embed.path == "/embed/M7lc1UVf-VE"
    assert parse_qs(embed.query) == {"start": ["80"], "end": ["95"]}
    assert parse_qs(urlsplit(reference.watch_url).query) == {"v": ["M7lc1UVf-VE"], "t": ["80s"]}


@pytest.mark.parametrize("url", [
    "https://youtube.com.example.com/watch?v=M7lc1UVf-VE",
    "https://www.youtube.com@example.com/watch?v=M7lc1UVf-VE",
    "https://www.youtube.com/watch?v=invalid",
    "https://www.youtube.com/playlist?list=PLexample",
    "file:///local/video.mp4",
    "https://www.youtube.com/watch?v=M7lc1UVf-VE&v=dQw4w9WgXcQ",
])
def test_invalid_links_are_rejected_before_rendering(url):
    from web.youtube import youtube_reference

    with pytest.raises(ValueError, match="YouTube"):
        youtube_reference(url, "", "")


@pytest.mark.parametrize("start,end", [("1:20", "1:20"), ("1:20", "1:19"), ("1:95", "2:00")])
def test_reference_validates_times(start, end):
    from web.youtube import youtube_reference

    with pytest.raises(ValueError, match="tiempo|final"):
        youtube_reference("https://youtu.be/M7lc1UVf-VE", start, end)


def test_public_app_shows_reference_and_clears_invalid_submission(tmp_path, monkeypatch):
    monkeypatch.delenv("FACTORY_GUARDIAN_API_URL", raising=False)
    monkeypatch.setenv("FACTORY_GUARDIAN_VIDEO_MODEL", str(tmp_path / "missing"))
    root = Path(__file__).resolve().parents[1]
    app = AppTest.from_file(str(root / "streamlit_app.py")).run()
    app.sidebar.button(key="nav-video").click().run()
    app.text_input[0].set_value("https://youtu.be/M7lc1UVf-VE?si=ignored")
    app.text_input[1].set_value("0:05")
    app.text_input[2].set_value("0:15")
    next(button for button in app.button if button.label == "Abrir tramo").click().run()

    assert not app.exception
    assert app.get("iframe")[0].proto.src == "https://www.youtube.com/embed/M7lc1UVf-VE?start=5&end=15"
    assert not app.get("file_uploader")

    app.text_input[0].set_value("https://example.com/clip.mp4")
    next(button for button in app.button if button.label == "Abrir tramo").click().run()
    assert app.error
    assert not app.get("iframe")
