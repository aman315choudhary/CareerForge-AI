"""Skill Gap Analysis using a Weighted Decision Matrix (WDM).

Each skill the target career requires is scored on four criteria:
  importance (to the role), gap (how far the student is from the required level),
  demand (market demand), ease (how quickly it can be learned: quick wins rank higher).
Priority = weighted sum of the normalised criteria. Skills already at the required level get priority 0.
"""
from taxonomy import SKILLS, CAREERS

DEFAULT_WEIGHTS = {"importance": 0.35, "gap": 0.35, "demand": 0.15, "ease": 0.15}


def coverage(skills, career):
    """Importance-weighted share of required skill level the student already has (0..1)."""
    reqs = CAREERS[career]
    total = sum(imp for _, imp in reqs.values())
    got = sum(imp * min(skills.get(s, 0) / req, 1.0) for s, (req, imp) in reqs.items())
    return got / total


def skill_gap_analysis(skills, career, weights=None):
    w = weights or DEFAULT_WEIGHTS
    rows = []
    for s, (req, imp) in CAREERS[career].items():
        lvl = skills.get(s, 0)
        gap = max(req - lvl, 0) / req
        meta = SKILLS[s]
        priority = (w["importance"] * imp / 5 + w["gap"] * gap +
                    w["demand"] * meta["demand"] / 5 + w["ease"] * meta["ease"] / 5) if gap > 0 else 0.0
        rows.append({
            "skill": s, "current": lvl, "required": req, "importance": imp,
            "gap": round(gap, 2), "priority": round(priority, 3),
            "status": "Met" if gap == 0 else ("Critical" if gap >= 0.5 and imp >= 4 else "Gap"),
        })
    rows.sort(key=lambda r: r["priority"], reverse=True)
    return rows
