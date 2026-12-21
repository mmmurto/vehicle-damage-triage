"use strict";
const $ = (id) => document.getElementById(id),
  make = (tag, txt) => {
    const e = document.createElement(tag);
    e.textContent = txt;
    return e;
  };
for (let i = 0; i < 36; i++) {
  const x = i * 22,
    h = 40 + ((i * 79) % 144);
  $("city").insertAdjacentHTML(
    "beforeend",
    `<g opacity=".7"><rect x="${x}" y="${233 - h}" width="20" height="${h}" fill="#0a162d"/><rect x="${x}" y="${233 - h}" width="20" height="${h}" fill="url(#windows)"/><path stroke="#4e6ac0" d="M${x + 9} ${233 - h}v-22"/></g>`,
  );
  $("road").insertAdjacentHTML(
    "beforeend",
    `<path d="M370 210L${(i - 18) * 90 + 370} 380"/>`,
  );
}
for (let y = 3; y < 160; y *= 1.53)
  $("road").insertAdjacentHTML("beforeend", `<path d="M0 ${230 + y}h740"/>`);
fetch("/health")
  .then((r) => r.json())
  .then((r) => ($("status").textContent = "● LOCAL / " + r.model))
  .catch(() => ($("status").textContent = "Offline"));
let items = [],
  answers = [],
  generation = 0,
  report = null;
$("exit").onclick = () => $("viewer").close();
async function progress() {
  const r = await fetch("/progress");
  const d = await r.json();
  if (!d.distinct) return;
  $("research").hidden = false;
  $("total").textContent =
    d.distinct.toLocaleString("en") + " distinct candidate files";
  $("progress").value = d.distinct;
  $("screened").textContent = d.screened
    ? d.screened.toLocaleString("en") +
      " candidates after screening · " +
      d.setAside +
      " files set aside"
    : "";
  $("sources").textContent =
    "Decoded files before deduplication: VehiDE " +
    (d.vehide || 0) +
    " · Minor Dent " +
    (d.dent || 0) +
    " · Open Images " +
    (d.open || 0) +
    " / Last audit: " +
    d.updated;
}
progress();
setInterval(progress, 90000);
const options = [
  "Unknown",
  "Front",
  "Rear",
  "Left",
  "Right",
  "Engine",
  "Close-up",
];
const checks = [
  "Flat or shredded tire",
  "Wheel pushed out of place",
  "Crushed roof or frame",
  "Glass blocks the driver’s view",
  "Possible leak, hidden impact or other concern",
  "Unclear or missing views / 50–50 case",
  "Only small surface marks visible",
  "No damage visible in the supplied views",
  "Body suddenly dropped or tire touches the wheel arch",
  "Loose part dragging or touching the ground",
  "Side mirror missing or damaged",
  "Bumper cover missing or loose",
];
const flags = checks.map((label, i) => {
  const el = make("label", ""),
    c = document.createElement("input");
  c.type = "checkbox";
  c.onchange = () => {
    if (i === 6 || i === 7) {
      flags[13 - i].checked = false;
      if (flags.some((h, k) => (k < 4 || k >= 8) && h.checked))
        c.checked = false;
    }
    if ((i < 4 || i >= 8) && c.checked) {
      flags[6].checked = false;
      flags[7].checked = false;
    }
    decide();
  };
  el.append(c, label);
  $("checks").append(el);
  return c;
});
function invalidate(keepNotes = false) {
  $("reroute").hidden = true;
  $("wait").querySelector("h3").textContent = "Waiting for photos";
  $("wait").querySelector("p").textContent =
    "Photos stay on this computer. Select the matching view and analyse.";
  generation++;
  report = null;
  answers = [];
  if (!keepNotes) flags.forEach((c) => (c.checked = false));
  $("review").hidden = true;
  $("wait").hidden = false;
  $("msg").textContent = "";
  $("run").disabled = !items.length;
  $("run").textContent = "Analyse photos →";
  window.speechSynthesis?.cancel();
}
function draw() {
  invalidate();
  $("more").hidden = true;
  $("append").checked = false;
  $("count").textContent = items.length + " / 8";
  $("thumbs").replaceChildren();
  items.forEach((item, i) => {
    const el = make("div", ""),
      img = new Image(),
      sel = make("select", ""),
      del = make("button", "×");
    img.src = item.url;
    img.tabIndex = 0;
    img.onclick = () => {
      $("full").src = item.url;
      $("viewer").showModal();
    };
    img.onkeydown = (e) => {
      if (e.key === "Enter") img.click();
    };
    img.alt = "Photo " + (i + 1);
    del.ariaLabel = "Remove photo " + (i + 1);
    sel.ariaLabel = "Photo " + (i + 1) + " angle";
    options.forEach((x) => sel.add(new Option(x, x)));
    sel.value = item.angle;
    sel.onchange = () => {
      const wasEngine = item.angle === "Engine";
      item.angle = sel.value;
      if (item.angle === "Engine" && $("mode").value === "cabin")
        changeMode("exterior");
      else if (wasEngine || item.angle === "Engine") invalidate(true);
      else decide();
    };
    del.onclick = () => {
      URL.revokeObjectURL(item.url);
      items.splice(i, 1);
      draw();
    };
    el.append(img, del, sel);
    $("thumbs").append(el);
  });
}
function add(files) {
  const errors = [];
  if (!files.length) return;
  if (
    (report || !$("more").hidden) &&
    !$("append").checked &&
    Array.from(files).some(
      (f) =>
        ["image/jpeg", "image/png", "image/webp"].includes(f.type) &&
        f.size <= 10485760,
    )
  )
    reset();
  for (const f of files) {
    if (items.length === 8) {
      errors.push("Maximum 8 photos.");
      break;
    }
    if (
      !["image/jpeg", "image/png", "image/webp"].includes(f.type) ||
      f.size > 10485760
    ) {
      errors.push("Use JPEG, WebP or PNG up to 10 MB.");
      continue;
    }
    items.push({ f, url: URL.createObjectURL(f), angle: "Unknown" });
  }
  draw();
  $("msg").textContent = errors.join(" ");
}
$("file").onchange = (e) => {
  add(e.target.files);
  e.target.value = "";
};
$("drop").ondragover = (e) => {
  e.preventDefault();
  $("drop").classList.add("active");
};
$("drop").ondragleave = () => $("drop").classList.remove("active");
$("drop").ondrop = (e) => {
  e.preventDefault();
  $("drop").classList.remove("active");
  add(e.dataTransfer.files);
};
function reset() {
  items.forEach((i) => URL.revokeObjectURL(i.url));
  items = [];
  $("roof").selectedIndex = 0;
  draw();
}
function changeMode(mode) {
  $("mode").value = mode;
  $("roof").hidden = mode === "cabin";
  $("modeNote").textContent =
    mode === "cabin"
      ? "Experimental CLIP matching only. Use one clear photo of a seat, dashboard or trim. No mechanical checks."
      : "Choose Engine under an under-hood photo, or let the scanner recognise it.";
  invalidate();
}
$("mode").onchange = () => changeMode($("mode").value);
$("inside").onclick = () => changeMode("cabin");
$("outside").onclick = () => changeMode("exterior");
$("reset").onclick = reset;
$("roof").onchange = () => decide();
$("about").onclick = () => document.querySelector("dialog").showModal();
$("close").onclick = () => document.querySelector("dialog").close();
async function run() {
  invalidate(true);
  $("wait").querySelector("h3").textContent = "Checking the photo type…";
  const g = generation;
  const results = [];
  $("run").disabled = true;
  $("wait").querySelector("p").textContent =
    "Each view is checked before the damage models run.";
  try {
    for (const item of items) {
      $("run").textContent =
        `Checking view ${results.length + 1} of ${items.length}…`;
      const scan =
        $("mode").value === "exterior" && item.angle === "Engine"
          ? "engine"
          : $("mode").value;
      const r = await fetch("/analyse?mode=" + scan, {
        method: "POST",
        headers: { "X-Nightshift": "local" },
        body: item.f,
      });
      if (!r.ok)
        throw Error(
          "Cannot read this image. Check format, size and resolution (max 24 MP).",
        );
      const payload = await r.json();
      if (payload.version !== "4.0")
        throw Error(
          "Restart Nightshift and reload this page. The app and server versions differ.",
        );
      results.push(payload);
      if (g !== generation) return;
    }
    if (wrongMode(results)) {
      $("more").hidden = false;
      return;
    }
    answers = results;
    $("more").hidden = false;
    $("matches").replaceChildren();
    answers.forEach((a, i) => {
      const card = make("section", "");
      const r = detailFinding(a);
      card.append(
        make(
          "small",
          `PHOTO ${i + 1} · ${r.status === "retry" ? "UNCLEAR" : r.status.toUpperCase()}`,
        ),
        make(
          "h3",
          r.labels.length
            ? r.labels.join(" · ")
            : r.status === "retry"
              ? "Another look needed"
              : a.view === "engine"
                ? "No clear crushing or fire damage"
                : "No clear damage detected",
        ),
        make(
          "p",
          a.view === "engine"
            ? "Engine bay · experimental visual check"
            : a.cues?.displaced
              ? "Rear bumper · regional damage check"
              : "Closest scene match: " + a.match + " (not a diagnosis)",
        ),
        illustrated(items[i], a),
      );
      if (a.cues?.arch) {
        markArch(card, a.cues.arch);
        if (!r.labels.length) {
          card.querySelector("small").textContent =
            "PHOTO " + (i + 1) + " · CLEARANCE CUE";
          card.querySelector("h3").textContent = "Tight wheel-arch gap";
        }
      }
      if (a.cues?.displaced) {
        const area = card.querySelector(".visual");
        for (const d of a.cues.displaced) {
          const [x, y, right, bottom] = d.window;
          const box = make("span", "Bumper area");
          box.className = "zone";
          Object.assign(box.style, {
            left: x * 100 + "%",
            top: y * 100 + "%",
            width: (right - x) * 100 + "%",
            height: (bottom - y) * 100 + "%",
            border: "2px dashed #ffb85e",
            background: "transparent",
            color: "#fff",
            textShadow: "1px 1px 3px black",
            fontSize: "12px",
          });
          area.append(box);
        }
      } else if (a.cues?.rear)
        card.append(
          make(
            "p",
            "Possible missing rear bumper cover · inferred from the scene and a missing-part tag, not a verified part location.",
          ),
        );
      card.append(
        make(
          "small",
          "V" +
            a.version +
            " / " +
            a.view.toUpperCase() +
            " / " +
            a.id.slice(0, 10),
        ),
      );
      r.labels.forEach((n) => {
        if (advice[n] && (r.serious || answers.length > 1))
          card.append(make("p", advice[n]));
      });
      r.notes.forEach((t) => card.append(make("p", t)));
      $("matches").append(card);
    });
    $("wait").hidden = true;
    $("review").hidden = false;
    decide();
    if (innerWidth < 851) $("output").scrollIntoView();
  } catch (e) {
    if (g === generation) {
      $("msg").textContent = e.message;
      $("wait").querySelector("h3").textContent = "Could not finish this check";
    }
  } finally {
    if (g === generation) {
      $("run").disabled = false;
      $("run").textContent = "Analyse again →";
    }
  }
}
$("run").onclick = run;
function decide() {
  if (!answers.length) return;
  window.speechSynthesis?.cancel();
  const {
    category,
    reason,
    next,
    color,
    rows,
    movement,
    context,
    uniquePhotos,
  } = assessment(
    answers,
    flags.map((f) => f.checked),
    checks,
  );
  report = {
    created: new Date().toISOString(),
    model: answers[0].cabin
      ? "CLIP cabin prompts"
      : [
          ...new Set(
            answers.map((a) =>
              a.view === "engine"
                ? "Engine bay visual check"
                : a.detector
                  ? "CLIP + YOLO11 + regional checks"
                  : "CLIP + regional checks",
            ),
          ),
        ].join(" / "),
    findings: rows,
    movement,
    context,
    uniquePhotos,
    version: answers[0].version,
    category,
    reason,
    next,
    scope:
      "Human-assisted visual research only. No mechanical safety verification.",
    roof:
      answers[0].cabin || answers.every((a) => a.view === "engine")
        ? null
        : $("roof").value,
    observations: checks.filter((_, i) => flags[i].checked),
    views: answers.map((a, i) => ({ ...a, angle: items[i].angle })),
  };
  showMovement(report);
  $("result").style.color = color;
  $("result").replaceChildren(
    make(
      "small",
      answers[0].cabin
        ? "INTERIOR · EXPERIMENTAL MATCH"
        : "VISIBLE DAMAGE DETECTED?",
    ),
    make("h3", category),
    make("p", reason),
    make("p", next),
    make("p", "Photos only · not a roadworthiness check."),
  );
  if ($("roof").selectedIndex === 2 && report.roof)
    $("result").append(
      make(
        "p",
        "An open convertible roof alone is not damage. Check for bent metal and glass damage.",
      ),
    );
}
$("print").onclick = () => window.print();
$("save").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
  );
  a.download = "nightshift-case.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
};
$("speak").onclick = () => {
  const voice = window.speechSynthesis
    ?.getVoices()
    .find((v) => v.localService && v.lang.startsWith("en"));
  if (!voice) {
    $("speak").textContent = "No local English voice";
    return;
  }
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(
    [
      report.category,
      report.reason,
      report.next,
      ...report.context,
      report.views[0].cabin ? "" : report.movement,
      "This is a photo check only.",
    ].join(". "),
  );
  u.voice = voice;
  speechSynthesis.speak(u);
};
for (const [key, name] of Object.entries({
  m4_roof_down: "BMW M4 · open roof",
  suv_roof_crush: "CR-V · crushed roof",
  flat_tire: "Flat tire",
  front_damage: "Front impact",
})) {
  const b = make("button", name),
    im = new Image();
  im.src = "/example/" + key + ".jpg";
  im.alt = "";
  b.prepend(im);
  b.onclick = async () => {
    reset();
    changeMode("exterior");
    const g = generation;
    const r = await fetch(im.src);
    const blob = await r.blob();
    if (g !== generation) return;
    add([blob]);
    if (key === "m4_roof_down") $("roof").selectedIndex = 2;
    $("scan").scrollIntoView();
    await run();
  };
  $("cards").append(b);
}
