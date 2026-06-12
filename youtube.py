import yt_dlp
import httpx
import re


def get_subtitles(url: str, log=None) -> dict:
    def _log(level, msg):
        if log:
            log(level, msg)

    _log("info", "영상 정보 가져오는 중...")

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as e:
        raise ValueError(_clean(str(e)))

    video_id  = info.get("id", "")
    title     = info.get("title", "제목 없음")
    channel   = info.get("uploader", "알 수 없음")
    thumbnail = info.get("thumbnail", "")
    duration  = info.get("duration", 0)

    _log("success", f"영상 확인: {title} ({channel})")

    # Find best subtitle URL (manual > auto, ko > en)
    subtitles    = info.get("subtitles", {})
    auto_caps    = info.get("automatic_captions", {})
    sub_url, lang, is_auto = None, None, False

    for source, auto in [(subtitles, False), (auto_caps, True)]:
        for l in ["ko", "ko-KR", "en", "en-US", "en-GB"]:
            if l not in source:
                continue
            for fmt in source[l]:
                if fmt.get("ext") == "vtt":
                    sub_url, lang, is_auto = fmt["url"], l, auto
                    break
            if sub_url:
                break
        if sub_url:
            break

    if not sub_url:
        raise ValueError(
            "자막을 찾을 수 없습니다. 한국어/영어 자막이 없거나 비공개 영상입니다."
        )

    kind = "자동 생성" if is_auto else "수동"
    _log("info", f"자막 발견: {lang.upper()} ({kind}) — 다운로드 중...")

    try:
        resp = httpx.get(sub_url, timeout=30, follow_redirects=True)
        resp.raise_for_status()
    except httpx.HTTPError as e:
        raise ValueError(f"자막 다운로드 실패: {e}")

    subtitle_text = _parse_vtt(resp.text)
    if not subtitle_text.strip():
        raise ValueError("자막 내용이 비어 있습니다.")

    _log("success", f"자막 파싱 완료 — {len(subtitle_text.splitlines())}줄 추출됨")

    return {
        "video_id":      video_id,
        "title":         title,
        "url":           url,
        "duration":      duration,
        "channel":       channel,
        "thumbnail":     thumbnail,
        "subtitle_text": subtitle_text,
        "subtitle_lang": lang,
    }


def _parse_vtt(vtt_content: str) -> str:
    lines = vtt_content.split("\n")
    segments, seen, i = [], set(), 0

    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith(("WEBVTT", "NOTE", "STYLE")):
            i += 1
            continue

        if "-->" in line:
            timestamp = _normalize_ts(line.split("-->")[0].strip())
            text_lines, i = [], i + 1
            while i < len(lines) and lines[i].strip():
                t = re.sub(r"<[^>]+>", "", lines[i].strip())
                t = re.sub(r"<\d+:\d+:\d+\.\d+>", "", t).strip()
                if t:
                    text_lines.append(t)
                i += 1
            if text_lines:
                text = " ".join(text_lines)
                if text not in seen:
                    seen.add(text)
                    segments.append(f"[{timestamp}] {text}")
        else:
            i += 1

    return "\n".join(segments)


def _normalize_ts(ts: str) -> str:
    ts = ts.split(".")[0]
    parts = ts.split(":")
    if len(parts) == 3:
        h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
        return f"{h * 60 + m:02d}:{s:02d}"
    return ts


def _clean(text: str) -> str:
    """ANSI 이스케이프 코드 및 yt-dlp 접두사 제거"""
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    text = re.sub(r"ERROR:\s*", "", text)
    return text.strip()
