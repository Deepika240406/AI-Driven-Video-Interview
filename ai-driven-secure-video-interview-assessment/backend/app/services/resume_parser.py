import re
from pathlib import Path
from typing import Any

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3,5}\)?[-.\s]?)?\d{3,5}[-.\s]?\d{4}")
PROGRAMMING_LANGUAGES = {"python", "java", "javascript", "typescript", "c++", "c#", "go", "rust", "sql", "kotlin", "swift", "r", "scala"}
TECH_SKILLS = {"react", "fastapi", "django", "flask", "postgresql", "mysql", "mongodb", "docker", "kubernetes", "aws", "azure", "gcp", "tensorflow", "pytorch", "opencv", "nlp", "machine learning", "deep learning", "spark", "redis", "graphql"}
SECTION_KEYS = {
    "education": ["education", "academic"],
    "projects": ["projects", "project experience"],
    "certifications": ["certifications", "certificates"],
    "work_experience": ["experience", "employment", "work history"],
    "internships": ["internship", "internships"],
    "achievements": ["achievements", "awards", "honors"],
}


class ResumeParserService:
    name = "resume_parser"
    version = "1.0.0"

    def health(self) -> dict:
        return {"status": "ok", "optional_dependencies": ["PyMuPDF", "pdfplumber", "spacy", "keybert"]}

    def extract_text(self, file_path: str) -> str:
        path = Path(file_path)
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            return self._extract_pdf(path)
        if suffix == ".docx":
            return self._extract_docx(path)
        raise ValueError("Only PDF and DOCX resumes are supported")

    def parse(self, file_path: str) -> dict[str, Any]:
        text = self.extract_text(file_path)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        email = EMAIL_RE.search(text)
        phone = PHONE_RE.search(text)
        keywords = self._keywords(text)
        profile = {
            "parsed_name": self._candidate_name(text, lines),
            "email": email.group(0) if email else None,
            "phone": phone.group(0) if phone else None,
            "resume_text": text,
            "summary": self._summary(text),
            "education": self._section_items(text, "education"),
            "technical_skills": sorted({k for k in keywords if k.lower() in TECH_SKILLS} | self._contains(text, TECH_SKILLS)),
            "programming_languages": sorted(self._contains(text, PROGRAMMING_LANGUAGES)),
            "internships": self._section_items(text, "internships"),
            "projects": self._section_items(text, "projects"),
            "certifications": self._section_items(text, "certifications"),
            "work_experience": self._section_items(text, "work_experience"),
            "achievements": self._section_items(text, "achievements"),
            "keywords": keywords[:30],
            "years_experience": self._years_experience(text),
        }
        return profile

    def _extract_pdf(self, path: Path) -> str:
        try:
            import fitz
            with fitz.open(path) as doc:
                return "\n".join(page.get_text() for page in doc)
        except Exception:
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                return "\n".join(page.extract_text() or "" for page in pdf.pages)

    def _extract_docx(self, path: Path) -> str:
        from docx import Document
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)

    def _candidate_name(self, text: str, lines: list[str]) -> str | None:
        try:
            import spacy
            nlp = spacy.load("en_core_web_sm")
            doc = nlp(text[:1500])
            for ent in doc.ents:
                if ent.label_ == "PERSON" and len(ent.text.split()) <= 4:
                    return ent.text
        except Exception:
            pass
        return lines[0] if lines else None

    def _keywords(self, text: str) -> list[str]:
        try:
            from keybert import KeyBERT
            kw_model = KeyBERT()
            return [kw for kw, _ in kw_model.extract_keywords(text, top_n=30, stop_words="english")]
        except Exception:
            words = re.findall(r"[A-Za-z][A-Za-z+#.\-]{2,}", text.lower())
            stop = {"and", "the", "with", "for", "from", "that", "this", "are", "was", "resume", "curriculum"}
            freq = {}
            for w in words:
                if w not in stop:
                    freq[w] = freq.get(w, 0) + 1
            return [w for w, _ in sorted(freq.items(), key=lambda x: x[1], reverse=True)[:30]]

    def _contains(self, text: str, vocabulary: set[str]) -> set[str]:
        lower = text.lower()
        return {skill for skill in vocabulary if skill in lower}

    def _section_items(self, text: str, section: str) -> list[str]:
        lower_lines = [line.strip() for line in text.splitlines() if line.strip()]
        aliases = SECTION_KEYS[section]
        capture = False
        items: list[str] = []
        for line in lower_lines:
            normalized = line.lower().strip(":")
            if any(alias in normalized for alias in aliases) and len(normalized) < 60:
                capture = True
                continue
            if capture and any(any(alias in normalized for alias in vals) for vals in SECTION_KEYS.values()) and len(normalized) < 60:
                break
            if capture:
                cleaned = re.sub(r"^[•\-*\d.)\s]+", "", line).strip()
                if cleaned:
                    items.append(cleaned[:300])
            if len(items) >= 10:
                break
        return items

    def _summary(self, text: str) -> str:
        sentences = re.split(r"(?<=[.!?])\s+", text.strip())
        return " ".join(sentences[:3])[:1200]

    def _years_experience(self, text: str) -> float:
        matches = re.findall(r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs)", text.lower())
        return max([float(x) for x in matches], default=0.0)
