from groq import Groq, RateLimitError
import os
import json
import re
import time

_client = None

def _get_client():
    global _client
    if _client is None:
        _client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    return _client


MAX_SUBTITLE_CHARS = 12000


def analyze_content(subtitle_data: dict, log=None) -> dict:
    def _log(level, msg):
        if log:
            log(level, msg)

    title = subtitle_data["title"]
    channel = subtitle_data["channel"]
    subtitle_text = subtitle_data["subtitle_text"]

    if len(subtitle_text) > MAX_SUBTITLE_CHARS:
        subtitle_text = subtitle_text[:MAX_SUBTITLE_CHARS] + "\n... (이하 생략)"
        _log("warn", f"자막이 길어 {MAX_SUBTITLE_CHARS}자로 잘라서 분석합니다")

    _log("info", f"Groq AI 분석 중 ({os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')})...")

    prompt = f"""YouTube 영상 자막을 분석하고 구조화된 JSON 데이터를 반환해 주세요.

영상 정보:
- 제목: {title}
- 채널: {channel}

자막:
{subtitle_text}

아래 JSON 형식으로만 응답하세요 (마크다운 코드블록 없이 순수 JSON만):
{{
  "summary": "영상의 핵심 내용을 3~5문장으로 요약 (한국어)",
  "key_points": ["핵심 포인트 1", "핵심 포인트 2", "핵심 포인트 3"],
  "keywords": ["키워드1", "키워드2", "키워드3", "키워드4", "키워드5"],
  "sections": [
    {{
      "timestamp": "MM:SS",
      "title": "섹션 제목",
      "content": "섹션 내용 요약"
    }}
  ],
  "tone": "informative | educational | entertainment | review | tutorial | vlog | news | other"
}}

요구사항:
- summary: 3~5문장, 한국어
- key_points: 3~7개, 한국어
- keywords: 5~10개, 단어 또는 짧은 구문, 한국어
- sections: 주요 구간 3~8개, 타임스탬프는 자막 기준으로 추정
- 모든 텍스트 한국어로 작성"""

    response = _call_with_retry(prompt, _log)

    raw = response.choices[0].message.content.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = raw.strip()

    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            result = json.loads(match.group())
        else:
            raise ValueError("AI 분석 결과를 파싱할 수 없습니다. 다시 시도해 주세요.")

    kw_count = len(result.get("keywords", []))
    sec_count = len(result.get("sections", []))
    _log("success", f"분석 완료 — 키워드 {kw_count}개, 섹션 {sec_count}개")
    return result


def _call_with_retry(prompt: str, log, max_retries: int = 3):
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    for attempt in range(max_retries):
        try:
            return _get_client().chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=8192,
            )
        except RateLimitError as e:
            wait = _parse_retry_after(str(e))
            if attempt < max_retries - 1:
                log("warn", f"API 한도 초과 — {wait}초 후 자동 재시도 ({attempt + 1}/{max_retries - 1})...")
                time.sleep(wait)
            else:
                raise ValueError("Groq API 한도 초과. 잠시 후 다시 시도해 주세요.")
        except Exception as e:
            raise ValueError(_friendly_error(e))


def _parse_retry_after(msg: str) -> int:
    m = re.search(r"retry.after['\"]:\s*(\d+)", msg, re.IGNORECASE)
    if m:
        return int(m.group(1)) + 2
    m = re.search(r"please try again in ([\d.]+)s", msg, re.IGNORECASE)
    if m:
        return int(float(m.group(1))) + 2
    return 30


def _friendly_error(e: Exception) -> str:
    msg = str(e)
    if "429" in msg or "rate_limit" in msg.lower():
        return "Groq API 요청 한도 초과. 잠시 후 다시 시도해 주세요."
    if "401" in msg or "invalid_api_key" in msg.lower():
        return "Groq API 키가 올바르지 않습니다. console.groq.com에서 키를 확인해 주세요."
    return f"Groq API 오류: {msg[:200]}"
