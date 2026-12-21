const $ = (id) => document.getElementById(id),
  batch = [];
let urls = [],
  caseId = "",
  version = 0,
  dirty = false;
async function hash(bytes) {
  return Array.from(
    new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
    (x) => x.toString(16).padStart(2, "0"),
  ).join("");
}
function clear() {
  version++;
  urls.forEach((u) => URL.revokeObjectURL(u));
  urls = [];
  caseId = "";
  $("photos").replaceChildren();
  $("note").textContent = "";
  $("error").textContent = "";
  $("add").disabled = true;
  const code = $("reviewer").value;
  $("entry").reset();
  $("reviewer").value = code;
}
$("dismiss").onclick = () => $("view").close();
$("images").onchange = async () => {
  const files = [...$("images").files];
  clear();
  const current = version;
  if (!files.length || files.length > 8) {
    $("note").textContent = "Choose 1–8 photos";
    return;
  }
  const ids = [];
  try {
    for (const file of files) {
      if (
        file.size > 10485760 ||
        !["image/jpeg", "image/png", "image/webp"].includes(file.type)
      )
        throw Error("Choose JPEG, PNG or WebP under 10 MB");
      const img = new Image();
      img.alt = `View ${ids.length + 1}`;
      img.src = URL.createObjectURL(file);
      urls.push(img.src);
      await img.decode();
      if (current !== version) return;
      const id = await hash(await file.arrayBuffer());
      if (current !== version) return;
      if (ids.includes(id)) throw Error("Remove repeated images");
      ids.push(id);
      img.tabIndex = 0;
      img.onclick = () => {
        $("full").src = img.src;
        $("view").showModal();
      };
      img.onkeydown = (e) => {
        if (e.key === "Enter") img.click();
      };
      $("photos").append(img);
    }
    const id = await hash(new TextEncoder().encode(ids.sort().join(":")));
    if (current !== version) return;
    if (batch.some((r) => r.caseId === id))
      throw Error("This case is already recorded");
    caseId = id;
    $("add").disabled = false;
  } catch (e) {
    if (current === version) {
      clear();
      $("note").textContent = e.message;
    }
  }
};
$("entry").onsubmit = (e) => {
  e.preventDefault();
  if (!caseId) return;
  const record = {
    caseId,
    photoCount: urls.length,
    protocol: "nightshift-independent-1",
  };
  for (const key of [
    "reviewer",
    "views",
    "design",
    "evidence",
    "action",
    "reason",
  ])
    record[key] = $(key).value.trim();
  if (!record.reason || !record.evidence) {
    $("error").textContent = "Add visible evidence and a reason.";
    return;
  }
  if (
    record.action === "Low visible concern" &&
    (record.views !== "Adequate" || urls.length < 4)
  ) {
    $("error").textContent =
      "Low concern requires at least four adequate views.";
    return;
  }
  if ((record.action === "Exclude") !== (record.views === "Out of scope")) {
    $("error").textContent = "Use Exclude together with Out of scope.";
    return;
  }
  batch.push(record);
  dirty = true;
  $("reviewer").readOnly = true;
  $("count").textContent = batch.length + " case(s) in memory";
  $("export").disabled = false;
  $("images").value = "";
  clear();
  $("note").textContent = "Recorded. Choose the next case or download labels.";
  window.scrollTo(0, 0);
};
$("export").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(batch, null, 2)], { type: "application/json" }),
  );
  a.download = "private-review-" + batch[0].reviewer + ".json";
  a.click();
  dirty = false;
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
};
window.onbeforeunload = (e) => {
  if (dirty) {
    e.preventDefault();
    e.returnValue = true;
  }
};
