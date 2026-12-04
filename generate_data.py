"""Synthetic student generator. All profiles are simulated; no real student data is used.
The 'placed' outcome is drawn from a hidden noisy function (with an interaction term and random noise) that is
different from the readiness formula, so validation is not a pure re-computation of the scoring rule."""
import json
import math
import random
from taxonomy import SKILLS, CAREERS, PROJECT_CATALOG, CERT_POOL
from twin import CareerTwin
from gap import coverage

FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Ananya", "Ishaan", "Saanvi", "Vihaan", "Tara", "Arjun", "Nisha",
         "Dev", "Riya", "Yash", "Kiara", "Neil", "Pooja", "Aditya", "Sneha"]
LAST = ["Shah", "Mehta", "Patel", "Iyer", "Nair", "Singh", "Verma", "Joshi", "Rao", "Desai", "Kulkarni", "Bose"]
ARCH = {"strong": (0.25, 0.95), "average": (0.40, 0.70), "weak": (0.20, 0.40), "mismatched": (0.15, 0.30)}
GOOD_VERBS = ["Built", "Developed", "Implemented", "Designed", "Deployed", "Engineered"]
POOR_STARTS = ["Worked on", "Responsible for", "Helped in", "Was part of"]


def sigmoid(z):
    return 1 / (1 + math.exp(-z))


def make_resume(t, rng, quality):
    skills = [s for s, l in t.skills.items() if l >= 2]
    if quality == "poor":
        skills = rng.sample(skills, max(1, len(skills) // 2)) if skills else []
    lines = [t.name, ""]
    lines += ["Education", f"- B.Tech, CGPA {t.cgpa}", ""]
    if quality != "poor" or rng.random() < 0.5:
        lines += ["Skills", "- " + ", ".join(skills) if skills else "- ", ""]
    if t.projects and (quality != "poor" or rng.random() < 0.6):
        lines.append("Projects")
        for p in t.projects:
            sk = ", ".join(p["skills"][:3])
            if quality == "good":
                lines.append(f"- {rng.choice(GOOD_VERBS)} {p['title']} using {sk}, improving accuracy by {rng.randint(8, 30)}%")
            elif quality == "ok":
                verb = rng.choice(GOOD_VERBS + POOR_STARTS)
                tail = f", improving results by {rng.randint(5, 25)}%" if rng.random() < 0.4 else ""
                lines.append(f"- {verb} {p['title']} using {sk}{tail}")
            else:
                lines.append(f"- {rng.choice(POOR_STARTS)} {p['title']}")
        lines.append("")
    if t.internship_months > 0 and (quality != "poor" or rng.random() < 0.7):
        lines.append("Experience")
        if quality == "good":
            lines.append(f"- Automated reporting for {rng.randint(3, 12)} teams, saving {rng.randint(5, 20)} hours per week")
        elif quality == "ok":
            lines.append("- Developed internal tools and reports during internship")
        else:
            lines.append("- Responsible for assisting the team")
        lines.append("")
    if t.certifications and quality != "poor":
        lines += ["Certifications"] + [f"- {c}" for c in t.certifications] + [""]
    return "\n".join(lines)


def make_student(i, rng):
    arch = rng.choices(list(ARCH), weights=[v[0] for v in ARCH.values()])[0]
    career = rng.choice(list(CAREERS))
    f = ARCH[arch][1]
    skills = {s: rng.choice([0, 0, 1, 1, 2]) for s in SKILLS}
    for s, (req, _) in CAREERS[career].items():
        skills[s] = int(min(5, max(0, round(req * f + rng.gauss(0, 0.7)))))
    if arch == "mismatched":
        other = rng.choice([c for c in CAREERS if c != career])
        for s, (req, _) in CAREERS[other].items():
            skills[s] = max(skills[s], int(min(5, max(0, round(req * 0.9 + rng.gauss(0, 0.5))))))

    cg_mu = {"strong": 8.6, "average": 7.6, "weak": 6.6, "mismatched": 7.2}[arch]
    cgpa = round(min(9.9, max(5.0, rng.gauss(cg_mu, 0.6))), 2)
    n_proj = {"strong": rng.randint(3, 5), "average": rng.randint(1, 3), "weak": rng.randint(0, 1), "mismatched": rng.randint(1, 2)}[arch]
    pool_in = [p for p in PROJECT_CATALOG if career in p["careers"]]
    projects = []
    for _ in range(n_proj):
        p = rng.choice(pool_in if rng.random() < 0.7 and pool_in else PROJECT_CATALOG)
        if all(p["title"] != q["title"] for q in projects):
            projects.append({"title": p["title"], "skills": p["skills"], "complexity": p["difficulty"]})
    months = {"strong": rng.choice([3, 4, 6, 6]), "average": rng.choice([0, 0, 2, 3]),
              "weak": rng.choice([0, 0, 0, 1]), "mismatched": rng.choice([0, 2])}[arch]
    lc_mu, lc_sd = {"strong": (250, 80), "average": (90, 60), "weak": (15, 15), "mismatched": (60, 50)}[arch]
    leetcode = int(max(0, rng.gauss(lc_mu, lc_sd)))
    github = int(max(0, rng.gauss(lc_mu / 20, 3)))
    cm_mu, cm_sd = {"strong": (7.5, 1.0), "average": (6.0, 1.3), "weak": (4.5, 1.3), "mismatched": (5.5, 1.5)}[arch]
    comm = round(min(10, max(1, rng.gauss(cm_mu, cm_sd))), 1)
    n_cert = {"strong": rng.randint(2, 4), "average": rng.randint(0, 2), "weak": rng.randint(0, 1), "mismatched": rng.randint(0, 2)}[arch]
    certs = rng.sample(CERT_POOL, n_cert)

    t = CareerTwin(student_id=f"S{i:03d}", name=f"{rng.choice(FIRST)} {rng.choice(LAST)}", target_career=career,
                   semester=rng.randint(3, 7), cgpa=cgpa, skills=skills, projects=projects, certifications=certs,
                   internship_months=months, leetcode_solved=leetcode, github_repos=github, communication=comm)

    qual = {"strong": rng.choices(["good", "ok", "poor"], [0.7, 0.25, 0.05])[0],
            "average": rng.choices(["good", "ok", "poor"], [0.2, 0.6, 0.2])[0],
            "weak": rng.choices(["good", "ok", "poor"], [0.05, 0.35, 0.6])[0],
            "mismatched": rng.choices(["good", "ok", "poor"], [0.15, 0.55, 0.3])[0]}[arch]
    t.resume_text = make_resume(t, rng, qual)

    cov = coverage(skills, career)
    z = (-4.0 + 3.2 * cov + 0.4 * (cgpa - 7.0) + 0.25 * min(len(projects), 4) + 0.15 * min(months, 6)
         + 0.004 * min(leetcode, 300) + 0.18 * (comm - 5) + (0.8 * cov if comm > 6 else 0) + rng.gauss(0, 0.9))
    t.meta = {"archetype": arch, "resume_quality": qual, "placed": int(rng.random() < sigmoid(z))}
    return t


def generate(n=60, seed=42):
    rng = random.Random(seed)
    return [make_student(i + 1, rng) for i in range(n)]


if __name__ == "__main__":
    students = generate()
    with open("students.json", "w") as f:
        json.dump([s.to_dict() for s in students], f, indent=1)
    placed = sum(s.meta["placed"] for s in students)
    print(f"Generated {len(students)} students, {placed} placed ({placed / len(students):.0%})")
