/* 小阳灵子 · 老人端交互逻辑
 * 负责：登录鉴权、SSE 流式对话、WebSocket 实时提醒、语音输入（ASR）、语音朗读（TTS）、药盒拍照识别
 */
const $ = (sel) => document.querySelector(sel);
const state = {
  token: localStorage.getItem("pill_token") || "",
  user: null,
  sessionId: "default",
  ttsOn: true,
  imageId: null,
  ws: null,
  audio: null,
  busy: false,
  recognizing: false,
  pendingReminder: null,
};

/* ---------------- 基础工具 ---------------- */
function toast(msg, isError = false) {
  const el = $("#toast");
  el.textContent = msg;
  el.className = "toast" + (isError ? " error" : "");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.add("hidden"), 3200);
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.token) headers.Authorization = "Bearer " + state.token;
  if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(options.json);
  }
  const res = await fetch(path, { ...options, headers });
  if (res.status === 401) {
    logout();
    throw new Error("登录已过期，请重新登录");
  }
  if (!res.ok) {
    let detail = "请求失败";
    try { detail = (await res.json()).detail || detail; } catch (e) { /* ignore */ }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  if (res.status === 204) return null;
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res.text();
}

function logout() {
  localStorage.removeItem("pill_token");
  state.token = "";
  if (state.ws) { try { state.ws.close(); } catch (e) {} }
  location.reload();
}

/* ---------------- 登录 / 注册 ---------------- */
function bindAuth() {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.onclick = () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t === tab));
      $("#login-form").classList.toggle("hidden", tab.dataset.tab !== "login");
      $("#register-form").classList.toggle("hidden", tab.dataset.tab !== "register");
    };
  });
  $("#reg-role").onchange = (e) => $("#reg-link-wrap").classList.toggle("hidden", e.target.value !== "family");

  $("#login-form").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const data = await api("/api/auth/login", {
        method: "POST",
        json: { username: $("#login-username").value.trim(), password: $("#login-password").value },
      });
      await afterLogin(data);
    } catch (err) { toast(err.message, true); }
  };
  $("#register-form").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const body = {
        username: $("#reg-username").value.trim(),
        password: $("#reg-password").value,
        full_name: $("#reg-fullname").value.trim(),
        role: $("#reg-role").value,
      };
      if (body.role === "family") body.linked_elder_username = $("#reg-link").value.trim();
      const data = await api("/api/auth/register", { method: "POST", json: body });
      await afterLogin(data);
    } catch (err) { toast(err.message, true); }
  };
  $("#quick-elder").onclick = () => quickLogin("chen", "123456", false);
  $("#quick-family").onclick = () => quickLogin("chenxm", "123456", true);
}

async function quickLogin(username, password, toFamily) {
  try {
    const data = await api("/api/auth/login", { method: "POST", json: { username, password } });
    localStorage.setItem("pill_token", data.access_token);
    state.token = data.access_token;
    if (toFamily || data.user.role === "family") location.href = "/family";
    else await afterLogin(data);
  } catch (err) { toast("演示账号登录失败：" + err.message, true); }
}

async function afterLogin(data) {
  state.token = data.access_token;
  state.user = data.user;
  localStorage.setItem("pill_token", state.token);
  if (data.user.role === "family") { location.href = "/family"; return; }
  enterApp();
}

/* ---------------- 主界面 ---------------- */
async function boot() {
  bindAuth();
  if (!state.token) return;
  try {
    const user = await api("/api/auth/me");
    if (user.role === "family") { location.href = "/family"; return; }
    state.user = user;
    enterApp();
  } catch (e) { /* 停留在登录页 */ }
}

function enterApp() {
  $("#login-mask").classList.add("hidden");
  $("#app").classList.remove("hidden");
  $("#user-name").textContent = state.user.full_name || state.user.username;
  loadHealth();
  loadSchedule();
  loadPlans();
  loadHistory();
  connectWS();
}

async function loadHealth() {
  try {
    const h = await api("/api/health");
    const badge = $("#mode-badge");
    if (h.mode === "live") {
      badge.textContent = "大模型 · " + h.llm_model;
      badge.className = "badge live";
    } else {
      badge.textContent = "离线演示模式";
      badge.className = "badge demo";
    }
  } catch (e) { /* ignore */ }
}

const STATUS_LABEL = { taken: "已服用", pending: "待服用", skipped: "已跳过", missed: "已漏服" };

async function loadSchedule() {
  try {
    const items = await api("/api/schedule/today");
    const ul = $("#schedule-list");
    ul.innerHTML = "";
    const countEl = $("#schedule-count");
    if (countEl) countEl.textContent = `${items.length} 项`;
    const progressEl = $("#today-progress");
    if (progressEl) {
      const done = items.filter((x) => x.status === "taken").length;
      progressEl.textContent = items.length ? `今日已完成 ${done} / ${items.length}` : "今日暂无服药安排";
    }
    if (!items.length) { ul.innerHTML = '<li class="muted">今天没有服药安排</li>'; return; }
    items.forEach((it) => {
      const li = document.createElement("li");
      li.className = "timeline-item " + it.status;
      li.innerHTML = `<span class="timeline-time">${escapeHtml(it.time)}</span>
        <span class="timeline-line"><span class="timeline-dot"></span></span>
        <div class="timeline-card">
          <div>
            <div class="timeline-name">${escapeHtml(it.medicine_name)}</div>
            <div class="timeline-meta">每次 ${escapeHtml(it.dose)}</div>
          </div>
        </div>`;
      const card = li.querySelector(".timeline-card");
      if (it.status === "pending") {
        const btn = document.createElement("button");
        btn.className = "status-btn";
        btn.textContent = "打卡";
        btn.onclick = async () => {
          try {
            await api("/api/logs", { method: "POST", json: { plan_id: it.plan_id, medicine_name: it.medicine_name, status: "taken" } });
            toast("打卡成功：" + it.medicine_name);
            loadSchedule();
          } catch (err) { toast(err.message, true); }
        };
        card.appendChild(btn);
      } else {
        const span = document.createElement("span");
        span.className = "status " + it.status;
        span.textContent = STATUS_LABEL[it.status] || it.status;
        card.appendChild(span);
      }
      ul.appendChild(li);
    });
  } catch (e) { $("#schedule-list").innerHTML = '<li class="muted">日程加载失败</li>'; }
}

async function loadPlans() {
  try {
    const plans = await api("/api/plans?active=true");
    const ul = $("#plan-list");
    ul.innerHTML = "";
    const countEl = $("#plan-count");
    if (countEl) countEl.textContent = `${plans.length} 种`;
    if (!plans.length) { ul.innerHTML = '<li class="muted">还没有服药计划，拍药盒或告诉我药名即可创建</li>'; return; }
    plans.forEach((p) => {
      const li = document.createElement("li");
      li.innerHTML = `<div class="pname">${escapeHtml(p.medicine_name)}</div>
        <div class="pmeta">每次 ${escapeHtml(p.dose)} · 每天 ${escapeHtml(p.times.join("、"))}${p.notes ? " · " + escapeHtml(p.notes) : ""}</div>`;
      ul.appendChild(li);
    });
  } catch (e) { /* ignore */ }
}

/* ---------------- 对话 ---------------- */
function addMsg(role, text = "") {
  const wrap = document.createElement("div");
  wrap.className = "msg " + role;
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  wrap.appendChild(bubble);
  $("#chat-box").appendChild(wrap);
  scrollBottom();
  return { wrap, bubble };
}

function scrollBottom() { $("#chat-box").scrollTop = $("#chat-box").scrollHeight; }

async function loadHistory() {
  try {
    const rows = await api("/api/chat/history?session_id=" + state.sessionId);
    if (rows.length) {
      rows.forEach((r) => addMsg(r.role, r.content));
    } else {
      addMsg("assistant", "您好，我是小阳灵子，您的居家用药小管家。左边是今天的吃药时间轴；您也可以在下面语音或打字问我，或者点右边“拍药盒 / 传照片”，我帮您看看这盒药怎么吃。");
    }
    scrollBottom();
  } catch (e) { /* ignore */ }
}

async function sendMessage(text, imageId = null) {
  text = (text || "").trim();
  if (state.busy) return;
  if (!text && !imageId) return;
  state.busy = true;
  $("#btn-send").disabled = true;
  if (text) addMsg("user", text);

  const { wrap, bubble } = addMsg("assistant", "");
  bubble.textContent = "正在思考…";
  const toolsEl = document.createElement("div");
  toolsEl.className = "tools";
  wrap.insertBefore(toolsEl, bubble);

  let reply = "";
  let audioUrl = null;
  const chips = {};
  try {
    const res = await fetch("/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + state.token },
      body: JSON.stringify({ message: text, session_id: state.sessionId, image_id: imageId, speak: state.ttsOn }),
    });
    if (res.status === 401) { logout(); return; }
    if (!res.ok || !res.body) throw new Error("对话服务暂不可用");

    const reader = res.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    let firstToken = true;
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop();
      for (const block of blocks) {
        const line = block.split("\n").find((l) => l.startsWith("data: "));
        if (!line) continue;
        let ev;
        try { ev = JSON.parse(line.slice(6)); } catch (e) { continue; }
        if (ev.type === "token") {
          if (firstToken) { bubble.textContent = ""; firstToken = false; }
          reply += ev.content;
          bubble.textContent = reply;
          scrollBottom();
        } else if (ev.type === "tool_start") {
          const chip = document.createElement("div");
          chip.className = "tool-chip";
          const args = ev.arguments && Object.keys(ev.arguments).length ? JSON.stringify(ev.arguments) : "";
          chip.innerHTML = `<span>🔧 正在调用工具</span><b>${ev.name}</b><span class="args">${escapeHtml(args)}</span>`;
          toolsEl.appendChild(chip);
          chips[ev.name] = chip;
          scrollBottom();
        } else if (ev.type === "tool_result") {
          const chip = chips[ev.name];
          if (chip) {
            chip.classList.add("done");
            chip.firstChild.textContent = "✅ 已调用工具";
            chip.title = ev.result || "";
          }
        } else if (ev.type === "error") {
          toast(ev.message, true);
        } else if (ev.type === "done") {
          reply = ev.reply || reply;
          if (reply) bubble.textContent = reply;
          audioUrl = ev.audio_url || null;
        }
      }
    }
    if (!reply) bubble.textContent = "抱歉，我这边没有听清楚，您能再说一遍吗？";
    if (audioUrl) playAudio(audioUrl);
    else if (state.ttsOn && reply) speak(reply);
  } catch (err) {
    bubble.textContent = "出错了：" + err.message;
    toast(err.message, true);
  } finally {
    state.busy = false;
    $("#btn-send").disabled = false;
    loadSchedule();
    loadPlans();
  }
  return reply;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

/* ---------------- 语音合成 TTS ---------------- */
async function speak(text) {
  if (!state.ttsOn || !text) return;
  try {
    const data = await api("/api/voice/tts", { method: "POST", json: { text } });
    playAudio(data.audio_url);
  } catch (e) {
    browserSpeak(text);
  }
}

function playAudio(url) {
  try {
    if (state.audio) { state.audio.pause(); state.audio = null; }
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    const audio = new Audio(url);
    state.audio = audio;
    audio.play().catch(() => toast("请点击页面任意位置后重试播放语音"));
  } catch (e) { /* ignore */ }
}

function browserSpeak(text) {
  if (!("speechSynthesis" in window)) { toast("当前浏览器不支持语音朗读"); return; }
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text.replace(/[*#`]/g, ""));
  u.lang = "zh-CN";
  u.rate = 0.95;
  window.speechSynthesis.speak(u);
}

/* ---------------- 语音识别 ASR（浏览器 Web Speech API 优先，后端识别兜底） ---------------- */
let recognition = null;
let mediaRecorder = null;
let recordedChunks = [];
let recording = false;

function setMicUI(on) {
  recording = on;
  $("#btn-mic").classList.toggle("recording", on);
  $("#btn-mic").innerHTML = on ? "⏹<span>点击结束</span>" : "🎤<span>按住说话</span>";
  $("#voice-tip").textContent = on ? "正在聆听，请说话…（例如：每天8点提醒我吃降压药）" : "";
}

function initAsr() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR) {
    recognition = new SR();
    recognition.lang = "zh-CN";
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.onresult = (e) => {
      let interim = "", finalText = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) finalText += e.results[i][0].transcript;
        else interim += e.results[i][0].transcript;
      }
      $("#input").value = finalText || interim;
      if (finalText) {
        $("#voice-tip").textContent = "识别结果：" + finalText;
        setTimeout(() => { if (!state.busy) { const t = finalText; $("#input").value = ""; sendMessage(t); } }, 250);
      }
    };
    recognition.onerror = (e) => {
      setMicUI(false);
      const map = { "not-allowed": "麦克风权限被拒绝，请在浏览器地址栏允许使用麦克风", "no-speech": "没有听到声音，请再试一次", "network": "浏览器语音服务不可用，请改用 Edge/Chrome 或后端识别" };
      $("#voice-tip").textContent = map[e.error] || ("语音识别出错：" + e.error);
    };
    recognition.onend = () => setMicUI(false);
  }
}

async function toggleMic() {
  if (state.busy) { toast("小阳灵子正在帮您核对，请稍等"); return; }
  if (recording) {
    if (recognition) recognition.stop(); else stopMediaRecorder();
    setMicUI(false);
    return;
  }
  if (window.speechSynthesis) window.speechSynthesis.cancel();
  if (state.audio) state.audio.pause();
  if (recognition) {
    try { recognition.start(); setMicUI(true); }
    catch (e) { $("#voice-tip").textContent = "启动语音识别失败：" + e.message; }
  } else {
    await startMediaRecorder();
  }
}

async function startMediaRecorder() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    recordedChunks = [];
    mediaRecorder = new MediaRecorder(stream);
    mediaRecorder.ondataavailable = (e) => recordedChunks.push(e.data);
    mediaRecorder.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      const blob = new Blob(recordedChunks, { type: "audio/webm" });
      const fd = new FormData();
      fd.append("file", blob, "voice.webm");
      $("#voice-tip").textContent = "正在识别语音…";
      try {
        const data = await api("/api/voice/transcribe", { method: "POST", body: fd });
        $("#voice-tip").textContent = `识别结果（${data.engine}）：${data.text}`;
        if (data.text) sendMessage(data.text);
      } catch (err) {
        $("#voice-tip").textContent = "后端语音识别不可用：" + err.message + " 建议使用 Edge / Chrome 浏览器（内置语音识别）。";
      }
    };
    mediaRecorder.start();
    setMicUI(true);
  } catch (e) {
    $("#voice-tip").textContent = "无法使用麦克风：" + e.message;
  }
}

function stopMediaRecorder() {
  if (mediaRecorder && mediaRecorder.state !== "inactive") mediaRecorder.stop();
}

/* ---------------- 药盒拍照识别 ---------------- */
async function uploadFile(file) {
  if (!file) return;
  if (!file.type.startsWith("image/")) { toast("请选择图片文件", true); return; }
  // 用户消息：图片预览
  const u = addMsg("user", "");
  const img = document.createElement("img");
  img.className = "msg-img";
  img.src = URL.createObjectURL(file);
  u.bubble.textContent = "";
  u.bubble.appendChild(img);
  const tip = document.createElement("div");
  tip.className = "meta";
  tip.textContent = "上传了药盒照片：" + file.name;
  u.wrap.appendChild(tip);

  const { wrap, bubble } = addMsg("assistant", "正在识别药盒上的文字，请稍等…");
  try {
    const fd = new FormData();
    fd.append("file", file, file.name);
    const data = await api("/api/vision/recognize", { method: "POST", body: fd });
    const m = data.medicine;
    const card = document.createElement("div");
    card.className = "vision-card";
    card.innerHTML = `
      <h4>💊 ${escapeHtml(m.name)} <span class="badge">${data.is_new ? "新识别" : "已存在"}</span></h4>
      <div class="row"><b>通用名：</b>${escapeHtml(m.generic_name || "—")}　<b>规格：</b>${escapeHtml(m.spec || "—")}</div>
      <div class="row"><b>用法用量：</b>${escapeHtml(m.usage_dosage || "—")}</div>
      <div class="row"><b>禁忌：</b>${escapeHtml(m.contraindications || "—")}</div>
      <div class="row"><b>注意事项：</b>${escapeHtml(m.precautions || "—")}</div>
      <div class="row"><b>有效期：</b>${escapeHtml(m.expiry_date || "未识别")}　<span class="muted">识别引擎：${escapeHtml(data.engine)}</span></div>
      ${(data.warnings || []).map((w) => `<div class="warn">⚠ ${escapeHtml(w)}</div>`).join("")}`;
    wrap.replaceChild(card, bubble);
    state.imageId = m.id;
    speak(data.speak_text);
    toast("识别完成：" + m.name);
    loadPlans();
    // 自动把识别结果交给智能体，进一步做用药指导
    setTimeout(() => { sendMessage("这个药怎么吃？有什么要注意的？", state.imageId); state.imageId = null; }, 600);
  } catch (err) {
    bubble.textContent = "药盒识别失败：" + err.message;
    toast(err.message, true);
  }
}

/* ---------------- WebSocket 实时提醒 ---------------- */
function connectWS() {
  if (!state.token) return;
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/api/ws/notifications?token=${encodeURIComponent(state.token)}`);
  state.ws = ws;
  ws.onopen = () => { const d = $("#ws-dot"); d.textContent = "● 实时提醒已连接"; d.classList.add("on"); };
  ws.onclose = () => {
    const d = $("#ws-dot"); d.textContent = "● 实时提醒未连接"; d.classList.remove("on");
    if (state.token) setTimeout(connectWS, 3000);
  };
  ws.onmessage = (e) => {
    let data;
    try { data = JSON.parse(e.data); } catch (err) { return; }
    if (data.type === "medication_reminder") showReminder("⏰ 该吃药啦", data);
    else if (data.type === "missed_alert") showReminder("⚠ 漏服提醒", data);
  };
}

function showReminder(title, payload) {
  state.pendingReminder = payload;
  $("#remind-title").textContent = title;
  $("#remind-text").textContent = payload.text || "";
  $("#remind-mask").classList.remove("hidden");
  if (payload.text) speak(payload.text);
}

/* ---------------- 事件绑定 ---------------- */
function bindApp() {
  $("#btn-send").onclick = () => { const v = $("#input").value; $("#input").value = ""; sendMessage(v); };
  $("#input").addEventListener("keydown", (e) => { if (e.key === "Enter") { const v = $("#input").value; $("#input").value = ""; sendMessage(v); } });
  document.querySelectorAll(".chip").forEach((c) => c.onclick = () => sendMessage(c.dataset.text));
  $("#btn-mic").onclick = toggleMic;
  $("#tts-toggle").onchange = (e) => {
    state.ttsOn = e.target.checked;
    if (!state.ttsOn) {
      if (state.audio) state.audio.pause();
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    }
  };
  $("#btn-camera").onclick = () => $("#file-input").click();
  $("#file-input").onchange = (e) => { uploadFile(e.target.files[0]); e.target.value = ""; };
  document.querySelectorAll(".demo-upload").forEach((btn) => {
    btn.onclick = async () => {
      try {
        const name = btn.dataset.file;
        const res = await fetch("/static/img/" + encodeURIComponent(name));
        const blob = await res.blob();
        uploadFile(new File([blob], name, { type: blob.type || "image/png" }));
      } catch (err) { toast("样例图片加载失败", true); }
    };
  });
  $("#btn-logout").onclick = logout;
  $("#btn-test-remind").onclick = async () => {
    try {
      const r = await api("/api/reminders/test", { method: "POST" });
      if (!r.pushed_to) toast("实时通道未连接，请刷新页面后重试", true);
    } catch (err) { toast(err.message, true); }
  };
  $("#btn-dismiss").onclick = () => $("#remind-mask").classList.add("hidden");
  $("#btn-taken").onclick = async () => {
    const p = state.pendingReminder || {};
    try {
      await api("/api/logs", { method: "POST", json: { plan_id: p.plan_id || null, medicine_name: p.medicine_name || "", status: "taken" } });
      toast("已记录：真棒，按时吃药啦！");
    } catch (err) { toast(err.message, true); }
    $("#remind-mask").classList.add("hidden");
    loadSchedule();
  };
}

bindApp();
initAsr();
boot();