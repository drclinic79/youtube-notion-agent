document.getElementById("urlInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter") analyze();
});

let logCollapsed = false;

function analyze() {
  const url = document.getElementById("urlInput").value.trim();
  if (!url)                    { showError("YouTube URL을 입력해 주세요."); return; }
  if (!isValidYouTubeUrl(url)) { showError("올바른 YouTube URL 형식이 아닙니다."); return; }

  reset();
  setBtn(true);
  openLogPanel();

  const source = new EventSource(`/api/analyze/stream?url=${encodeURIComponent(url)}`);

  source.onmessage = (event) => {
    const msg = JSON.parse(event.data);

    if (msg.type === "log") {
      addLog(msg.level, msg.message);

    } else if (msg.type === "result") {
      source.close();
      setBtn(false);
      addLog("success", "모든 작업이 완료됐습니다.");
      setDot("done");
      showResult(msg.data);

    } else if (msg.type === "error") {
      source.close();
      setBtn(false);
      setDot("error");
      showError(msg.message);
    }
  };

  source.onerror = () => {
    source.close();
    setBtn(false);
    setDot("error");
    showError("서버 연결이 끊겼습니다. 서버가 실행 중인지 확인해 주세요.");
  };
}

// ── Button ──────────────────────────────────────

function setBtn(loading) {
  const btn = document.getElementById("analyzeBtn");
  btn.disabled = loading;
  btn.querySelector(".btn-text").textContent = loading ? "분석 중…" : "분석하기";
}

// ── Log panel ────────────────────────────────────

function openLogPanel() {
  document.getElementById("logPanel").classList.remove("hidden");
  document.getElementById("logEntries").innerHTML = "";
  logCollapsed = false;
  document.getElementById("logBody").style.display = "";
  document.getElementById("logToggleBtn").textContent = "접기 ▲";
  setDot("running");
}

function setDot(state) {
  const dot = document.getElementById("logDot");
  dot.className = "log-dot " + state;
}

function addLog(level, message) {
  const entries = document.getElementById("logEntries");
  const ts = new Date().toTimeString().slice(0, 8);
  const icons = { info: "·", success: "✓", warn: "!", error: "✕" };

  const el = document.createElement("div");
  el.className = `log-entry log-${level}`;
  el.innerHTML =
    `<span class="log-ts">${ts}</span>` +
    `<span class="log-icon">${icons[level] ?? "·"}</span>` +
    `<span class="log-msg">${esc(message)}</span>`;
  entries.appendChild(el);

  const body = document.getElementById("logBody");
  body.scrollTop = body.scrollHeight;
}

function toggleLog() {
  logCollapsed = !logCollapsed;
  document.getElementById("logBody").style.display = logCollapsed ? "none" : "";
  document.getElementById("logToggleBtn").textContent = logCollapsed ? "펼치기 ▼" : "접기 ▲";
}

// ── Result ───────────────────────────────────────

function showResult(data) {
  const { video_title, channel, thumbnail, notion_url, analysis } = data;

  document.getElementById("thumbnail").src      = thumbnail || "";
  document.getElementById("videoTitle").textContent  = video_title || "";
  document.getElementById("channelName").textContent = channel || "";
  document.getElementById("notionLink").href     = notion_url || "#";
  document.getElementById("summary").textContent = analysis?.summary || "";

  document.getElementById("keywords").innerHTML =
    (analysis?.keywords || [])
      .map((k) => `<span class="tag">${esc(k)}</span>`)
      .join("");

  document.getElementById("keyPoints").innerHTML =
    (analysis?.key_points || [])
      .map((p) => `<li>${esc(p)}</li>`)
      .join("");

  const sections = analysis?.sections || [];
  if (sections.length > 0) {
    document.getElementById("sections").innerHTML = sections.map((s) => `
      <div class="timeline-item">
        <div class="tl-header">
          <span class="tl-ts">${esc(s.timestamp || "")}</span>
          <span class="tl-title">${esc(s.title || "")}</span>
        </div>
        ${s.content ? `<p class="tl-content">${esc(s.content)}</p>` : ""}
      </div>`).join("");
    document.getElementById("sectionsSection").classList.remove("hidden");
  } else {
    document.getElementById("sectionsSection").classList.add("hidden");
  }

  document.getElementById("result").classList.remove("hidden");
}

// ── Error ────────────────────────────────────────

function showError(msg) {
  document.getElementById("errorMessage").textContent = stripAnsi(msg);
  document.getElementById("error").classList.remove("hidden");
}

// ── Helpers ──────────────────────────────────────

function reset() {
  document.getElementById("error").classList.add("hidden");
  document.getElementById("result").classList.add("hidden");
}

function isValidYouTubeUrl(url) {
  return /^https?:\/\/(www\.)?(youtube\.com\/watch\?.*v=|youtu\.be\/)[\w-]{11}/.test(url);
}

function esc(text) {
  const d = document.createElement("div");
  d.textContent = String(text);
  return d.innerHTML;
}

function stripAnsi(str) {
  return String(str).replace(/\x1B\[[0-9;]*m/g, "").replace(/←\[[0-9;]*m/g, "").trim();
}
