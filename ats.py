"""ATS-style resume-to-job-description matcher.
An estimate of how an applicant tracking system would read a resume against ONE job description. Real ATS products differ,
so this is explainable by design: every point comes from a visible rule (keyword hits, text similarity, format checks)."""
import re
from collections import Counter
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from taxonomy import ALIASES
from resume import extract_skills, SECTION_KEYS

WEIGHTS = {"hard_skills": 0.40, "other_keywords": 0.15, "text_similarity": 0.15, "format": 0.20, "requirements": 0.10}
BANDS = [(85, "Strong match"), (70, "Good match"), (50, "Fair match"), (0, "Low match")]
MUST = re.compile(r"\b(must|required|requirement|mandatory|essential|proficien\w+|strong)\b", re.I)
NICE = re.compile(r"\b(preferred|nice to have|good to have|bonus|plus|desirable|familiarity|exposure)\b", re.I)
STOP = set("""a an the and or of to in for on with by at from as is are be been was were this that these those it its we you your our their
will can may should would could have has had do does not no yes if then than so such into out up down over under about across per via
within without who whom what which when where why how all any each other more most some also etc using use used work working works
experience experiences years year team teams ability skills skill knowledge strong good great excellent role roles job candidate
candidates responsibilities responsibility requirements required preferred plus join looking company opportunity position
including include includes well new best high based understanding develop developing development build building support
environment business projects project technical communication etc eg ie must like able
ensure help make part""".split())
DEGREE_WORDS = {"b.tech", "btech", "bachelor", "degree", "engineering", "computer", "science", "related", "intern", "internship", "graduate", "student"}
SPECIAL = re.compile(r"[+#.\-/]|\d")


def _term_pat(term):
    return re.compile(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])")


def jd_requirements(jd):
    """Catalogue skills named in the job description, with importance: 1 normal, 2 if the sentence says must/required."""
    skills = {}
    for sent in re.split(r"[\n.;•]", jd):
        found = extract_skills(sent)
        if not found:
            continue
        w = 3 if MUST.search(sent) else (1 if NICE.search(sent) else 2)
        for s in found:
            skills[s] = max(skills.get(s, 0), w)
    counts = {s: len(re.findall(r"(?<![a-z0-9])" + re.escape(s.lower()) + r"(?![a-z0-9])", jd.lower())) for s in skills}
    for s in skills:
        if counts[s] >= 3:
            skills[s] = min(3, skills[s] + 1)
    return skills


def extra_keywords(jd, covered_skills, top=12):
    """Frequent non-catalogue terms from the job description (tools, domain words)."""
    covered = {a for s in covered_skills for a in ALIASES[s]} | {s.lower() for s in covered_skills}
    covered |= {w for c in list(covered) for w in re.split(r"[\s/&]+", c) if w}
    cnt, proper = Counter(), set()
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9+#.\-]*[A-Za-z0-9+#]|[A-Za-z]", jd):
        w = m.group(); k = w.lower().strip(".-"); cnt[k] += 1
        before = jd[:m.start()].rstrip()[-1:]
        if (w.isupper() and len(w) >= 2) or (w[0].isupper() and before not in ("", ".", ":", "•", "-", "*", "!", "?")):
            proper.add(k)
    out = []
    for t, c in cnt.most_common():
        if t in STOP or len(t) < 3 or t in covered or t in DEGREE_WORDS:
            continue
        if c >= 2 or SPECIAL.search(t) or t in proper:
            out.append(t)
        if len(out) >= top:
            break
    return out


def format_checks(text):
    low = text.lower()
    n_words = len(text.split())
    lines = [l for l in text.splitlines() if l.strip()]
    pipes = sum(l.count("|") >= 2 for l in lines)
    odd = sum(1 for ch in text if ord(ch) > 0x2fff and ch not in "–—‘’“”•·…")
    checks = [
        ("Standard section headings (Education, Skills, Projects, Experience)",
         sum(bool(re.search(p, low)) for p in SECTION_KEYS.values()) / len(SECTION_KEYS)),
        ("Email address present", 1.0 if re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text) else 0.0),
        ("Phone number present", 1.0 if re.search(r"(?:\+?\d[\d\s-]{8,}\d)", text) else 0.0),
        ("Plain layout (no table or column text that ATS parsers scramble)", 0.0 if pipes >= 3 or "\t" in text or odd > 5 else 1.0),
        ("Length about one page (200-700 words)", 1.0 if 200 <= n_words <= 700 else 0.5 if 120 <= n_words <= 900 else 0.0),
    ]
    return checks


def requirement_checks(jd, text, experience_months):
    """Degree and years-of-experience asks that a job description can state."""
    jl, low = jd.lower(), text.lower()
    items = []
    if re.search(r"b\.?\s?tech|b\.?\s?e\b|bachelor|degree|engineering|computer science", jl):
        ok = bool(re.search(r"b\.?\s?tech|b\.?\s?e\b|bachelor|b\.?\s?sc|m\.?\s?sc|m\.?\s?tech|degree|university|institute|engineering", low))
        items.append(("Degree asked for in the job description appears in the resume", 1.0 if ok else 0.0))
    yrs = [int(x) for x in re.findall(r"(\d+)\s*\+?\s*(?:-\s*\d+\s*)?years?", jl)]
    if yrs and min(yrs) > 0:
        need = min(yrs) * 12
        have = experience_months if experience_months is not None else 0
        items.append((f"Experience: job asks for {min(yrs)}+ year(s), resume shows {have} month(s)", min(1.0, have / need)))
    return items


def ats_match(resume, jd, experience_months=None):
    low = resume.lower()
    reqs = jd_requirements(jd)
    found = extract_skills(resume)
    tot = sum(reqs.values())
    hard = (sum(w for s, w in reqs.items() if s in found) / tot) if tot else 0.0

    extras = extra_keywords(jd, reqs)
    hit = [k for k in extras if _term_pat(k).search(low)]
    other = (len(hit) / len(extras)) if extras else 0.0

    tf = TfidfVectorizer(ngram_range=(1, 2), stop_words="english").fit_transform([jd.lower(), low])
    sim = min(1.0, float(cosine_similarity(tf[0], tf[1])[0, 0]) / 0.3)

    fc = format_checks(resume)
    fmt = sum(v for _, v in fc) / len(fc)
    rc = requirement_checks(jd, resume, experience_months)
    req = (sum(v for _, v in rc) / len(rc)) if rc else 1.0

    parts = {"hard_skills": hard, "other_keywords": other, "text_similarity": sim, "format": fmt, "requirements": req}
    if not reqs:                                    # no catalogue skills in the JD: fall back on the other signals
        w = {**WEIGHTS, "hard_skills": 0.0}; z = sum(w.values()); w = {k: v / z for k, v in w.items()}
    else:
        w = WEIGHTS
    score = round(100 * sum(w[k] * parts[k] for k in parts), 1)
    band = next(b for lim, b in BANDS if score >= lim)

    matched = sorted([s for s in reqs if s in found], key=lambda s: -reqs[s])
    missing = sorted([s for s in reqs if s not in found], key=lambda s: -reqs[s])
    must_missing = [s for s in missing if reqs[s] >= 3]
    tips = []
    if must_missing:
        tips.append("Must-have skills from the job description that your resume does not show: " + ", ".join(must_missing) +
                    ". Add them only if you really have them, in the Skills section and in a project or experience bullet.")
    other_missing = [s for s in missing if s not in must_missing]
    if other_missing:
        tips.append("Other skills the job asks for: " + ", ".join(other_missing[:6]) + ".")
    miss_kw = [k for k in extras if k not in hit]
    if miss_kw:
        tips.append("Terms in the job description not found in your resume (exact words matter to many ATS): " + ", ".join(miss_kw[:8]) + ".")
    for label, v in fc:
        if v < 1:
            tips.append("Format: " + label + ".")
    for label, v in rc:
        if v < 1:
            tips.append("Requirement: " + label + ".")
    if sim < 0.5:
        tips.append("Reuse the job description's own wording for what you have done (for example its tool and domain names).")
    return {"score": score, "band": band, "parts": {k: round(v, 2) for k, v in parts.items()}, "weights": w,
            "required_skills": reqs, "matched": matched, "missing": missing, "must_missing": must_missing,
            "extra_keywords": extras, "extra_hit": hit, "format_checks": fc, "requirement_checks": rc, "suggestions": tips}
