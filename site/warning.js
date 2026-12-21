"use strict";

// Original instrument glyphs on a 64 × 48 grid. Only static paths enter the SVG.
const ring =
  "M13 8Q1 24 13 40M51 8Q63 24 51 40M49 24a17 17 0 1 1-34 0 17 17 0 1 1 34 0";
const lamp = "M29 10Q61 5 61 24T29 38Q23 24 29 10Z";
const icons = {
  "Oil pressure": [
    "red",
    "oil can drip lubricant",
    "M5 16h10l8 5h14v5l18-9 4 4-21 15H19L5 20ZM23 14h12m-6 0v7M57 29q-7 10 0 10t0-10Z",
  ],
  Coolant: [
    "red",
    "temperature water thermometer overheating waves",
    "M22 28a8 8 0 1 0 12 0V7a6 6 0 0 0-12 0ZM35 9h9m-9 7h6m-6 7h9M4 39q7-5 14 0t14 0 14 0 14 0M28 16v16",
  ],
  Brakes: [
    "red",
    "exclamation circle parking handbrake fluid",
    ring + "M32 14v13m0 6v1",
  ],
  Charging: [
    "red",
    "battery alternator plus minus electrical",
    "M7 13h50v26H7ZM15 13V8h8v5m18 0V8h8v5M14 25h10m16 0h10m-5-5v10",
  ],
  "Check engine": [
    "amber",
    "motor emissions malfunction MIL",
    "M12 17h7l6-6h15l5 6h6v6l8-4v18l-8-4v5H29l-6-6H12ZM5 18v14m0-7h7M26 5h14m-7 0v6",
  ],
  "Tyre pressure": [
    "amber",
    "tpms tire flat horseshoe exclamation",
    "M16 6Q1 25 14 39H50Q63 25 48 6M15 39v3m8-3v3m9-3v3m9-3v3m8-3v3M32 11v13m0 6v1",
  ],
  ABS: [
    "amber",
    "anti lock brakes circle",
    ring +
      "M20 28l3-9 3 9m-5-3h4m5 3v-9h3q5 2 0 4.5 5 2.5 0 4.5h-3m14-9h-3q-5 3 0 4.5t0 4.5h-3",
    1.8,
  ],
  Airbag: [
    "red",
    "SRS restraint person ball seat",
    "M20 10a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 20l8 14h18l6 9M6 23l9 17h18M56 15a11 11 0 1 1-22 0 11 11 0 1 1 22 0",
  ],
  Stability: [
    "amber",
    "traction skid slippery ESC ESP car",
    "M13 24V14l6-2 4-8h18l4 8 6 2v10ZM19 12h26M19 18h4m18 0h4M20 29q-15 4 0 8t0 8M44 29q-15 4 0 8t0 8",
  ],
  "Low fuel": [
    "amber",
    "gas petrol pump",
    "M8 41h32M13 41V6h22v35M19 12h10v10H19ZM35 25q9-2 9 6t9 0V15L44 6m2 3v7h7",
  ],
  "High beam": [
    "blue",
    "headlights full beam main lights",
    lamp + "M4 10h15M4 17h15M4 24h15M4 31h15M4 38h15",
  ],
  "Low beam": [
    "green",
    "dipped headlights lights",
    lamp + "M4 16l15-6M4 24l15-6M4 32l15-6M4 40l15-6",
  ],
};

const stop = "Stop safely",
  check = "Check now",
  service = "Service soon",
  info = "Indicator";
const levels = {
  [stop]: "stop",
  [check]: "check",
  [service]: "service",
  [info]: "info",
};
const entries = [];
function add(name, level, meaning, steps, state = "Steady") {
  entries.push({ name, level, meaning, steps, state });
}
add(
  "Oil pressure",
  stop,
  "The engine may have too little oil pressure. This is not an oil change reminder.",
  [
    "Pull over safely and switch off the engine immediately once stopped.",
    "Do not restart to test it. A normal oil level does not rule out low pressure.",
    "Call roadside assistance for recovery. Follow the manual for any oil level check.",
  ],
);
add("Coolant", stop, "A red thermometer can mean the engine is overheating.", [
  "Pull over safely, switch off and keep everyone away from steam.",
  "Do not open the bonnet while steam is escaping. Never remove a hot coolant cap.",
  "Let the system cool and call for assistance. Do not resume driving just because the light goes out.",
]);
add(
  "Brakes",
  stop,
  "This can mean the parking brake is applied or the braking system needs attention.",
  [
    "Slow smoothly and stop out of traffic. If braking is impaired, seek emergency help.",
    "While securely parked, check the parking brake indication against the manual.",
    "If the light remains with the parking brake released, the pedal feels unusual or ABS is also lit, do not drive. Arrange recovery.",
  ],
);
add(
  "Charging",
  stop,
  "With the vehicle running, electrical power may be lost without warning.",
  [
    "Move to a safe place promptly. Steering assistance may change.",
    "Turn off nonessential accessories, but keep safety lights and visibility aids on as needed.",
    "Once parked, power down and call for help. Do not disconnect the battery or touch high-voltage parts.",
  ],
);
add(
  "Check engine",
  service,
  "A steady light can flag an engine or emissions fault. The symbol alone cannot identify the part.",
  [
    "Stop safely and read any messages. If the car shakes, loses power, overheats or the light flashes, switch off and call for help.",
    "If the manual allows continued driving and operation is normal, avoid heavy loads and hard acceleration.",
    "Book a prompt inspection. Keep fault messages for the technician.",
  ],
);
add(
  "Check engine",
  stop,
  "A flashing engine light may indicate a severe misfire that can damage the exhaust system.",
  [
    "Ease off the accelerator and pull over safely, away from dry grass or other flammable material.",
    "Switch off once stopped. Do not rev the engine to check whether the light clears.",
    "Call roadside assistance before continuing.",
  ],
  "Flashing",
);
add(
  "Tyre pressure",
  check,
  "One or more tyres may be significantly underinflated.",
  [
    "Ease off gradually, avoid abrupt steering and stop somewhere safe.",
    "If a tyre looks flat, is damaged or the vehicle pulls or vibrates, do not drive on it. Call for help.",
    "Check all cold pressures against the vehicle placard, not the tyre sidewall. Follow the manual before resetting the monitor.",
  ],
);
add(
  "Tyre pressure",
  check,
  "Flashing followed by a steady light can mean the pressure monitor is unavailable.",
  [
    "Stop safely. Do not assume the tyres are properly inflated.",
    "Inspect for damage and verify cold pressures with a gauge against the vehicle placard. Seek assistance if unsure.",
    "Arrange a monitor inspection; a pressure loss may not trigger another alert.",
  ],
  "Flashing",
);
add(
  "ABS",
  service,
  "Anti-lock assistance may be unavailable, even if normal braking seems unchanged.",
  [
    "Stop safely and look for a red brake warning. If present or braking feels abnormal, do not drive; call for recovery.",
    "If the manual permits travel, increase following distance and allow extra stopping space.",
    "Have the brake system checked promptly.",
  ],
);
add(
  "Airbag",
  service,
  "Airbags or belt tensioners may not protect occupants as designed.",
  [
    "Park safely. Distinguish this from the passenger airbag OFF indicator using the manual.",
    "Keep belts fastened during travel. Do not probe wiring, connectors or airbag covers.",
    "Contact a qualified repairer promptly for advice before further travel.",
  ],
);
add(
  "Stability",
  check,
  "A steady skidding-car light may indicate disabled or unavailable stability assistance.",
  [
    "Reduce speed smoothly and stop safely to check for OFF or fault messages.",
    "Follow the manual to restore normal settings if intentionally switched off.",
    "If it stays on, avoid slippery routes and arrange service. If handling is abnormal, request recovery.",
  ],
);
add(
  "Stability",
  check,
  "A brief flash can mean traction or stability control is intervening.",
  [
    "Ease off the accelerator smoothly and avoid sudden steering or braking.",
    "Increase the gap ahead. Stop safely if conditions are too slippery.",
    "If flashing persists on dry roads or handling feels wrong, stop and seek assistance.",
  ],
  "Flashing",
);
add(
  "Low fuel",
  check,
  "Remaining range may be limited. The reserve varies by model and conditions.",
  [
    "Plan a safe fuel stop promptly. Do not rely on a fixed reserve distance.",
    "Switch off before refuelling and verify the correct fuel type on the filler flap.",
    "If power fades, pull over safely and call for assistance rather than walking along a busy road.",
  ],
);
add(
  "High beam",
  info,
  "Blue parallel rays usually mean the main beams are on.",
  [
    "Dip the lights for approaching traffic and when following another vehicle.",
    "Use dipped lights in fog. Check the manual for automatic beam controls.",
  ],
);
add(
  "Low beam",
  info,
  "Green slanted rays usually indicate dipped headlights.",
  [
    "While parked, verify the lamp switch position in the manual.",
    "Check that front and rear lamps actually work before night driving. Daytime running lights may not illuminate the rear.",
  ],
);

const byId = (id) => document.getElementById(id);
const filters = byId("filters"),
  lights = byId("lights"),
  detail = byId("detail");
const advice = byId("advice"),
  voice = byId("voice"),
  feedback = byId("feedback");
const synth = window.speechSynthesis;
let selected, localVoice, reading;

function refreshVoice() {
  localVoice = synth
    ?.getVoices()
    .find((v) => v.localService && /^en(-|_|$)/i.test(v.lang));
  voice.disabled = !localVoice || !window.SpeechSynthesisUtterance;
  feedback.textContent = voice.disabled
    ? "No local English voice available."
    : "On-device English voice";
}
function silence() {
  if (!reading) return;
  reading = null;
  synth.cancel();
  voice.textContent = "Read aloud";
}
voice.onclick = () => {
  if (reading) return silence();
  if (!localVoice || !selected) return;
  const speech = new SpeechSynthesisUtterance(
    advice.innerText + ". Follow your vehicle display and owner’s manual.",
  );
  speech.voice = localVoice;
  speech.lang = localVoice.lang;
  speech.onend = speech.onerror = (event) => {
    if (reading !== speech) return;
    reading = null;
    voice.textContent = "Read aloud";
    if (event.type === "error")
      feedback.textContent = "Local playback failed. Read the steps above.";
  };
  reading = speech;
  voice.textContent = "Stop reading";
  synth.speak(speech);
};
synth?.addEventListener("voiceschanged", refreshVoice);
window.addEventListener("pagehide", silence);
refreshVoice();

function glyph(name) {
  const [colour, , path, width = 3] = icons[name];
  return `<svg class="${colour}" viewBox="0 0 64 48" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`;
}
function show(entry, clicked = false) {
  silence();
  selected = entry;
  detail.hidden = !entry;
  if (!entry) return;
  const { name, level, state, meaning, steps } = entry;
  for (const button of lights.children) {
    button.setAttribute(
      "aria-pressed",
      String(button.value === `${name}-${state}`),
    );
  }
  advice.innerHTML = `<div class="bar">${glyph(name)}<strong class="level ${levels[level]}">${level}</strong></div>
    <small>${icons[name][0].toUpperCase()} / ${state.toUpperCase()}</small>
    <h2>${name}</h2><p>${meaning}</p><ol>${steps.map((step) => `<li>${step}</li>`).join("")}</ol>
    <p>Always follow the vehicle display and owner’s manual for your model.</p>`;
  if (clicked && matchMedia("(max-width: 850px)").matches) {
    detail.focus({ preventScroll: true });
    detail.scrollIntoView({ block: "start" });
  }
}
function render() {
  const terms = byId("query").value.trim().toLowerCase().split(/\s+/);
  const matches = entries.filter(({ name, state, level, meaning }) => {
    const haystack = [name, state, level, meaning, ...icons[name].slice(0, 2)]
      .join(" ")
      .toLowerCase();
    return (
      terms.every((term) => haystack.includes(term)) &&
      (!byId("symbol").value || name === byId("symbol").value) &&
      (!byId("state").value || state === byId("state").value) &&
      (!byId("urgency").value || level === byId("urgency").value)
    );
  });
  byId("count").textContent =
    `${matches.length} / ${entries.length} LIGHT STATES`;
  lights.replaceChildren();
  for (const entry of matches) {
    const button = document.createElement("button");
    button.value = `${entry.name}-${entry.state}`;
    button.innerHTML = `${glyph(entry.name)}${entry.name}<span>${entry.state}</span>`;
    button.setAttribute(
      "aria-label",
      `${entry.name}, ${entry.state}, ${entry.level}`,
    );
    button.setAttribute("aria-controls", "detail");
    button.onclick = () => show(entry, true);
    lights.append(button);
  }
  if (!matches.length)
    lights.textContent = "No matches. Reset filters or check the manual.";
  show(matches.includes(selected) ? selected : matches[0]);
}
for (const name of Object.keys(icons).sort())
  byId("symbol").add(new Option(name, name));
filters.oninput = render;
filters.onsubmit = (event) => event.preventDefault();
filters.onreset = () => {
  selected = null;
  setTimeout(render, 0);
};
render();
