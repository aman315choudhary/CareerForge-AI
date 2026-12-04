"""Runs every CareerForge module on one twin and returns a single snapshot dictionary."""
from taxonomy import CAREERS
from gap import skill_gap_analysis, coverage
from roadmap import build_roadmap
from readiness import readiness_score, failure_analysis
from resume import resume_score
from projects import recommend_projects


def snapshot(t, hours_per_sem=120, resume_text=None):
    rs = resume_score(resume_text if resume_text is not None else t.resume_text, t.target_career)
    return {
        "readiness": readiness_score(t),
        "gaps": skill_gap_analysis(t.skills, t.target_career),
        "roadmap": build_roadmap(t.skills, t.target_career, t.semester, hours_per_sem),
        "resume": rs,
        "projects": recommend_projects(t.skills, t.target_career, [p["title"] for p in t.projects]),
        "failures": failure_analysis(t, rs["score"]),
        "career_fit": {c: round(coverage(t.skills, c), 2) for c in CAREERS},
    }
