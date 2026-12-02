import re
from dataclasses import dataclass
from app.core.config import get_settings
from app.services.job_matching import JobMatchingService

FILLERS = {"um", "uh", "like", "basically", "you know", "actually", "literally"}
EXAMPLE_MARKERS = {"for example", "for instance", "in my project", "i built", "i implemented", "case study", "such as", "when i", "i used"}
WEAK_ANSWER_MARKERS = {"i don't know", "dont know", "not sure", "no idea", "i cannot answer", "skip"}


@dataclass
class TextAnalysisResult:
    score: float
    depth: float
    clarity: float
    examples: float
    relevance: float
    features: dict


class TextAnalysisService:
    name = "text_analysis"
    version = "2.0.0"

    def __init__(self):
        self.matcher = JobMatchingService()

    def health(self) -> dict:
        return {"status": "ok", "formula": "Depth*.35 + Clarity*.25 + Examples*.20 + Relevance/Correctness*.20"}

    def analyze(
        self,
        question: str,
        answer: str,
        ideal_answer: str | None = None,
        duration_seconds: float = 0.0,
        expected_keywords: list[str] | None = None,
        question_type: str | None = None,
    ) -> TextAnalysisResult:
        answer_l = answer.lower().strip()
        words = re.findall(r"\b[\w+#.-]+\b", answer_l)
        word_count = len(words)
        duration_minutes = max(duration_seconds / 60, 0.01)
        wpm = word_count / duration_minutes
        filler_count = sum(answer_l.count(f) for f in FILLERS)
        technical_vocab = len([w for w in words if len(w) > 5 or w in {"api", "sql", "jwt", "ml", "nlp", "cv", "cnn", "rnn", "orm"}])

        weak_answer = any(marker in answer_l for marker in WEAK_ANSWER_MARKERS)
        depth = self._depth_score(word_count)
        fluency_penalty = min(40, filler_count * 8)
        wpm_score = 100 if 60 <= wpm <= 160 else max(30, 100 - abs(wpm - 110) * 0.6)
        clarity = max(0, min(100, (wpm_score * 0.55) + (min(100, technical_vocab * 7) * 0.25) + ((100 - fluency_penalty) * 0.20)))
        examples = self._examples_score(answer_l, word_count, question_type)

        ref = ideal_answer or question
        semantic_relevance = self.matcher.semantic_similarity(answer, ref)
        keyword_coverage = self._keyword_coverage(answer_l, expected_keywords or [])
        reasoning_score = self._reasoning_score(answer_l, question_type)
        llm_judge = self._optional_llm_judge(question, answer, ideal_answer)

        # Relevance here means answer correctness + question relevance. If an LLM key is configured,
        # it can judge correctness; otherwise semantic similarity + keywords + reasoning are used.
        if llm_judge is not None:
            relevance = round((llm_judge * 0.60) + (semantic_relevance * 0.25) + (keyword_coverage * 0.15), 2)
        else:
            relevance = round((semantic_relevance * 0.55) + (keyword_coverage * 0.25) + (reasoning_score * 0.20), 2)

        if weak_answer:
            depth = min(depth, 20)
            clarity = min(clarity, 35)
            examples = min(examples, 10)
            relevance = min(relevance, 15)

        score = round(depth * 0.35 + clarity * 0.25 + examples * 0.20 + relevance * 0.20, 2)
        return TextAnalysisResult(score, round(depth, 2), round(clarity, 2), round(examples, 2), round(relevance, 2), {
            "word_count": word_count,
            "words_per_minute": round(wpm, 2),
            "filler_count": filler_count,
            "technical_vocabulary_count": technical_vocab,
            "semantic_relevance": semantic_relevance,
            "keyword_coverage": keyword_coverage,
            "reasoning_score": reasoning_score,
            "llm_judge_score": llm_judge,
            "weak_answer_detected": weak_answer,
            "question_type": question_type,
            "expected_keywords": expected_keywords or [],
            "thresholds": {"low_depth_lt_words": 15, "optimal_depth_words": [40, 120], "optimal_wpm": [60, 160]},
        })

    def _depth_score(self, word_count: int) -> float:
        if word_count < 15:
            return 25
        if 40 <= word_count <= 140:
            return 100
        if word_count < 40:
            return 45 + (word_count - 15) * 2.2
        return max(60, 100 - (word_count - 140) * 0.25)

    def _examples_score(self, answer_l: str, word_count: int, question_type: str | None) -> float:
        has_example = any(m in answer_l for m in EXAMPLE_MARKERS)
        has_numbers = bool(re.search(r"\d+|percent|latency|accuracy|seconds|users|requests", answer_l))
        has_steps = len(re.findall(r"first|second|third|then|next|finally|step", answer_l)) >= 2
        base = 100 if has_example else min(75, max(20, word_count * 1.1))
        if question_type in {"coding", "puzzle", "system_design", "debugging"} and has_steps:
            base += 15
        if has_numbers:
            base += 10
        return round(min(100, base), 2)

    def _keyword_coverage(self, answer_l: str, keywords: list[str]) -> float:
        clean = [k.lower().strip() for k in keywords if k and len(str(k).strip()) > 1]
        if not clean:
            return 50.0
        matched = 0
        for kw in clean:
            if kw in answer_l:
                matched += 1
        return round(min(100, (matched / max(1, len(clean))) * 100), 2)

    def _reasoning_score(self, answer_l: str, question_type: str | None) -> float:
        markers = ["because", "therefore", "first", "then", "next", "finally", "trade-off", "edge case", "complexity", "validate", "test"]
        count = sum(1 for m in markers if m in answer_l)
        score = min(100, 35 + count * 12)
        if question_type == "coding" and any(x in answer_l for x in ["o(", "complexity", "hash", "heap", "sort", "loop"]):
            score += 20
        if question_type == "puzzle" and any(x in answer_l for x in ["case", "divide", "compare", "balance", "assume"]):
            score += 20
        return round(min(100, score), 2)

    def _optional_llm_judge(self, question: str, answer: str, ideal_answer: str | None) -> float | None:
        settings = get_settings()
        if settings.llm_provider.lower() != "openai" or not settings.openai_api_key:
            return None
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.openai_api_key)
            prompt = (
                "Score the candidate answer from 0 to 100 for correctness and relevance. "
                "Return only a number.\n"
                f"Question: {question}\nIdeal rubric: {ideal_answer or ''}\nCandidate answer: {answer}"
            )
            resp = client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=8,
            )
            value = float(re.findall(r"\d+(?:\.\d+)?", resp.choices[0].message.content)[0])
            return max(0, min(100, value))
        except Exception:
            return None