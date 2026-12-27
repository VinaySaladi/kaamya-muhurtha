/* Test site: sign-in, customer reading, astrologer review. All rules are enforced on the server. */
(function () {
  "use strict";
  const $ = (i) => document.getElementById(i), esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
  let code = "", me = null, bank = [], S, V = null, queue = [], poll = null, rvMsg = "", warns = null;
  try { code = sessionStorage.kjcode || ""; } catch { /* private mode */ }
  const fresh = () => ({ step: 0, d: { who: "me", name: "", dob: "", tob: "", city: "", lang: "en", adult: false, agree: false }, concern: "", qi: 0, ans: {}, note: "", save: false, msg: "", care: "", id: "", view: null });
  S = fresh();

  async function api(path, body, method) {
    let r; try { r = await fetch(path, { method: method || (body ? "POST" : "GET"), headers: { "x-access-code": code, ...(body ? { "content-type": "application/json" } : {}) }, body: body ? JSON.stringify(body) : undefined }); } catch { throw new Error("Can't reach the server. Check your connection and try again."); }
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error((j.error && j.error.message) || "Something went wrong. Please try again."); Object.assign(e, j.error); e.status = r.status; if (r.status === 401 && me) out(); throw e; }
    return j;
  }
  window.KJ.api = api;

  // ---------------------------------------------------------------- sign-in
  function out() { me = null; code = ""; try { delete sessionStorage.kjcode; } catch { /* ignore */ } S = fresh(); V = null; clearInterval(poll); $("app").hidden = true; $("nav").hidden = true; $("login").hidden = false; $("whoami").textContent = ""; }
  async function enter() {
    me = await api("/v1/jyotish/me"); bank = await api("/v1/jyotish/concerns"); try { sessionStorage.kjcode = code; } catch { /* ignore */ }
    $("login").hidden = true; $("app").hidden = false; $("nav").hidden = false; $("whoami").textContent = `Signed in as ${me.name}.`;
    const last = (await api("/v1/jyotish/requests")).find((r) => !["DELIVERED", "AWAITING_PAYMENT", "REFUND_DUE"].includes(r.status)); if (last) { S.id = last.id; S.step = 4; await refresh(); }
    home(); render(); window.KJ.ready(); await loadQueue(); clearInterval(poll); poll = setInterval(() => { if (!document.hidden && me) tickUi(); }, 5000);
  }
  async function tickUi() { try { if (S.id && S.step === 4) { const b = S.view && S.view.status; await refresh(); if (S.view.status !== b) render(); } if (!V) await loadQueue(); else if (V.status === "DRAFTING") { V = await api(`/v1/jyotish/review/${V.id}/open`, {}); review(); } } catch { /* next tick tries again */ } }
  $("lf").addEventListener("submit", async (e) => { e.preventDefault(); code = $("code").value.trim(); $("lerr").hidden = true; try { await enter(); $("code").value = ""; } catch (x) { me = null; $("lerr").textContent = x.message; $("lerr").hidden = false; } });

  function home() {
    const adm = me.role === "admin";
    $("home").innerHTML = `<div><h2>How to test</h2><ol style="padding-left:20px;margin:0"><li style="margin-bottom:10px"><b>Check charts you know.</b> Open Kundli, enter the birth details, and compare with the chart you trust. Do 5 to 10.</li><li style="margin-bottom:10px"><b>Choose the rules.</b> Open Pandit check and answer the nine questions.</li><li style="margin-bottom:10px"><b>Ask for a reading.</b> Open Reading and go through it as a customer. No payment is taken.</li><li style="margin-bottom:10px"><b>Review it.</b> Open Astrologer, choose the reading, correct anything wrong, tell us how good the draft was, and approve it.</li><li><b>See the result.</b> Go back to Reading to see what the customer gets.</li></ol></div>
<div><h2>Please remember</h2><p>Use your own details, or those of someone who has agreed. Use initials instead of full names.</p><p>Birth details are deleted when a reading is approved, unless the customer ticked "save".</p><p>Correct the reading as you would for a real family. If the draft is bad, say so plainly. That helps us most.</p>${adm ? `<h2 style="margin-top:28px">For admins</h2><div class="row"><button data-a="csv">Download feedback</button><button data-a="wipe">Delete all test readings</button></div><p id="admsg" class="mut" role="status" style="margin-top:8px"></p>` : ""}<div class="row"><button data-a="out">Sign out</button></div></div>`;
  }

  // ---------------------------------------------------------------- customer
  const STEPS = ["Birth details", "Your concern", "A few questions", "Check and send", "Astrologer review", "Your reading"];
  const C = () => bank.find((c) => c.code === S.concern), err = () => (S.msg ? `<div class="err" role="alert">${esc(S.msg)}</div>` : ""), price = () => "₹" + me.price_inr;
  const refresh = async () => { S.view = await api(`/v1/jyotish/requests/${S.id}`); if (S.view.status === "DELIVERED") { S.step = 5; const v = S.view; S = fresh(); S.view = v; S.id = v.id; S.step = 5; } };
  function render() {
    $("stp").innerHTML = STEPS.map((s, i) => `<li${i === S.step ? ' aria-current="step"' : ""}>${s}</li>`).join("");
    $("rd").innerHTML = S.care ? `<h2>Let's stop here for now</h2><div class="care"><p>${esc(S.care)}</p></div><div class="row"><button data-a="restart">Start again</button></div>` : [details, concern, questions, check, waiting, reading][S.step]();
  }
  function details() {
    const d = S.d, o = (v, t, k) => `<option value="${v}"${d[k] === v ? " selected" : ""}>${t}</option>`;
    return `<h2>Whose chart shall we read?</h2><div class="form">
<label>This reading is for<select data-d="who" id="rwho">${o("me", "Me", "who")}${o("child", "My child, under 18", "who")}${o("other", "An adult who has agreed", "who")}</select></label>
<label>Name<input id="rname" data-d="name" maxlength="60" autocomplete="off" value="${esc(d.name)}"></label><label>Date of birth<input id="rdob" type="date" min="1900-01-01" data-d="dob" value="${esc(d.dob)}"></label><label>Time of birth<input id="rtob" type="time" data-d="tob" value="${esc(d.tob)}"></label><label>Birth city<input id="rcity" list="cities" data-d="city" value="${esc(d.city)}"></label>
<label>Reading language<select data-d="lang" id="rlang">${o("en", "English", "lang")}${o("te", "Telugu", "lang")}${o("hi", "Hindi", "lang")}${o("mr", "Marathi", "lang")}</select></label></div>
<label class="tick"><input type="checkbox" id="radult" data-c="adult"${d.adult ? " checked" : ""}><span>I am 18 or older.</span></label>
<label class="tick"><input type="checkbox" id="ragree" data-c="agree"${d.agree ? " checked" : ""}><span>Use these details to prepare this reading. ${d.who === "child" ? "I am the child's parent or guardian." : d.who === "other" ? "The person has agreed to this." : ""}</span></label>${err()}
<div class="row"><button class="go" data-a="details">Continue</button><button data-a="sample">Fill a sample person</button></div>`;
  }
  const concern = () => `<h2>What is on your mind most?</h2><p>Choose one. The next questions and the reading will be about this.</p><div class="ch2">${bank.filter((c) => S.d.who !== "child" || ["education", "general"].includes(c.code)).map((c) => `<button data-a="concern" data-v="${c.code}" aria-pressed="${S.concern === c.code}">${c.name}</button>`).join("")}</div><p class="mut">A reading costs ${price()}. An astrologer approves it, and you get it within ${me.promise_hours} hours.</p><p class="mut">We don't read charts for health, pregnancy, court cases, shares or how long someone will live.</p>${err()}<div class="row"><button data-a="back">Back</button></div>`;
  function questions() {
    const qs = C().questions, n = qs.length + 1;
    if (S.qi >= qs.length) return `<p class="mut">Question ${n} of ${n}, optional</p><h2>Anything else the astrologer should know?</h2><label>In your own words, in any language<textarea id="rnote2" maxlength="500" data-n>${esc(S.note)}</textarea></label><p class="mut">Please leave out phone numbers, ID numbers, bank details and other people's private matters.</p>${err()}<div class="row"><button class="go" data-a="note">Continue</button><button data-a="back">Back</button></div>`;
    const q = qs[S.qi];
    return `<p class="mut">Question ${S.qi + 1} of ${n}</p><h2>${q.text}</h2><div class="ch2">${q.options.map((o, i) => `<button data-a="ans" data-v="${i}" aria-pressed="${S.ans[q.id] === o}">${o}</button>`).join("")}</div><p class="mut">Why we ask: ${q.why.charAt(0).toLowerCase() + q.why.slice(1)}.</p><div class="row"><button data-a="back">Back</button></div>`;
  }
  const table = (rows) => `<table><tbody>${rows.filter((r) => r[1]).map(([a, b]) => `<tr><td>${esc(a)}<td>${esc(b)}</tr>`).join("")}</tbody></table>`, born = (p) => `${p.dob.split("-").reverse().join("-")}, ${p.tob}, ${p.city}`;
  const check = () => `<h2>Is everything right?</h2>${table([["Reading for", S.d.name + (S.d.who === "child" ? " (child)" : "")], ["Born", born(S.d)], ["Concern", C().name], ...C().questions.map((q) => [q.text, S.ans[q.id]]), ["Your note", S.note]])}
<label class="tick"><input type="checkbox" id="rsave" data-s${S.save ? " checked" : ""}><span>Save this birth chart for my next reading. If you leave this off, birth details are deleted once your reading is delivered.</span></label><p><b>${price()}</b> for this reading. You'll have it within ${me.promise_hours} hours, or a full refund if it takes longer than ${me.refund_hours} hours.</p>${err()}<div class="row"><button class="go" data-a="send">Pay ${price()} and send</button><button data-a="back">Back</button></div><p class="mut" style="margin-top:12px">Testing: no payment is taken.</p>`;
  function waiting() {
    const v = S.view || {};
    if (v.status === "NEEDS_CUSTOMER") return `<h2>The astrologer has a question</h2><p>${esc(v.question)}</p><label>Your answer<textarea id="rreply" maxlength="500"></textarea></label>${err()}<div class="row"><button class="go" data-a="reply">Send answer</button></div>`;
    return `<h2>Your reading is being prepared</h2><p>An experienced astrologer checks every reading before you see it. You'll have yours within ${me.promise_hours} hours, and we'll message you when it's ready. If it takes longer than ${me.refund_hours} hours, you get a full refund.</p><p>You can close this page.</p>${S.msg ? err() : ""}<p class="mut" style="margin-top:16px">Testing: open the Astrologer tab to review it.</p><div class="row"><button data-a="restart">Start another reading</button></div>`;
  }
  function reading() { const f = S.view.reading; return `<h2>${esc(f.name)}, your reading is ready</h2><p class="mut">${esc(S.view.concern_name)}. Reviewed by ${esc(f.reviewer)}.</p>${f.sections.map((s) => `<div class="sec"><h3>${esc(s.title)}</h3><p style="white-space:pre-wrap">${esc(s.text)}</p></div>`).join("")}<p class="mut">This is traditional guidance, not a promise of events. Please don't use it in place of medical, legal or financial advice. ${f.chart_saved ? "Your birth chart is saved for next time, and you can ask us to delete it whenever you like." : "Your birth details and answers have now been deleted."}</p><div class="row"><button data-a="restart">Start a new reading</button></div>`; }

  // ---------------------------------------------------------------- astrologer
  const ST = { DRAFTING: "Draft being prepared", PENDING_REVIEW: "Ready to review", NEEDS_CUSTOMER: "Waiting for the customer's answer", REFUND_DUE: "Too late, refund due" }, LN = { en: "English", te: "Telugu", hi: "Hindi", mr: "Marathi" };
  async function loadQueue() { queue = await api("/v1/jyotish/review/queue"); const n = queue.filter((r) => r.status === "PENDING_REVIEW" && (!r.reviewer || r.reviewer === me.name)).length; $("cnt").textContent = n ? ` (${n})` : ""; if (!V) review(); }
  const when = (t) => new Date(t).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
  function review() {
    const box = $("rv"), m = rvMsg ? `<div class="err" role="alert">${esc(rvMsg)}</div>` : "";
    if (!V) { box.innerHTML = `<h2>Readings to review</h2>${m}${queue.length ? `<div class="scroll"><table style="min-width:560px"><thead><tr><th>Concern<th>Language<th>Status<th>Due<th></tr></thead><tbody>${queue.map((r) => `<tr><td>${esc(r.concern_name)}<td>${LN[r.language]}<td>${ST[r.status]}${r.reviewer ? `, ${r.reviewer === me.name ? "with you" : "with " + esc(r.reviewer)}` : ""}<td>${when(r.due)}<td>${["PENDING_REVIEW", "DRAFTING"].includes(r.status) && (!r.reviewer || r.reviewer === me.name) ? `<button data-a="open" data-v="${r.id}">Open</button>` : ""}</tr>`).join("")}</tbody></table></div>` : "<p>Nothing is waiting. New readings appear here by themselves.</p>"}`; return; }
    const d = V.draft, w = warns || V.warnings, secs = d ? d.sections : [];
    box.innerHTML = `<div class="row" style="margin:0 0 16px"><button data-a="close">Back to the list</button><button data-a="release">Leave it for someone else</button></div><h2>${esc(V.concern_name)}: ${esc(V.person.name)}</h2><div class="two"><div><h3>What the customer told us</h3>${table([["Born", born(V.person)], ["For", { me: "Self", child: "Their child", other: "An adult who agreed" }[V.for_whom]], ["Language", LN[V.language]], ...V.answers.map((x) => [x.q, x.a]), ["Note", V.note], ["You asked", V.asked], ["Answer", V.reply]])}
<h3 style="margin-top:24px">Chart facts</h3><table><tbody>${V.facts.map((f) => `<tr><td>${f.id}<td>${esc(f.text)}</tr>`).join("")}</tbody></table></div><div><h3>Draft reading</h3>
${V.status === "DRAFTING" ? '<p role="status">The draft is being prepared. This usually takes under a minute.</p>' : ""}${V.draft_error ? `<div class="err">${esc(V.draft_error)}. You can draft again, or write it by hand.</div>` : ""}${w.length ? `<div class="warn"><b>Please fix ${w.length === 1 ? "this point" : "these points"}</b><ul>${w.map((x) => `<li>${esc(x)}`).join("")}</ul></div>` : ""}${d && d.for_astrologer ? `<div class="warn"><b>Please check</b><br>${esc(d.for_astrologer)}${d.flags && d.flags.length ? "<br>Left out: " + esc(d.flags.join("; ")) : ""}</div>` : ""}
${secs.map((s, i) => `<label style="margin-bottom:8px">Heading<input id="st${i}" data-e="${i}" data-k="title" maxlength="200" value="${esc(s.title)}"></label><label style="margin-bottom:18px">Text${s.basis && s.basis.length ? ", from " + esc(s.basis.join(", ")) : ""}<textarea id="sx${i}" maxlength="4000" style="min-height:170px" data-e="${i}" data-k="text">${esc(s.text)}</textarea></label>`).join("")}
${V.status !== "PENDING_REVIEW" ? "" : d ? `<h3>Your opinion of the draft</h3><label>Before you corrected it, the draft was<select id="fd"><option value="">Choose<option value="right">Right as it was<option value="small">Good, small changes needed<option value="large">Large changes needed<option value="wrong">Wrong</select></label><label class="tick"><input type="checkbox" id="fc"><span>Something in the chart itself is wrong</span></label><label>What was wrong or sounded unnatural?<textarea id="ft" maxlength="1000"></textarea></label>
<h3 style="margin-top:24px">Approve</h3>${[["chart", "I checked the chart and the running dasha"], ["safe", "It makes no promise, uses no fear, and stays off restricted topics"], ["answers", "It answers what the customer asked"]].map(([k, t]) => `<label class="tick"><input type="checkbox" id="ck${k}"><span>${t}</span></label>`).join("")}${m}<div class="row"><button class="go" data-a="approve">Approve and deliver</button><button data-a="savedraft">Save for later</button><button data-a="redraft">Draft again</button></div>` : `${m}<div class="row"><button class="go" data-a="redraft">Draft again</button><button data-a="manual">Write by hand</button></div>`}
${V.status === "PENDING_REVIEW" && !V.asked ? `<h3 style="margin-top:28px">Need one more detail?</h3><label>Question to the customer<input id="rask" maxlength="200"></label><div class="row"><button data-a="ask">Ask the customer</button></div>` : ""}</div></div>`;
  }
  const keepForm = (fn) => { const ids = ["fd", "ft", "rask"], ck = ["fc", "ckchart", "cksafe", "ckanswers"], a = ids.map((i) => $(i)?.value), b = ck.map((i) => $(i)?.checked); fn(); ids.forEach((i, n) => { if ($(i) && a[n] != null) $(i).value = a[n]; }); ck.forEach((i, n) => { if ($(i)) $(i).checked = !!b[n]; }); };

  // ---------------------------------------------------------------- actions
  const careOr = (e) => { if (e.code === "care_needed") S.care = e.message; else S.msg = e.message; render(); };
  const act = {
    out, restart() { S = fresh(); render(); },
    sample() { S.msg = ""; Object.assign(S.d, { name: "Sample person", dob: "1994-01-05", tob: "22:10", city: "Hyderabad", who: "me" }); render(); },
    async details() { const d = S.d; d.city = d.city.trim(); try { if (!d.name.trim()) throw new Error("Enter the name."); if (!d.adult) throw new Error("You need to be 18 or older to ask for a reading."); if (!d.agree) throw new Error("Please agree to the use of these details so we can prepare the reading.");
      const age = d.dob ? Math.floor((Date.now() - new Date(d.dob)) / 31557600000) : null; if (age !== null && age < 17 && d.who !== "child") throw new Error('This person is under 18. Choose "My child, under 18" if you are the parent or guardian.');
      await api("/v1/jyotish/chart", { name: d.name, dob: d.dob, tob: d.tob, city: d.city }); S.msg = ""; if (d.who === "child" && !["education", "general"].includes(S.concern)) S.concern = ""; S.step = 1; } catch (e) { S.msg = e.message; } render(); },
    concern(v) { if (S.concern !== v) { S.ans = {}; S.concern = v; } S.qi = 0; S.step = 2; S.msg = ""; render(); },
    ans(v) { const q = C().questions[S.qi]; S.ans[q.id] = q.options[v]; S.qi++; render(); },
    async note() { try { const c = await api("/v1/jyotish/check-note", { text: S.note }); S.note = c.text; S.msg = c.removed.length ? `We removed a ${c.removed.join(" and ")} from your note. We never need it.` : ""; S.step = 3; render(); } catch (e) { careOr(e); } },
    back() { S.msg = ""; if (S.step === 2 && S.qi > 0) S.qi--; else { S.step--; if (S.step === 2) S.qi = C().questions.length; } render(); },
    async send() { try { const d = S.d, r = await api("/v1/jyotish/requests", { for_whom: d.who, person: { name: d.name, dob: d.dob, tob: d.tob, city: d.city }, requester_is_adult: d.adult, consent: d.agree, concern: S.concern, answers: S.ans, note: S.note, language: d.lang, save_chart: S.save }); S.view = await api(`/v1/jyotish/requests/${r.id}/paid`, {}); S.id = r.id; S.msg = ""; S.step = 4; render(); loadQueue(); } catch (e) { careOr(e); } },
    async reply() { try { S.view = await api(`/v1/jyotish/requests/${S.id}/reply`, { text: $("rreply").value }); S.msg = ""; render(); } catch (e) { careOr(e); } },
    async open(v) { rvMsg = ""; warns = null; V = await api(`/v1/jyotish/review/${v}/open`, {}); review(); },
    async close() { V = null; rvMsg = ""; await loadQueue(); review(); },
    async release() { await api(`/v1/jyotish/review/${V.id}/release`, {}); await act.close(); },
    async redraft() { V = await api(`/v1/jyotish/review/${V.id}/redraft`, {}); warns = null; rvMsg = ""; review(); },
    manual() { V.draft = { sections: ["The answer", "What the chart shows", "The current phase", "Practical steps"].map((title) => ({ title, text: "", basis: [] })) }; V.draft_error = ""; review(); },
    async savedraft() { const n = await api(`/v1/jyotish/review/${V.id}/save`, { sections: V.draft.sections }); V = n; warns = null; rvMsg = "Saved. You can come back to it."; keepForm(review); },
    async ask() { await api(`/v1/jyotish/review/${V.id}/ask`, { question: $("rask").value }); V = null; rvMsg = "Question sent to the customer."; await loadQueue(); },
    async approve() { await api(`/v1/jyotish/review/${V.id}/approve`, { sections: V.draft.sections, checks: { chart: $("ckchart").checked, safe: $("cksafe").checked, answers: $("ckanswers").checked }, feedback: { draft: $("fd").value, chart_right: !$("fc").checked, comment: $("ft").value } }); V = null; warns = null; rvMsg = "Approved and delivered. Thank you."; await loadQueue(); if (S.id) { await refresh(); render(); } },
    async csv() { const r = await fetch("/v1/jyotish/feedback.csv", { headers: { "x-access-code": code } }), a = document.createElement("a"); a.href = URL.createObjectURL(await r.blob()); a.download = "jyotish-feedback.csv"; a.click(); },
    async wipe(v, b) { if (b.dataset.sure) { const r = await api("/v1/jyotish/test/wipe", {}); b.dataset.sure = ""; b.textContent = "Delete all test readings"; $("admsg").textContent = `Deleted ${r.deleted}. Feedback is kept.`; S = fresh(); V = null; render(); await loadQueue(); } else { b.dataset.sure = "1"; b.textContent = "Press again to delete for everyone"; } },
  };
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-a]"); if (!b || b.disabled) return; b.disabled = true;
    try { await act[b.dataset.a](b.dataset.v, b); } catch (x) { if (me && b.closest("#review")) { rvMsg = x.message; if (x.warnings) warns = x.warnings; if (x.code === "wrong_status" || x.code === "not_yours") { V = null; await loadQueue().catch(() => {}); } keepForm(review); } else if (me) { S.msg = x.message; render(); } }
    b.disabled = false;
  });
  document.addEventListener("input", (e) => { const t = e.target, x = t.dataset; if (x.d) { S.d[x.d] = t.value; if (x.d === "who") { S.d.agree = false; render(); $("rwho").focus(); } } else if (x.c) S.d[x.c] = t.checked; else if ("n" in x) S.note = t.value; else if ("s" in x) S.save = t.checked; else if (x.e) V.draft.sections[x.e][x.k] = t.value; });
  if (code) enter().catch(() => out());
})();
