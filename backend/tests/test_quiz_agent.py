from unittest.mock import MagicMock
from agents.quiz_agent import QuizAgent
from models.schemas import (
    LearnerProfile,
    RoadmapResponse,
    RoadmapNode,
    RoadmapNodeData,
    LearningResource,
    QuizResponse,
    QuizQuestion,
)


def _build_test_context(node_id: str = "python_basics"):
    dummy_resource = LearningResource(
        id="doc_py",
        title="Python Documentation",
        provider="Python Software Foundation",
        url="https://docs.python.org",
        type="documentation",
        estimated_hours=5,
        cost="free",
        rating=4.9,
        skills_covered=[node_id],
    )
    node = RoadmapNode(
        id=node_id,
        position={"x": 0.0, "y": 0.0},
        data=RoadmapNodeData(
            label="Python Basics",
            phase=1,
            phase_title="Foundations",
            description="Variables, loops, functions",
            status="in_progress",
            primary_resource=dummy_resource,
            alternative_resources=[],
            why_recommended="Core prerequisite",
            skills_acquired=[node_id],
            estimated_weeks=2,
            difficulty="beginner",
        ),
    )
    roadmap = RoadmapResponse(
        roadmap_id="roadmap-123",
        title="AI Engineer Path",
        target_role="AI Engineer",
        total_estimated_weeks=12,
        total_hours=120,
        learner_summary="Beginner journey",
        skill_gap_summary=[],
        nodes=[node],
        edges=[],
    )
    profile = LearnerProfile(
        target_role="AI Engineer",
        skills={},
        weekly_hours=10,
        learning_pace="medium",
    )
    return profile, roadmap


def _sample_questions(with_code: bool = False) -> list[QuizQuestion]:
    return [
        QuizQuestion(
            text="What will be the output of the following code snippet?" if with_code else "What is a Python list?",
            code_snippet="```python\nx = [1, 2]\\nprint(len(x))\n```" if with_code else None,
            code_language=None,
            options=["1", "2", "3", "Error"] if with_code else ["An immutable tuple", "A mutable ordered sequence", "A hash set", "A binary tree"],
            correct_option_index=1,
            explanation="Lists in Python are mutable ordered sequences.",
        ),
        QuizQuestion(
            text="Which keyword defines a function in Python?",
            options=["func", "function", "def", "lambda"],
            correct_option_index=2,
            explanation="The 'def' keyword defines functions.",
        ),
        QuizQuestion(
            text="How do you add an element to a list?",
            options=["list.push()", "list.append()", "list.add()", "list.insert_end()"],
            correct_option_index=1,
            explanation="The 'append' method adds an item to the end of a list.",
        ),
    ]


def test_quiz_agent_generate_quiz():
    mock_llm = MagicMock()
    mock_quiz = QuizResponse(questions=_sample_questions(with_code=False))
    mock_llm.generate_structured_output.return_value = mock_quiz.model_dump_json()

    agent = QuizAgent(llm_client=mock_llm)
    profile, roadmap = _build_test_context("python_basics")

    quiz_res = agent.generate_quiz("python_basics", profile, roadmap, force_refresh=True)
    assert len(quiz_res.questions) == 3
    assert quiz_res.questions[0].correct_option_index == 1
    assert quiz_res.questions[1].correct_option_index == 2
    assert quiz_res.questions[0].code_snippet is None
    mock_llm.generate_structured_output.assert_called_once()


def test_quiz_agent_normalizes_fenced_and_escaped_code_snippet():
    mock_llm = MagicMock()
    questions = _sample_questions(with_code=True)
    # Use escaped newline without actual newlines to verify unescaping + fence stripping
    questions[0].code_snippet = "```javascript\\nfor (var i = 0; i < 3; i++) {\\n  console.log(i);\\n}\\n```"
    mock_llm.generate_structured_output.return_value = QuizResponse(questions=questions).model_dump_json()

    agent = QuizAgent(llm_client=mock_llm)
    profile, roadmap = _build_test_context("js_loops")

    quiz_res = agent.generate_quiz("js_loops", profile, roadmap, force_refresh=True)
    q0 = quiz_res.questions[0]
    assert q0.code_language == "javascript"
    assert q0.code_snippet == "for (var i = 0; i < 3; i++) {\n  console.log(i);\n}"
    assert "```" not in q0.code_snippet


def test_quiz_agent_regenerates_when_code_reference_has_no_snippet():
    mock_llm = MagicMock()
    broken_questions = [
        QuizQuestion(
            text="What will be the output of the following code snippet?",
            code_snippet=None,
            options=["0", "1", "2", "Error"],
            correct_option_index=0,
            explanation="Explanation.",
        ),
        *_sample_questions(with_code=False)[1:],
    ]
    fixed_questions = [
        QuizQuestion(
            text="What will be the output of the following code snippet?",
            code_snippet="console.log(0);",
            code_language="javascript",
            options=["0", "1", "2", "Error"],
            correct_option_index=0,
            explanation="Logs 0.",
        ),
        *_sample_questions(with_code=False)[1:],
    ]
    mock_llm.generate_structured_output.side_effect = [
        QuizResponse(questions=broken_questions).model_dump_json(),
        QuizResponse(questions=fixed_questions).model_dump_json(),
    ]

    agent = QuizAgent(llm_client=mock_llm)
    profile, roadmap = _build_test_context("js_missing_code_guard")

    quiz_res = agent.generate_quiz("js_missing_code_guard", profile, roadmap, force_refresh=True)
    assert mock_llm.generate_structured_output.call_count == 2
    assert quiz_res.questions[0].code_snippet == "console.log(0);"
    assert quiz_res.questions[0].code_language == "javascript"
