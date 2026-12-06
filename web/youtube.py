"""Valida enlaces para el reproductor incrustado de YouTube."""
from dataclasses import dataclass
import re
from urllib.parse import parse_qs, urlencode, urlsplit

WATCH_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com",
    "youtube-nocookie.com", "www.youtube-nocookie.com",
}
SHORT_HOSTS = {"youtu.be", "www.youtu.be"}
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
TIME = re.compile(r"([0-9]+):([0-5][0-9])")
INVALID_LINK = "Pega el enlace de un video de YouTube, como youtube.com/watch o youtu.be."


@dataclass(frozen=True)
class YouTubeReference:
    embed_url: str
    watch_url: str


def youtube_video_id(url: str) -> str:
    try:
        parts = urlsplit(url.strip())
        host = parts.netloc.lower()
        if parts.scheme not in {"https", "http"} or host not in WATCH_HOSTS | SHORT_HOSTS:
            raise ValueError
        path = parts.path.strip("/").split("/")
        if host in SHORT_HOSTS and len(path) == 1:
            video_id = path[0]
        elif path == ["watch"]:
            values = parse_qs(parts.query, max_num_fields=40).get("v", [])
            video_id = values[0] if len(values) == 1 else ""
        elif len(path) == 2 and path[0] in {"embed", "shorts", "live"}:
            video_id = path[1]
        else:
            video_id = ""
    except ValueError:
        raise ValueError(INVALID_LINK) from None
    if VIDEO_ID.fullmatch(video_id) is None:
        raise ValueError(INVALID_LINK)
    return video_id


def seconds(value: str) -> int:
    match = TIME.fullmatch(value.strip())
    if match is None:
        raise ValueError("Escribe el tiempo en el formato m:ss, por ejemplo 1:20.")
    minutes, remaining = map(int, match.groups())
    return minutes * 60 + remaining


def youtube_reference(url: str, start_mark: str, end_mark: str) -> YouTubeReference:
    video_id = youtube_video_id(url)
    start = seconds(start_mark) if start_mark.strip() else 0
    end = seconds(end_mark) if end_mark.strip() else None
    if end is not None and end <= start:
        raise ValueError("El tiempo final debe ser posterior al inicio.")

    player_params = {"start": start}
    if end is not None:
        player_params["end"] = end
    watch_params = {"v": video_id, "t": f"{start}s"}
    return YouTubeReference(
        embed_url=f"https://www.youtube.com/embed/{video_id}?{urlencode(player_params)}",
        watch_url=f"https://www.youtube.com/watch?{urlencode(watch_params)}",
    )
