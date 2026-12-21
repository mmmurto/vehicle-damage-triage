// Visible findings are not evidence that an entire vehicle is roadworthy.
const advice = {
  "flat tire":
    "Do not drive on a deflated tire. Arrange roadside help. Check the sidewall and rim before reuse.",
  "shattered glass":
    "Keep clear of loose glass. Check the driver’s sight line. Do not drive if visibility or glass retention is affected.",
  "broken lamp":
    "Check for sharp edges and whether the light works. Do not rely on a damaged lamp in traffic.",
  crack:
    "Check both ends of the line and whether the part is loose. A crack near a wheel, support or glass edge needs a professional check.",
  dent: "Look along the panel in side light. Check door gaps, loose edges and clearance around the tire.",
  scratch:
    "Check the paint in daylight. If bare metal is showing, ask a body shop about corrosion protection. A photo cannot establish depth.",
  "possible major impact":
    "Do not drive until professionally assessed. Look for body distortion, wheel displacement or loose parts from a safe distance.",
  "missing part":
    "Find which part is missing. Check for exposed wiring, loose panels or sharp edges.",
  puncture:
    "Look for an opening in the panel. This panel label does not identify a flat tire.",
  tear: "Check for loose material and sharp edges. Keep clear of unstable parts.",
  "torn upholstery":
    "Compare with the original seam. For a tear near a seat airbag, have a specialist check it before using the seat.",
  "interior scuff":
    "Check the trim under diffuse daylight. Do not sand or apply solvents near an airbag cover.",
  "broken trim":
    "Check for sharp edges or material that could obstruct a pedal or control.",
};
function finding(a) {
  const boxes = a.boxes || [],
    known = a.extra?.labels || [],
    strong = boxes.filter((b) => b.score >= 0.6),
    weak = boxes.filter((b) => b.score < 0.6),
    labels = new Set(strong.map((b) => b.label));
  const quality = a.warnings.filter((w) =>
    [
      "Low resolution",
      "Exposure needs review",
      "Low contrast",
      "Vehicle not established",
    ].includes(w),
  );
  const cabin = a.cabin;
  if (
    a.match === "Other or unclear scene" ||
    quality.includes("Low contrast") ||
    Math.min(...(a.size || [999])) < 128
  )
    return {
      status: "retry",
      labels: [],
      serious: false,
      quality,
      notes: ["Please use a clear, well-lit car photo. " + quality.join(" · ")],
    };
  const damageScene = [
    "Heavy impact damage",
    "Crushed roof or broken windshield",
    "Side or bumper damage",
  ].includes(a.match);
  // A text match alone confused panel close-ups with tires. Require a localized tire flag.
  const wheelCue = !cabin && a.match === "Flat or torn tire";
  if (
    !cabin &&
    ["Heavy impact damage", "Crushed roof or broken windshield"].includes(
      a.match,
    ) &&
    !labels.size
  )
    labels.add("possible major impact");
  if (cabin && Object.hasOwn(advice, a.match)) labels.add(a.match);
  if (!cabin)
    for (const b of weak)
      if (
        known.includes(b.label) &&
        (damageScene ||
          (b.score >= 0.4 &&
            ![
              "Car exterior",
              "Convertible with roof down",
              "Wheel detail",
            ].includes(a.match)))
      )
        labels.add(b.label);
  if (!labels.size && (damageScene || wheelCue) && known.length)
    known.forEach((n) => labels.add(n));
  const second = known.filter((n) => !labels.has(n));
  const serious =
    [...labels].some((n) =>
      ["flat tire", "possible major impact"].includes(n),
    ) ||
    a.match === "Crushed roof or broken windshield" ||
    a.match === "Heavy impact damage";
  const open = a.match === "Convertible with roof down";
  // Damage-only tags are unreliable evidence on an ordinary whole-car scene.
  const whole = [
    "Car exterior",
    "Convertible with roof down",
    "Wheel detail",
  ].includes(a.match);
  const unclear =
    quality.includes("Exposure needs review") ||
    (!a.detector && !cabin) ||
    wheelCue ||
    damageScene ||
    (!whole && second.length > 0) ||
    (cabin && quality.length > 0);
  const status = labels.size ? "yes" : unclear ? "retry" : "no";
  const notes = [];
  if (wheelCue && !labels.has("flat tire"))
    notes.push(
      "The scene resembles a wheel close-up, but a flat tire was not confirmed. Check tire pressure before relying on it.",
    );
  if (open)
    notes.push(
      "If this is a convertible, an open roof is not damage by itself. The model cannot confirm the body style.",
    );
  if (
    a.match === "Heavy impact damage" &&
    labels.size &&
    !labels.has("possible major impact")
  )
    notes.push(
      "The scene model also suggests a possible impact. Check the wider area; the visible marks may not tell the whole story.",
    );
  if (quality.length)
    notes.push(
      quality.join(" · ") + ". Try a sharper, evenly lit photo of this area.",
    );
  if (second.length && !whole)
    notes.push(
      "Separate image classifier suggests " +
        second.join(", ") +
        ". No matching strong box; verify visually.",
    );
  if (weak.some((b) => !labels.has(b.label)))
    notes.push(
      "Weaker signals: " +
        [
          ...new Set(
            weak.filter((b) => !labels.has(b.label)).map((b) => b.label),
          ),
        ].join(", ") +
        ". These may be false alarms.",
    );
  if (!a.detector && !cabin)
    notes.push(
      "Box detector unavailable. Only scene and image-level cues were checked.",
    );
  return { status, labels: [...labels], serious, notes, quality };
}
function verdict(answers, yes, checks, classify = finding) {
  const rows = answers.map(classify),
    labels = [...new Set(rows.flatMap((r) => r.labels))];
  const danger = checks.slice(0, 4).filter((_, i) => yes[i]);
  const duplicate = new Set(answers.map((a) => a.id)).size < answers.length;
  const positives = rows.filter((r) => r.status === "yes").length,
    uncertain = rows.filter((r) => r.status === "retry").length;
  let category = positives
    ? "Yes · visible damage suspected"
    : uncertain
      ? "Unclear · try a closer view"
      : "No clear damage detected";
  let reason = positives
    ? `Flagged in ${positives} of ${rows.length} photos: ${labels.join(", ")}.`
    : uncertain
      ? "The photo or the model signals are inconclusive."
      : "No strong damage signal in the area shown.";
  let next = positives
    ? labels
        .map((n) => advice[n])
        .filter(Boolean)
        .join(" ")
    : uncertain
      ? "Retake only the area of concern in daylight, without glare."
      : "No extra angles needed for this photo check. This does not rule out hidden damage.";
  let color = positives ? "#ffbb80" : uncertain ? "#ffd17c" : "var(--mint)";
  if (positives && uncertain) reason += ` ${uncertain} other view(s) unclear.`;
  if (duplicate)
    reason += " Repeated photo detected; this is not independent evidence.";
  if (danger.length || rows.some((r) => r.serious)) {
    color = "#ff8197";
    next =
      "Do not drive. " +
      (danger.length
        ? "You reported: " + danger.join("; ") + ". "
        : "A potentially serious hazard was flagged. ") +
      "Arrange professional help before driving.";
  } else if (yes[4] || yes[5])
    next =
      "You reported uncertainty or a possible hidden issue. Get it checked before driving.";
  else if (answers.some((a) => a.match === "Heavy impact damage"))
    next += " Possible impact: get a professional check before driving.";
  if (yes[6] || yes[7])
    reason += " Your observation: " + checks[yes[6] ? 6 : 7] + ".";
  return { category, reason, next, color, rows };
}
function illustrated(item, a) {
  const fig = make("figure", ""),
    wrap = make("div", ""),
    img = new Image();
  wrap.className = "visual";
  img.src = item.url;
  img.alt = "Photo with suggested damage regions";
  wrap.append(img);
  fig.append(wrap);
  const list = make("div", "");
  list.className = "zones";
  (a.boxes || [])
    .filter((b) => b.score >= 0.6)
    .forEach((b, i) => {
      const [x, y, r, t] = b.box;
      const box = make("span", String(i + 1));
      box.className = "zone";
      Object.assign(box.style, {
        left: x * 100 + "%",
        top: y * 100 + "%",
        width: (r - x) * 100 + "%",
        height: (t - y) * 100 + "%",
      });
      wrap.append(box);
      const tag = make(
        "button",
        `${i + 1} · ${b.label} · ${b.score.toFixed(2)}`,
      );
      tag.title = "Toggle this box. Score is not a probability.";
      tag.onclick = () => {
        box.hidden = !box.hidden;
        tag.style.opacity = box.hidden ? 0.5 : 1;
      };
      list.append(tag);
    });
  if (list.childElementCount)
    fig.append(
      list,
      make(
        "p",
        "Tap a label to toggle its box. Detector scores are not safety probabilities.",
      ),
    );
  else
    fig.append(
      make(
        "p",
        a.view === "engine"
          ? a.cues?.exposed_front
            ? "Mixed engine and front view · scene-level suggestion, not a measured gap."
            : "Under-hood view · exterior damage detector skipped."
          : a.cues?.displaced
            ? "Dashed outline: area checked by the regional classifier."
            : "No strong localized box. Scene suggestions refer to the whole view.",
      ),
    );
  return fig;
}
