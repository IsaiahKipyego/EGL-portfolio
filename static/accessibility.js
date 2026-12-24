(() => {
  const root = document.documentElement;
  const defaults = {size: 100, headings: false, links: false, reading: false, spacing: false, contrast: false, motion: false};
  let settings = {...defaults};
  try { settings = {...defaults, ...JSON.parse(localStorage.getItem("eastwood-accessibility") || "{}")}; } catch {}
  settings.size = Math.min(150, Math.max(100, Number(settings.size) || 100));
  const icon = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="4" r="2"/><path d="M4 9l8 2 8-2M12 11v5m-5 6 5-6 5 6"/></svg>';
  const launch = document.createElement("button");
  launch.className = "a11y-launch";
  launch.type = "button";
  launch.setAttribute("aria-label", "Open accessibility menu");
  launch.setAttribute("aria-haspopup", "dialog");
  launch.innerHTML = icon;
  const dialog = document.createElement("dialog");
  dialog.className = "a11y-dialog";
  dialog.setAttribute("aria-labelledby", "a11y-title");
  dialog.innerHTML = `<div class="a11y-header"><strong id="a11y-title">Accessibility menu</strong>
    <button type="button" data-close aria-label="Close accessibility menu">×</button></div>
    <div class="a11y-body"><h3>Quick profiles</h3><div class="a11y-grid">
    <button type="button" data-profile="reading">Reading</button>
    <button type="button" data-profile="contrast">High contrast</button>
    <button type="button" data-profile="motion">Reduced motion</button></div>
    <h3>Text size</h3><div class="a11y-size">
    <button type="button" data-size="-10" aria-label="Decrease text size">−</button>
    <output data-size-value>100%</output><button type="button" data-size="10" aria-label="Increase text size">+</button></div>
    <h3>Reading</h3><div class="a11y-grid">
    <button type="button" data-setting="headings">Highlight headings</button>
    <button type="button" data-setting="links">Highlight links</button>
    <button type="button" data-setting="reading">Reading font</button>
    <button type="button" data-setting="spacing">Letter spacing</button></div>
    <h3>Display</h3><div class="a11y-grid">
    <button type="button" data-setting="contrast">High contrast</button>
    <button type="button" data-setting="motion">Reduce motion</button></div>
    <button class="a11y-reset" type="button" data-reset>Reset settings</button></div>`;
  document.body.append(launch, dialog);
  const text = [...document.querySelectorAll("main :is(h1,h2,h3,h4,p,a,li,label,blockquote,strong,span), header a, footer :is(p,a,h3), .topbar span")];
  function measure() {
    root.classList.remove("a11y-scaled");
    text.forEach(el => el.style.setProperty("--a11y-base-size", getComputedStyle(el).fontSize));
    root.classList.toggle("a11y-scaled", settings.size !== 100);
  }
  function apply() {
    for (const key of ["headings", "links", "reading", "spacing", "contrast", "motion"]) {
      root.classList.toggle("a11y-" + (key === "motion" ? "reduce-motion" : key), Boolean(settings[key]));
      dialog.querySelector(`[data-setting="${key}"]`).setAttribute("aria-pressed", String(Boolean(settings[key])));
    }
    root.style.setProperty("--a11y-scale", String(settings.size / 100));
    root.classList.toggle("a11y-scaled", settings.size !== 100);
    dialog.querySelector("[data-size-value]").textContent = settings.size + "%";
    try { localStorage.setItem("eastwood-accessibility", JSON.stringify(settings)); } catch {}
    document.dispatchEvent(new Event("a11ychange"));
  }
  launch.addEventListener("click", () => dialog.showModal());
  dialog.querySelector("[data-close]").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => launch.focus());
  dialog.querySelectorAll("[data-size]").forEach(button => button.addEventListener("click", () => {
    settings.size = Math.min(150, Math.max(100, settings.size + Number(button.dataset.size)));
    apply();
  }));
  dialog.querySelectorAll("[data-setting]").forEach(button => button.addEventListener("click", () => {
    const key = button.dataset.setting;
    settings[key] = !settings[key];
    apply();
  }));
  dialog.querySelectorAll("[data-profile]").forEach(button => button.addEventListener("click", () => {
    const profiles = {
      reading: {size: 110, reading: true, spacing: true},
      contrast: {contrast: true, links: true, headings: true},
      motion: {motion: true}
    };
    settings = {...defaults, ...profiles[button.dataset.profile]};
    apply();
  }));
  dialog.querySelector("[data-reset]").addEventListener("click", () => { settings = {...defaults}; apply(); });
  window.addEventListener("resize", measure);
  measure();
  apply();
})();
