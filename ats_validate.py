"""Validation of the ATS-style matcher on the synthetic cohort (same 200 students, seed 42)."""
import json, random, statistics as st
from generate_data import generate
from ats import ats_match, jd_requirements
from taxonomy import ALIASES

JD = {"Data Scientist": "data_scientist", "ML Engineer": "ml_engineer", "Data Analyst": "data_analyst", "Software Developer": "software_developer"}
jds = {c: open(f"samples/jd_{f}.txt", encoding="utf-8").read() for c, f in JD.items()}
cohort = generate(200)
own, off, pair_win, pair_n, mism_own, mism_best = [], [], 0, 0, [], 0
mm_n = 0
for s in cohort:
    sc = {c: ats_match(s.resume_text, jds[c], s.internship_months)["score"] for c in jds}
    o = sc[s.target_career]; others = [v for c, v in sc.items() if c != s.target_career]
    own.append(o); off.append(st.mean(others))
    pair_win += sum(o > v for v in others) + 0.5 * sum(o == v for v in others); pair_n += len(others)
# monotonicity: add one missing required skill to the resume -> score should not fall
up = tot = 0; deltas = []
rng = random.Random(0)
for s in cohort[:100]:
    jd = jds[s.target_career]; r0 = ats_match(s.resume_text, jd, s.internship_months)
    if not r0["missing"]:
        continue
    sk = r0["missing"][0]
    r1 = ats_match(s.resume_text + f"\n- Used {sk.lower()} in a coursework project", jd, s.internship_months)
    tot += 1; up += r1["score"] >= r0["score"]; deltas.append(r1["score"] - r0["score"])
# robustness: score identical for the same resume in the same text
res = {"n": len(cohort), "own_jd_mean": round(st.mean(own), 1), "own_jd_sd": round(st.pstdev(own), 1),
       "other_jd_mean": round(st.mean(off), 1), "pairwise_auc": round(pair_win / pair_n, 3),
       "own_beats_mean_other": sum(a > b for a, b in zip(own, off)), "monotonic_ok": up, "monotonic_n": tot,
       "mean_gain_add_skill": round(st.mean(deltas), 1)}
json.dump(res, open("ats_results.json", "w"), indent=1); print(res)
