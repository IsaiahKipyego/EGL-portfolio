(() => {
  const launch = document.createElement("button");
  launch.type = "button";
  launch.className = "chat-launch";
  launch.textContent = "Ask us";
  launch.setAttribute("aria-expanded", "false");
  const panel = document.createElement("section");
  panel.className = "chat-panel";
  panel.hidden = true;
  panel.setAttribute("aria-label", "Inquiry assistant");
  panel.innerHTML = `<div class="chat-head"><div><strong>Inquiry assistant</strong><span class="chat-subtitle">Send a message to our team</span></div><button type="button" aria-label="Close inquiry assistant">×</button></div>
    <div class="chat-log" role="log" aria-live="polite"></div>
    <form class="chat-form"><div class="chat-input"></div><div class="chat-actions">
    <button class="chat-back" type="button">← Back</button><span class="chat-progress"></span>
    <button class="button" type="submit">Continue →</button></div></form>`;
  const widget = document.createElement("div");
  widget.className = "chat-widget";
  widget.append(launch, panel);
  document.body.append(widget);
  const positionKey = "eastwood-chat-position";
  let drag = null, dragged = false;
  function place(x, y) {
    const width = widget.offsetWidth, height = widget.offsetHeight;
    x = Math.max(8, Math.min(window.innerWidth - width - 8, x));
    y = Math.max(8, Math.min(window.innerHeight - height - 8, y));
    Object.assign(widget.style, {left: x + "px", top: y + "px", right: "auto", bottom: "auto", margin: "0"});
    if (!panel.hidden) positionPanel();
    return {x, y};
  }
  function positionPanel() {
    const rect = widget.getBoundingClientRect();
    const width = Math.min(350, window.innerWidth - 24);
    const left = Math.max(12, Math.min(window.innerWidth - width - 12, rect.left));
    panel.style.width = width + "px";
    panel.style.left = (left - rect.left) + "px";
    panel.style.right = "auto";
    const above = rect.top - 16;
    if (above >= 220 || above >= window.innerHeight - rect.bottom) {
      panel.style.bottom = "calc(100% + 8px)";
      panel.style.top = "auto";
      panel.style.maxHeight = Math.max(100, above) + "px";
    } else {
      panel.style.top = "calc(100% + 8px)";
      panel.style.bottom = "auto";
      panel.style.maxHeight = Math.max(100, window.innerHeight - rect.bottom - 16) + "px";
    }
  }
  try {
    const saved = JSON.parse(localStorage.getItem(positionKey) || "null");
    if (saved && Number.isFinite(saved.x) && Number.isFinite(saved.y)) place(saved.x, saved.y);
  } catch {}
  launch.title = "Ask us · drag to move";
  launch.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    const rect = widget.getBoundingClientRect();
    drag = {id: event.pointerId, x: event.clientX, y: event.clientY, left: rect.left, top: rect.top};
    dragged = false;
    launch.setPointerCapture(event.pointerId);
  });
  launch.addEventListener("pointermove", event => {
    if (!drag || event.pointerId !== drag.id) return;
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (Math.hypot(dx, dy) > 5) dragged = true;
    if (dragged) place(drag.left + dx, drag.top + dy);
  });
  function endDrag(event) {
    if (!drag || event.pointerId !== drag.id) return;
    if (dragged) {
      const rect = widget.getBoundingClientRect();
      try { localStorage.setItem(positionKey, JSON.stringify({x: rect.left, y: rect.top})); } catch {}
    }
    drag = null;
  }
  launch.addEventListener("pointerup", endDrag);
  launch.addEventListener("pointercancel", endDrag);
  launch.addEventListener("click", event => {
    if (dragged) { event.preventDefault(); event.stopImmediatePropagation(); dragged = false; }
  }, true);
  window.addEventListener("resize", () => {
    const rect = widget.getBoundingClientRect();
    place(rect.left, rect.top);
  });
  const log = panel.querySelector(".chat-log");
  const form = panel.querySelector("form");
  const inputBox = panel.querySelector(".chat-input");
  const submit = form.querySelector('[type="submit"]');
  const back = form.querySelector(".chat-back");
  const progress = form.querySelector(".chat-progress");
  const prompts = ["What is your name?", "What is your email address?", "Which service interests you?", "How can we help?"];
  const keys = ["name", "email", "service", "message"];
  const profile = document.querySelector("#chat-services").dataset;
  function initialValues() {
    return { ...(profile.name ? {name: profile.name} : {}), ...(profile.email ? {email: profile.email} : {}) };
  }
  function firstStep() {
    return !profile.name ? 0 : !profile.email ? 1 : 2;
  }
  let step = firstStep(), values = initialValues();
  function bubble(text, visitor = false) {
    const item = document.createElement("div");
    item.className = "chat-bubble" + (visitor ? " visitor" : "");
    item.textContent = text;
    log.append(item);
    log.scrollTop = log.scrollHeight;
  }
  function prompt() {
    bubble(prompts[step]);
    inputBox.replaceChildren();
    let input;
    if (step === 2) {
      input = document.createElement("select");
      input.append(document.querySelector("#chat-services").content.cloneNode(true));
    } else if (step === 3) {
      input = document.createElement("textarea");
      input.rows = 3;
      input.maxLength = 5000;
    } else {
      input = document.createElement("input");
      input.type = step === 1 ? "email" : "text";
      input.maxLength = step === 1 ? 254 : 120;
    }
    input.required = step !== 2;
    input.setAttribute("aria-label", prompts[step]);
    if (values[keys[step]]) input.value = values[keys[step]];
    inputBox.append(input);
    submit.textContent = step === 3 ? "Send inquiry ↗" : "Continue →";
    back.hidden = step <= firstStep();
    progress.textContent = `Step ${step - firstStep() + 1} of ${4 - firstStep()}`;
    input.focus();
  }
  back.addEventListener("click", () => {
    if (step <= firstStep()) return;
    for (let i = 0; i < 3 && log.lastElementChild; i++) log.lastElementChild.remove();
    step--;
    prompt();
  });
  function close() {
    panel.hidden = true;
    launch.setAttribute("aria-expanded", "false");
    launch.focus();
  }
  launch.addEventListener("click", () => {
    if (!panel.hidden) { close(); return; }
    panel.hidden = false;
    positionPanel();
    launch.setAttribute("aria-expanded", "true");
    if (!log.children.length) {
      bubble("Hello! This automated assistant sends inquiries to our team.");
      prompt();
    } else inputBox.querySelector("input,select,textarea,button")?.focus();
  });
  panel.querySelector(".chat-head button").addEventListener("click", close);
  panel.addEventListener("keydown", event => { if (event.key === "Escape") close(); });
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const input = inputBox.firstElementChild;
    if (!input) return;
    const value = input.value.trim();
    if (!value && step !== 2) return;
    values[keys[step]] = value;
    if (step < 3) {
      bubble(step === 2 ? input.selectedOptions[0].textContent : value, true);
      step++;
      if (step === 1 && profile.email) step = 2;
      prompt();
      return;
    }
    submit.disabled = true;
    try {
      const response = await fetch("/contact", {method: "POST", headers: {"Accept": "application/json"}, body: new URLSearchParams(values)});
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.message || "Unable to send.");
      bubble(value, true);
      bubble(result.message);
      inputBox.replaceChildren();
      submit.textContent = "New inquiry";
      back.hidden = true;
      progress.textContent = "Sent";
      step = firstStep();
      values = initialValues();
    } catch (error) {
      bubble(error.message || "Could not send. Please try again.");
    } finally { submit.disabled = false; }
  });
  submit.addEventListener("click", () => {
    if (!inputBox.firstElementChild && submit.textContent === "New inquiry") {
      log.replaceChildren();
      bubble("Hello! This automated assistant sends inquiries to our team.");
      prompt();
    }
  });
})();
