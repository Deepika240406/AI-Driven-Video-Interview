import math
from dataclasses import dataclass
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


@dataclass
class MatchResult:
    skill_match: float
    experience_match: float
    education_match: float
    certification_match: float
    overall_match: float
    explanation: dict


class JobMatchingService:
    name = "job_matching"
    version = "1.0.0"

    def __init__(self):
        self._model = None

    def health(self) -> dict:
        return {"status": "ok", "embedding_model": "all-mpnet-base-v2 with tfidf fallback"}

    def semantic_similarity(self, a: str, b: str) -> float:
        if not a.strip() or not b.strip():
            return 0.0
        try:
            from sentence_transformers import SentenceTransformer, util
            if self._model is None:
                self._model = SentenceTransformer("all-mpnet-base-v2")
            emb = self._model.encode([a, b], convert_to_tensor=True)
            score = util.cos_sim(emb[0], emb[1]).item()
        except Exception:
            vec = TfidfVectorizer(stop_words="english").fit_transform([a, b])
            score = cosine_similarity(vec[0:1], vec[1:2])[0][0]
        return round(max(0.0, min(1.0, score)) * 100, 2)

    def match(self, profile, job) -> MatchResult:
        resume_text = profile.resume_text or " "
        jd = job.description
        skills_text = " ".join((profile.technical_skills or []) + (profile.programming_languages or []) + (profile.keywords or []))
        required_text = " ".join(job.required_skills or []) + " " + jd
        skill = self.semantic_similarity(skills_text, required_text)
        education = self.semantic_similarity(" ".join(profile.education or []), jd)
        cert = self.semantic_similarity(" ".join(profile.certifications or []), jd)
        exp_ratio = 100.0 if job.min_experience_years <= 0 else min(100.0, (profile.years_experience / job.min_experience_years) * 100)
        semantic_overall = self.semantic_similarity(resume_text, jd)
        overall = round((skill * 0.40) + (exp_ratio * 0.20) + (education * 0.15) + (cert * 0.10) + (semantic_overall * 0.15), 2)
        return MatchResult(skill, round(exp_ratio, 2), education, cert, overall, {
            "semantic_resume_jd": semantic_overall,
            "matched_skills": sorted(set(profile.technical_skills or []).intersection(set(job.required_skills or []))),
            "model": "all-mpnet-base-v2/fallback",
        })
