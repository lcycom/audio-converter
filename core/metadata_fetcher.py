"""
联网元数据查找模块 —— 当本地元数据不足时，通过公开音乐API补全。

数据源：
  - 网易云音乐搜索API（中文歌曲覆盖最佳）
  - 封面图片/歌词从API返回的URL下载

注意：使用公开搜索接口，仅供个人元数据补全用途。
"""

import urllib.request
import urllib.parse
import json
import os
from typing import Optional

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://music.163.com",
}

_TIMEOUT = 10


def _http_get(url: str, timeout: int = _TIMEOUT) -> Optional[bytes]:
    try:
        req = urllib.request.Request(url, headers=_HEADERS)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except Exception:
        return None


def _http_get_json(url: str, timeout: int = _TIMEOUT) -> Optional[dict]:
    data = _http_get(url, timeout)
    if data is None:
        return None
    try:
        return json.loads(data.decode("utf-8"))
    except Exception:
        return None


def search_song(title: str, artist: str = "") -> Optional[dict]:
    """
    搜索歌曲元数据。
    Returns:
        dict with: title, artist, album, song_id, album_id, image_url, year
        或 None（未找到/网络错误）
    """
    query = f"{title} {artist}".strip()
    if not query:
        return None

    params = urllib.parse.urlencode({
        "s": query, "type": 1, "offset": 0, "limit": 5
    })
    url = f"https://music.163.com/api/search/get?{params}"
    data = _http_get_json(url)
    if not data or data.get("code") != 200:
        return None

    songs = data.get("result", {}).get("songs", [])
    if not songs:
        return None

    best = songs[0]
    if artist:
        for s in songs:
            song_artists = ",".join(a.get("name", "") for a in s.get("artists", []))
            if artist.lower() in song_artists.lower():
                best = s
                break

    result = {
        "title": best.get("name", ""),
        "artist": ",".join(a.get("name", "") for a in best.get("artists", [])),
        "album": best.get("album", {}).get("name", ""),
        "song_id": best.get("id"),
        "album_id": best.get("album", {}).get("id"),
        "image_url": best.get("album", {}).get("picUrl", ""),
        "year": "",
    }

    if best.get("album", {}).get("publishTime"):
        try:
            result["year"] = str(best["album"]["publishTime"])[:4]
        except Exception:
            pass

    return result


def get_lyrics(song_id: int) -> Optional[str]:
    """获取歌词（LRC格式）"""
    if not song_id:
        return None
    url = f"https://music.163.com/api/song/lyric?id={song_id}&lv=1&kv=1&tv=-1"
    data = _http_get_json(url)
    if not data:
        return None
    lrc = data.get("lrc", {}).get("lyric")
    if lrc:
        return lrc
    tlyric = data.get("tlyric", {}).get("lyric")
    return tlyric or None


def download_image(url: str, timeout: int = _TIMEOUT) -> Optional[bytes]:
    """下载图片为 bytes"""
    if not url:
        return None
    if url.startswith("//"):
        url = "https:" + url
    return _http_get(url, timeout)


def get_image_mime(data: bytes) -> str:
    if data[:4] == b"\x89PNG":
        return "image/png"
    if data[:2] == b"\xff\xd8":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:2] == b"BM":
        return "image/bmp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return "image/jpeg"


def fetch_full_metadata(
    title: str,
    artist: str = "",
    fetch_image: bool = True,
    fetch_lyrics: bool = True,
    progress_callback=None,
) -> dict:
    """
    联网查找完整元数据（标题/艺术家/专辑/年份/封面/歌词）。

    Returns:
        dict with: title, artist, album, year, image_data, image_mime, lyrics, found
    """
    result = {
        "title": "", "artist": "", "album": "", "year": "",
        "image_data": None, "image_mime": None, "lyrics": None,
        "found": False,
    }

    if progress_callback:
        progress_callback(0.1)

    song = search_song(title, artist)
    if not song:
        return result

    result["found"] = True
    result["title"] = song.get("title", "")
    result["artist"] = song.get("artist", "")
    result["album"] = song.get("album", "")
    result["year"] = song.get("year", "")

    if progress_callback:
        progress_callback(0.4)

    if fetch_image and song.get("image_url"):
        img = download_image(song["image_url"])
        if img:
            result["image_data"] = img
            result["image_mime"] = get_image_mime(img)

    if progress_callback:
        progress_callback(0.7)

    if fetch_lyrics and song.get("song_id"):
        lrc = get_lyrics(song["song_id"])
        if lrc:
            result["lyrics"] = lrc

    if progress_callback:
        progress_callback(1.0)

    return result


def is_metadata_sufficient(meta: dict) -> bool:
    """判断元数据是否充足（标题+艺术家+专辑都有）"""
    return bool(meta.get("title") and meta.get("artist") and meta.get("album"))
