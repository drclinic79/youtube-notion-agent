from notion_client import Client
import os
from datetime import datetime, timezone

BLOCK_LIMIT = 1900  # Notion hard limit is 2000, keep margin

_client = None

def _get_client():
    global _client
    if _client is None:
        _client = Client(auth=os.getenv("NOTION_API_KEY"))
    return _client


def save_to_notion(analysis: dict, url: str, video_title: str, thumbnail: str = "", log=None) -> str:
    def _log(level, msg):
        if log:
            log(level, msg)

    database_id = os.getenv("NOTION_DATABASE_ID")
    if not database_id:
        raise ValueError("NOTION_DATABASE_ID 환경 변수가 설정되지 않았습니다.")

    _log("info", "Notion 페이지 생성 중...")

    keywords = [{"name": kw[:100]} for kw in analysis.get("keywords", [])[:10]]
    summary = analysis.get("summary", "")[:BLOCK_LIMIT]

    properties = {
        "Name":        {"title": [{"text": {"content": video_title[:2000]}}]},
        "YouTube URL": {"url": url},
        "Keywords":    {"multi_select": keywords},
        "Summary":     {"rich_text": [{"text": {"content": summary}}]},
        "Date":        {"date": {"start": datetime.now(timezone.utc).isoformat()}},
    }

    create_kwargs = {
        "parent": {"database_id": database_id},
        "properties": properties,
        "children": _build_blocks(analysis),
    }
    if thumbnail:
        create_kwargs["cover"] = {"type": "external", "external": {"url": thumbnail}}

    page = _get_client().pages.create(**create_kwargs)
    page_id = page["id"].replace("-", "")
    notion_url = f"https://www.notion.so/{page_id}"

    _log("success", f"Notion 저장 완료")
    return notion_url


def _build_blocks(analysis: dict) -> list:
    blocks = []
    blocks.append(_h2("요약"))
    blocks.extend(_p(analysis.get("summary", "")))

    key_points = analysis.get("key_points", [])
    if key_points:
        blocks.append(_h2("핵심 포인트"))
        for point in key_points:
            blocks.append(_bullet(point))

    keywords = analysis.get("keywords", [])
    if keywords:
        blocks.append(_h2("키워드"))
        blocks.extend(_p(" · ".join(keywords)))

    sections = analysis.get("sections", [])
    if sections:
        blocks.append(_h2("섹션별 내용"))
        for s in sections:
            ts = s.get("timestamp", "")
            title = s.get("title", "")
            blocks.append(_h3(f"[{ts}] {title}"))
            if s.get("content"):
                blocks.extend(_p(s["content"]))

    return blocks


def _h2(text: str) -> dict:
    return {"object": "block", "type": "heading_2",
            "heading_2": {"rich_text": [{"type": "text", "text": {"content": text[:BLOCK_LIMIT]}}]}}


def _h3(text: str) -> dict:
    return {"object": "block", "type": "heading_3",
            "heading_3": {"rich_text": [{"type": "text", "text": {"content": text[:BLOCK_LIMIT]}}]}}


def _p(text: str) -> list:
    """긴 텍스트를 BLOCK_LIMIT 단위로 잘라 여러 paragraph 블록으로 반환"""
    chunks = [text[i:i + BLOCK_LIMIT] for i in range(0, max(len(text), 1), BLOCK_LIMIT)]
    return [
        {"object": "block", "type": "paragraph",
         "paragraph": {"rich_text": [{"type": "text", "text": {"content": chunk}}]}}
        for chunk in chunks
    ]


def _bullet(text: str) -> dict:
    return {"object": "block", "type": "bulleted_list_item",
            "bulleted_list_item": {"rich_text": [{"type": "text", "text": {"content": text[:BLOCK_LIMIT]}}]}}
