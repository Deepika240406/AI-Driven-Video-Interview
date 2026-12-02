from dataclasses import dataclass
from app.core.config import get_settings


@dataclass
class GeneratedQuestion:
    text: str
    difficulty: str
    context: dict


class QuestionGenerationService:
    """Adaptive question generator.

    The fallback generator is intentionally strong for demos even without an LLM key:
    - resume/project based
    - job-description based
    - technical concept
    - coding/pseudocode
    - debugging/scenario
    - puzzle/logic
    - system design
    Difficulty is routed from the current interview score.
    """

    name = "adaptive_question_generation"
    version = "2.0.0"

    QUESTION_PLAN = [
        "resume_project",
        "technical_depth",
        "coding",
        "debugging",
        "system_design",
        "puzzle",
        "behavioral",
        "job_scenario",
        "coding_optimization",
        "project_deep_dive",
        "security_scalability",
        "data_modeling",
        "testing_validation",
        "tradeoff",
        "closing_strength",
    ]

    def health(self) -> dict:
        return {"status": "ok", "provider": get_settings().llm_provider, "version": self.version}

    def difficulty_for_score(self, score: float) -> str:
        if score > 80:
            return "advanced"
        if score >= 50:
            return "intermediate"
        return "beginner"

    def generate(self, profile, job, previous_answers: list[str], current_score: float, question_number: int) -> GeneratedQuestion:
        difficulty = self.difficulty_for_score(current_score if question_number > 1 else 50)
        question_type = self.QUESTION_PLAN[(question_number - 1) % len(self.QUESTION_PLAN)]
        prompt = self._build_prompt(profile, job, previous_answers, difficulty, question_number, question_type)
        llm_question = self._call_llm(prompt)
        if llm_question:
            text = llm_question
        else:
            text = self._fallback_question(profile, job, difficulty, question_number, question_type)
        ideal = self._ideal_answer(profile, job, difficulty, question_type)
        keywords = self._expected_keywords(profile, job, question_type)
        return GeneratedQuestion(
            text=text,
            difficulty=difficulty,
            context={
                "prompt": prompt,
                "current_score": current_score,
                "question_type": question_type,
                "competency": self._competency(question_type),
                "ideal_answer": ideal,
                "expected_keywords": keywords,
                "rubric": {
                    "answer_quality": "Correctness, depth, relevance, concrete examples, trade-offs, and clarity",
                    "text_formula": "Depth*0.35 + Clarity*0.25 + Examples*0.20 + Relevance/Correctness*0.20",
                    "adaptive_rule": ">80 advanced, 50-80 intermediate, <50 beginner",
                },
            },
        )

    def _build_prompt(self, profile, job, previous_answers, difficulty, question_number, question_type) -> str:
        return (
            f"Generate question {question_number}/15 for a {difficulty} interview. "
            f"Question type: {question_type}. Job title: {job.title}. "
            f"JD: {job.description[:1200]}. Required skills: {job.required_skills}. "
            f"Candidate skills: {profile.technical_skills}, languages: {profile.programming_languages}. "
            f"Candidate projects: {profile.projects[:4]}. Candidate experience: {profile.work_experience[:3]}. "
            f"Previous answers: {previous_answers[-3:]}. Return one concise human interviewer question only."
        )

    def _call_llm(self, prompt: str) -> str | None:
        settings = get_settings()
        if settings.llm_provider.lower() == "openai" and settings.openai_api_key:
            try:
                from openai import OpenAI
                client = OpenAI(api_key=settings.openai_api_key)
                resp = client.chat.completions.create(
                    model=settings.openai_model,
                    messages=[
                        {"role": "system", "content": "You are a professional human technical interviewer. Ask one adaptive question only."},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.65,
                    max_tokens=180,
                )
                return resp.choices[0].message.content.strip()
            except Exception:
                return None
        return None

    def _fallback_question(self, profile, job, difficulty: str, question_number: int, question_type: str) -> str:
        skills = list(dict.fromkeys((profile.technical_skills or []) + (profile.programming_languages or []) + (job.required_skills or [])))
        skill = skills[(question_number - 1) % len(skills)] if skills else "your strongest technical skill"
        project = (profile.projects or ["one of your most relevant projects"])[0]
        role = job.title or "this role"

        if question_type == "resume_project":
            return f"I saw this project in your resume: {str(project)[:180]}. Can you explain the problem, your exact contribution, the tech stack, and the result?"
        if question_type == "technical_depth":
            if difficulty == "advanced":
                return f"Explain {skill} at production depth. What internal limitations, failure cases, and performance trade-offs should we consider for {role}?"
            if difficulty == "intermediate":
                return f"Explain how you have used {skill} in a real project, including the architecture and why you chose it."
            return f"Explain the basics of {skill} and give a simple example."
        if question_type == "coding":
            if difficulty == "advanced":
                return "Coding question: Design an efficient algorithm to find the top K most frequent words from a large stream of interview transcripts. Explain data structures, time complexity, and edge cases."
            if difficulty == "intermediate":
                return "Coding question: Given a list of candidate skill strings, write pseudocode to normalize them, remove duplicates, and rank the most relevant skills for a job description."
            return "Coding question: Write simple pseudocode to count how many times each word appears in a sentence."
        if question_type == "debugging":
            return f"Suppose a {skill}-based feature works locally but fails in production. How would you debug it step by step?"
        if question_type == "system_design":
            if difficulty == "advanced":
                return f"Design a scalable {role} system that processes resumes, video interviews, audio transcripts, and recruiter dashboards. Cover APIs, database schema, async workers, and monitoring."
            return f"Design a simple end-to-end system for {role} that accepts user input, stores data, runs AI inference, and shows results on a dashboard."
        if question_type == "puzzle":
            if difficulty == "advanced":
                return "Puzzle: You have 12 identical-looking coins and one is heavier or lighter. Using a balance scale only 3 times, how would you identify the odd coin and whether it is heavier or lighter? Explain your reasoning."
            if difficulty == "intermediate":
                return "Puzzle: You have two ropes, each burns in exactly 60 minutes but unevenly. How can you measure exactly 45 minutes?"
            return "Puzzle: If a train travels 60 km in 1 hour, how far does it travel in 15 minutes? Explain your reasoning."
        if question_type == "behavioral":
            return "Tell me about a time you got stuck in a technical problem. What did you try, what failed, and how did you finally solve it?"
        if question_type == "job_scenario":
            return f"In this job, you may need to build {job.description[:120]}. How would you approach the first two weeks of implementation?"
        if question_type == "coding_optimization":
            return "A resume parser is slow for large PDF files. What would you optimize first in code, model loading, database writes, and background processing?"
        if question_type == "project_deep_dive":
            return f"Choose the most technically difficult part of {str(project)[:120]}. What was the hardest bug or design decision, and how did you validate the solution?"
        if question_type == "security_scalability":
            return "How would you secure an AI interview platform with JWT auth, file uploads, video streams, and role-based dashboards?"
        if question_type == "data_modeling":
            return "Design database tables for jobs, candidates, resumes, interviews, questions, answers, evaluations, and integrity events. What relationships and indexes would you use?"
        if question_type == "testing_validation":
            return "How would you test that an AI scoring pipeline is reliable, fair, and not too slow for live interviews?"
        if question_type == "tradeoff":
            return f"Compare two possible approaches for implementing {skill} in this product. What trade-offs would make you choose one over the other?"
        return "Finally, summarize why your skills and project experience make you a strong fit for this role."

    def _ideal_answer(self, profile, job, difficulty: str, question_type: str) -> str:
        base = (
            f"A strong answer should be relevant to {job.title}, use the candidate's resume experience, "
            f"explain concrete implementation details, mention trade-offs, validation/testing, edge cases, and measurable outcomes. "
        )
        if question_type in {"coding", "coding_optimization"}:
            base += "For coding, the answer should include clear pseudocode or algorithm steps, data structures, complexity, and edge cases. "
        if question_type == "puzzle":
            base += "For puzzles, the answer should show step-by-step reasoning, not just the final answer. "
        if question_type == "system_design":
            base += "For system design, the answer should cover APIs, database, async processing, reliability, security, and monitoring. "
        if difficulty == "advanced":
            base += "Advanced answers should include bottlenecks, failure modes, scalability, security, and observability."
        elif difficulty == "intermediate":
            base += "Intermediate answers should include practical project experience and implementation choices."
        else:
            base += "Beginner answers should correctly explain fundamentals with a simple example."
        return base

    def _expected_keywords(self, profile, job, question_type: str) -> list[str]:
        base = list(dict.fromkeys((profile.technical_skills or []) + (profile.programming_languages or []) + (job.required_skills or [])))[:12]
        extra = {
            "coding": ["algorithm", "pseudocode", "complexity", "edge cases"],
            "coding_optimization": ["latency", "cache", "batch", "async", "profiling"],
            "system_design": ["api", "database", "queue", "worker", "monitoring", "security"],
            "puzzle": ["reasoning", "steps", "assumption"],
            "security_scalability": ["jwt", "rbac", "validation", "encryption", "rate limit"],
            "testing_validation": ["unit test", "integration", "metrics", "latency", "fairness"],
        }.get(question_type, [])
        return list(dict.fromkeys([str(x).lower() for x in base + extra]))

    def _competency(self, question_type: str) -> str:
        return {
            "resume_project": "resume authenticity and project ownership",
            "technical_depth": "technical fundamentals and depth",
            "coding": "coding and algorithmic thinking",
            "debugging": "debugging and production troubleshooting",
            "system_design": "architecture and scalability",
            "puzzle": "logical reasoning",
            "behavioral": "communication and problem solving",
            "job_scenario": "role-specific applied thinking",
            "coding_optimization": "performance optimization",
            "project_deep_dive": "project depth and validation",
            "security_scalability": "security and reliability",
            "data_modeling": "database architecture",
            "testing_validation": "testing and model validation",
            "tradeoff": "engineering judgment",
            "closing_strength": "role fit",
        }.get(question_type, "general technical evaluation")