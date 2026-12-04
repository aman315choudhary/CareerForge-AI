"""CareerForge AI dashboard. Run with:  streamlit run app.py"""
import json
import os
import pandas as pd
import streamlit as st

from twin import CareerTwin
from generate_data import generate
from taxonomy import CAREERS, SKILLS, PROJECT_CATALOG, CERT_POOL
from gap import skill_gap_analysis, DEFAULT_WEIGHTS
from engine import snapshot
from chatbot import reply, new_state, INTRO, CHIPS, INTERVIEW_CHIPS
from llm import LLM, DEFAULT_MODELS
from onboarding import read_resume, parse_resume
from ats import ats_match
import ui

st.set_page_config(page_title="CareerForge AI", page_icon="logo_icon.png", layout="wide")
ui.inject()

# ---------------------------------------------------------------- state
if "twins" not in st.session_state:
    data = json.load(open("students.json")) if os.path.exists("students.json") else [s.to_dict() for s in generate(60)]
    st.session_state.twins = {d["student_id"]: CareerTwin.from_dict(d) for d in data}
    st.session_state.chat = {}
twins = st.session_state.twins

with st.sidebar:
    st.image("logo_main.png", width="stretch")
    mode = st.radio("Mode", ["My Career (student)", "Research: synthetic cohort"], key="mode")
student_mode = mode.startswith("My")
if not student_mode:
    st.caption("Research mode: validation on synthetic student profiles (no real student data).")


def onboarding():
    """Step 1-3 for a student: upload resume, review what was detected, create the twin."""
    _l, _m, _r = st.columns([1, 2, 1])
    _m.image("logo_main.png", width="stretch")
    ui.hero("Build your Career Digital Twin", "Upload your resume and get a personal readiness score, skill-gap ranking, semester roadmap and an ATS-style resume check.",
            ["PDF, DOCX or TXT", "Processed in this session only"])
    c1, c2, c3 = st.columns(3)
    for col, n, h, p in [(c1, 1, "Upload", "Drop your resume. We read sections, skills, projects and experience."),
                         (c2, 2, "Review", "Correct anything we got wrong. You stay in control of your twin."),
                         (c3, 3, "Get guidance", "Roadmap, readiness score, ATS match, projects and a mock interview.")]:
        col.markdown(f'<div class="step"><div class="n">{n}</div><b>{h}</b><p>{p}</p></div>', unsafe_allow_html=True)
    st.write("")
    up = st.file_uploader("Resume", type=["pdf", "docx", "txt"])
    if os.path.exists("samples/sample_resume.txt") and st.button("Or try a sample resume"):
        st.session_state.parsed = parse_resume(open("samples/sample_resume.txt", encoding="utf-8").read())
        st.session_state.parsed_name = "sample"
    if up is not None and st.session_state.get("parsed_name") != up.name + str(up.size):
        try:
            txt = read_resume(up.name, up.getvalue())
            if len(txt.split()) < 30:
                st.error("Could not read enough text. If this is a scanned PDF, upload a DOCX/TXT or a text-based PDF.")
            else:
                st.session_state.parsed = parse_resume(txt)
                st.session_state.parsed_name = up.name + str(up.size)
        except Exception as e:                                   # noqa: BLE001
            st.error(f"Could not read this file ({e}). Try another format.")
    p = st.session_state.get("parsed")
    if not p:
        st.info("Waiting for a resume. Nothing is stored beyond this browser session.")
        return
    st.success("Detected sections: " + ", ".join(p["sections_found"] or ["none"]) +
               ". A resume cannot prove skill level, so levels are estimates capped at 4. Please correct anything wrong.")
    with st.form("review"):
        c1, c2, c3 = st.columns(3)
        name = c1.text_input("Name", p["name"] or "Student")
        target = c2.selectbox("Target career", list(CAREERS), index=list(CAREERS).index(p["suggested_career"]))
        sem = c3.slider("Current semester", 1, 8, int(p["semester"] or 5))
        d1, d2, d3, d4 = st.columns(4)
        cg = d1.number_input("CGPA", 0.0, 10.0, float(p["cgpa"] or 7.0), 0.1)
        im = d2.number_input("Internship months", 0, 24, int(p["internship_months"]))
        lc = d3.number_input("Practice problems solved", 0, 2000, int(p["leetcode_solved"] or 0))
        gh = d4.number_input("GitHub repos", 0, 200, int(p["github_repos"] or len(p["projects"])))
        comm = st.slider("Communication skills (self-rating, 0-10)", 0.0, 10.0, 5.0, 0.5,
                         help="Not visible on a resume, so we ask. Be honest; the mock interview can help calibrate it.")
        st.write("**Skills** (edit levels 0-5)")
        sk_df = pd.DataFrame([{"Skill": k, "Level": int(v), "Evidence": p["evidence"][k]} for k, v in
                              sorted(p["skills"].items(), key=lambda kv: -kv[1])])
        sk_ed = st.data_editor(sk_df, hide_index=True, width="stretch", disabled=["Skill", "Evidence"],
                               column_config={"Level": st.column_config.NumberColumn(min_value=0, max_value=5, step=1)})
        st.write("**Projects** (add, edit or delete rows; skills comma-separated, complexity 1-3)")
        pr_df = pd.DataFrame([{"Title": x["title"], "Skills": ", ".join(x["skills"]), "Complexity": x["complexity"]}
                              for x in p["projects"]], columns=["Title", "Skills", "Complexity"]).astype({"Complexity": int})
        pr_ed = st.data_editor(pr_df, num_rows="dynamic", hide_index=True, width="stretch",
                               column_config={"Complexity": st.column_config.NumberColumn(min_value=1, max_value=3, step=1)})
        certs = st.text_area("Certifications (one per line)", "\n".join(p["certifications"]))
        go = st.form_submit_button("Create my Career Digital Twin", type="primary")
    if go:
        projs = []
        for _, r in pr_ed.iterrows():
            title = str(r["Title"] or "").strip()
            if not title or title == "None":
                continue
            sk = [x.strip() for x in str(r["Skills"] or "").split(",") if x.strip() in SKILLS]
            projs.append({"title": title, "skills": sk, "complexity": int(r["Complexity"] or 1)})
        skills = {r["Skill"]: int(r["Level"]) for _, r in sk_ed.iterrows()}
        tw = CareerTwin(student_id="ME", name=name, target_career=target, semester=int(sem), cgpa=float(cg), skills=skills,
                        projects=projs, certifications=[c.strip() for c in certs.splitlines() if c.strip()],
                        internship_months=int(im), leetcode_solved=int(lc), github_repos=int(gh),
                        communication=float(comm), resume_text=p["text"])
        tw.log_event("Twin created from uploaded resume")
        st.session_state.my_twin = tw
        st.session_state.chat.pop("ME", None)
        st.rerun()


if student_mode:
    if "my_twin" not in st.session_state:
        onboarding()
        st.stop()
    t = st.session_state.my_twin
    sid = "ME"
else:
    pass

# ---------------------------------------------------------------- sidebar: choose + update the twin
with st.sidebar:
    if student_mode:
        st.markdown(f"**{t.name}** · {t.target_career}")
        if st.button("Upload a different resume"):
            for k in ("my_twin", "parsed", "parsed_name"):
                st.session_state.pop(k, None)
            st.rerun()
    else:
        sid = st.selectbox("Student", list(twins), format_func=lambda k: f"{k} · {twins[k].name} · {twins[k].target_career}")
        t = twins[sid]
    new_target = st.selectbox("Target career", list(CAREERS), index=list(CAREERS).index(t.target_career))
    if new_target != t.target_career:
        t.update_profile(target_career=new_target)

    st.subheader("Update the twin")
    with st.expander("Skill level", expanded=False):
        sk = st.selectbox("Skill", list(SKILLS), key="sk_sel")
        lvl = st.slider("Level (0-5)", 0, 5, int(t.skills.get(sk, 0)), key=f"lvl_{sid}_{sk}")
        if st.button("Save skill"):
            t.update_skill(sk, lvl)
    with st.expander("Add project", expanded=False):
        ptitle = st.selectbox("Catalog project", [p["title"] for p in PROJECT_CATALOG], key="proj_sel")
        if st.button("Add project"):
            p = next(p for p in PROJECT_CATALOG if p["title"] == ptitle)
            t.add_project(p["title"], p["skills"], p["difficulty"])
    with st.expander("Add certification", expanded=False):
        cert = st.selectbox("Certification", CERT_POOL, key="cert_sel")
        if st.button("Add certification"):
            t.add_certification(cert)
    with st.expander("Profile numbers", expanded=False):
        cg = st.number_input("CGPA", 0.0, 10.0, float(t.cgpa), 0.1, key=f"cg_{sid}")
        cm = st.slider("Communication (0-10)", 0.0, 10.0, float(t.communication), 0.5, key=f"cm_{sid}")
        lc = st.number_input("Problems solved", 0, 2000, int(t.leetcode_solved), key=f"lc_{sid}")
        im = st.number_input("Internship months", 0, 24, int(t.internship_months), key=f"im_{sid}")
        sem = st.slider("Current semester", 1, 8, int(t.semester), key=f"sem_{sid}")
        if st.button("Save profile"):
            t.update_profile(cgpa=cg, communication=cm, leetcode_solved=int(lc), internship_months=int(im), semester=sem)

hours = st.sidebar.slider("Study hours per semester", 40, 300, 120, 10)

with st.sidebar.expander("Chatbot LLM (optional, free tier)"):
    prov = st.selectbox("Provider", ["Offline (rules only)", "Gemini", "Groq"], key="llm_prov")
    pname = {"Gemini": "gemini", "Groq": "groq"}.get(prov)
    api_key = st.text_input("API key", type="password", key="llm_key", disabled=pname is None,
                            help="Kept only in this browser session. Or set GEMINI_API_KEY / GROQ_API_KEY as an environment variable.")
    model = st.text_input("Model", DEFAULT_MODELS.get(pname, ""), key=f"llm_model_{pname}", disabled=pname is None)
llm = LLM(pname, api_key or None, model or None) if pname else None
with st.sidebar:
    st.divider()
    st.caption("An academic project at")
    st.image("dau_logo.png", width=170)
snap = snapshot(t, hours_per_sem=hours)
r = snap["readiness"]

tab_names = ["Overview", "Skill Gap", "Roadmap", "Resume", "Projects", "Risks", "Chatbot"] + ([] if student_mode else ["Cohort Validation"])
tabs = st.tabs(tab_names)

# ---------------------------------------------------------------- overview
with tabs[0]:
    bc = ui.BAND_COLOR[r["band"]]
    ui.hero(f"Hello, {t.name.split()[0] if t.name else 'there'}", f"Your Career Digital Twin for {t.target_career}",
            [f"Semester {t.semester}", f"CGPA {t.cgpa}", f"{len(t.projects)} projects", f"{t.internship_months} internship months"],
            badge=(f"{r['score']}", r["band"]), badge_color=bc)
    c1, c2, c3, c4 = st.columns(4)
    cov = snap["career_fit"][t.target_career]
    ui.kpi(c1, "Placement readiness", f"{r['score']} / 100", r["band"], r["score"], bc)
    ui.kpi(c2, "Skill coverage", f"{cov:.0%}", f"for {t.target_career}", cov * 100, ui.TEAL)
    ui.kpi(c3, "Resume score", f"{snap['resume']['score']}", "quality of the resume itself", snap["resume"]["score"], ui.NAVY)
    ui.kpi(c4, "Problems solved", f"{t.leetcode_solved}", f"{t.github_repos} repositor{'y' if t.github_repos == 1 else 'ies'}", min(100, t.leetcode_solved / 2.5), ui.ORANGE)
    st.write("")
    left, right = st.columns([1.1, 1])
    with left:
        st.markdown('<div class="sec">Where the score comes from</div>', unsafe_allow_html=True)
        ui.hbar({k.title(): float(v) for k, v in r["contributions"].items()}, ui.TEAL, fmt=".1f")
        st.caption("Points earned per component. Weights: " + ", ".join(f"{k} {int(v * 100)}%" for k, v in
                   {"skills": .35, "academics": .15, "projects": .15, "experience": .10, "communication": .10, "coding": .10, "certifications": .05}.items()))
    with right:
        st.markdown('<div class="sec">Fit with each career path</div>', unsafe_allow_html=True)
        ui.hbar({k: round(v * 100) for k, v in snap["career_fit"].items()}, ui.NAVY, vmax=100, fmt=".0f")
        st.caption("Skill coverage (%) against each path's required skills.")
    st.markdown('<div class="sec">Update history</div>', unsafe_allow_html=True)
    if t.history:
        st.dataframe(pd.DataFrame(t.history).iloc[::-1], width="stretch", hide_index=True)
    else:
        st.info("No updates yet. Use the sidebar to update skills, projects or certifications and watch readiness change.")

# ---------------------------------------------------------------- skill gap
with tabs[1]:
    st.markdown('<div class="sec">Skill gap analysis (Weighted Decision Matrix)</div>', unsafe_allow_html=True)
    with st.expander("Adjust decision-matrix weights"):
        cols = st.columns(4)
        raw = {k: cols[i].slider(k.title(), 0.0, 1.0, float(v), 0.05, key=f"w_{k}") for i, (k, v) in enumerate(DEFAULT_WEIGHTS.items())}
        tot = sum(raw.values()) or 1.0
        wts = {k: v / tot for k, v in raw.items()}
        st.caption("Weights are normalised to sum to 1. Priority = weighted sum of importance, gap size, market demand and ease of learning.")
    rows = skill_gap_analysis(t.skills, t.target_career, wts)
    df = pd.DataFrame(rows)
    st.dataframe(df, width="stretch", hide_index=True)
    ui.grouped(df, "skill", ["current", "required"], [ui.TEAL, ui.NAVY])

# ---------------------------------------------------------------- roadmap
with tabs[2]:
    st.markdown('<div class="sec">Semester-wise roadmap</div>', unsafe_allow_html=True)
    rm = snap["roadmap"]
    st.caption(f"{rm['total_hours']} study hours needed in total; budget {hours} h per semester.")
    for sem, items in rm["plan"].items():
        if items:
            with st.expander(f"Semester {sem} · {sum(i['hours'] for i in items)} h", expanded=True):
                st.dataframe(pd.DataFrame(items)[["skill", "hours", "target_level", "resource", "milestone"]],
                             width="stretch", hide_index=True)
    if rm["unscheduled"]:
        st.warning("Not enough semesters left for: " + ", ".join(u["skill"] for u in rm["unscheduled"]) +
                   ". Increase the weekly hours (sidebar) or narrow the target.")
    if not any(rm["plan"].values()):
        st.success("No gaps to schedule for this career path.")

# ---------------------------------------------------------------- resume
with tabs[3]:
    sub_score, sub_ats = st.tabs(["Resume score", "ATS match to a job"])
    with sub_score:
        txt = st.text_area("Resume text (edit and re-analyse)", t.resume_text, height=240, key=f"resume_{sid}")
        rs = snapshot(t, hours_per_sem=hours, resume_text=txt)["resume"]
        a, b = st.columns([1, 2])
        with a:
            ui.gauge(rs["score"], ui.NAVY, "Resume score")
        with b:
            ui.hbar({k.replace("_", " ").title(): round(v * 100) for k, v in rs["breakdown"].items()}, ui.TEAL, vmax=100)
        st.markdown('<div class="sec">Skills detected</div>', unsafe_allow_html=True)
        st.markdown(ui.chips(rs["found_skills"], "ok"), unsafe_allow_html=True)
        st.markdown('<div class="sec">Suggestions</div>', unsafe_allow_html=True)
        for sg in rs["suggestions"] or ["Looks solid."]:
            st.write(f"- {sg}")
        if st.button("Save resume to twin"):
            t.update_profile(resume_text=txt)
    with sub_ats:
        st.caption("Paste or upload a job description and see how an applicant tracking system would read your resume against it. "
                   "This is an explainable estimate, not the exact score any company's ATS would give.")
        src = st.radio("Job description", ["Paste text", "Upload file", "Use a sample"], horizontal=True, key=f"jdsrc_{sid}")
        jd_text = ""
        if src == "Paste text":
            jd_text = st.text_area("Paste the job description", height=200, key=f"jdpaste_{sid}")
        elif src == "Upload file":
            jf = st.file_uploader("Job description (PDF, DOCX or TXT)", type=["pdf", "docx", "txt"], key=f"jdfile_{sid}")
            if jf is not None:
                try:
                    jd_text = read_resume(jf.name, jf.getvalue())
                except Exception as e:                           # noqa: BLE001
                    st.error(f"Could not read this file ({e}).")
        else:
            fn = {"Data Scientist": "data_scientist", "ML Engineer": "ml_engineer", "Data Analyst": "data_analyst", "Software Developer": "software_developer"}
            pick = st.selectbox("Sample role", list(fn), index=list(fn).index(t.target_career), key=f"jdpick_{sid}")
            path = f"samples/jd_{fn[pick]}.txt"
            if os.path.exists(path):
                jd_text = open(path, encoding="utf-8").read()
                with st.expander("Show the sample job description"):
                    st.write(jd_text)
        resume_for_ats = t.resume_text
        if len(jd_text.split()) < 15:
            st.info("Add a job description (at least a few lines) to run the match.")
        elif len(resume_for_ats.split()) < 30:
            st.warning("The resume text saved in your twin is too short to analyse.")
        else:
            res = ats_match(resume_for_ats, jd_text, t.internship_months)
            col = {"Strong match": ui.GREEN, "Good match": ui.TEAL, "Fair match": ui.ORANGE, "Low match": ui.RED}[res["band"]]
            g, parts = st.columns([1, 2])
            with g:
                ui.gauge(res["score"], col, res["band"])
            with parts:
                names = {"hard_skills": "Required skills", "other_keywords": "Other keywords", "text_similarity": "Text similarity",
                         "format": "ATS-friendly format", "requirements": "Degree / experience"}
                ui.hbar({names[k]: round(v * 100) for k, v in res["parts"].items()}, col, vmax=100)
                st.caption("Weights: " + ", ".join(f"{names[k]} {int(w * 100)}%" for k, w in res["weights"].items() if w))
            c1, c2 = st.columns(2)
            with c1:
                st.markdown('<div class="sec">Skills you match</div>', unsafe_allow_html=True)
                st.markdown(ui.chips(res["matched"], "ok"), unsafe_allow_html=True)
                st.markdown('<div class="sec">Keywords found</div>', unsafe_allow_html=True)
                st.markdown(ui.chips(res["extra_hit"], "kw"), unsafe_allow_html=True)
            with c2:
                st.markdown('<div class="sec">Must-have skills missing</div>', unsafe_allow_html=True)
                st.markdown(ui.chips(res["must_missing"], "must"), unsafe_allow_html=True)
                st.markdown('<div class="sec">Other skills missing</div>', unsafe_allow_html=True)
                st.markdown(ui.chips([m for m in res["missing"] if m not in res["must_missing"]], "miss"), unsafe_allow_html=True)
            st.markdown('<div class="sec">Format and requirement checks</div>', unsafe_allow_html=True)
            ui.checklist(res["format_checks"] + res["requirement_checks"])
            st.markdown('<div class="sec">What to do next</div>', unsafe_allow_html=True)
            for sg in res["suggestions"] or ["Your resume already matches this job description well."]:
                st.write(f"- {sg}")
            st.caption("Only add a skill to your resume if you really have it. Missing items are signals of where to learn or show evidence, not words to paste in.")

# ---------------------------------------------------------------- projects
with tabs[4]:
    st.markdown('<div class="sec">Project advisor</div>', unsafe_allow_html=True)
    if not snap["projects"]:
        st.info("No catalog project closes your current gaps.")
    for p in snap["projects"]:
        with st.container(border=True):
            st.markdown(f"**{p['title']}** · difficulty {p['difficulty']}/3 · match score {p['score']}")
            st.write(p["desc"])
            st.caption(p["why"])
            if st.button("Mark as completed", key=f"done_{sid}_{p['title']}"):
                src = next(x for x in PROJECT_CATALOG if x["title"] == p["title"])
                t.add_project(src["title"], src["skills"], src["difficulty"])
                st.rerun()

# ---------------------------------------------------------------- risks
with tabs[5]:
    st.markdown('<div class="sec">Placement failure analysis (Inverse Thinking)</div>', unsafe_allow_html=True)
    st.caption("We asked: how would a student guarantee failing placements? Each answer became a check below.")
    st.dataframe(pd.DataFrame([{"Failure mode": f["mode"], "Triggered": "Yes" if f["triggered"] else "No"} for f in snap["failures"]]),
                 width="stretch", hide_index=True)
    for f in snap["failures"]:
        if f["triggered"]:
            st.warning(f"**{f['mode']}.** {f['advice']}")

# ---------------------------------------------------------------- chatbot
with tabs[6]:
    st.markdown('<div class="sec">Career assistant</div>', unsafe_allow_html=True)
    store = st.session_state.chat.setdefault(sid, {"msgs": [{"role": "assistant", "content": INTRO}], "state": new_state(), "mode": None})
    ready = llm is not None and llm.ready
    st.caption("Understanding: " + (f"LLM ({llm.label}) with rule-based fallback" if ready else "offline rules (add a free Gemini or Groq key in the sidebar for open-ended questions)")
               + ". All scores and profile updates are computed by code, never by the LLM."
               + (f"  Last reply: {store['mode']}." if store["mode"] else ""))
    for m in store["msgs"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
    in_interview = bool(store["state"]["interview"])
    chips = INTERVIEW_CHIPS if in_interview else CHIPS
    cols = st.columns(len(chips))
    clicked = next((c for c, col in zip(chips, cols) if col.button(c, key=f"chip_{sid}_{c}", width="stretch")), None)
    q = st.chat_input("Answer the interview question..." if in_interview else "Ask, update your profile, run a what-if, or start a mock interview...") or clicked
    if q:
        store["msgs"].append({"role": "user", "content": q})
        ans, store["mode"] = reply(t, snap, store["state"], q, llm)
        if ready and llm.last_error:
            ans += f"\n\n*(LLM unavailable: {llm.last_error}. Used offline rules.)*"
        store["msgs"].append({"role": "assistant", "content": ans})
        st.rerun()

# ---------------------------------------------------------------- cohort validation
if not student_mode:
  with tabs[7]:
      st.subheader("Validation on the synthetic cohort")
      if os.path.exists("results.json"):
          res = json.load(open("results.json"))
          st.caption(f"{res['n_students']} synthetic students, overall placement rate {res['placement_rate']:.0%}.")
          cmp_ = pd.DataFrame({k: {m: f"{v[0]:.3f} ± {v[1]:.3f}" for m, v in d.items()} for k, d in res["readiness_comparison"].items()}).T
          st.write("**Readiness model comparison (5x5 repeated CV)**")
          st.dataframe(cmp_, width="stretch")
          cols = st.columns(2)
          for i, (f, cap) in enumerate([("fig_roc.png", "ROC curves"), ("fig_readiness_dist.png", "Readiness score by outcome"),
                                        ("fig_failure_flags.png", "Placement rate vs failure modes"), ("fig_resume.png", "Resume score vs quality")]):
              if os.path.exists(f"figures/{f}"):
                  cols[i % 2].image(f"figures/{f}", caption=cap)
      else:
          st.info("Run `python validate.py` to generate results.")
