import os
import subprocess
import yt_dlp
from googlesearch import search

os.makedirs("downloads", exist_ok=True)

def google_search_music(query, max_results=5):
    """جست‌وجوی آهنگ در گوگل و برگرداندن لیست نتایج"""
    results = []
    q = f"دانلود آهنگ {query} mp3"
    try:
        for i, url in enumerate(search(q, num_results=max_results, lang="fa"), start=1):
            results.append({"id": i, "title": url.split("/")[-1] or query, "url": url})
    except Exception as e:
        print("Google Search Error:", e)
    return results

def download_audio(query_or_url, out_path="downloads/%(title)s.%(ext)s"):
    """دانلود فایل صوتی با yt-dlp"""
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": out_path,
        "noplaylist": True,
        "quiet": True,
        "default_search": "ytsearch1"
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(query_or_url, download=True)
        if "entries" in info:
            info = info["entries"][0]
        return {
            "title": info.get("title", "Unknown"),
            "file": ydl.prepare_filename(info),
            "duration": info.get("duration", 0)
        }

def build_ffmpeg_filter(volume=100, speed=1.0, bass=0, treble=0):
    """ساخت فیلتر FFmpeg برای کنترل ولوم، سرعت، بیس و تریبل"""
    vol = max(1, min(200, volume)) / 100.0
    spd = max(0.5, min(5.0, speed))
    bass_db = (max(0, min(100, bass)) / 100.0) * 15
    treble_db = (max(0, min(100, treble)) / 100.0) * 15

    filters = [f"volume={vol}"]
    if spd != 1.0:
        rem = spd
        while rem > 2.0:
            filters.append("atempo=2.0")
            rem /= 2.0
        filters.append(f"atempo={rem:.2f}")
    if bass_db > 0:
        filters.append(f"bass=g={bass_db:.1f}")
    if treble_db > 0:
        filters.append(f"treble=g={treble_db:.1f}")
    return ",".join(filters)

def apply_audio_effects(input_file, output_file, volume=100, speed=1.0, bass=0, treble=0, seek_sec=0):
    """خروجی گرفتن از فایل صوتی با افکت‌های انتخاب‌شده"""
    af = build_ffmpeg_filter(volume, speed, bass, treble)
    cmd = ["ffmpeg", "-y"]
    if seek_sec > 0:
        cmd += ["-ss", str(seek_sec)]
    cmd += ["-i", input_file, "-af", af, output_file]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return output_file
