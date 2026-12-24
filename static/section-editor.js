(() => {
  const section = document.querySelector("#section-content");
  if (!section) return;
  const source = section.querySelector('[name="section_content_json"]');
  const editor = section.querySelector(".section-content-editor");
  let sections;
  try { sections = JSON.parse(source.value); } catch { return; }
  if (!sections || typeof sections !== "object" || Array.isArray(sections)) return;
  const cardSections = new Set(["process", "capabilities", "engagement", "contact_steps"]);
  const icons = ["", "target", "bolt", "shield", "users", "globe", "code", "cloud", "layers", "chart", "compass", "pen", "database", "plug", "check", "clock"];
  const sync = () => { source.value = JSON.stringify(sections); };
  function inputField(parent, label, value, update, multiline = false) {
    const wrap = document.createElement("label");
    wrap.className = "form-field";
    wrap.append(label);
    const input = document.createElement(multiline ? "textarea" : "input");
    if (multiline) input.rows = 3;
    input.value = value || "";
    input.addEventListener("input", () => { update(input.value); sync(); });
    wrap.append(input);
    parent.append(wrap);
  }
  function button(parent, label, fn, disabled = false) {
    const el = document.createElement("button");
    el.type = "button";
    el.textContent = label;
    el.disabled = disabled;
    el.addEventListener("click", () => { fn(); sync(); });
    parent.append(el);
  }
  function renderCards(parent, key, data) {
    const area = document.createElement("div");
    area.className = "why-card-editor";
    parent.append(area);
    if (!Array.isArray(data.cards)) data.cards = [];
    function draw() {
      area.replaceChildren();
      data.cards.forEach((card, index) => {
        const box = document.createElement("fieldset");
        box.className = "why-card-fields";
        const legend = document.createElement("legend");
        legend.textContent = `Card ${index + 1}`;
        box.append(legend);
        const grid = document.createElement("div");
        grid.className = "editor-grid";
        inputField(grid, "Title", card.title, v => card.title = v);
        inputField(grid, "Description", card.description, v => card.description = v, true);
        if (key === "capabilities") {
          const label = document.createElement("label");
          label.className = "form-field";
          label.append("Icon");
          const select = document.createElement("select");
          icons.forEach(icon => select.add(new Option(icon || "Default", icon, false, icon === card.icon)));
          select.addEventListener("change", () => { card.icon = select.value; sync(); });
          label.append(select);
          grid.append(label);
        }
        if (key === "engagement") {
          inputField(grid, "Short label", card.tag, v => card.tag = v);
          inputField(grid, "Features (one per line)", (card.features || []).join("\n"),
            v => card.features = v.split("\n").map(s => s.trim()).filter(Boolean), true);
        }
        const visibility = document.createElement("label");
        visibility.className = "form-field";
        visibility.append("Visibility");
        const select = document.createElement("select");
        select.add(new Option("Visible", "1", false, card.active !== false));
        select.add(new Option("Hidden", "0", false, card.active === false));
        select.addEventListener("change", () => { card.active = select.value === "1"; sync(); });
        visibility.append(select);
        grid.append(visibility);
        box.append(grid);
        const actions = document.createElement("div");
        actions.className = "why-card-actions";
        button(actions, "Move up", () => {
          [data.cards[index - 1], data.cards[index]] = [data.cards[index], data.cards[index - 1]]; draw();
        }, index === 0);
        button(actions, "Move down", () => {
          [data.cards[index + 1], data.cards[index]] = [data.cards[index], data.cards[index + 1]]; draw();
        }, index === data.cards.length - 1);
        button(actions, "Remove", () => { data.cards.splice(index, 1); draw(); });
        box.append(actions);
        area.append(box);
      });
      const actions = document.createElement("div");
      actions.className = "why-card-actions";
      button(actions, "Add card", () => {
        data.cards.push({ title: "", description: "", icon: "", tag: "", features: [], active: true });
        draw();
      });
      area.append(actions);
    }
    draw();
  }
  const pages = [
    ["Home", "/", ["home_services", "featured_projects", "home_insights", "voices"],
      [["Services", "/admin/services"], ["Projects", "/admin/projects"], ["Articles", "/admin/posts"], ["Testimonials", "/admin/testimonials"]]],
    ["About", "/about", ["values", "leadership"], [["About page", "/admin/company_profile/1"], ["Team", "/admin/team"]]],
    ["Services", "/services", ["services_hero", "services", "engagement"], [["Service records", "/admin/services"]]],
    ["Portfolio", "/portfolio", ["portfolio_hero", "portfolio"], [["Project records", "/admin/projects"]]],
    ["Insights / Journal", "/blog", ["journal_hero", "journal", "more_reading"], [["Manage articles and cover images", "/admin/posts"]]],
    ["Contact", "/contact", ["contact_hero", "contact_steps"], []],
    ["Shared sections", "", ["process", "capabilities", "feedback", "cta", "related_work", "more_work", "project_cta"], []]
  ];
  const names = {
    home_services: "Services heading", featured_projects: "Featured projects heading",
    home_insights: "Home insights heading", voices: "Testimonials heading",
    journal_hero: "Insights page banner", journal: "Article listing heading",
    more_reading: "Related articles heading", process: "How we work",
    capabilities: "Technical capabilities", engagement: "Engagement models",
    services_hero: "Services page banner", portfolio_hero: "Portfolio page banner",
    contact_hero: "Contact page banner", contact_steps: "What happens next"
  };
  function renderSection(parent, key, data) {
    const details = document.createElement("details");
    details.className = "section-edit-group";
    const summary = document.createElement("summary");
    const name = key.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
    summary.textContent = `${names[key] || name} · ${data.title}`;
    details.append(summary);
    const grid = document.createElement("div");
    grid.className = "editor-grid";
    inputField(grid, "Section label", data.label, v => data.label = v);
    inputField(grid, "Heading", data.title, v => data.title = v);
    inputField(grid, "Description", data.lead, v => data.lead = v, true);
    details.append(grid);
    if (cardSections.has(key)) renderCards(details, key, data);
    parent.append(details);
  }
  const shown = new Set();
  pages.forEach(([label, url, keys, links]) => {
    const group = document.createElement("details");
    group.className = "section-page-group";
    const summary = document.createElement("summary");
    summary.textContent = label;
    group.append(summary);
    const content = document.createElement("div");
    content.className = "section-page-content";
    const nav = document.createElement("div");
    nav.className = "section-page-links";
    function addLink(text, href) {
      const a = document.createElement("a");
      a.className = "text-link";
      a.textContent = text;
      a.href = href;
      nav.append(a);
    }
    if (url) addLink("View page ↗", url);
    links.forEach(([text, href]) => addLink(text + " →", href));
    if (nav.childElementCount) content.append(nav);
    keys.forEach(key => {
      if (!sections[key]) return;
      shown.add(key);
      renderSection(content, key, sections[key]);
    });
    group.append(content);
    editor.append(group);
  });
  Object.entries(sections).forEach(([key, data]) => {
    if (!shown.has(key)) renderSection(editor, key, data);
  });
  source.closest("label").hidden = true;
})();
