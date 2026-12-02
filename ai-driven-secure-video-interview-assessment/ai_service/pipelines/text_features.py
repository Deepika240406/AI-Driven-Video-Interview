def extract_text_features(question: str, answer: str) -> dict:
    return {"question_length": len(question.split()), "answer_length": len(answer.split())}
