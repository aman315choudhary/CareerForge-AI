"""Validation experiments on the synthetic cohort. Produces results.json and figures/*.png."""
import copy
import json
import os
import numpy as np
from scipy.stats import kendalltau, spearmanr
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve, accuracy_score, f1_score
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from generate_data import generate
from taxonomy import CAREERS
from gap import coverage, skill_gap_analysis, DEFAULT_WEIGHTS
from roadmap import build_roadmap
from readiness import readiness_score, failure_analysis
from resume import resume_score
from projects import recommend_projects
from twin import CareerTwin

SEED = 42
N = 200                      # larger cohort than the dashboard demo so that estimates are stable
rng = np.random.default_rng(SEED)
students = generate(N, seed=SEED)
os.makedirs("figures", exist_ok=True)
R = {"n_students": N}

y = np.array([s.meta["placed"] for s in students])
R["placement_rate"] = round(float(y.mean()), 3)
R["archetype_counts"] = {a: sum(s.meta["archetype"] == a for s in students) for a in ["strong", "average", "weak", "mismatched"]}

# ---- 1. Placement readiness vs ML baselines -------------------------------------------------------------
score = np.array([readiness_score(s)["score"] for s in students])
X = np.array([[coverage(s.skills, s.target_career), s.cgpa, len(s.projects), sum(p["complexity"] for p in s.projects),
               s.internship_months, s.leetcode_solved, s.github_repos, s.communication, len(s.certifications)]
              for s in students])
models = {"Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
          "Random Forest": RandomForestClassifier(n_estimators=200, random_state=SEED, min_samples_leaf=3)}
cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=SEED)
folds = list(cv.split(X, y))
res = {"Weighted readiness score": {"auc": [], "acc": [], "f1": []}}
for name in models:
    res[name] = {"auc": [], "acc": [], "f1": []}
for tr, te in folds:
    sc = score[te]
    res["Weighted readiness score"]["auc"].append(roc_auc_score(y[te], sc))
    pred = (sc >= 60).astype(int)
    res["Weighted readiness score"]["acc"].append(accuracy_score(y[te], pred))
    res["Weighted readiness score"]["f1"].append(f1_score(y[te], pred))
    for name, m in models.items():
        m.fit(X[tr], y[tr])
        p = m.predict_proba(X[te])[:, 1]
        res[name]["auc"].append(roc_auc_score(y[te], p))
        res[name]["acc"].append(accuracy_score(y[te], (p >= 0.5).astype(int)))
        res[name]["f1"].append(f1_score(y[te], (p >= 0.5).astype(int)))
R["readiness_comparison"] = {k: {m: [round(float(np.mean(v)), 3), round(float(np.std(v)), 3)] for m, v in d.items()}
                             for k, d in res.items()}

# threshold sweep for the weighted score (so the 'ready' cut-off is justified, not assumed)
sweep = {}
for th in [40, 50, 55, 60, 65, 70]:
    pred = (score >= th).astype(int)
    sweep[th] = {"acc": round(accuracy_score(y, pred), 3), "f1": round(f1_score(y, pred), 3)}
R["threshold_sweep"] = sweep
R["placement_rate_by_band"] = {}
for b in ["Early Stage", "Developing", "Nearly Ready", "Placement Ready"]:
    idx = [i for i, s in enumerate(students) if readiness_score(s)["band"] == b]
    R["placement_rate_by_band"][b] = {"n": len(idx), "placed": round(float(y[idx].mean()), 3) if idx else None}

plt.figure(figsize=(4.2, 3.6))
plt.plot(*roc_curve(y, score)[:2], label=f"Weighted score (AUC {roc_auc_score(y, score):.2f})", color="#1f77b4", lw=2)
skf = StratifiedKFold(5, shuffle=True, random_state=SEED)
for name, col in zip(models, ["#d95f02", "#7570b3"]):
    p = cross_val_predict(models[name], X, y, cv=skf, method="predict_proba")[:, 1]
    plt.plot(*roc_curve(y, p)[:2], label=f"{name} (AUC {roc_auc_score(y, p):.2f})", color=col, lw=1.6, ls="--")
plt.plot([0, 1], [0, 1], color="grey", lw=0.8, ls=":")
plt.xlabel("False positive rate"); plt.ylabel("True positive rate"); plt.legend(fontsize=7, loc="lower right")
plt.tight_layout(); plt.savefig("figures/fig_roc.png", dpi=200); plt.close()

plt.figure(figsize=(4.2, 3.2))
plt.hist(score[y == 1], bins=14, alpha=0.7, label="Placed", color="#1b9e77")
plt.hist(score[y == 0], bins=14, alpha=0.7, label="Not placed", color="#d95f02")
plt.xlabel("Placement readiness score"); plt.ylabel("Students"); plt.legend(fontsize=8)
plt.tight_layout(); plt.savefig("figures/fig_readiness_dist.png", dpi=200); plt.close()

# ---- 2. Skill-gap WDM weight sensitivity ----------------------------------------------------------------
base = np.array(list(DEFAULT_WEIGHTS.values()))
overlaps, taus = [], []
for s in students[:100]:
    ref = [r for r in skill_gap_analysis(s.skills, s.target_career) if r["gap"] > 0]
    if len(ref) < 4:
        continue
    ref_rank = [r["skill"] for r in ref]
    for _ in range(20):
        w = rng.dirichlet(base * 40)
        pert = dict(zip(DEFAULT_WEIGHTS, w))
        alt = [r for r in skill_gap_analysis(s.skills, s.target_career, pert) if r["gap"] > 0]
        alt_rank = [r["skill"] for r in alt]
        overlaps.append(len(set(ref_rank[:3]) & set(alt_rank[:3])) / 3)
        pos = {k: i for i, k in enumerate(alt_rank)}
        taus.append(kendalltau(range(len(ref_rank)), [pos[k] for k in ref_rank])[0])
R["wdm_sensitivity"] = {"top3_overlap_mean": round(float(np.mean(overlaps)), 3),
                        "kendall_tau_mean": round(float(np.nanmean(taus)), 3), "perturbations": len(overlaps)}

# ---- 3. Resume intelligence -----------------------------------------------------------------------------
rs = np.array([resume_score(s.resume_text, s.target_career)["score"] for s in students])
q = np.array([{"poor": 0, "ok": 1, "good": 2}[s.meta["resume_quality"]] for s in students])
R["resume"] = {"mean_by_quality": {k: round(float(rs[q == v].mean()), 1) for k, v in [("poor", 0), ("ok", 1), ("good", 2)]},
               "spearman_with_quality": round(float(spearmanr(rs, q)[0]), 3)}
plt.figure(figsize=(4.2, 3.2))
plt.boxplot([rs[q == 0], rs[q == 1], rs[q == 2]], tick_labels=["Poor", "Average", "Good"], patch_artist=True,
            boxprops=dict(facecolor="#cfe2f3"), medianprops=dict(color="#1f3a5f"))
plt.xlabel("Resume quality (generated label)"); plt.ylabel("Resume Intelligence score")
plt.tight_layout(); plt.savefig("figures/fig_resume.png", dpi=200); plt.close()

# ---- 4. Inverse thinking: failure modes vs outcome --------------------------------------------------------
nflags = np.array([sum(f["triggered"] for f in failure_analysis(s, rs[i])) for i, s in enumerate(students)])
R["failure_modes"] = {"spearman_flags_vs_placed": round(float(spearmanr(nflags, y)[0]), 3),
                      "placement_rate_by_flags": {}}
labels, rates = [], []
for k, lab in [((0, 1), "0-1"), ((2, 3), "2-3"), ((4, 5), "4-5"), ((6, 7), "6-7")]:
    idx = np.where((nflags >= k[0]) & (nflags <= k[1]))[0]
    R["failure_modes"]["placement_rate_by_flags"][lab] = {"n": int(len(idx)), "placed": round(float(y[idx].mean()), 3) if len(idx) else None}
    if len(idx):
        labels.append(lab); rates.append(100 * y[idx].mean())
trig = {fid: round(float(np.mean([next(f for f in failure_analysis(s, rs[i]) if f["id"] == fid)["triggered"]
                                  for i, s in enumerate(students)])), 3) for fid in ["F1", "F2", "F3", "F4", "F5", "F6", "F7"]}
R["failure_modes"]["trigger_rate"] = trig
plt.figure(figsize=(4.2, 3.2))
plt.bar(labels, rates, color="#4c78a8")
plt.xlabel("Number of failure modes triggered"); plt.ylabel("Placement rate (%)")
plt.tight_layout(); plt.savefig("figures/fig_failure_flags.png", dpi=200); plt.close()

# ---- 5. Roadmap and project advisor: projected effect --------------------------------------------------
full, gains, rm_hours = 0, [], []
cover_top3, proj_gain = [], []
for s in students:
    before = readiness_score(s)["score"]
    rm = build_roadmap(s.skills, s.target_career, s.semester)
    full += int(not rm["unscheduled"])
    rm_hours.append(rm["total_hours"])
    sim = CareerTwin.from_dict(copy.deepcopy(s.to_dict()))
    for sk in rm["scheduled_skills"]:
        req = CAREERS[s.target_career].get(sk, (2, 0))[0]
        sim.skills[sk] = max(sim.skills.get(sk, 0), req)
    gains.append(readiness_score(sim)["score"] - before)

    gaps = [r["skill"] for r in skill_gap_analysis(s.skills, s.target_career) if r["gap"] > 0][:3]
    recs = recommend_projects(s.skills, s.target_career, [p["title"] for p in s.projects], k=3)
    if gaps and recs:
        covered = set(sk for r in recs for sk in r["closes_gaps"])
        cover_top3.append(len(covered & set(gaps)) / len(gaps))
        top = recs[0]
        sim2 = CareerTwin.from_dict(copy.deepcopy(s.to_dict()))
        sim2.projects.append({"title": top["title"], "skills": [], "complexity": top["difficulty"]})
        for sk in top["closes_gaps"]:
            sim2.skills[sk] = sim2.skills.get(sk, 0) + 1
        proj_gain.append(readiness_score(sim2)["score"] - before)
R["roadmap"] = {"fully_scheduled_before_graduation": round(full / N, 3), "mean_total_hours": round(float(np.mean(rm_hours)), 1),
                "projected_readiness_gain_mean": round(float(np.mean(gains)), 1)}
R["project_advisor"] = {"top3_gap_coverage_mean": round(float(np.mean(cover_top3)), 3),
                        "projected_gain_from_top_pick_mean": round(float(np.mean(proj_gain)), 1)}

with open("results.json", "w") as f:
    json.dump(R, f, indent=2)
print(json.dumps(R, indent=2))
