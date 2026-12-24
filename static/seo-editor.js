(() => {
  const section = document.querySelector("#seo");
  if (!section) return;
  const source = section.querySelector('[name="seo_pages_json"]');
  const editor = section.querySelector(".seo-page-editor");
  let pages;
  try { pages = JSON.parse(source.value); } catch { return; }
  if (!pages || typeof pages !== "object") return;
  const sync = () => { source.value = JSON.stringify(pages); };
  Object.entries(pages).forEach(([path, page]) => {
    const group = document.createElement("details");
    group.className = "section-edit-group";
    const summary = document.createElement("summary");
    summary.textContent = `${page.label} · ${path}`;
    group.append(summary);
    const grid = document.createElement("div");
    grid.className = "editor-grid";
    function field(label, key, limit, multiline) {
      const wrap = document.createElement("label");
      wrap.className = "form-field";
      wrap.append(label);
      const input = document.createElement(multiline ? "textarea" : "input");
      input.value = page[key] || "";
      if (multiline) input.rows = 3;
      const count = document.createElement("small");
      const update = () => { count.textContent = `${input.value.length} characters · suggested maximum ${limit}`; };
      input.addEventListener("input", () => { page[key] = input.value; sync(); update(); });
      update();
      wrap.append(input, count);
      grid.append(wrap);
    }
    field("Search title", "title", 60, false);
    field("Meta description", "description", 160, true);
    group.append(grid);
    editor.append(group);
  });
  source.closest("label").hidden = true;
})();
