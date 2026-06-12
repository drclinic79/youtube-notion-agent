"""
Notion 데이터베이스를 자동으로 생성합니다.
.env에 NOTION_PARENT_PAGE_ID를 설정한 뒤 실행하세요.
"""
from notion_client import Client
import os
from dotenv import load_dotenv

load_dotenv()


def main():
    api_key = os.getenv("NOTION_API_KEY")
    parent_page_id = os.getenv("NOTION_PARENT_PAGE_ID")

    if not api_key:
        print("[오류] .env에 NOTION_API_KEY를 설정해 주세요.")
        return
    if not parent_page_id:
        print("[오류] .env에 NOTION_PARENT_PAGE_ID를 설정해 주세요.")
        print("  → Notion 페이지 URL에서 마지막 32자리 ID를 복사하면 됩니다.")
        return

    notion = Client(auth=api_key)

    db = notion.databases.create(
        parent={"type": "page_id", "page_id": parent_page_id},
        title=[{"type": "text", "text": {"content": "YouTube 분석 아카이브"}}],
        properties={
            "제목":        {"title": {}},
            "YouTube URL": {"url": {}},
            "키워드":      {"multi_select": {}},
            "요약":        {"rich_text": {}},
            "생성일":      {"date": {}},
        },
    )

    db_id = db["id"]
    print(f"[완료] 데이터베이스 생성 완료")
    print(f"\n아래 값을 .env 파일에 추가하세요:\n")
    print(f"NOTION_DATABASE_ID={db_id}")


if __name__ == "__main__":
    main()
