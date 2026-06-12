import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv

load_dotenv()

from youtube import get_subtitles
from analyzer import analyze_content
from notion_helper import save_to_notion

app = FastAPI(title="YouTube Notion Agent")
_executor = ThreadPoolExecutor(max_workers=4)


@app.get("/api/analyze/stream")
async def analyze_stream(url: str):
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()

    def log(level: str, message: str):
        loop.call_soon_threadsafe(
            queue.put_nowait, {"type": "log", "level": level, "message": message}
        )

    def run_pipeline():
        try:
            subtitle_data = get_subtitles(url, log=log)
            analysis = analyze_content(subtitle_data, log=log)
            notion_url = save_to_notion(
                analysis=analysis,
                url=url,
                video_title=subtitle_data["title"],
                thumbnail=subtitle_data.get("thumbnail", ""),
                log=log,
            )
            loop.call_soon_threadsafe(
                queue.put_nowait,
                {
                    "type": "result",
                    "data": {
                        "notion_url": notion_url,
                        "video_title": subtitle_data["title"],
                        "channel": subtitle_data["channel"],
                        "thumbnail": subtitle_data.get("thumbnail", ""),
                        "analysis": analysis,
                    },
                },
            )
        except Exception as e:
            loop.call_soon_threadsafe(
                queue.put_nowait, {"type": "error", "message": str(e)}
            )
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    loop.run_in_executor(_executor, run_pipeline)

    async def generate():
        while True:
            item = await queue.get()
            if item is None:
                break
            yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory="static", html=True), name="static")
