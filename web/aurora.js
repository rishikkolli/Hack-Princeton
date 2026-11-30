/* Aurora matcher + chat UI. Mirrors aurora/matcher.py and aurora/conversation.py. */
(function (root) {
  "use strict";

  const NEGATION_WINDOW = 3;
  const CLAUSE_BREAKS = new Set([".", "but", "though", "although", "except"]);

  function tokenize(text) {
    return text
      .toLowerCase()
      .replace(/’/g, "'")
      .replace(/[.!?;,\n]+/g, " . ")
      .replace(/[^a-z0-9'. ]+/g, " ")
      .split(/\s+/)
      .filter(Boolean);
  }

  function tokenMatches(token, word, last) {
    return token === word || (last && (token === word + "s" || token === word + "es"));
  }

  function findPhrase(tokens, phrase, negators) {
    const words = tokenize(phrase);
    const n = words.length;
    let affirmed = false, negated = false;
    for (let i = 0; i + n <= tokens.length; i++) {
      let ok = true;
      for (let j = 0; j < n; j++) {
        if (!tokenMatches(tokens[i + j], words[j], j === n - 1)) { ok = false; break; }
      }
      if (!ok) continue;
      let windowToks = tokens.slice(Math.max(0, i - NEGATION_WINDOW), i);
      for (let k = windowToks.length - 1; k >= 0; k--) {
        if (CLAUSE_BREAKS.has(windowToks[k])) { windowToks = windowToks.slice(k + 1); break; }
      }
      if (windowToks.some((w) => negators.has(w))) negated = true;
      else affirmed = true;
    }
    return [affirmed, negated];
  }

  function hits(tokens, keywords, negators) {
    const pos = [], neg = [];
    for (const kw of keywords) {
      const [a, n] = findPhrase(tokens, kw, negators);
      if (a) pos.push(kw);
      if (n) neg.push(kw);
    }
    return [pos, neg];
  }

  function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }

  function dropContained(list) {
    return list.filter((h) => !list.some((o) => o !== h && new RegExp("\\b" + escapeRe(h) + "\\b").test(o)));
  }

  function detectStatus(text, db) {
    const tokens = tokenize(text);
    const negators = new Set(db.negators);
    const [sickPos, sickNeg] = hits(tokens, db.status.sick, negators);
    const [healthyPos, healthyNeg] = hits(tokens, db.status.healthy, negators);
    const sick = dropContained(sickPos).length + healthyNeg.length;
    const healthy = healthyPos.length + sickNeg.length;
    if (sick > healthy) return "sick";
    if (healthy > sick) return "healthy";
    return null;
  }

  function assess(text, db) {
    const tokens = tokenize(text);
    const negators = new Set(db.negators);
    const redFlags = [];
    for (const flag of db.red_flags) {
      const [pos] = hits(tokens, flag.keywords, negators);
      if (pos.length) redFlags.push({ id: flag.id, message: flag.message, matched: pos });
    }
    const scored = [];
    db.conditions.forEach((cond, order) => {
      const pos = dropContained(hits(tokens, cond.keywords, negators)[0]);
      if (pos.length) scored.push({ score: pos.length, order, match: { id: cond.id, name: cond.name, article: cond.article, matched: pos } });
    });
    scored.sort((a, b) => b.score - a.score || a.order - b.order);
    const conditions = scored.map((s) => s.match);
    const status = conditions.length || redFlags.length ? "sick" : detectStatus(text, db);
    return { status, conditions, red_flags: redFlags };
  }

  const Aurora = { tokenize, findPhrase, detectStatus, assess };
  if (typeof module !== "undefined" && module.exports) { module.exports = Aurora; return; }
  root.Aurora = Aurora;

  /* ---------------- Chat UI ---------------- */
  const TEXT = {
    greeting: "Hello, I'm Aurora. How are you feeling today: healthy or sick?",
    clarify: "Sorry, I didn't catch that. Are you feeling healthy or sick?",
    symptoms: "I'm sorry to hear that. Tell me your main symptoms, for example fever, sore throat or fatigue.",
    habits: "Great to hear! What do you do to stay healthy, for example jogging, yoga or biking?",
    habitsReply: "Keep it up. Regular activity, sleep and good food go a long way.",
    noMatch: "I couldn't match those symptoms to an article. If you're worried or they get worse, please contact a doctor or nurse.",
    disclaimer: "This is general health information, not a diagnosis. If symptoms are severe, getting worse or you're unsure, contact a healthcare professional.",
  };

  document.addEventListener("DOMContentLoaded", async () => {
    const log = document.getElementById("chat-log");
    const form = document.getElementById("chat-form");
    const input = document.getElementById("chat-input");
    const micBtn = document.getElementById("mic-btn");
    const speakToggle = document.getElementById("speak-toggle");
    const restartBtn = document.getElementById("restart-btn");
    if (!log) return;

    let db;
    try {
      db = await fetch("aurora/data/symptoms.json").then((r) => r.json());
    } catch (e) {
      addMsg("bot", "Couldn't load the symptom database. If you opened this file directly, run `python -m http.server` and visit http://localhost:8000.");
      return;
    }

    let stage, transcript, clarified;

    function speak(text) {
      if (!speakToggle.checked || !("speechSynthesis" in window)) return;
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
    }

    function addMsg(who, text, extra) {
      const el = document.createElement("div");
      el.className = "msg " + who + (extra ? " " + extra : "");
      el.textContent = text;
      log.appendChild(el);
      log.scrollTop = log.scrollHeight;
      return el;
    }

    function bot(text, extra) { addMsg("bot", text, extra); speak(text); }

    function showResults(result) {
      const firstNew = log.children.length;
      for (const f of result.red_flags) bot("Important: " + f.message, "urgent");
      if (result.conditions.length) {
        const names = result.conditions.map((c) => c.name.toLowerCase()).join(", ");
        bot((result.red_flags.length ? "Once you've gotten help, these articles about " + names + " may be useful."
          : "Based on what you told me, these articles about " + names + " may help."));
        const list = document.createElement("div");
        list.className = "msg bot results";
        for (const c of result.conditions) {
          const a = document.createElement("a");
          a.href = c.article.url; a.target = "_blank"; a.rel = "noopener";
          const name = document.createElement("strong"); name.textContent = c.name;
          const title = document.createElement("span"); title.textContent = c.article.title;
          const why = document.createElement("small"); why.textContent = "matched: " + c.matched.join(", ");
          a.append(name, title, why);
          list.appendChild(a);
        }
        log.appendChild(list);
      } else if (!result.red_flags.length) {
        bot(TEXT.noMatch);
      }
      addMsg("bot", TEXT.disclaimer, "note");
      // keep the start of the answer (and any urgent warning) in view
      const first = log.children[firstNew];
      if (first) log.scrollTop = first.offsetTop - log.offsetTop - 8;
      stage = "done";
      restartBtn.hidden = false;
      input.placeholder = "Start over to check new symptoms";
    }

    function handle(text) {
      text = text.trim();
      if (!text || stage === "done") return;
      addMsg("user", text);
      transcript.push(text);
      if (stage === "status") {
        const status = Aurora.assess(text, db).status;
        if (status === "healthy") { stage = "habits"; bot(TEXT.habits); return; }
        if (status === null && !clarified) { clarified = true; bot(TEXT.clarify); return; }
        const sofar = Aurora.assess(transcript.join(". "), db);
        if (sofar.conditions.length) { showResults(sofar); return; }
        stage = "symptoms"; bot(TEXT.symptoms); return;
      }
      if (stage === "symptoms") { showResults(Aurora.assess(transcript.join(". "), db)); return; }
      if (stage === "habits") {
        bot(TEXT.habitsReply); stage = "done"; restartBtn.hidden = false;
      }
    }

    function start() {
      log.innerHTML = "";
      stage = "status"; transcript = []; clarified = false;
      restartBtn.hidden = true;
      input.placeholder = "Type here, or tap the mic and talk";
      bot(TEXT.greeting);
    }

    form.addEventListener("submit", (e) => { e.preventDefault(); handle(input.value); input.value = ""; input.focus(); });
    restartBtn.addEventListener("click", start);

    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SR) {
      const rec = new SR();
      rec.lang = "en-US"; rec.interimResults = false; rec.maxAlternatives = 1;
      rec.onresult = (e) => handle(e.results[0][0].transcript);
      rec.onend = () => micBtn.classList.remove("listening");
      rec.onerror = () => micBtn.classList.remove("listening");
      micBtn.addEventListener("click", () => {
        if (micBtn.classList.contains("listening")) { rec.stop(); return; }
        window.speechSynthesis && window.speechSynthesis.cancel();
        micBtn.classList.add("listening");
        rec.start();
      });
    } else {
      micBtn.disabled = true;
      micBtn.title = "Voice input isn't supported in this browser. Try Chrome or Edge, or type instead.";
    }

    document.querySelectorAll("[data-example]").forEach((b) =>
      b.addEventListener("click", () => {
        if (stage === "done") start();
        if (stage === "status") handle("I'm feeling sick");
        handle(b.dataset.example);
      }));

    start();
  });
})(typeof window !== "undefined" ? window : globalThis);
