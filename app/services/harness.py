from app.services.ai_service import AIService


class StudyForgeHarness:
    def __init__(self, ai_service: AIService) -> None:
        self.ai_service = ai_service

    def summarize(self, module, chunks) -> dict:
        return self.ai_service.generate_summary(module, chunks)

    def generate_quiz(self, module, chunks, num_questions: int = 5) -> dict:
        return self.ai_service.generate_quiz(module, chunks, num_questions)

    def generate_ds_blanc(
        self,
        module,
        chunks,
        difficulty: str = "medium",
        num_questions: int = 10,
        duration_minutes: int = 60,
        topics: str = "",
    ) -> dict:
        return self.ai_service.generate_ds_blanc(
            module,
            chunks,
            difficulty=difficulty,
            num_questions=num_questions,
            duration_minutes=duration_minutes,
            topics=topics,
        )
