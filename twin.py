"""Career Digital Twin: a structured, continuously updated profile of one student."""
from dataclasses import dataclass, field, asdict
from datetime import datetime


@dataclass
class CareerTwin:
    student_id: str
    name: str
    target_career: str
    semester: int
    cgpa: float
    skills: dict                      # skill -> level 0..5
    projects: list = field(default_factory=list)         # {"title", "skills", "complexity"}
    certifications: list = field(default_factory=list)
    internship_months: int = 0
    leetcode_solved: int = 0
    github_repos: int = 0
    communication: float = 5.0        # 0..10
    resume_text: str = ""
    history: list = field(default_factory=list)          # event log with readiness snapshots
    meta: dict = field(default_factory=dict)             # simulation-only ground truth, never read by the engine

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(**d)

    # ---- continuous updates -------------------------------------------------
    def _record(self, event):
        from readiness import readiness_score          # lazy import avoids a cycle
        self.history.append({
            "ts": datetime.now().isoformat(timespec="seconds"),
            "event": event,
            "readiness": readiness_score(self)["score"],
        })

    def log_event(self, event):
        self._record(event)

    def update_skill(self, skill, level):
        self.skills[skill] = max(0, min(5, int(level)))
        self._record(f"Skill updated: {skill} -> {self.skills[skill]}")

    def add_project(self, title, skills, complexity=2):
        self.projects.append({"title": title, "skills": list(skills), "complexity": int(complexity)})
        for s in skills:
            self.skills[s] = max(self.skills.get(s, 0), min(5, self.skills.get(s, 0) + 1))
        self._record(f"Project added: {title}")

    def add_certification(self, name):
        self.certifications.append(name)
        self._record(f"Certification added: {name}")

    def update_profile(self, **fields):
        for k, v in fields.items():
            setattr(self, k, v)
        self._record("Profile updated: " + ", ".join(fields))
