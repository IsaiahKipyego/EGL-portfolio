(() => {
  const section = document.querySelector("#why-eastwood");
  if (!section) return;
  const source = section.querySelector('[name="why_cards_json"]');
  const list = section.querySelector(".why-card-editor");
  let cards;
  try { cards = JSON.parse(source.value); } catch { return; }
  if (!Array.isArray(cards)) return;
  const icons = ["target", "bolt", "shield", "users", "globe", "code", "cloud", "layers", "chart", "compass", "pen", "database", "plug", "check", "clock", "mail", "phone", "pin"];
  const sync = () => { source.value = JSON.stringify(cards); };
  function render() {
    list.replaceChildren();
    cards.forEach((card, index) => {
      const box = document.createElement("fieldset");
      box.className = "why-card-fields";
      const legend = document.createElement("legend");
      legend.textContent = `Card ${index + 1}`;
      box.append(legend);
      const grid = document.createElement("div");
      grid.className = "editor-grid";
      function field(label, control) {
        const wrapper = document.createElement("label");
        wrapper.className = "form-field";
        wrapper.append(label, control);
        grid.append(wrapper);
      }
      const title = document.createElement("input");
      title.value = card.title || "";
      title.addEventListener("input", () => { card.title = title.value; sync(); });
      field("Title", title);
      const icon = document.createElement("select");
      icons.forEach(name => icon.add(new Option(name, name, false, name === card.icon)));
      icon.addEventListener("change", () => { card.icon = icon.value; sync(); });
      field("Icon", icon);
      const description = document.createElement("textarea");
      description.rows = 3;
      description.value = card.description || "";
      description.addEventListener("input", () => { card.description = description.value; sync(); });
      field("Description", description);
      const active = document.createElement("select");
      active.add(new Option("Visible", "1", false, card.active !== false));
      active.add(new Option("Hidden", "0", false, card.active === false));
      active.addEventListener("change", () => { card.active = active.value === "1"; sync(); });
      field("Visibility", active);
      box.append(grid);
      const actions = document.createElement("div");
      actions.className = "why-card-actions";
      function action(label, fn, disabled = false) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        button.disabled = disabled;
        button.addEventListener("click", () => { fn(); sync(); render(); });
        actions.append(button);
      }
      action("Move up", () => { [cards[index - 1], cards[index]] = [cards[index], cards[index - 1]]; }, index === 0);
      action("Move down", () => { [cards[index + 1], cards[index]] = [cards[index], cards[index + 1]]; }, index === cards.length - 1);
      action("Remove", () => cards.splice(index, 1));
      box.append(actions);
      list.append(box);
    });
    const add = document.createElement("button");
    add.type = "button";
    add.className = "button outline-light";
    add.textContent = "Add card";
    add.addEventListener("click", () => {
      cards.push({ title: "", description: "", icon: "target", active: true });
      sync(); render();
    });
    list.append(add);
  }
  source.closest("label").hidden = true;
  render();
})();
