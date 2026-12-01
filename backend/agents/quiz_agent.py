import re
from services.llm_client import LLMClient
from services.cache_service import CacheService
from models.schemas import LearnerProfile, RoadmapResponse, QuizQuestion, QuizResponse

_CODE_REFERENCE_PATTERN = re.compile(
    r"\b(?:following|below|above|given)\s+(?:\w+\s+){0,2}(?:code|snippet|program|function|script|example)\b"
    r"|\b(?:this|the)\s+(?:code\s+snippet|snippet|code\s+below)\b",
    re.IGNORECASE,
)
_FENCED_CODE_PATTERN = re.compile(r"```[\s\S]*?```")
_OUTER_FENCE_PATTERN = re.compile(r"^\s*```([a-zA-Z0-9_#+-]*)[ \t]*\r?\n([\s\S]*?)```\s*$")


class QuizAgent:
    def __init__(self, llm_client: LLMClient = None):
        self.llm_client = llm_client or LLMClient()
        self.cache = CacheService()

    @staticmethod
    def _normalize_question(question: QuizQuestion) -> QuizQuestion:
        """Strips accidental markdown fences and unescapes literal newlines in code_snippet."""
        snippet = question.code_snippet
        lang = question.code_language

        if snippet is not None:
            if "\n" not in snippet and "\\n" in snippet:
                snippet = snippet.replace("\\n", "\n").replace("\\t", "  ")

            fence_match = _OUTER_FENCE_PATTERN.match(snippet)
            if fence_match:
                if not lang and fence_match.group(1):
                    lang = fence_match.group(1).strip()
                snippet = fence_match.group(2)

            snippet = snippet.strip("\r\n")
            if not snippet.strip():
                snippet = None
                lang = None

        return question.model_copy(update={"code_snippet": snippet, "code_language": lang})

    @classmethod
    def _normalize_quiz(cls, quiz: QuizResponse) -> QuizResponse:
        return quiz.model_copy(
            update={"questions": [cls._normalize_question(q) for q in quiz.questions]}
        )

    @staticmethod
    def _has_missing_code(quiz: QuizResponse) -> bool:
        """Returns True if any question references code without supplying a snippet or fenced block."""
        for q in quiz.questions:
            if not _CODE_REFERENCE_PATTERN.search(q.text or ""):
                continue
            has_snippet = bool(q.code_snippet and q.code_snippet.strip())
            has_inline_fence = bool(_FENCED_CODE_PATTERN.search(q.text or ""))
            if not has_snippet and not has_inline_fence:
                return True
        return False

    def generate_quiz(
        self,
        node_id: str,
        profile: LearnerProfile,
        roadmap: RoadmapResponse,
        force_refresh: bool = False,
        user_id: str = None,
    ) -> QuizResponse:
        active_node = next((n for n in roadmap.nodes if n.id == node_id), None)
        if not active_node:
            raise ValueError("Node not found in roadmap.")

        cache_key_kwargs = {"node_id": node_id, "target_role": profile.target_role}

        if not force_refresh:
            cached_quiz_str = self.cache.get("quiz_v3", **cache_key_kwargs)
            if cached_quiz_str:
                print(f"[CacheService] Cache HIT for quiz_v3 (node: {node_id})")
                return QuizResponse.model_validate_json(cached_quiz_str)

        print(f"[CacheService] Generating quiz via AI (node: {node_id}, force_refresh={force_refresh})")
        system_instruction = (
            "You are an expert technical AI tutor. Your goal is to evaluate if a learner has genuinely mastered a specific topic. "
            "Generate exactly 3 multiple-choice questions that test their applied, conceptual understanding. "
            "Whenever a question asks about code output, behavior, or debugging, you MUST populate `code_snippet` with the complete, "
            "runnable, properly indented multi-line code and set `code_language` (e.g. 'javascript', 'python'). "
            "Never refer to 'the following code' or 'this code snippet' unless `code_snippet` contains the full code."
        )

        diff_str = (
            active_node.data.difficulty.value
            if hasattr(active_node.data.difficulty, "value")
            else str(active_node.data.difficulty)
        )

        prompt = f"""
Learner Profile:
Target Role: {profile.target_role}
Experience Level: {diff_str}

Topic to Test:
Milestone Title: {active_node.data.label}
Description: {active_node.data.description}
Skills Acquired: {', '.join(active_node.data.skills_acquired)}

Generate exactly 3 multiple-choice questions to test the learner's understanding of this topic.
Ensure the questions are applied and conceptual, not just rote memorization.
Formatting Requirements:
1. For any question involving code, keep `text` as the question prompt only, put the complete multi-line indented code in `code_snippet` (raw code without triple backticks), and set `code_language` (e.g. "javascript").
2. For pure conceptual questions with no code, set `code_snippet` and `code_language` to null.
3. Options must be an array of exactly 4 strings. If an option refers to code identifiers, values, or errors, use single backticks (e.g. `undefined`, `TypeError`).
4. correct_option_index must be between 0 and 3 and MUST strictly match the explanation.
5. explanation must clearly explain why the correct answer is right and why the others are wrong.
"""

        response_str = self.llm_client.generate_structured_output(
            prompt=prompt,
            response_schema=QuizResponse,
            system_instruction=system_instruction,
        )
        quiz = self._normalize_quiz(QuizResponse.model_validate_json(response_str))

        if self._has_missing_code(quiz):
            print(f"[QuizAgent] Detected missing code snippet in generated quiz for {node_id}, regenerating...")
            correction_prompt = (
                f"{prompt}\n\n"
                "CRITICAL CORRECTION: Your previous response asked about 'the following code' or a snippet "
                "but left `code_snippet` empty. Every question referencing code MUST include the complete, "
                "self-contained multi-line code inside `code_snippet` and its language in `code_language`."
            )
            retry_str = self.llm_client.generate_structured_output(
                prompt=correction_prompt,
                response_schema=QuizResponse,
                system_instruction=system_instruction,
            )
            quiz = self._normalize_quiz(QuizResponse.model_validate_json(retry_str))

        if self._has_missing_code(quiz):
            raise ValueError("Generated quiz referenced a code snippet without including the code.")

        self.cache.set("quiz_v3", quiz.model_dump_json(), ttl_seconds=86400, **cache_key_kwargs)
        return quiz
