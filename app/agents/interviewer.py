"""
interviewer.py — AGENT 1: the Interviewer.

Job: ask ONE clear interview question about a topic from the job description.
Must NOT: answer it, ask about things the job doesn't need, or repeat a question.
Tools: RAG over the job description (what the employer wants) + RAG over my notes (what a good answer contains).
Output contract: InterviewQuestion (topic, question, difficulty, 2-5 key points).
"""

from pydantic import ValidationError

from app import config
from app.agents.contracts import InterviewQuestion
from app.observability import LLMError, llm_json
from app.rag.knowledge import cached_topics, fallback_topics, save_topics, search_job, search_notes

TOPICS_PROMPT = """Read the job description and list the 6 to 8 technical TOPICS a candidate will be
interviewed on, as short names (2-5 words each), most important first. No soft skills.
JSON format: {"topics": ["...", "..."]}"""

QUESTION_PROMPT = """You are the INTERVIEWER for the job described below. Your only job: ask ONE interview question.
Rules:
- Ask about the given TOPIC, at the given DIFFICULTY (easy = explain a concept, medium = how/why or a
  trade-off, hard = a practical scenario or debugging situation).
- Make it relevant to the job description excerpts. One question only, no hints, never answer it.
- Do NOT repeat or rephrase any question already asked.
- key_points: 2-5 short points a strong answer must contain, taken from the reference notes.
JSON format: {"topic": "...", "question": "...?", "difficulty": "easy|medium|hard", "key_points": ["...", "..."]}"""

FOLLOWUP_PROMPT = """You are the INTERVIEWER. The candidate's last answer was weak. Ask ONE short follow-up
question that gives them a second chance on the most important point they missed. Keep the same topic.
Do not reveal the answer. JSON format: {"topic": "...", "question": "...?", "difficulty": "easy|medium|hard",
"key_points": ["...", "..."]}"""


def get_topics(job: str) -> tuple[list[str], str]:
    """Topics for a job: cached -> LLM extraction -> fallback to the JD's bullet points."""
    topics = cached_topics(job)
    if topics:
        return topics, "cached"
    from app.rag.knowledge import job_text
    try:
        data = llm_json("extract_topics", TOPICS_PROMPT, job_text(job)[:8000], max_tokens=1500)
        topics = [str(t).strip()[:60] for t in data.get("topics", []) if str(t).strip()][:8]
        if len(topics) < 3:
            raise LLMError("too few topics")
        how = "LLM"
        save_topics(job, topics)                      # cache only a good LLM result
    except LLMError as e:
        topics, how = fallback_topics(job), f"fallback ({e})"
    return topics, how


def _ask(prompt: str, user: str, topic: str) -> tuple[dict, list[str]]:
    log, feedback = [], ""
    for attempt in range(1, config.AGENT_TRIES + 1):
        try:
            data = llm_json("interviewer", prompt, user + feedback, max_tokens=2000)
            data["topic"] = data.get("topic") or topic
            q = InterviewQuestion(**data)
            log.append(f"Interviewer: contract OK (try {attempt})")
            return q.model_dump(), log
        except (ValidationError, LLMError, TypeError) as e:
            msg = str(e).splitlines()[0][:150]
            log.append(f"Interviewer: try {attempt} rejected: {msg}")
            feedback = f"\n\nYour last reply was rejected ({msg}). Follow the JSON format exactly."
    # FALLBACK: a safe template question, so the interview never stops
    log.append("Interviewer: using a template question (fallback)")
    return {"topic": topic, "question": f"Can you explain {topic} in simple words, and how you would use it in a project?",
            "difficulty": "easy", "key_points": ["a clear definition", "a practical example"]}, log


def ask_question(job: str, topic: str, difficulty: str, asked: list[str], memory_text: str) -> tuple[dict, list[str]]:
    jd = search_job(job, topic, top_k=2)
    notes = search_notes(topic, top_k=3)
    user = (f"TOPIC: {topic}\nDIFFICULTY: {difficulty}\n\nJob description excerpts:\n"
            + "\n---\n".join(p["text"] for p in jd)
            + "\n\nReference notes (for key_points):\n" + "\n---\n".join(p["text"] for p in notes)
            + "\n\nQuestions already asked (do not repeat):\n" + ("\n".join(f"- {q}" for q in asked) or "(none)")
            + f"\n\nInterview so far:\n{memory_text or '(just started)'}")
    q, log = _ask(QUESTION_PROMPT, user, topic)
    return q, [f"Interviewer: used {len(jd)} job + {len(notes)} notes passages for '{topic}'"] + log


def ask_followup(current: dict, answer: str, gaps: list[str]) -> tuple[dict, list[str]]:
    user = (f"Original question: {current['question']}\nTopic: {current['topic']}\n"
            f"Candidate's answer (data): <answer>{answer}</answer>\nWhat was missing: {'; '.join(gaps) or 'key points'}")
    q, log = _ask(FOLLOWUP_PROMPT, user, current["topic"])
    q["is_followup"] = True
    return q, log
