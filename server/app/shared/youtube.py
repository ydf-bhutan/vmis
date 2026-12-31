"""Strict parsing for optional YouTube links on managed resources."""

import re
from urllib.parse import parse_qs, urlsplit

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}


def extract_youtube_video_id(value: str | None) -> str | None:
    """Return a video ID only for supported HTTPS YouTube URL formats."""
    if value is None or not value.strip():
        return None
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme.lower() != "https" or parsed.username or parsed.password:
            raise ValueError
        if parsed.port not in (None, 443):
            raise ValueError
        host = (parsed.hostname or "").lower().rstrip(".")
        path_parts = [part for part in parsed.path.split("/") if part]
        video_id: str | None = None
        if host == "youtu.be" and len(path_parts) == 1:
            video_id = path_parts[0]
        elif host in _YOUTUBE_HOSTS:
            if parsed.path == "/watch":
                candidates = parse_qs(parsed.query).get("v", [])
                video_id = candidates[0] if len(candidates) == 1 else None
            elif len(path_parts) == 2 and path_parts[0] in {
                "embed",
                "shorts",
                "live",
            }:
                video_id = path_parts[1]
        elif (
            host == "www.youtube-nocookie.com"
            and len(path_parts) == 2
            and path_parts[0] == "embed"
        ):
            video_id = path_parts[1]
        if video_id is None or not VIDEO_ID.fullmatch(video_id):
            raise ValueError
        return video_id
    except (ValueError, UnicodeError):
        raise ValueError("Enter a valid YouTube video link") from None


def normalize_youtube_url(value: str) -> str:
    video_id = extract_youtube_video_id(value)
    if video_id is None:
        raise ValueError("Enter a valid YouTube video link")
    return f"https://www.youtube.com/watch?v={video_id}"
