"""Resume ingestion: turns an uploaded resume (PDF / DOCX / TXT) into a draft Career Digital Twin.
Everything here is heuristic and deliberately conservative: a resume cannot prove proficiency, so detected
levels are capped at 4 and the student reviews/corrects every field before the twin is created."""
import io
import re
from datetime import date

from taxonomy import SKILLS, CAREERS, PROJECT_CATALOG
from resume import extract_skills
from gap import coverage

BULLET_GLYPHS = "\uf0b7\uf0a7\u25aa\u25e6\u25cf\u2022\u25a0\u2023\u2043\u2219"
HEADINGS = {
    "education": r"education|academic",
    "skills": r"(technical\s+)?skills|technologies|tech stack|competencies",
    "projects": r"(academic\s+|personal\s+)?projects?",
    "experience": r"(work\s+)?experience|internships?|employment|training",
    "certifications": r"certifications?|certificates?|courses|licenses",
    "other": r"achievements?|awards?|positions of responsibility|extracurricular|activities|interests|summary|objective|profile|publications?|languages",
}
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


# ------------------------------------------------------------------ reading files
def read_resume(name, data):
    """Return plain text from an uploaded file's bytes."""
    ext = name.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        from pypdf import PdfReader
        text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages)
    elif ext == "docx":
        import docx
        d = docx.Document(io.BytesIO(data))
        lines = [p.text for p in d.paragraphs]
        for tb in d.tables:
            for row in tb.rows:
                lines.append(" | ".join(c.text.strip() for c in row.cells))
        text = "\n".join(lines)
    else:
        text = data.decode("utf-8", errors="ignore")
    return normalise(text)


def normalise(text):
    for g in BULLET_GLYPHS:
        text = text.replace(g, "•")
    text = text.replace("\r", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"•\s*\n\s*", "• ", text)          # bullet glyph alone on a line
    return text.strip()


# ------------------------------------------------------------------ sections
def _heading_key(line):
    s = re.sub(r"[^a-z& ]", "", line.lower()).strip()
    if not s or len(s.split()) > 4 or line.strip().startswith(("-", "•", "*")):
        return None
    for key, pat in HEADINGS.items():
        if re.fullmatch(pat, s):
            return key
    return None


def split_sections(text):
    sections, cur, header = {"header": []}, "header", None
    for line in text.splitlines():
        k = _heading_key(line)
        if k:
            cur = k
            sections.setdefault(cur, [])
            continue
        sections.setdefault(cur, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


# ------------------------------------------------------------------ individual fields
def parse_name(text):
    for line in text.splitlines():
        line = line.strip()
        if line:
            if len(line.split()) <= 5 and not re.search(r"[\d@:/]", line) and _heading_key(line) is None:
                return line.title() if line.isupper() else line
            return ""
    return ""


def parse_cgpa(text):
    m = re.search(r"(?:cgpa|gpa|cpi|spi)\s*[:\-–(]?\s*(\d+(?:\.\d+)?)\s*(?:/\s*(10|4|4\.0|10\.0))?", text, re.I)
    if not m:
        m2 = re.search(r"(\d+(?:\.\d+)?)\s*/\s*10\b", text)
        if not m2:
            return None
        v = float(m2.group(1))
    else:
        v = float(m.group(1))
        if m.group(2) and m.group(2).startswith("4"):
            v *= 2.5
        elif v <= 4.0 and not m.group(2):
            v *= 2.5
    return round(v, 2) if 0 < v <= 10 else None


def parse_semester(edu_text, today=None):
    today = today or date.today()
    m = re.search(r"(?:semester|sem)\s*[:\-]?\s*([1-8])\b", edu_text, re.I)
    if m:
        return int(m.group(1))
    years = re.findall(r"(20\d\d)\s*(?:[-–—]|to)\s*(20\d\d|present|current|ongoing)", edu_text, re.I)
    if years:
        end = years[0][1]
        end = today.year + (1 if today.month >= 7 else 0) if not end.isdigit() else int(end)
        if today.month >= 7:
            sem = 7 - 2 * (end - (today.year + 1))
        else:
            sem = 8 - 2 * (end - today.year)
        return max(1, min(8, sem))
    return None


def _month_idx(s):
    return MONTHS.index(s[:3].lower())


def parse_internship_months(text):
    """Months of internship/work experience: explicit '3 months', else date ranges, else 2 per mention."""
    total, lines = 0, [l for l in text.splitlines() if l.strip()]
    for l in lines:
        m = re.search(r"(\d+)\s*[- ]?\s*(?:months?|mos?)\b", l, re.I)
        if m:
            total += int(m.group(1))
            continue
        r = re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*'?(\d{4})\s*(?:[-–—]|to)\s*"
                      r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*'?(\d{4})", l, re.I)
        if r:
            a = int(r.group(2)) * 12 + _month_idx(r.group(1))
            b = int(r.group(4)) * 12 + _month_idx(r.group(3))
            total += max(1, b - a + 1)
    if total == 0 and re.search(r"intern", text, re.I):
        total = 2 * len(re.findall(r"intern(?:ship)?\b", text, re.I)) if len(text) < 600 else 2
    return min(total, 24)


def parse_leetcode(text):
    vals = [int(x) for x in re.findall(r"(\d{2,4})\+?\s*(?:dsa\s+|coding\s+|leetcode\s+)?(?:problems|questions)", text, re.I)]
    vals += [int(x) for x in re.findall(r"leetcode[^\n\d]{0,40}(\d{2,4})", text, re.I)]
    return max(vals) if vals else None


def parse_github_repos(text):
    m = re.search(r"(\d+)\+?\s*(?:public\s+)?(?:repos|repositories)", text, re.I)
    if m:
        return int(m.group(1))
    links = set(re.findall(r"github\.com/[\w.-]+/[\w.-]+", text, re.I))
    return len(links) or None


def parse_certifications(block):
    out = []
    for l in block.splitlines():
        l = l.strip().lstrip("•-*– ").strip()
        if 3 <= len(l) <= 120 and not re.fullmatch(r"[\d\W]+", l):
            out.append(re.split(r"\s+[|–—]\s+|\s+\(\d{4}\)", l)[0].strip())
    return out[:12]


def _clean_title(line):
    line = line.strip().lstrip("•-*– ").strip()
    line = re.sub(r"^(?:was part of|helped in|worked on|responsible for|built|developed|implemented|designed|created|deployed|engineered)\s+", "", line, flags=re.I)
    line = re.split(r"\s+(?:using|with|in|via)\s+|\s+[|–—]\s+|:\s+|\s+-\s+|,\s+", line)[0]
    return line.strip(" .")[:80]


def parse_projects(block):
    """Group the Projects section into projects. Works for title-line + bullets and for one-bullet-per-project."""
    lines = [l for l in block.splitlines() if l.strip()]
    if not lines:
        return []
    is_b = lambda l: l.strip().startswith(("•", "-", "*", "–"))
    chunks = []
    if any(not is_b(l) for l in lines) and any(is_b(l) for l in lines):
        for l in lines:
            if not is_b(l):
                chunks.append([l])
            elif chunks:
                chunks[-1].append(l)
            else:
                chunks.append([l])
    else:
        chunks = [[l] for l in lines]
    projects = []
    for c in chunks:
        title = _clean_title(c[0])
        if len(title) < 3:
            continue
        body = " ".join(c)
        skills = sorted(extract_skills(body))
        complexity = 1 + min(2, len(skills) // 3)
        projects.append({"title": title, "skills": skills, "complexity": complexity})
    return projects[:8]


# ------------------------------------------------------------------ skills
def estimate_skills(text, sections, projects, certs):
    """Evidence-based level estimate. Listed = 2; each project that uses it +1 (max +2); experience +1; cert +1.
    Capped at 4 because a resume alone cannot demonstrate expert (5) proficiency."""
    in_skills = extract_skills(sections.get("skills", ""))
    in_exp = extract_skills(sections.get("experience", ""))
    in_cert = extract_skills(" ".join(certs))
    in_any = extract_skills(text)
    levels, evidence = {}, {}
    for s in SKILLS:
        pts, why = 0, []
        if s in in_skills:
            pts += 2; why.append("skills list")
        n_proj = sum(s in p["skills"] for p in projects)
        if n_proj:
            pts += min(2, n_proj); why.append(f"{n_proj} project(s)")
        if s in in_exp:
            pts += 1; why.append("experience")
        if s in in_cert:
            pts += 1; why.append("certification")
        if pts == 0 and s in in_any:
            pts, why = 1, ["mentioned"]
        levels[s] = min(4, pts)
        evidence[s] = ", ".join(why) if why else "not found"
    return levels, evidence


def suggest_career(levels):
    return max(CAREERS, key=lambda c: coverage(levels, c))


# ------------------------------------------------------------------ main entry
def parse_resume(text):
    text = normalise(text)
    sec = split_sections(text)
    edu = sec.get("education", "")
    exp_block = sec.get("experience", "")
    projects = parse_projects(sec.get("projects", ""))
    certs = parse_certifications(sec.get("certifications", ""))
    levels, evidence = estimate_skills(text, sec, projects, certs)
    other = text
    return {
        "name": parse_name(text),
        "cgpa": parse_cgpa(edu or text) or parse_cgpa(text),
        "semester": parse_semester(edu or text),
        "internship_months": parse_internship_months(exp_block) if exp_block else 0,
        "leetcode_solved": parse_leetcode(other),
        "github_repos": parse_github_repos(other),
        "certifications": certs,
        "projects": projects,
        "skills": levels,
        "evidence": evidence,
        "suggested_career": suggest_career(levels),
        "sections_found": [k for k in ("education", "skills", "projects", "experience", "certifications") if sec.get(k)],
        "text": text,
    }
