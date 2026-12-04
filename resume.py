"""Resume Intelligence: keyword/ATS match, structure, quantification, action verbs, TF-IDF similarity to the role."""
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from taxonomy import CAREERS, ALIASES

ACTION_VERBS = {"built", "developed", "designed", "implemented", "created", "led", "optimised", "optimized", "improved",
                "reduced", "increased", "analysed", "analyzed", "deployed", "automated", "trained", "evaluated",
                "engineered", "delivered", "launched", "migrated", "streamlined"}
WEAK_STARTS = ("worked on", "responsible for", "helped", "assisted", "involved in", "was part of")
SECTION_KEYS = {"education": "education", "skills": "skills", "projects": "projects",
                "experience": "experience|internship", "certifications": "certification"}


def _pattern(alias):
    return re.compile(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])")


_PATTERNS = {s: [_pattern(a) for a in set([s.lower()] + al)] for s, al in ALIASES.items()}


def extract_skills(text):
    low = text.lower()
    return {s for s, pats in _PATTERNS.items() if any(p.search(low) for p in pats)}


def _jd_text(career):
    parts = []
    for s, (_, imp) in CAREERS[career].items():
        parts += [" ".join(ALIASES[s])] * imp
    return " ".join(parts)


def _bullets(text):
    return [l.strip()[1:].strip() for l in text.splitlines() if l.strip().startswith(("-", "•", "*"))]


def resume_score(text, career):
    reqs = CAREERS[career]
    found = extract_skills(text)
    tot = sum(imp for _, imp in reqs.values())
    ats = sum(imp for s, (_, imp) in reqs.items() if s in found) / tot

    docs = [_jd_text(c) for c in CAREERS] + [text.lower()]
    tf = TfidfVectorizer(ngram_range=(1, 2)).fit_transform(docs)
    jd_idx = list(CAREERS).index(career)
    jd_sim = float(cosine_similarity(tf[-1], tf[jd_idx])[0, 0])
    jd_sim = min(1.0, jd_sim / 0.5)           # 0.5 cosine is already a strong match

    low = text.lower()
    sections = {k: bool(re.search(p, low)) for k, p in SECTION_KEYS.items()}
    structure = sum(sections.values()) / len(sections)

    bullets = _bullets(text)
    if bullets:
        quant = sum(bool(re.search(r"\d", b)) for b in bullets) / len(bullets)
        strong = sum(b.lower().split()[0].strip(",.") in ACTION_VERBS for b in bullets) / len(bullets)
        weak = sum(b.lower().startswith(WEAK_STARTS) for b in bullets) / len(bullets)
    else:
        quant = strong = weak = 0.0
    verbs = max(0.0, strong - 0.5 * weak)

    n_words = len(text.split())
    length = 1.0 if 200 <= n_words <= 700 else max(0.0, 1 - abs(n_words - (200 if n_words < 200 else 700)) / 300)

    parts = {"keyword_match": ats, "role_similarity": jd_sim, "structure": structure,
             "quantification": min(1.0, quant / 0.5), "action_verbs": min(1.0, verbs / 0.7), "length": length}
    wts = {"keyword_match": 0.30, "role_similarity": 0.15, "structure": 0.15,
           "quantification": 0.20, "action_verbs": 0.10, "length": 0.10}
    score = round(100 * sum(wts[k] * parts[k] for k in parts), 1)

    missing = [s for s, (_, imp) in sorted(reqs.items(), key=lambda kv: -kv[1][1]) if s not in found][:6]
    tips = []
    for k, present in sections.items():
        if not present:
            tips.append(f"Add a {k.title()} section.")
    if parts["quantification"] < 0.6:
        tips.append("Quantify results in more bullets (percentages, counts, time saved, dataset sizes).")
    if parts["action_verbs"] < 0.6:
        tips.append("Start bullets with strong action verbs (Built, Implemented, Reduced) and drop 'worked on' / 'responsible for'.")
    if missing:
        tips.append("Role keywords not found: " + ", ".join(missing) + ". Include them only where you truly have the skill.")
    if length < 1:
        tips.append("Adjust length to roughly one page (about 200-700 words).")
    return {"score": score, "breakdown": {k: round(v, 2) for k, v in parts.items()},
            "found_skills": sorted(found), "missing_skills": missing, "suggestions": tips}
