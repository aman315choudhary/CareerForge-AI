"""Explainable Placement Readiness score plus Inverse-Thinking failure analysis."""
from gap import coverage

WEIGHTS = {"skills": 0.35, "academics": 0.15, "projects": 0.15, "experience": 0.10,
           "communication": 0.10, "coding": 0.10, "certifications": 0.05}

BANDS = [(75, "Placement Ready"), (60, "Nearly Ready"), (40, "Developing"), (0, "Early Stage")]


def _clip(x):
    return max(0.0, min(1.0, x))


def components(t):
    """Each component is normalised to 0..1."""
    proj_pts = sum(p.get("complexity", 1) for p in t.projects)
    return {
        "skills": coverage(t.skills, t.target_career),
        "academics": _clip((t.cgpa - 5.0) / 5.0),
        "projects": _clip(proj_pts / 6.0),
        "experience": _clip(t.internship_months / 6.0),
        "communication": _clip(t.communication / 10.0),
        "coding": _clip(0.7 * min(t.leetcode_solved / 250, 1) + 0.3 * min(t.github_repos / 10, 1)),
        "certifications": _clip(len(t.certifications) / 3.0),
    }


def readiness_score(t):
    comp = components(t)
    contrib = {k: round(100 * WEIGHTS[k] * v, 1) for k, v in comp.items()}
    score = round(sum(contrib.values()), 1)
    band = next(name for cut, name in BANDS if score >= cut)
    # largest shortfall = weight * (1 - value): what would add the most points
    headroom = {k: round(100 * WEIGHTS[k] * (1 - v), 1) for k, v in comp.items()}
    return {"score": score, "band": band, "components": {k: round(v, 2) for k, v in comp.items()},
            "contributions": contrib, "headroom": dict(sorted(headroom.items(), key=lambda kv: -kv[1]))}


# Inverse Thinking: "How would a student guarantee placement failure?" -> each answer is a checkable failure mode.
FAILURE_MODES = [
    ("F1", "Core skill gaps", lambda t, c, r: c["skills"] < 0.55,
     "Role-critical skills are well below the required level. Start with the top items in the skill gap analysis."),
    ("F2", "No project evidence", lambda t, c, r: len(t.projects) < 2,
     "Fewer than two projects. Build at least two end-to-end projects aligned with the target role."),
    ("F3", "No real-world exposure", lambda t, c, r: t.internship_months < 2,
     "No meaningful internship. Pursue an internship, open-source contribution or freelance project."),
    ("F4", "Weak communication", lambda t, c, r: t.communication < 5.5,
     "Communication score is low. Practise mock interviews and structured explanations (STAR format)."),
    ("F5", "Little coding practice", lambda t, c, r: t.leetcode_solved < 60,
     "Few practice problems solved. Aim for steady daily practice on core data structures."),
    ("F6", "Low academic score", lambda t, c, r: t.cgpa < 6.5,
     "CGPA is below common eligibility cut-offs. Offset it with strong projects and skills."),
    ("F7", "Weak resume", lambda t, c, r: r is not None and r < 50,
     "Resume scores poorly. Add measurable results, strong action verbs and role keywords."),
]


def failure_analysis(t, resume_score=None):
    comp = components(t)
    out = []
    for fid, name, rule, advice in FAILURE_MODES:
        out.append({"id": fid, "mode": name, "triggered": bool(rule(t, comp, resume_score)), "advice": advice})
    return out
