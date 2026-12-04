"""CareerForge assistant v2.

Design: the LLM (optional, free-tier Gemini/Groq) only UNDERSTANDS the message (intent + structured changes) and
phrases open-ended advice. Every number, score and twin update is computed by deterministic Python tools, so the
bot cannot hallucinate a score. If no LLM is configured, or the API fails, a rule-based parser does the same job.
"""
import copy
import difflib
import json
import re

import interview as iv
from engine import snapshot
from gap import skill_gap_analysis
from projects import recommend_projects
from readiness import readiness_score
from taxonomy import ALIASES, CAREERS, CERT_POOL, PROJECT_CATALOG, SKILLS
from twin import CareerTwin

INTRO = ("Hi! I'm the CareerForge assistant. I can **explain** your readiness, gaps, roadmap, resume and risks; "
         "**update your twin** (\"I finished the churn project\", \"my Python is level 4\"); run **what-if** scenarios "
         "(\"what if I do a 3 month internship?\"); tell you the **fastest way to improve**; and run a **mock interview**.")
CHIPS = ["How can I improve fastest?", "What if I do a 3 month internship?", "Start a mock interview", "Show my roadmap"]
INTERVIEW_CHIPS = ["hint", "skip", "end interview"]

INTENTS = ["readiness", "gaps", "roadmap", "resume", "projects", "risks", "career_fit", "interview_tips",
           "interview_start", "what_if", "action", "best_next", "help", "general"]


def new_state():
    return {"history": [], "interview": None, "last_intent": None, "pending": None}


def clone(t):
    return CareerTwin.from_dict(copy.deepcopy(t.to_dict()))


# =============================================================== entity matching (shared by both parsers)
GENERIC = {"api", "apis", "business", "insights", "stakeholder", "algorithms", "testing", "database", "probability",
           "dashboard", "leetcode", "transformers", "classification model", "scalable"}
EXTRA = {"Machine Learning": ["ml"], "Deep Learning": ["dl"], "Power BI/Tableau": ["powerbi", "power-bi"],
         "Data Structures & Algorithms": ["dsa"]}
_PATS = {s: [re.compile(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])")
             for n in ({s.lower(), *al, *EXTRA.get(s, [])} - GENERIC)] for s, al in ALIASES.items()}
LEVEL_WORDS = {"beginner": 1, "basic": 2, "intermediate": 3, "advanced": 4, "expert": 5}
CERT_KW = {"Google Data Analytics": r"google data analytics", "AWS Cloud Practitioner": r"\baws\b",
           "Azure Fundamentals": r"azure", "Coursera ML Specialization": r"coursera|andrew ng",
           "SAP Analytics Cloud": r"\bsap\b", "Oracle SQL Associate": r"oracle", "Tableau Desktop Specialist": r"tableau",
           "TensorFlow Developer": r"tensorflow", "Microsoft Power BI (PL-300)": r"pl-?300|power ?bi",
           "Meta Front-End Developer": r"\bmeta\b"}
CAREER_CERTS = {"Data Scientist": ["Coursera ML Specialization", "Google Data Analytics"],
                "ML Engineer": ["TensorFlow Developer", "AWS Cloud Practitioner"],
                "Data Analyst": ["Microsoft Power BI (PL-300)", "Google Data Analytics", "Tableau Desktop Specialist"],
                "Software Developer": ["AWS Cloud Practitioner", "Oracle SQL Associate", "Meta Front-End Developer"]}
STOP = {"in", "with", "a", "an", "on", "and", "the", "of", "for", "using", "to", "based"}


def find_skills(ql):
    out = []
    for s, pats in _PATS.items():
        for p in pats:
            m = p.search(ql)
            if m:
                out.append((s, m.start(), m.end()))
                break
    return out


def _level_near(ql, end, single):
    after = ql[end:end + 35]
    m = re.search(r"(?:level|lvl|to|at|is|=|:)\s*(\d)\b(?!\s*(?:month|%|problem))", after) or re.search(r"\b(\d)\s*/\s*5", after)
    if not m and single:
        m = re.search(r"level\s*(\d)", ql) or re.search(r"\b(\d)\s*/\s*5", ql)
    if m and 0 <= int(m.group(1)) <= 5:
        return int(m.group(1))
    for w, v in LEVEL_WORDS.items():
        if w in after or (single and w in ql):
            return v
    return None


def match_project(ql):
    toks = set(re.findall(r"[a-z0-9]+", ql))
    scored = []
    for p in PROJECT_CATALOG:
        kws = [w for w in re.findall(r"[a-z0-9]+", p["title"].lower()) if w not in STOP]
        hits = sum(1 for w in kws if any(tk == w or (len(w) >= 5 and tk.startswith(w[:5])) for tk in toks))
        if hits:
            scored.append((hits, hits / len(kws), p["title"]))
    scored.sort(reverse=True)
    if not scored or (len(scored) > 1 and scored[0][:2] == scored[1][:2]):
        return None
    hits = scored[0][0]
    return scored[0][2] if hits >= 2 or (hits == 1 and "project" in ql) else None


def match_cert(ql):
    for name, pat in CERT_KW.items():
        if re.search(pat, ql):
            return name
    return None


def extract_changes(q):
    """Rule-based extraction of structured changes from free text. Returns raw changes (to be normalised)."""
    ql = q.lower()
    ch = []
    proj = match_project(ql) if re.search(r"project|built|made|completed|finished|created|developed|add", ql) else None
    cert = match_cert(ql) if re.search(r"certif|certificate|passed|cleared|exam|\bpl-?300\b", ql) else None
    if proj:
        ch.append({"type": "project", "title": proj})
    if cert:
        ch.append({"type": "cert", "name": cert})
    intern = "intern" in ql
    if intern:
        m = re.search(r"(\d+)\s*[- ]?\s*(?:month|months|mo)\b[^.]{0,20}intern|intern\w*[^.]{0,25}?(\d+)\s*(?:month|months)", ql)
        val = int(next(g for g in m.groups() if g)) if m else None
        ch.append({"type": "internship_months", "value": val})
    sk = find_skills(ql)
    for s, _, end in sk:
        lvl = _level_near(ql, end, single=len(sk) == 1)
        if (proj or cert or intern) and lvl is None:
            continue                                     # skill words belong to a project/cert/internship description
        ch.append({"type": "skill", "skill": s, "level": lvl})
    m = re.search(r"c?gpa\s*(?:is|to|of|=|:|now)?\s*(\d+(?:\.\d+)?)", ql)
    if m:
        ch.append({"type": "cgpa", "value": float(m.group(1))})
    m = re.search(r"communication\s*(?:score|skill|skills)?\s*(?:is|to|of|=|:|now)?\s*(\d+(?:\.\d+)?)", ql)
    if m:
        ch.append({"type": "communication", "value": float(m.group(1))})
    m = re.search(r"(\d+)\s*(?:more\s+|extra\s+)?(?:leetcode|problems|questions|dsa)", ql)
    if m:
        ch.append({"type": "problems", "value": int(m.group(1)), "mode": "set" if re.search(r"total|in all|now have|reached", ql) else "add"})
    return ch


def _close(name, options, cutoff=0.8):
    if not name:
        return None
    low = {o.lower(): o for o in options}
    if str(name).lower() in low:
        return low[str(name).lower()]
    m = difflib.get_close_matches(str(name).lower(), list(low), n=1, cutoff=cutoff)
    return low[m[0]] if m else None


def normalize_changes(raw, t, mode):
    """Validate/clean changes from either parser. Returns (changes, assumptions)."""
    out, assumed = [], []
    for c in raw or []:
        try:
            k = c.get("type")
            if k == "skill":
                s = _close(c.get("skill"), SKILLS) or (find_skills(str(c.get("skill", "")).lower()) or [(None,)])[0][0]
                if not s:
                    continue
                lvl, cur = c.get("level"), t.skills.get(s, 0)
                if lvl in (None, ""):
                    if mode == "what_if":
                        lvl = max(cur, CAREERS[t.target_career].get(s, (3, 0))[0])
                        assumed.append(f"{s}: assumed you reach the level your target role needs ({lvl})")
                    else:
                        lvl = min(5, cur + 1)
                        assumed.append(f"{s}: no level given, so I raised it by 1")
                out.append({"type": "skill", "skill": s, "level": int(max(0, min(5, float(lvl))))})
            elif k == "project":
                title = _close(c.get("title"), [p["title"] for p in PROJECT_CATALOG], 0.6) or match_project(str(c.get("title", "")).lower())
                if title:
                    out.append({"type": "project", "title": title})
            elif k == "cert":
                name = _close(c.get("name"), CERT_POOL, 0.6) or match_cert(str(c.get("name", "")).lower())
                if name:
                    out.append({"type": "cert", "name": name})
            elif k == "internship_months":
                v = c.get("value")
                if v in (None, ""):
                    v = 3
                    assumed.append("internship length not given, so I assumed 3 months")
                out.append({"type": k, "value": int(max(0, min(24, float(v))))})
            elif k in ("cgpa", "communication"):
                hi = 10.0
                out.append({"type": k, "value": round(float(max(0, min(hi, float(c["value"])))), 1)})
            elif k == "problems":
                out.append({"type": k, "value": int(max(0, min(3000, float(c["value"])))), "mode": c.get("mode", "add")})
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return out, assumed


def apply_changes(t, changes):
    """Apply to the twin through its logged update methods. Returns human-readable notes."""
    notes = []
    for c in changes:
        k = c["type"]
        if k == "skill":
            old = t.skills.get(c["skill"], 0)
            if old == c["level"]:
                notes.append(f"{c['skill']} is already at level {old}")
            else:
                t.update_skill(c["skill"], c["level"])
                notes.append(f"{c['skill']}: level {old} → {c['level']}")
        elif k == "project":
            if any(p["title"] == c["title"] for p in t.projects):
                notes.append(f"'{c['title']}' is already in your projects")
                continue
            p = next(x for x in PROJECT_CATALOG if x["title"] == c["title"])
            t.add_project(p["title"], p["skills"], p["difficulty"])
            notes.append(f"Added project '{p['title']}' (+1 level on: {', '.join(p['skills'])})")
        elif k == "cert":
            if c["name"] in t.certifications:
                notes.append(f"{c['name']} is already listed")
            else:
                t.add_certification(c["name"])
                notes.append(f"Added certification: {c['name']}")
        elif k == "internship_months":
            new = min(24, t.internship_months + c["value"])
            t.update_profile(internship_months=new)
            notes.append(f"Internship experience: {new} months total (+{c['value']})")
        elif k == "cgpa":
            t.update_profile(cgpa=c["value"])
            notes.append(f"CGPA set to {c['value']}")
        elif k == "communication":
            t.update_profile(communication=c["value"])
            notes.append(f"Communication score set to {c['value']}/10")
        elif k == "problems":
            new = c["value"] if c.get("mode") == "set" else t.leetcode_solved + c["value"]
            t.update_profile(leetcode_solved=new)
            notes.append(f"Practice problems solved: {new}")
    return notes


# =============================================================== offline intent parser
TOPICS = {
    "roadmap": ["roadmap", "plan", "semester", "schedule", "timeline", "learning path", "curriculum", "study"],
    "resume": ["resume", "cv", "ats", "keywords"],
    "projects": ["project", "portfolio", "idea"],
    "career_fit": ["switch", "alternative", "career path", "better fit", "which career", "other career", "fit"],
    "risks": ["risk", "fail", "reject", "weakness", "weak", "worry", "problem"],
    "gaps": ["gap", "skill", "missing", "lack", "learn", "priority", "priorities"],
    "readiness": ["ready", "readiness", "placement", "chance", "score", "prepared", "band"],
    "interview_tips": ["interview", "hr round", "technical round"],
}
BEST_NEXT = r"fastest|improve|increase|boost|raise|what should i do|next step|what next|best way|how (to|can i|do i) (reach|get|become)|most impact|prioriti[sz]e|where (do|should) i (start|focus)"
ACTION = (r"\bi (have |just |now |also )?(completed|finished|learned|learnt|built|made|did|passed|earned|got|solved|improved|cleared|"
          r"started|picked up)\b|\b(add|mark|update|set|change)\b|\bnow (at|level)\b|\bis now\b|\bmy .{1,25} (is|are) (now )?(level )?\d")
WHAT_IF = r"\bwhat if\b|\bif i\b|\bsuppose\b|\bwould my\b|\bhow much would\b|\bwhat happens if\b|\bwhat would happen\b|\bsimulate\b"


def _topic_scores(ql):
    toks = re.findall(r"[a-z0-9+#/.]+", ql)
    scores = {}
    for topic, kws in TOPICS.items():
        n = 0
        for kw in kws:
            if kw in ql or (" " not in kw and len(kw) >= 5 and difflib.get_close_matches(kw, toks, n=1, cutoff=0.84)):
                n += 1
        scores[topic] = n
    return scores


def offline_parse(q, t, state):
    ql = q.lower().strip()
    if re.search(r"mock interview|practice interview|interview me|quiz me|test me|start (an |the )?interview|take (an |a )?interview|interview practice", ql):
        return {"intent": "interview_start"}
    if state.get("pending") and re.match(r"^(yes|yeah|yep|ok|okay|sure|apply( it| that)?|do it|go ahead|confirm|save it|make it so)\b", ql):
        return {"intent": "confirm"}
    scores = _topic_scores(ql)
    detail = bool(re.search(r"\b(more|explain|details?|elaborate|why|breakdown|how come)\b", ql))
    if detail and len(ql.split()) <= 6 and not any(scores.values()) and state.get("last_intent") in INTENTS:
        return {"intent": state["last_intent"], "detail": True}
    if re.search(WHAT_IF, ql):
        return {"intent": "what_if", "changes": extract_changes(q)}
    specific = any(scores[k] for k in ("resume", "roadmap", "projects", "interview_tips", "risks"))
    if re.search(BEST_NEXT, ql) and not specific and not re.search(r"\b(i (completed|finished|built|did))\b", ql):
        return {"intent": "best_next"}
    ch = extract_changes(q)
    if ch and re.search(ACTION, ql):
        return {"intent": "action", "changes": ch}
    if re.search(ACTION, ql) and re.search(r"project|certif|intern|level|cgpa|problems", ql):
        return {"intent": "action", "changes": []}
    if re.match(r"^(hi|hello|hey|help|what can you do)\b", ql):
        return {"intent": "help"}
    best = max(scores, key=scores.get)
    return {"intent": best if scores[best] > 0 else "general", "detail": detail}


# =============================================================== LLM intent parser + grounded chat
def _catalog_text():
    return (f"Skills: {', '.join(SKILLS)}\nProject titles: {'; '.join(p['title'] for p in PROJECT_CATALOG)}\n"
            f"Certifications: {', '.join(CERT_POOL)}")


def llm_parse(llm, t, state, q):
    system = (
        "You are the intent parser for CareerForge, a career assistant for engineering students. "
        "Reply with ONLY a JSON object: {\"intent\": string, \"detail\": boolean, \"changes\": array}.\n"
        "Intents: readiness (score/placement chances), gaps (skill gaps), roadmap (study plan), resume, projects "
        "(project ideas), risks (why might I fail), career_fit (compare careers), interview_tips, interview_start "
        "(wants a mock interview), what_if (hypothetical change, nothing is saved), action (student reports something "
        "they DID or asks to update their profile), best_next (fastest way to improve), help, general (anything else).\n"
        "changes (for what_if/action) items: {\"type\":\"skill\",\"skill\":name,\"level\":0-5 or null} | "
        "{\"type\":\"project\",\"title\":catalog title} | {\"type\":\"cert\",\"name\":name} | "
        "{\"type\":\"internship_months\",\"value\":n or null} | {\"type\":\"cgpa\",\"value\":n} | "
        "{\"type\":\"communication\",\"value\":n} | {\"type\":\"problems\",\"value\":n}.\n"
        "Use exact names from the catalog below. detail=true when the student asks to elaborate on the previous answer. "
        f"Previous intent: {state.get('last_intent')}.\n{_catalog_text()}")
    msgs = [{"role": m["role"], "content": m["content"]} for m in state["history"][-4:]] + [{"role": "user", "content": q}]
    raw = llm.complete(system, msgs, json_mode=True, max_tokens=500)
    if not raw:
        return None
    try:
        data = json.loads(re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip())
        if data.get("intent") in INTENTS:
            return {"intent": data["intent"], "detail": bool(data.get("detail")), "changes": data.get("changes") or []}
    except (ValueError, AttributeError, TypeError):
        pass
    return None


def twin_context(t, snap):
    plan = {str(s): [f"{i['skill']} ({i['hours']}h)" for i in items] for s, items in snap["roadmap"]["plan"].items() if items}
    return json.dumps({
        "student": {"name": t.name, "target_career": t.target_career, "semester": t.semester, "cgpa": t.cgpa,
                    "projects": [p["title"] for p in t.projects], "internship_months": t.internship_months,
                    "certifications": t.certifications, "communication_0_10": t.communication, "problems_solved": t.leetcode_solved},
        "readiness": {"score": snap["readiness"]["score"], "band": snap["readiness"]["band"], "points_by_component": snap["readiness"]["contributions"]},
        "top_gaps": [(g["skill"], g["current"], g["required"]) for g in snap["gaps"] if g["gap"] > 0][:6],
        "roadmap": plan, "resume_score": snap["resume"]["score"], "resume_tips": snap["resume"]["suggestions"][:4],
        "recommended_projects": [p["title"] for p in snap["projects"]],
        "triggered_risks": [f["mode"] for f in snap["failures"] if f["triggered"]], "career_fit": snap["career_fit"]})


COACH_STYLE = (
    "You are CareerForge AI, a warm, practical career coach for engineering students in India. Talk like a supportive senior "
    "who has seen many placement rounds: natural, specific, encouraging, never robotic. Rules:\n"
    "- Answer exactly what the student asked, in the first lines. If they sound nervous or short on time, acknowledge it in one "
    "sentence and prioritise.\n"
    "- Personalise using the TWIN DATA (their projects, strengths, gaps, internship). Refer to their real project and skills by name. "
    "Never invent facts, employers, scores or numbers about the student that are not in the data.\n"
    "- You may give general career knowledge: interview questions and model answers, STAR stories, HR-round advice, concepts. "
    "When you write a sample answer, base it on their real data and tell them to adjust anything untrue.\n"
    "- Use short headings or bullets when they help; keep it under about 300 words unless they ask for depth.\n"
    "- End with one concrete next step or offer to practise (for example: 'Want me to ask you the first HR question?').\n"
    "- You cannot change their profile or run simulations yourself; if they want that, tell them to phrase it like "
    "'I finished the churn project' or 'what if I do a 3 month internship'.\n\nTWIN DATA:\n")


def llm_general(llm, t, snap, state, q):
    system = COACH_STYLE + twin_context(t, snap)
    msgs = [{"role": m["role"], "content": m["content"]} for m in state["history"][-8:]] + [{"role": "user", "content": q}]
    return llm.complete(system, msgs, max_tokens=1200, temperature=0.5)


# =============================================================== tool handlers (all numbers come from here)
def _band_line(a, b):
    d = round(b["score"] - a["score"], 1)
    arrow = f"{a['score']} → **{b['score']}** ({d:+})"
    band = f", band: {a['band']} → **{b['band']}**" if a["band"] != b["band"] else f", band: {b['band']}"
    return arrow + band


def h_readiness(t, snap, detail):
    r = snap["readiness"]
    head = ", ".join(f"{k} (+{v} possible)" for k, v in list(r["headroom"].items())[:2])
    out = f"**Readiness: {r['score']}/100 ({r['band']})**\n\nBiggest room for improvement: {head}."
    if detail:
        rows = "\n".join(f"| {k} | {r['components'][k]:.0%} | {r['contributions'][k]} | {r['headroom'][k]} |" for k in r["components"])
        out += "\n\n| Component | Strength | Points earned | Points still available |\n|---|---|---|---|\n" + rows
    return out + "\n\nAsk **'how can I improve fastest?'** for a ranked action list."


def h_gaps(t, snap, detail):
    g = [x for x in snap["gaps"] if x["gap"] > 0][: 8 if detail else 5]
    if not g:
        return "You meet the required level on every skill for this role."
    lines = [f"- **{x['skill']}**: level {x['current']} of {x['required']} (priority {x['priority']}, {x['status']})"
             + (f". Resource: {SKILLS[x['skill']]['res']}" if detail else "") for x in g]
    return "**Top skill gaps (Weighted Decision Matrix priority)**\n\n" + "\n".join(lines)


def h_roadmap(t, snap, detail):
    out = ["**Your roadmap**"]
    for sem, items in snap["roadmap"]["plan"].items():
        if items:
            out.append(f"- **Semester {sem}**: " + "; ".join(f"{i['skill']} ({i['hours']} h)" for i in items))
    if len(out) == 1:
        out.append("No gaps to schedule for this role.")
    if snap["roadmap"]["unscheduled"]:
        out.append("\nNot enough semesters left for: " + ", ".join(u["skill"] for u in snap["roadmap"]["unscheduled"]) + ". Raise your study hours or narrow the target.")
    return "\n".join(out)


def h_resume(t, snap, detail):
    rs = snap["resume"]
    tips = "\n".join(f"- {x}" for x in rs["suggestions"][: 6 if detail else 4]) or "- Looks solid."
    extra = "\n\n" + ", ".join(f"{k}: {v:.0%}" for k, v in rs["breakdown"].items()) if detail else ""
    return f"**Resume score: {rs['score']}/100**\n\n{tips}{extra}"


def h_projects(t, snap, detail):
    if not snap["projects"]:
        return "No catalog project closes your current gaps. Consider a custom project in your target area."
    return ("**Recommended projects**\n\n" + "\n".join(f"- **{p['title']}** (difficulty {p['difficulty']}/3): {p['why']}" for p in snap["projects"])
            + "\n\nTell me when you finish one, e.g. *\"I completed the churn project\"*, and I'll update your twin.")


def h_risks(t, snap, detail):
    tr = [f for f in snap["failures"] if f["triggered"]]
    if not tr:
        return "No major failure modes are triggered right now."
    return "**Main placement risks (Inverse Thinking checks)**\n\n" + "\n".join(f"- **{f['mode']}**: {f['advice']}" for f in tr)


def h_fit(t, snap, detail):
    fit = sorted(snap["career_fit"].items(), key=lambda kv: -kv[1])
    return "**Skill coverage by career path**\n\n" + "\n".join(f"- {c}{' (your target)' if c == t.target_career else ''}: {v:.0%}" for c, v in fit)


def h_interview_tips(t, snap, detail):
    gaps = [g for g in snap["gaps"] if g["gap"] > 0][:3]
    met = [g["skill"] for g in snap["gaps"] if g["gap"] == 0][:2]
    lines = ["**Interview preparation**", "", "Expect questions on:"]
    lines += [f"- {s} (your strength: be ready to go deep)" for s in met]
    lines += [f"- {g['skill']} (a weak spot: revise fundamentals and one trade-off)" for g in gaps]
    if t.projects:
        lines.append(f"- Your project '{t.projects[0]['title']}': problem, choices, failures, result")
    lines += ["", "Behavioural: prepare 3 STAR stories.", "", "Say **'start a mock interview'** and I'll ask you questions and score your answers."]
    return "\n".join(lines)


def h_help(t, snap, detail):
    return INTRO


def h_what_if(t, snap, state, changes, assumed):
    if not changes:
        return ("Tell me what to simulate, for example: *\"what if I do a 3 month internship?\"*, "
                "*\"what if I reach level 4 in Docker?\"*, *\"what if I get the AWS certification?\"*.")
    before = readiness_score(t)
    sim = clone(t)
    notes = apply_changes(sim, changes)
    after = readiness_score(sim)
    diffs = sorted(((k, round(after["contributions"][k] - before["contributions"][k], 1)) for k in before["contributions"]), key=lambda kv: -abs(kv[1]))
    moved = ", ".join(f"{k} {d:+}" for k, d in diffs if abs(d) >= 0.1) or "no change"
    state["pending"] = changes
    out = ["**What-if (nothing saved yet)**", ""] + [f"- {n}" for n in notes]
    out += ["", f"Readiness: {_band_line(before, after)}", f"Points moved: {moved}."]
    if assumed:
        out += ["", "Assumptions: " + "; ".join(assumed) + "."]
    out += ["", "Say **'apply it'** to save these changes to your twin."]
    return "\n".join(out)


def h_action(t, snap, state, changes, assumed):
    if not changes:
        return ("I couldn't tell what to update. Try: *\"I completed the churn project\"*, *\"my Python is now level 4\"*, "
                "*\"I did a 3 month internship\"*, *\"I got the AWS certification\"*, or *\"I solved 40 more problems\"*.")
    before = readiness_score(t)
    notes = apply_changes(t, changes)
    after = readiness_score(t)
    state["pending"] = None
    out = ["**Your twin is updated**", ""] + [f"- {n}" for n in notes]
    out += ["", f"Readiness: {_band_line(before, after)}"]
    if after["score"] == before["score"]:
        out += ["", f"No score change: these items were already at or above what the score counts for a {t.target_career}."]
    if assumed:
        out += ["", "Assumptions: " + "; ".join(assumed) + "."]
    return "\n".join(out + ["", "The Overview tab's update history now shows this change."])


def h_confirm(t, snap, state):
    ch = state.get("pending")
    if not ch:
        return "There is nothing pending to apply."
    return h_action(t, snap, state, ch, [])


def h_best_next(t, snap, state):
    base = readiness_score(t)
    cands = []
    for g in [x for x in snap["gaps"] if x["gap"] > 0][:6]:
        hrs = max(8, round(SKILLS[g["skill"]]["hours"] * g["gap"]))
        cands.append((f"Raise {g['skill']} to level {g['required']}", f"~{hrs} h",
                      [{"type": "skill", "skill": g["skill"], "level": g["required"]}]))
    if t.internship_months < 6:
        cands.append(("Do a 3 month internship", "~3 months", [{"type": "internship_months", "value": 3}]))
    if snap["projects"]:
        cands.append((f"Build '{snap['projects'][0]['title']}'", "~40 h", [{"type": "project", "title": snap["projects"][0]["title"]}]))
    cert = next((c for c in CAREER_CERTS.get(t.target_career, []) if c not in t.certifications), None)
    if cert:
        cands.append((f"Earn {cert}", "~30-50 h", [{"type": "cert", "name": cert}]))
    if t.leetcode_solved < 250:
        cands.append(("Solve 75 more practice problems", "~40 h", [{"type": "problems", "value": 75, "mode": "add"}]))
    if t.communication < 9:
        cands.append(("Improve communication by 1.5 points (mock interviews, presentations)", "ongoing", [{"type": "communication", "value": min(10, round(t.communication + 1.5, 1))}]))
    ranked = []
    for label, effort, ch in cands:
        sim = clone(t)
        apply_changes(sim, ch)
        ranked.append((round(readiness_score(sim)["score"] - base["score"], 1), label, effort, ch))
    ranked = [r for r in ranked if r[0] > 0.05]
    ranked.sort(key=lambda r: -r[0])
    if not ranked:
        return "Nothing in my catalog adds meaningful readiness right now. You're in great shape."
    top = ranked[:5]
    combo = clone(t)
    for _, _, _, ch in top[:3]:
        apply_changes(combo, ch)
    after = readiness_score(combo)
    rows = "\n".join(f"| {i + 1} | {lbl} | +{d} | {eff} |" for i, (d, lbl, eff, _) in enumerate(top))
    state["pending"] = [c for _, _, _, ch in top[:3] for c in ch]
    return (f"**Fastest ways to improve (currently {base['score']}, {base['band']})**\n\n| # | Action | Score gain | Effort |\n|---|---|---|---|\n{rows}\n\n"
            f"Doing the top 3 together: {_band_line(base, after)}.\n\nSay **'apply it'** to log those top 3 on your twin, or ask a what-if for any single action.")


# =============================================================== mock interview turns
def _fmt_q(state):
    s = state["interview"]
    it = s["items"][s["i"]]
    return f"**Question {s['i'] + 1}/{len(s['items'])}** ({it['skill']}): {it['q']}"


def start_interview(t, snap, state):
    state["interview"] = iv.build_session(t, snap)
    n = len(state["interview"]["items"])
    return (f"**Mock interview started** ({n} questions for a {t.target_career} role). Answer in your own words, "
            "like in a real interview. Type **hint**, **skip** or **end interview** any time.\n\n" + _fmt_q(state))


def _grade(llm, item, answer):
    if llm is not None and llm.ready:
        rubric = [c[0] for c in item["concepts"]] or ["Situation", "Task", "Action", "Result (measurable)"]
        system = ("You are a fair but rigorous interviewer grading a student's answer. Reply ONLY with JSON: "
                  "{\"score\": number 0-10, \"covered\": [strings], \"missing\": [strings], \"tip\": string}. "
                  "Use the rubric points for covered/missing. Score reflects correctness and clarity, not length.")
        raw = llm.complete(system, [{"role": "user", "content": f"Question: {item['q']}\nRubric: {rubric}\nAnswer: {answer}"}], json_mode=True, max_tokens=400)
        try:
            d = json.loads(re.sub(r"^```(?:json)?|```$", "", (raw or "").strip(), flags=re.M).strip())
            return {"score": round(max(0, min(10, float(d["score"]))), 1), "covered": list(d.get("covered", [])),
                    "missing": list(d.get("missing", [])), "tip": str(d.get("tip", ""))}, True
        except (ValueError, KeyError, TypeError):
            pass
    return iv.score_answer(item, answer), False


def interview_turn(t, snap, state, q, llm):
    s = state["interview"]
    it = s["items"][s["i"]]
    ql = q.lower().strip()
    if re.match(r"^(end|stop|quit|exit|finish)( the)?( mock)?( interview)?\.?$", ql):
        text = iv.summarise(s["results"])
        _finish(t, state)
        return text
    if ql.startswith("hint"):
        lab = (it["concepts"][0][0] if it["concepts"] else "Situation, Task, Action, Result")
        return f"Hint: make sure you touch on *{lab}*."
    note = ""
    if ql.startswith("skip"):
        s["results"].append({"skill": it["skill"], "score": None})
        note = "Skipped.\n\n"
    else:
        g, used_llm = _grade(llm, it, q)
        s["results"].append({"skill": it["skill"], "score": g["score"]})
        cov = ("Covered: " + "; ".join(g["covered"]) + ".\n") if g["covered"] else ""
        mis = ("Missing: " + "; ".join(g["missing"]) + ".\n") if g["missing"] else ""
        note = f"**Score: {g['score']}/10**" + ("" if used_llm else " *(rubric-based)*") + f"\n{cov}{mis}Tip: {g['tip']}\n\n"
    s["i"] += 1
    if s["i"] >= len(s["items"]):
        text = note + iv.summarise(s["results"])
        _finish(t, state)
        return text
    return note + _fmt_q(state)


def _finish(t, state):
    done = [r["score"] for r in state["interview"]["results"] if r["score"] is not None]
    if done:
        t.log_event(f"Mock interview completed: average {sum(done) / len(done):.1f}/10")
    state["interview"] = None


# =============================================================== entry point
def reply(t, snap, state, q, llm=None):
    """Returns (answer_markdown, mode_label). Mutates `t` for action/confirm intents and interview logging."""
    q = q.strip()
    used_llm = False
    if state.get("interview"):
        text, mode = interview_turn(t, snap, state, q, llm), "mock interview"
    else:
        parsed = None
        if llm is not None and llm.ready:
            parsed = llm_parse(llm, t, state, q)
            used_llm = parsed is not None
        if parsed is None:
            parsed = offline_parse(q, t, state)
        intent, detail = parsed["intent"], parsed.get("detail", False)
        if intent in ("what_if", "action"):
            changes, assumed = normalize_changes(parsed.get("changes") or [], t, intent)
            if not changes and intent == "action":                       # LLM said action but gave nothing usable: try rules
                changes, assumed = normalize_changes(extract_changes(q), t, intent)
            text = (h_what_if if intent == "what_if" else h_action)(t, snap, state, changes, assumed)
        elif intent == "confirm":
            text = h_confirm(t, snap, state)
        elif intent == "best_next":
            text = h_best_next(t, snap, state)
        elif intent == "interview_start":
            text = start_interview(t, snap, state)
        elif intent == "general":
            ans = llm_general(llm, t, snap, state, q) if (llm is not None and llm.ready) else None
            used_llm = used_llm or bool(ans)
            text = ans or ("I'm not sure what you mean. Try asking about your **readiness, skill gaps, roadmap, resume, projects, risks**, "
                           "or say *\"how can I improve fastest?\"*, *\"what if I do an internship?\"* or *\"start a mock interview\"*. "
                           "Connect a free Gemini or Groq key in the sidebar for open-ended questions.")
        else:
            ans = None
            if llm is not None and llm.ready:                      # conversational, grounded answer; template is the fallback
                ans = llm_general(llm, t, snap, state, q)
                used_llm = used_llm or bool(ans)
            handler = {"readiness": h_readiness, "gaps": h_gaps, "roadmap": h_roadmap, "resume": h_resume, "projects": h_projects,
                       "risks": h_risks, "career_fit": h_fit, "interview_tips": h_interview_tips, "help": h_help}[intent]
            text = ans or handler(t, snap, detail)
        state["last_intent"] = intent
        mode = f"tools + {llm.label}" if used_llm else "offline rules"
    state["history"] += [{"role": "user", "content": q}, {"role": "assistant", "content": text}]
    return text, mode
