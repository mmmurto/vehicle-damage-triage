// Preserve the v2 damage question; separate visual context from possible movement and road use.
function detailFinding(a) {
  if (a.view === "engine") {
    const hazard = a.cues?.underhood;
    const front = a.cues?.exposed_front;
    const labels = [
      hazard,
      front ? "possible missing or displaced front bumper cover" : null,
    ].filter(Boolean);
    return {
      status: labels.length ? "yes" : a.warnings.length ? "retry" : "no",
      labels,
      serious: !!hazard,
      quality: a.warnings,
      notes: front
        ? [
            "The frame also shows a possible exposed front end. Check the bumper mounts, cooling components and wiring before driving.",
          ]
        : [
            ...a.warnings,
            "Engine bay only: hoses, wiring and covers are expected. This check looks for severe crushing or fire damage, not leaks, missing parts or internal faults.",
          ],
    };
  }
  const r = finding(a);
  if (!a.cues?.rear) return r;
  const areas = a.cues.displaced;
  r.status = "yes";
  r.labels = r.labels.filter((x) => x !== "missing part");
  r.labels.unshift(
    areas
      ? "possible displaced rear bumper cover"
      : "possible missing rear bumper cover",
  );
  if (areas?.some((d) => d.scuff) && !r.labels.includes("scratch"))
    r.labels.push("possible bumper scuff");
  if (areas)
    r.notes.unshift(
      "Check the gap below the taillight and beside the wheel arch. The highlighted area is a search region, not the exact damage boundary.",
    );
  return r;
}
function assessment(views, yes, checks) {
  const unique = [...new Map(views.map((a) => [a.id, a])).values()];
  const base = verdict(unique, yes, checks, detailFinding);
  const engineOnly = unique.every((a) => a.view === "engine");
  if (engineOnly && base.category.startsWith("No clear")) {
    base.category = "Engine bay · no clear severe damage detected";
    base.reason =
      "No strong sign of severe crushing or fire damage in this view.";
    if (!yes.slice(0, 6).some(Boolean))
      base.next =
        "A photo cannot confirm engine condition, fluid levels or whether the vehicle starts.";
  }
  if (
    !engineOnly &&
    unique.some((a) => a.view === "engine" && !a.cues?.exposed_front)
  )
    base.reason += " Engine views cover only severe crushing or fire damage.";
  const arch = unique.some((a) => a.cues?.arch),
    rear = unique.some((a) => a.cues?.rear);
  const hazard =
    yes.slice(0, 4).some(Boolean) ||
    base.rows.some((r) => r.serious) ||
    yes[8] ||
    yes[9];
  let movement =
    "Not established. A photo cannot test steering, power, brakes or wheel rotation.";
  let action = base.next;
  const context = [];
  if (unique.length < views.length)
    base.reason += " Repeated photo detected and counted once.";
  if (arch)
    context.push(
      "The tire appears close to the wheel arch. Low ride height can reflect a suspension problem, an adjustable setting, load or camera angle.",
    );
  if (unique.some((a) => a.cues?.displaced))
    context.push(
      "The rear bumper cover may have pulled away from its mounts. Check for loose edges below the taillight, rubbing and exposed clips.",
    );
  else if (rear)
    context.push(
      "The rear bumper cover may be missing or detached. Check the exposed mounts, wiring, lights and clearance around the wheel.",
    );
  if (yes[10])
    context.push(
      "You reported a missing or damaged mirror. Check visibility and local requirements before road use.",
    );
  if (yes[11] && !rear)
    context.push(
      "You reported a missing or loose bumper cover. Check its mounts and exposed parts.",
    );
  if (!views[0].cabin && (rear || yes[10] || yes[11])) {
    movement =
      "Movement may be possible. A missing cover or mirror alone does not normally prevent rolling. This photo cannot confirm that the wheels turn freely or that the car runs.";
    action =
      "Before road use, have exposed or loose parts, lights, visibility and wheel clearance checked. Do not drive if anything drags, rubs or could detach.";
  }
  if (unique.some((a) => a.cues?.exposed_front)) {
    action =
      "Have the exposed front end, cooling system and loose components checked before driving. Do not drive with dragging parts or a leak.";
    context.push(
      "An open hood can show both engine components and exterior damage. A missing cover does not establish engine failure.",
    );
  }
  if (arch) {
    movement =
      "Wheel clearance is uncertain. A tire can rub when steering or when the suspension compresses.";
    action =
      "Compare both sides while parked on level ground. If one corner has dropped, the body touches the ground or a tire rubs, do not drive. Arrange professional recovery.";
    if (base.category.startsWith("No clear")) {
      base.category = "Possible low ride height";
      base.reason =
        "A narrow wheel-arch gap was flagged. Suspension failure is not confirmed.";
      base.color = "#ffbe73";
    }
  }
  if (yes.slice(8).some(Boolean) || yes.slice(0, 4).some(Boolean)) {
    if (
      base.category.startsWith("Engine bay") ||
      base.category.startsWith("No clear") ||
      base.category.startsWith("Unclear")
    ) {
      base.category = "Issue reported by you";
      base.reason =
        "Your observation takes priority. The image alone did not confirm the issue.";
      base.color = "#ffbe73";
    }
  }
  if (hazard) {
    movement =
      "Do not attempt to move the vehicle under its own power. A potential obstruction or serious hazard takes priority.";
    action =
      yes[8] || yes[9]
        ? "Do not drive. You reported a sudden drop, contact or dragging. Arrange recovery and a suspension or underbody check."
        : base.next;
    base.color = "#ff8197";
  } else if (yes[4] || yes[5]) action = base.next;
  return {
    ...base,
    next: action,
    movement,
    context,
    uniquePhotos: unique.length,
  };
}
function showMovement(report) {
  const panel = $("movement");
  panel.replaceChildren();
  if (report.views[0].cabin) return;
  panel.append(
    make("small", "MOVEMENT / NOT A ROAD TEST"),
    make("p", report.movement),
  );
  for (const line of report.context) panel.append(make("p", line));
}
function markArch(card, arch) {
  const mark = make("span", "");
  mark.className = "arch";
  mark.title = "Apparent arch gap · not to scale";
  Object.assign(mark.style, {
    left: (arch.x - arch.width / 2) * 100 + "%",
    top: arch.y * 100 - 4.5 + "%",
    width: arch.width * 100 + "%",
  });
  card.querySelector(".visual").append(mark);
  card.append(
    make(
      "p",
      "Orange ring: check this wheel-arch gap. Shadow and perspective can mislead this experimental check.",
    ),
  );
}
function wrongMode(results) {
  const blocked = results
    .map((a, i) => (a.blocked ? { i, view: a.view } : null))
    .filter(Boolean);
  if (!blocked.length) return false;
  const label = (v) =>
    v === "cabin" ? "Interior" : v === "engine" ? "Engine" : "Exterior";
  const message = blocked
    .map(({ i, view }) =>
      view === "unknown"
        ? `Photo ${i + 1}: no clear vehicle view. Try a well-lit car photo.`
        : `Photo ${i + 1}: this looks like an ${label(view).toLowerCase()} view. Use ${label(view)} scan.`,
    )
    .join(" ");
  $("msg").textContent = message;
  const target = blocked[0].view;
  if (
    target !== "unknown" &&
    blocked.length === results.length &&
    blocked.every((x) => x.view === target)
  ) {
    $("reroute").hidden = false;
    $("reroute").textContent = "Switch to " + label(target) + " and analyse →";
    $("reroute").onclick = () => {
      for (const item of items)
        item.angle = target === "engine" ? "Engine" : "Unknown";
      draw();
      changeMode(target === "engine" ? "exterior" : target);
      run();
    };
  } else
    $("msg").textContent +=
      " Remove the mismatched view before checking this case.";
  $("wait").hidden = false;
  $("wait").querySelector("h3").textContent = "Check photo type";
  $("wait").querySelector("p").textContent = message;
  return true;
}
