"""
音频元数据写入模块 —— 将标题/艺术家/专辑/年份/封面图片/歌词写入输出文件。
支持 MP3(ID3v2) / FLAC(Vorbis Comment) / OGG / M4A 格式。
依赖 mutagen 库。
"""

import os
from typing import Optional


def write_metadata(
    file_path: str,
    title: str = "",
    artist: str = "",
    album: str = "",
    album_artist: str = "",
    year: str = "",
    track_number: str = "",
    genre: str = "",
    comment: str = "",
    image_data: bytes = None,
    image_mime: str = "image/jpeg",
    lyrics: str = "",
) -> bool:
    """
    将元数据写入音频文件。返回 True 表示成功。
    """
    ext = os.path.splitext(file_path)[1].lower()
    try:
        if ext == ".mp3":
            return _write_mp3(file_path, title, artist, album, album_artist,
                              year, track_number, genre, comment, image_data, image_mime, lyrics)
        elif ext == ".flac":
            return _write_flac(file_path, title, artist, album, album_artist,
                               year, track_number, genre, comment, image_data, image_mime, lyrics)
        elif ext in (".ogg", ".oga"):
            return _write_ogg(file_path, title, artist, album, album_artist,
                              year, track_number, genre, comment, image_data, image_mime, lyrics)
        elif ext in (".m4a", ".aac", ".alac"):
            return _write_m4a(file_path, title, artist, album, album_artist,
                              year, track_number, genre, comment, image_data, image_mime, lyrics)
        else:
            return False
    except Exception as e:
        print(f"[metadata] 写入失败 {file_path}: {e}")
        return False


def _write_mp3(path, title, artist, album, album_artist, year, track, genre, comment, img, img_mime, lyrics):
    from mutagen.mp3 import MP3
    from mutagen.id3 import ID3, TIT2, TPE1, TPE2, TALB, TDRC, TRCK, TCON, COMM, APIC, USLT

    try:
        audio = MP3(path)
    except Exception:
        return False

    try:
        tags = audio.tags
        if tags is None:
            tags = ID3()
            audio.tags = tags
    except Exception:
        tags = ID3()
        audio.tags = tags

    if title:
        tags.add(TIT2(encoding=3, text=title))
    if artist:
        tags.add(TPE1(encoding=3, text=artist))
    if album_artist:
        tags.add(TPE2(encoding=3, text=album_artist))
    if album:
        tags.add(TALB(encoding=3, text=album))
    if year:
        tags.add(TDRC(encoding=3, text=year))
    if track:
        tags.add(TRCK(encoding=3, text=track))
    if genre:
        tags.add(TCON(encoding=3, text=genre))
    if comment:
        tags.add(COMM(encoding=3, lang="chi", desc="", text=comment))
    if img:
        mime = img_mime or "image/jpeg"
        if img[:4] == b"\x89PNG":
            mime = "image/png"
        tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=img))
    if lyrics:
        tags.add(USLT(encoding=3, lang="chi", desc="", text=lyrics))

    audio.save()
    return True


def _write_flac(path, title, artist, album, album_artist, year, track, genre, comment, img, img_mime, lyrics):
    from mutagen.flac import FLAC, Picture

    audio = FLAC(path)

    if title:
        audio["title"] = title
    if artist:
        audio["artist"] = artist
    if album_artist:
        audio["albumartist"] = album_artist
    if album:
        audio["album"] = album
    if year:
        audio["date"] = year
    if track:
        audio["tracknumber"] = track
    if genre:
        audio["genre"] = genre
    if comment:
        audio["comment"] = comment
    if lyrics:
        audio["lyrics"] = lyrics

    if img:
        pic = Picture()
        pic.type = 3
        pic.mime = img_mime or "image/jpeg"
        if img[:4] == b"\x89PNG":
            pic.mime = "image/png"
        pic.data = img
        pic.desc = "Cover"
        audio.clear_pictures()
        audio.add_picture(pic)

    audio.save()
    return True


def _write_ogg(path, title, artist, album, album_artist, year, track, genre, comment, img, img_mime, lyrics):
    from mutagen.oggvorbis import OggVorbis

    audio = OggVorbis(path)

    if title:
        audio["title"] = title
    if artist:
        audio["artist"] = artist
    if album_artist:
        audio["albumartist"] = album_artist
    if album:
        audio["album"] = album
    if year:
        audio["date"] = year
    if track:
        audio["tracknumber"] = track
    if genre:
        audio["genre"] = genre
    if comment:
        audio["comment"] = comment
    if lyrics:
        audio["lyrics"] = lyrics

    audio.save()
    return True


def _write_m4a(path, title, artist, album, album_artist, year, track, genre, comment, img, img_mime, lyrics):
    from mutagen.mp4 import MP4, MP4Cover

    audio = MP4(path)

    if title:
        audio["\xa9nam"] = [title]
    if artist:
        audio["\xa9ART"] = [artist]
    if album_artist:
        audio["aART"] = [album_artist]
    if album:
        audio["\xa9alb"] = [album]
    if year:
        audio["\xa9day"] = [year]
    if track:
        try:
            tn = int(track.split("/")[0])
            audio["trkn"] = [(tn, 0)]
        except (ValueError, IndexError):
            pass
    if genre:
        audio["\xa9gen"] = [genre]
    if comment:
        audio["\xa9cmt"] = [comment]
    if lyrics:
        audio["\xa9lyr"] = [lyrics]
    if img:
        cover_format = MP4Cover.FORMAT_JPEG
        if img[:4] == b"\x89PNG":
            cover_format = MP4Cover.FORMAT_PNG
        audio["covr"] = [MP4Cover(img, cover_format)]

    audio.save()
    return True
