const $ = (id) => document.getElementById(id),
  make = (type, text) => {
    const e = document.createElement(type);
    e.textContent = text;
    return e;
  };
const key = "nightshift-notes-v1";
let items = [],
  available = true;
try {
  items = JSON.parse(localStorage.getItem(key) || "[]");
  if (!Array.isArray(items)) throw Error();
} catch {
  available = false;
  items = [];
  $("message").textContent = "Browser storage unavailable. No changes made.";
}
function save(records) {
  if (!available) return false;
  try {
    localStorage.setItem(key, JSON.stringify(records));
    items = records;
    render();
    return true;
  } catch {
    $("message").textContent = "Could not save. Check your storage settings.";
    return false;
  }
}
function render() {
  const cars = [...new Set(items.map((x) => x.car))];
  $("known").replaceChildren(...cars.map((x) => new Option(x, x)));
  $("cars").textContent = cars.length;
  $("issues").textContent = items.filter(
    (x) => x.kind === "Damage note" && !x.resolved,
  ).length;
  $("done").textContent = items.filter((x) => x.kind === "Repair").length;
  $("download").disabled = !items.length;
  const term = $("search").value.trim().toLowerCase(),
    list = items
      .filter((x) =>
        [x.note, x.car, x.part, x.kind].join(" ").toLowerCase().includes(term),
      )
      .sort((a, b) => b.day.localeCompare(a.day));
  $("entries").replaceChildren();
  if (!list.length)
    $("entries").append(
      make(
        "p",
        items.length
          ? "No matching entries."
          : "Your first saved note will appear here.",
      ),
    );
  for (const x of list) {
    const card = make("section", ""),
      bar = make("div", ""),
      del = make("button", "Delete");
    bar.className = "bar";
    del.className = "danger";
    del.onclick = () => {
      if (confirm("Delete this entry?")) save(items.filter((y) => y !== x));
    };
    card.append(
      make("small", x.day + " · " + x.kind + " / " + x.part),
      make("h3", x.car),
      make("strong", x.stars),
      make("p", x.note),
    );
    if (x.kind === "Damage note") {
      const toggle = make(
        "button",
        x.resolved ? "Resolved ✓ · reopen" : "Mark resolved",
      );
      toggle.onclick = () =>
        save(items.map((y) => (y === x ? { ...y, resolved: !x.resolved } : y)));
      bar.append(toggle);
    }
    bar.append(del);
    card.append(bar);
    $("entries").append(card);
  }
}
$("day").valueAsDate = new Date();
$("search").oninput = render;
document.querySelector("form").onsubmit = (e) => {
  e.preventDefault();
  const x = Object.fromEntries(
    ["day", "car", "note", "part", "kind", "stars"].map((k) => [
      k,
      $(k).value.trim(),
    ]),
  );
  if (!x.car || !x.note) return;
  if (save([x, ...items])) {
    $("note").value = "";
    $("message").textContent = "Saved locally.";
    $("search").value = "";
    render();
  }
};
$("download").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(items, null, 2)], { type: "application/json" }),
  );
  a.download = "nightshift-private-notes.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
};
render();
