"""Semester-wise Career Roadmap: orders prioritised gaps by prerequisites and fits them into an hours budget."""
from taxonomy import SKILLS, PREREQ
from gap import skill_gap_analysis


def build_roadmap(skills, career, current_sem, hours_per_sem=120, last_sem=8, weights=None):
    gaps = [r for r in skill_gap_analysis(skills, career, weights) if r["gap"] > 0]
    need = {r["skill"]: dict(r) for r in gaps}
    prio = {r["skill"]: r["priority"] for r in gaps}
    primary = set(need)

    # pull in weak prerequisites (level < 2) as supporting skills
    stack = list(need)
    while stack:
        s = stack.pop()
        for p in PREREQ.get(s, []):
            if skills.get(p, 0) < 2 and p not in need:
                need[p] = {"skill": p, "current": skills.get(p, 0), "required": 2,
                           "gap": (2 - skills.get(p, 0)) / 2}
                prio[p] = 0.5
                stack.append(p)

    hours = {s: max(8, round(SKILLS[s]["hours"] * need[s]["gap"])) for s in need}

    # topological order, highest priority first among ready skills
    done, order, remaining = set(), [], set(need)
    while remaining:
        ready = [s for s in remaining if all(p not in need or p in done for p in PREREQ.get(s, []))]
        if not ready:
            ready = list(remaining)
        s = max(ready, key=lambda x: prio[x])
        order.append(s)
        done.add(s)
        remaining.discard(s)

    sems = list(range(min(current_sem, last_sem), last_sem + 1))
    plan = {sem: [] for sem in sems}
    unscheduled, idx, cap_left = [], 0, hours_per_sem
    for s in order:
        h = hours[s]
        while h > 0 and idx < len(sems):
            take = min(h, cap_left)
            plan[sems[idx]].append({
                "skill": s, "hours": take, "target_level": need[s]["required"],
                "resource": SKILLS[s]["res"], "supporting": s not in primary,
                "milestone": f"Show {s} in a small project or timed assessment",
            })
            h -= take
            cap_left -= take
            if cap_left == 0:
                idx += 1
                cap_left = hours_per_sem
        if h > 0:
            unscheduled.append({"skill": s, "hours": h})
    return {"plan": plan, "total_hours": sum(hours.values()), "unscheduled": unscheduled,
            "scheduled_skills": [s for s in order if s not in {u["skill"] for u in unscheduled}]}
