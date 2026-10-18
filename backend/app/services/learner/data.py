"""All of the learner's data as one JSON export, and the reset of the learning state.

Reset clears review cards, notebook entries and lesson results; conversation and
practice-round history stays (the server keeps the learner's history).
"""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.content.lessons import B1_WOHNUNGSSUCHE_LESSON
from app.core.serialization import load_json
from app.models.flashcard import Flashcard
from app.models.user import User
from app.repositories import conversations as threads
from app.repositories import exam_sessions as rounds_repo
from app.repositories import flashcards as cards_repo
from app.repositories import lesson_records, satz_analyses
from app.repositories import mistakes as mistakes_repo
from app.repositories import mock_exams as mock_repo
from app.services.mock_exam.papers import export_rows as mock_exam_export


async def export_learner_data(db: AsyncSession, user: User) -> dict[str, Any]:
    """Full export of user profile, flashcards, mistakes, and progress as JSON."""
    cards = await cards_repo.all_cards(db, user.id)
    mistakes = await mistakes_repo.all_mistakes(db, user.id)
    conversations = await threads.conversations_by_creation(db, user.id)
    messages = await threads.messages_by_thread(db, user.id, (t.id for t in conversations))
    exam_rounds = await rounds_repo.rounds_by_start(db, user.id)
    analysed = await satz_analyses.all_analyses(db, user.id)
    papers = await mock_repo.all_papers(db, user.id)
    paper_sections = await mock_repo.sections_of(db, user.id, [p.id for p in papers])
    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "learner": {
            "name": user.username,
            "display_name": user.display_name,
            "native_language": user.native_language,
            "target_language": user.target_language,
            "bio": user.bio,
            "goals": load_json(user.learning_goals, []) if user.learning_goals else [],
        },
        "flashcards": [
            {
                "word": c.word,
                "definition": c.definition,
                "example": c.example_sentence,
                "repetitions": c.repetitions,
                "interval": c.interval,
                "ease_factor": c.ease_factor,
                "next_review": str(c.next_review),
            }
            for c in cards
        ],
        "mistakes_notebook": [
            {
                "original": m.original_text,
                "corrected": m.corrected_text,
                "category": m.category,
                "reason": m.reason_english,
                "mastered": m.mastered,
            }
            for m in mistakes
        ],
        "conversations": [
            {
                "id": t.id,
                "title": t.title,
                "channel": t.source,
                "created_at": str(t.created_at),
                "messages": [
                    {"role": m.role, "content": m.content, "created_at": str(m.created_at)}
                    for m in messages[t.id]
                ],
            }
            for t in conversations
        ],
        "b1_practice_rounds": [
            {
                "id": r.id,
                "round_number": r.round_number,
                "teil": r.teil,
                "mode": r.mode.value,
                "topic_title": r.topic_title,
                "status": r.status.value,
                "report_id": r.report_id,
                "started_at": str(r.started_at),
                "ended_at": str(r.ended_at),
                "turns": load_json(r.turns_json, []),
            }
            for r in exam_rounds
        ],
        "satzmaschine_sentences": [
            {"sentence": a.sentence_text, "analysed_at": str(a.created_at), "analysis": load_json(a.analysis_json, {})}
            for a in analysed
        ],
        "mock_exams": mock_exam_export(papers, paper_sections),
    }


async def reset_learning_state(db: AsyncSession, user: User) -> None:
    """Clear cards, notebook and lesson results, then add the three starter cards again."""
    await cards_repo.delete_all(db, user.id)
    await mistakes_repo.delete_all(db, user.id)
    await lesson_records.delete_all(db, user.id)
    await db.commit()
    for v in B1_WOHNUNGSSUCHE_LESSON.vocabulary[:3]:
        db.add(
            Flashcard(
                user_id=user.id,
                study_plan_id=1,
                word=v["word"],
                definition=v["translation"],
                translation=v["translation"],
                example_sentence=v["example"],
                ease_factor=2.5,
                interval=0,
                repetitions=0,
                next_review=date.today(),
            )
        )
    await db.commit()
