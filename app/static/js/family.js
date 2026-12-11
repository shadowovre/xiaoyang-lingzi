/* 小阳灵子 · 家属端关怀工作台：每 15 秒自动刷新老人的日程 / 依从率 / 风险提醒 */
const $ = (s) => document.querySelector(s);
const token = localStorage.getItem("pill_token") || "";
const STATUS_LABEL = { taken: "已服用", pending: "待服用", skipped: "已跳过", missed: "已漏服" };
const WEEKDAY = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];

function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.add("hidden"), 3000);
}

async function api(path, options = {}) {
  const res = await fetch(path, { ...options, headers: { Authorization: "Bearer " + token, ...(options.headers || {}) } });
  if (res.status === 401) { localStorage.removeItem("pill_token"); location.href = "/"; throw new Error("请先登录"); }
  if (!res.ok) {
    let msg = "请求失败";
    try { msg = (await res.json()).detail || msg; } catch (e) {}
    throw new Error(msg);
  }
  return res.json();
}

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function weekday(dateStr) {
  const d = new Date(dateStr + "T00:00:00");
  return Number.isNaN(d.getTime()) ? "" : WEEKDAY[d.getDay()];
}

function render(data) {
  const rate = Number(data.adherence_rate) || 0;
  const todo = Math.max(data.today_total - data.today_taken, 0);

  // 顶部与左栏老人档案
  $("#elder-name").textContent = data.elder_name;
  $("#patient-name").textContent = data.elder_name;
  $("#avatar-text").textContent = (data.elder_name || "老").slice(0, 1);
  $("#patient-meta").textContent = "老人 · 已绑定家属";
  $("#c-rate").textContent = rate;
  $("#c-today").textContent = `${data.today_taken} / ${data.today_total}`;
  $("#c-todo").textContent = todo;
  $("#c-plans").textContent = data.plans.length;
  $("#side-today").textContent = `${data.today_taken} / ${data.today_total}`;
  $("#side-todo").textContent = todo;
  $("#ring-value").textContent = `${rate}%`;
  const ring = $("#adherence-ring");
  if (ring) ring.style.setProperty("--rate", rate);
  $("#today-summary").textContent = `已服 ${data.today_taken} / ${data.today_total}`;

  // 近 7 天节律柱状图
  const bars = $("#bars");
  bars.innerHTML = "";
  data.weekly.forEach((w) => {
    const col = document.createElement("div");
    col.className = "bar-col";
    const h = Math.max(Number(w.rate) || 0, 3);
    const low = w.rate < 80 && w.due;
    col.innerHTML = `<div class="bar-val">${w.taken}/${w.due}</div>
      <div class="bar ${low ? "low" : ""}" style="height:${Math.min(h, 100)}%"></div>
      <div class="bar-day">${weekday(w.date)}</div>
      <div class="bar-label">${esc(w.date.slice(5))}</div>`;
    bars.appendChild(col);
  });

  // 需要关注
  const alerts = $("#alerts");
  alerts.innerHTML = data.alerts.length
    ? data.alerts.map((a) => `<li>⚠ ${esc(a)}</li>`).join("")
    : '<li class="ok">✓ 暂无异常，老人用药情况良好</li>';

  // 今日服药时间轴
  const todayBody = $("#today-body");
  todayBody.innerHTML = data.today_schedule.length
    ? data.today_schedule.map((it) => `<div class="timeline-row ${it.status}">
        <span class="t-time">${esc(it.time)}</span>
        <div class="t-main"><b>${esc(it.medicine_name)}</b><span>每次 ${esc(it.dose)}</span></div>
        <span class="status ${it.status}">${STATUS_LABEL[it.status] || esc(it.status)}</span>
      </div>`).join("")
    : '<div class="muted">今天没有服药安排</div>';

  // 最近打卡动态
  const logsBody = $("#logs-body");
  logsBody.innerHTML = data.recent_logs.length
    ? data.recent_logs.map((l) => {
        const time = esc(l.created_at.replace("T", " ").slice(5, 16));
        const skipped = l.status !== "taken";
        return `<li>
          <div class="log-top"><span class="log-time">${time}</span>
            <span class="log-status ${skipped ? "skipped" : ""}">${skipped ? "已跳过" : "已服用"}</span></div>
          <div class="log-name">${esc(l.medicine_name)}</div>
        </li>`;
      }).join("")
    : '<li class="muted">暂无打卡记录</li>';

  // 正在执行的服药计划
  const plansBody = $("#plans-body");
  plansBody.innerHTML = data.plans.length
    ? data.plans.map((p) => `<div class="plan-card">
        <b>${esc(p.medicine_name)}</b>
        <div class="p-dose">每次 ${esc(p.dose)}</div>
        <div class="p-times">${p.times.map((t) => `<span>${esc(t)}</span>`).join("")}</div>
        <div class="p-note">${esc(p.notes || "按医嘱服用")} · 从 ${esc(p.start_date)} 开始</div>
      </div>`).join("")
    : '<div class="muted">暂无服药计划</div>';

  $("#refresh-tip").textContent = "更新于 " + new Date().toLocaleTimeString("zh-CN", { hour12: false });
}

async function refresh() {
  try {
    render(await api("/api/family/overview"));
  } catch (err) {
    $("#refresh-tip").textContent = err.message;
    toast(err.message);
  }
}

$("#btn-logout").onclick = () => { localStorage.removeItem("pill_token"); location.href = "/"; };
if (!token) location.href = "/";
else { refresh(); setInterval(refresh, 15000); }