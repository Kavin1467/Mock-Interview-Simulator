"""Skill taxonomy extractor, document metadata analyzer, and Resume-to-JD gap engine."""

from __future__ import annotations

import re
from typing import Any

# Canonical skill -> regex match aliases
SKILL_TAXONOMY: dict[str, list[str]] = {
    # Languages
    "Python": [r"\bpython\b"],
    "Java": [r"\bjava\b(?!script)"],
    "JavaScript": [r"\bjavascript\b", r"\bjs\b", r"\bes6\b"],
    "TypeScript": [r"\btypescript\b", r"\bts\b"],
    "C++": [r"\bc\+\+\b", r"\bcpp\b"],
    "C#": [r"\bc#\b", r"\bcsharp\b"],
    "C": [r"(?<![a-zA-Z0-9_])c(?![+#a-zA-Z0-9_])"],
    "Go": [r"\bgolang\b", r"\bgo language\b"],
    "Rust": [r"\brust\b"],
    "SQL": [r"\bsql\b", r"\bt-sql\b", r"\bpl/sql\b"],
    "HTML/CSS": [r"\bhtml5?\b", r"\bcss3?\b"],
    "Bash/Shell": [r"\bbash\b", r"\bshell scripting\b", r"\bpowershell\b"],
    "R": [r"\br programming\b", r"\brstudio\b"],
    # Web / Backend / Frontend
    "React": [r"\breact(?:\.js|js)?\b"],
    "Next.js": [r"\bnext\.?js\b"],
    "Angular": [r"\bangular\b"],
    "Vue.js": [r"\bvue(?:\.js|js)?\b"],
    "Node.js": [r"\bnode(?:\.js|js)?\b"],
    "Express.js": [r"\bexpress(?:\.js|js)?\b"],
    "FastAPI": [r"\bfastapi\b"],
    "Flask": [r"\bflask\b"],
    "Django": [r"\bdjango\b"],
    "Spring Boot": [r"\bspring\s*boot\b", r"\bspring framework\b"],
    "GraphQL": [r"\bgraphql\b"],
    "REST API": [r"\brest(?:ful)?\s+apis?\b", r"\brest api\b"],
    "WebSockets": [r"\bwebsockets?\b"],
    "Tailwind CSS": [r"\btailwind(?:\s*css)?\b"],
    "Electron": [r"\belectron(?:\.js)?\b"],
    "Vite": [r"\bvite\b"],
    "Zustand": [r"\bzustand\b"],
    "Redux": [r"\bredux\b"],
    # Databases & Caching
    "PostgreSQL": [r"\bpostgres(?:ql)?\b"],
    "MySQL": [r"\bmysql\b"],
    "SQLite": [r"\bsqlite\b"],
    "MongoDB": [r"\bmongo(?:db)?\b"],
    "Redis": [r"\bredis\b"],
    "Firebase": [r"\bfirebase\b"],
    "Supabase": [r"\bsupabase\b"],
    "FAISS": [r"\bfaiss\b"],
    "ChromaDB": [r"\bchromadb\b", r"\bchroma\b"],
    "Database Migrations": [r"\balembic\b", r"\bmigrations?\b", r"\bflyway\b"],
    # AI / ML / Data Science / CV / NLP
    "Machine Learning": [r"\bmachine learning\b", r"\bml\b"],
    "Deep Learning": [r"\bdeep learning\b", r"\bneural networks?\b"],
    "NLP": [r"\bnlp\b", r"\bnatural language processing\b"],
    "Computer Vision": [r"\bcomputer vision\b"],
    "OpenCV": [r"\bopencv\b", r"\bcv2\b"],
    "MediaPipe": [r"\bmediapipe\b"],
    "PyTorch": [r"\bpytorch\b", r"\btorch\b"],
    "TensorFlow": [r"\btensorflow\b", r"\bkeras\b"],
    "Scikit-learn": [r"\bscikit-learn\b", r"\bsklearn\b"],
    "Pandas": [r"\bpandas\b"],
    "NumPy": [r"\bnumpy\b"],
    "RAG": [r"\brag\b", r"\bretrieval[- ]augmented generation\b"],
    "LLMs": [r"\bllms?\b", r"\blarge language models?\b", r"\bprompt engineering\b"],
    "Transformers": [r"\bhugging\s*face\b", r"\bsentence[- ]transformers\b", r"\btransformers\b"],
    "Whisper / STT": [r"\bwhisper\b", r"\bspeech[- ]to[- ]text\b", r"\bstt\b"],
    "LangChain": [r"\blangchain\b"],
    "ONNX": [r"\bonnx\b"],
    "Data Visualization": [r"\bmatplotlib\b", r"\bseaborn\b", r"\brecharts\b", r"\btableau\b", r"\bpower\s*bi\b"],
    "Statistics": [r"\bstatistics\b", r"\bhypothesis testing\b", r"\ba/b testing\b", r"\bprobability\b"],
    # Cloud / DevOps / Tools
    "Docker": [r"\bdocker\b", r"\bcontainer(?:s|ization)?\b"],
    "Kubernetes": [r"\bkubernetes\b", r"\bk8s\b"],
    "AWS": [r"\baws\b", r"\bamazon web services\b", r"\bec2\b", r"\bs3\b", r"\blambda\b"],
    "Azure": [r"\bazure\b"],
    "GCP": [r"\bgcp\b", r"\bgoogle cloud\b"],
    "CI/CD": [r"\bci/cd\b", r"\bgithub actions\b", r"\bjenkins\b", r"\bgitlab ci\b"],
    "Git": [r"\bgit\b", r"\bgithub\b", r"\bgitlab\b"],
    "Linux": [r"\blinux\b", r"\bubuntu\b"],
    "Terraform": [r"\bterraform\b"],
    "Nginx": [r"\bnginx\b"],
    # Core CS & Engineering
    "Data Structures & Algorithms": [r"\bdata structures\b", r"\balgorithms\b", r"\bdsa\b", r"\bleetcode\b"],
    "System Design": [r"\bsystem design\b", r"\bmicroservices\b", r"\bdistributed systems\b", r"\bscalability\b"],
    "OOP": [r"\boop\b", r"\bobject[- ]oriented\b"],
    "Testing / QA": [r"\bpytest\b", r"\bjest\b", r"\bunit test(?:s|ing)?\b", r"\bjunit\b", r"\btdd\b"],
    "Security / Auth": [r"\boauth\b", r"\bjwt\b", r"\bauthentication\b", r"\bauthorization\b", r"\bcybersecurity\b", r"\brbac\b"],
    "Agile / Scrum": [r"\bagile\b", r"\bscrum\b", r"\bkanban\b"],
    "Streamlit": [r"\bstreamlit\b"],
    "Excel": [r"\bexcel\b", r"\bpivot tables?\b"],
    "ETL / Pipelines": [r"\betl\b", r"\bairflow\b", r"\bdata pipelines?\b", r"\bspark\b", r"\bkafka\b"],
}

_COMPILED_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    skill: [re.compile(pat, re.IGNORECASE) for pat in patterns]
    for skill, patterns in SKILL_TAXONOMY.items()
}

_CERT_KEYWORDS = (
    "aws certified", "azure fundamentals", "google cloud", "coursera", "udemy",
    "certification", "certified", "nptel", "oracle certified", "ccna", "pmp",
)


def extract_skills(text: str) -> list[str]:
    """Return sorted canonical skills detected in text."""
    if not text:
        return []
    found: list[str] = []
    # Avoid single-letter "C" false positives unless surrounded by programming context
    has_programming_context = bool(
        re.search(r"\b(c\+\+|python|java|programming|language|compiler|embedded|linux)\b", text, re.IGNORECASE)
    )
    for skill, patterns in _COMPILED_PATTERNS.items():
        if skill == "C" and not has_programming_context:
            continue
        if any(p.search(text) for p in patterns):
            found.append(skill)
    return sorted(found)


def extract_structured_metadata(doc_role: str, text: str, word_count: int, page_count: int | None) -> dict[str, Any]:
    """Lightweight deterministic metadata extraction for resumes, JDs, and study notes."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    metadata: dict[str, Any] = {
        "rag_indexed": True,
        "word_count": word_count,
        "page_count": page_count,
    }

    if doc_role == "resume":
        projects: list[str] = []
        certifications: list[str] = []
        in_projects = False
        for line in lines:
            lower = line.lower()
            if re.match(r"^(projects?|academic projects?|key projects?)\b", lower):
                in_projects = True
                continue
            if re.match(r"^(education|experience|skills?|certifications?|internships?|summary|achievements?)\b", lower):
                in_projects = False
            if in_projects and 4 <= len(line) <= 120:
                if line.startswith(("•", "-", "*")) or ":" in line[:45] or len(line.split()) <= 10:
                    cleaned = line.lstrip("•-* ").strip()
                    if cleaned and cleaned not in projects:
                        projects.append(cleaned)
            if any(ck in lower for ck in _CERT_KEYWORDS) and len(line) <= 140:
                cleaned = line.lstrip("•-* ").strip()
                if cleaned not in certifications:
                    certifications.append(cleaned)

        exp_match = re.search(r"\b(\d+(?:\.\d+)?)\+?\s*years?\s+(?:of\s+)?experience\b", text, re.IGNORECASE)
        if exp_match:
            metadata["years_experience"] = float(exp_match.group(1))
        metadata["projects"] = projects[:8]
        metadata["certifications"] = certifications[:6]

    elif doc_role == "job_description":
        responsibilities: list[str] = []
        for line in lines:
            if line.startswith(("•", "-", "*")) and 15 <= len(line) <= 180:
                cleaned = line.lstrip("•-* ").strip()
                responsibilities.append(cleaned)
                if len(responsibilities) >= 8:
                    break
        metadata["responsibilities"] = responsibilities

    elif doc_role in {"project_report", "study_notes"}:
        headings = [
            ln.lstrip("#").strip()[:90]
            for ln in lines
            if ln.startswith("#") or (ln.isupper() and 4 <= len(ln) <= 60)
        ]
        metadata["topics"] = list(dict.fromkeys(headings))[:12]

    return metadata


def compute_skill_gap(
    resume_skills: list[str],
    jd_skills: list[str],
    *,
    semantic_match_score: float = 0.0,
) -> dict[str, Any]:
    """Compare Resume skills against Job Description requirements."""
    r_set = set(resume_skills)
    j_set = set(jd_skills)

    matched = sorted(r_set & j_set)
    missing = sorted(j_set - r_set)
    bonus = sorted(r_set - j_set)

    if j_set:
        exact_ratio = len(matched) / len(j_set)
        # Blend exact skill overlap (80%) with semantic document alignment (20%)
        blended = exact_ratio * 0.8 + max(0.0, min(1.0, semantic_match_score)) * 0.2
        match_pct = round(max(0.0, min(100.0, blended * 100.0)), 1)
    else:
        match_pct = round(max(0.0, min(100.0, semantic_match_score * 100.0)), 1)

    priority_topics = missing[:5] if missing else matched[:3]
    if not j_set:
        summary = "No canonical technical skills were detected in the Job Description. Review document text or upload a richer JD."
    elif match_pct >= 80:
        summary = f"Strong alignment ({match_pct}%). Focus interview prep on deep-diving {', '.join(priority_topics)}."
    elif match_pct >= 55:
        summary = f"Moderate fit ({match_pct}%). Prioritize brushing up on {', '.join(missing[:3] or matched[:2])}."
    else:
        summary = f"Significant skill gap ({match_pct}%). Prepare fundamentals for {', '.join(missing[:4])}."

    return {
        "match_pct": match_pct,
        "semantic_alignment_pct": round(max(0.0, min(1.0, semantic_match_score)) * 100.0, 1),
        "matched_skills": matched,
        "missing_skills": missing,
        "bonus_skills": bonus,
        "priority_topics": priority_topics,
        "summary": summary,
    }
