// License: GPL-3.0
// RFID tags: a suggestion row under each slot, and "find a spool by its tag".
// Loaded after app.js and uses its helpers. A tag never changes a label by
// itself: every write goes through the review step below.
"use strict";

const TAG_API = {
  slots: "tags/slots",
  lookup: "tags/lookup",
  link: "tags/link",
  apply: "tags/apply",
  dismiss: "tags/dismiss",
};
let tagSlots = [];

const spoolText = (s) => [`#${s.spool_id}`, s.material, s.vendor, s.name].filter(Boolean).join(" · ");
const labelText = (l) => [l.material, l.brand, l.subtype].filter(Boolean).join(" · ") || "unnamed label";
const prettyUid = (u) => u.match(/../g).join(":").toLowerCase();
const tagName = (t) => (t.uid ? prettyUid(t.uid) : t.tag || "");

// ---- slot rows --------------------------------------------------------------

function tagRowText(t) {
  switch (t.action) {
    case "verified": return "Tag matches the label";
    case "propose": return `Tag: ${spoolText(t.spool)}`;
    case "conflict": return "Tag and label disagree";
    case "unknown_tag": return "New tag";
    default: return t.candidates.length ? "Tag fits several spools" : "Tag unclear";
  }
}

function tagRow(t) {
  const row = el("div", `tag-row tag-${t.action}`);
  const text = el("span", "tag-text", tagRowText(t));
  text.title = [tagName(t), ...t.reasons].filter(Boolean).join(" — ");
  row.appendChild(text);
  if (t.action !== "verified") {
    const b = el("button", "btn btn-ghost btn-small", t.action === "unknown_tag" ? "Link…" : "Review…");
    b.type = "button";
    b.setAttribute("aria-label", `${b.textContent} tag in ${slotLabel(t.ace, t.slot)}`);
    b.addEventListener("click", () => openSlotTag(t));
    row.appendChild(b);
  }
  return row;
}

function paintTags() {
  document.querySelectorAll(".tag-row").forEach((r) => r.remove());
  tagSlots.filter((t) => t.action !== "none").forEach((t) => {
    const card = document.querySelector(`.slot[data-ace="${t.ace}"][data-slot="${t.slot}"]`);
    if (card) card.parentElement.appendChild(tagRow(t));
  });
}

async function loadTags() {
  try {
    const res = await jget(TAG_API.slots);
    tagSlots = res.slots;
    $("#tag-note").textContent = res.hub_ok === false ? "Tags not checked: FilamentHub is unreachable."
      : res.observed_ok ? "" : "Tags not checked: the printer did not answer.";
  } catch (e) {
    tagSlots = [];
    $("#tag-note").textContent = `Tags not checked: ${e.message}`;
  }
  paintTags();
}

// ---- dialog -----------------------------------------------------------------

function showTagDialog(title, ...nodes) {
  $("#tag-title").textContent = title;
  const body = $("#tag-body");
  body.innerHTML = "";
  nodes.filter(Boolean).forEach((n) => body.appendChild(n));
  $("#tag-error").textContent = "";
  if (!$("#tag-dialog").open) $("#tag-dialog").showModal();
}

function actionButton(text, cls, fn) {
  const b = el("button", `btn ${cls}`, text);
  b.type = "button";
  b.addEventListener("click", async () => {
    b.disabled = true;
    $("#tag-error").textContent = "";
    try { await fn(); } catch (e) { $("#tag-error").textContent = e.message; }
    b.disabled = false;
  });
  return b;
}

function spoolChooser(list, onPick) {
  const box = el("div", "tag-chooser");
  const input = el("input", "filter");
  input.type = "search";
  input.placeholder = "Filter by number / name / material / vendor…";
  input.setAttribute("aria-label", "Filter spools");
  const ul = el("ul", "pick-list");
  const draw = () => {
    ul.innerHTML = "";
    const needle = input.value.trim().toLowerCase();
    const hits = list.filter((s) => matches(needle, `#${s.spool_id}`, s.name, s.material, s.vendor));
    if (!hits.length) ul.appendChild(el("li", "empty-note", "No matching spools."));
    hits.forEach((s) => {
      const li = el("li");
      li.appendChild(pickButton({
        color: s.color, title: s.name || `Spool #${s.spool_id}`,
        sub: spoolText(s), aside: s.card_uid ? "has a tag" : "",
        onPick: async () => {
          try { await onPick(s); } catch (e) { $("#tag-error").textContent = e.message; }
        },
      }));
      ul.appendChild(li);
    });
  };
  input.addEventListener("input", draw);
  draw();
  if (list.length > 8) box.appendChild(input);
  box.appendChild(ul);
  return box;
}

function compareRow(name, color, text) {
  const r = el("div", "tag-compare");
  r.append(el("span", "tag-compare-name", name), swatch(color), el("span", null, text));
  return r;
}

// Last step before any label is written. Shows what is there now and what will
// replace it; the server refuses if the printer has changed since.
function reviewApply(spool, ace, slot, reasons = [], notice = "") {
  const info = tagSlots.find((t) => t.ace === ace && t.slot === slot) || {};
  const feeds = info.head !== null && info.head !== undefined;
  const notes = reasons.map((r) => el("p", "tag-hint", r));
  if (notice) notes.unshift(el("p", "tag-warn", notice));
  if (info.tag && info.spool && info.spool.spool_id !== spool.spool_id) {
    notes.push(el("p", "tag-warn", `The tag in this slot belongs to another spool: ${spoolText(info.spool)}.`));
  }
  if (feeds) {
    notes.push(el("p", "tag-warn", `This slot feeds toolhead ${info.head + 1}. ` +
      "Relabelling it also changes what the printer thinks is loaded in that head."));
  }
  const buttons = el("div", "tag-buttons");
  buttons.append(
    actionButton(info.label ? "Replace label" : "Use this spool", "", async () => {
      try {
        await jpost(TAG_API.apply, { ace, slot, spool_id: spool.spool_id,
          seen_tag: info.tag ?? null, seen_label: info.label ?? null, seen_head: info.head ?? null });
      } catch (e) {
        if (e.status !== 409) throw e;
        await loadTags();     // show what is there now and ask again
        reviewApply(spool, ace, slot, [], `${e.message}. Please check again.`);
        return;
      }
      $("#tag-dialog").close();
      toast(`${slotLabel(ace, slot)} is now ${spoolText(spool)}`);
      await render();
    }),
    actionButton("Cancel", "btn-ghost", () => $("#tag-dialog").close()));
  showTagDialog(slotLabel(ace, slot),
    info.label ? compareRow("Label now", info.label.color, labelText(info.label))
      : compareRow("Label now", null, "none"),
    compareRow("Spool", spool.color, spoolText(spool)), ...notes, buttons);
}

async function linkTag(uid, spool, then) {
  const linked = async () => {
    toast(`Tag linked to ${spoolText(spool)}`);
    await render();
    await then();
  };
  const send = (force) => jpost(TAG_API.link, { uid, spool_id: spool.spool_id, force });
  try {
    await send(false);
  } catch (e) {
    if (e.status !== 409) throw e;
    showTagDialog("Move this tag?", el("p", "tag-warn", e.message),
      actionButton(`Link it to #${spool.spool_id} instead`, "btn-danger", async () => {
        await send(true);
        await linked();
      }));
    return;
  }
  await linked();
}

function openSlotTag(t) {
  const reasons = t.reasons.map((r) => el("p", "tag-hint", r));
  const dismiss = t.action === "unknown_tag" && actionButton("Don't ask about this tag", "btn-ghost", async () => {
    await jpost(TAG_API.dismiss, { ace: t.ace, slot: t.slot, tag: t.tag });
    $("#tag-dialog").close();
    await loadTags();
  });
  if (t.spool) { reviewApply(t.spool, t.ace, t.slot, t.reasons); return; }
  const title = `${slotLabel(t.ace, t.slot)}: ${tagName(t)}`;
  const choices = t.candidates.length ? spools.filter((s) => t.candidates.includes(s.spool_id)) : spools;
  if (t.action === "ambiguous" && !t.candidates.length) { showTagDialog(title, ...reasons); return; }
  showTagDialog(title, ...reasons,
    t.decoded && el("p", "tag-hint", `The tag says: ${labelText(t.decoded)}`),
    el("p", null, "Which spool is it?"),
    spoolChooser(choices, (s) => (t.uid
      ? linkTag(t.uid, s, () => reviewApply(s, t.ace, t.slot))
      : reviewApply(s, t.ace, t.slot))),
    dismiss);
}

// ---- find by tag ------------------------------------------------------------

function showFound(uid, spool) {
  const grid = el("div", "tag-slots");
  tagSlots.forEach((t) => {
    const b = el("button", "btn btn-ghost", slotLabel(t.ace, t.slot));
    b.type = "button";
    b.addEventListener("click", () => reviewApply(spool, t.ace, t.slot));
    grid.appendChild(b);
  });
  showTagDialog(`Tag ${prettyUid(uid)}`,
    compareRow("Spool", spool.color, spoolText(spool)),
    spool.location && el("p", "tag-hint", `Recorded in ${slotLabel(spool.location.ace, spool.location.slot)}`),
    el("p", null, tagSlots.length ? "Put it in:" : "The printer did not answer, so it cannot be placed now."),
    grid,
    actionButton("This tag is on a different spool now…", "btn-ghost", () => chooseSpool(uid, spools,
      "Which spool is it on now?")));
}

function chooseSpool(uid, list, question) {
  showTagDialog(`Tag ${prettyUid(uid)}`, el("p", null, question),
    spoolChooser(list, (s) => linkTag(uid, s, () => findTag(uid))));
}

async function findTag(text) {
  const res = await jget(`${TAG_API.lookup}?uid=${encodeURIComponent(text)}`);
  if (res.status === "linked") { showFound(res.uid, res.spools[0]); return; }
  const several = res.status === "ambiguous_spools";
  chooseSpool(res.uid, several ? res.spools : spools,
    several ? "Several spools claim this tag. Which one is it?"
      : "This tag is not linked yet. Which spool is it on?");
}

async function runFind(text) {
  $("#tag-note").textContent = "";
  try {
    await findTag(text);
  } catch (e) {
    $("#tag-note").textContent = / 400$/.test(e.message)
      ? "That is not a tag ID. Expected something like 04:22:52:51:c8:2a:81." : e.message;
  }
}

// Web NFC: Chrome on Android, over HTTPS, and not inside the console's iframe.
async function scanTag() {
  const note = $("#tag-note");
  const stop = new AbortController();
  try {
    const reader = new window.NDEFReader();
    reader.onreading = (ev) => { stop.abort(); note.textContent = ""; runFind(ev.serialNumber); };
    reader.onreadingerror = () => { note.textContent = "Could not read that tag. Try again."; };
    await reader.scan({ signal: stop.signal });
    note.textContent = "Hold the phone against the tag…";
  } catch (e) { note.textContent = `Cannot scan: ${e.message}`; }
}

$("#tag-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = $("#tag-input").value.trim();
  if (text) runFind(text);
});
if ("NDEFReader" in window) {
  const framed = window.top !== window.self;
  $("#tag-scan").hidden = framed;
  $("#tag-scan-window").hidden = !framed;
  $("#tag-scan").addEventListener("click", scanTag);
}
$("#tag-close").addEventListener("click", () => $("#tag-dialog").close());
$("#tag-dialog").addEventListener("click", (e) => { if (e.target === e.currentTarget) e.currentTarget.close(); });
document.addEventListener("fh:grid", loadTags);
