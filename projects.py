"""Project Advisor: ranks catalog projects by how much prioritised gap they close, scaled by feasibility."""
from taxonomy import PROJECT_CATALOG
from gap import skill_gap_analysis


def recommend_projects(skills, career, done_titles=(), k=3):
    gaps = {r["skill"]: r["priority"] for r in skill_gap_analysis(skills, career) if r["gap"] > 0}
    out = []
    for p in PROJECT_CATALOG:
        if p["title"] in done_titles:
            continue
        covered = [s for s in p["skills"] if s in gaps]
        if not covered:
            continue
        value = sum(gaps[s] for s in covered)
        mean_lvl = sum(skills.get(s, 0) for s in p["skills"]) / len(p["skills"])
        feasibility = min(1.0, (mean_lvl + 1.5) / (p["difficulty"] + 1.5))   # harder projects need a stronger base
        fit = 1.0 if career in p["careers"] else 0.6
        out.append({
            "title": p["title"], "desc": p["desc"], "difficulty": p["difficulty"],
            "closes_gaps": covered, "score": round(value * feasibility * fit, 3),
            "why": f"Closes {len(covered)} gap skill(s): {', '.join(covered)}. "
                   f"{'Matches' if fit == 1 else 'Partly matches'} the {career} path; "
                   f"{'comfortable' if feasibility >= 0.9 else 'stretch'} at your current level.",
        })
    out.sort(key=lambda r: r["score"], reverse=True)
    return out[:k]
