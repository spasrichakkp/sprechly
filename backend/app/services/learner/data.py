"""All of the learner's data as one JSON export, and the reset of the learning state.

Reset clears review cards, notebook entries, their practice log and brick progress;
conversation and practice-round history and the collected brick sentences stay (the server
keeps the learner's history).
"""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.content.starter_cards import STARTER_CARDS
from app.core.serialization import load_json
from app.models.flashcard import Flashcard
from app.models.user import User
from app.repositories import bausteine as bricks_repo
from app.repositories import brick_sentences as sentences_repo
from app.repositories import conversations as threads
from app.repositories import exam_sessions as rounds_repo
from app.repositories import flashcards as cards_repo
from app.repositories import mistakes as mistakes_repo
from app.repositories import mock_exams as mock_repo
from app.repositories import oral_exams as oral_repo
from app.repositories import practice_events as events_repo
from app.repositories import satz_analyses
from app.services.mock_exam.papers import export_rows as mock_exam_export


async def export_learner_data(db: AsyncSession, user: User) -> dict[str, Any]:
    """Full export of user profile, flashcards, mistakes, and progress as JSON."""
    cards = await cards_repo.all_cards(db, user.id)
    mistakes = await mistakes_repo.all_mistakes(db, user.id)
    conversations = await threads.conversations_by_creation(db, user.id)
    messages = await threads.messages_by_thread(db, user.id, (t.id for t in conversations))
    exam_rounds = await rounds_repo.rounds_by_start(db, user.id)
    oral_exams = await oral_repo.list_exams(db, user.id)
    analysed = await satz_analyses.all_analyses(db, user.id)
    papers = await mock_repo.all_papers(db, user.id)
    paper_sections = await mock_repo.sections_of(db, user.id, [p.id for p in papers])
    practice = await events_repo.all_events(db, user.id)
    bricks = await bricks_repo.progress_rows(db, user.id)
    brick_uses = await bricks_repo.spoken_uses(db, user.id)
    brick_sentences = await sentences_repo.all_sentences(db, user.id)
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
                "exam_id": r.exam_id,
                "started_at": str(r.started_at),
                "ended_at": str(r.ended_at),
                "turns": load_json(r.turns_json, []),
            }
            for r in exam_rounds
        ],
        "full_oral_exams": [
            {
                "id": e.id,
                "started_at": str(e.started_at),
                "ended_at": str(e.ended_at),
                "warmup": load_json(e.warmup_json, []),
                "result": load_json(e.result_json, None) if e.result_json else None,
            }
            for e in oral_exams
        ],
        "satzmaschine_sentences": [
            {"sentence": a.sentence_text, "analysed_at": str(a.created_at), "analysis": load_json(a.analysis_json, {})}
            for a in analysed
        ],
        "mock_exams": mock_exam_export(papers, paper_sections),
        "practice": [
            {"kind": e.kind.value, "outcome": e.outcome.value, "category": e.category,
             "quality": e.quality, "hints_used": e.hints_used, "at": str(e.created_at)}
            for e in practice
        ],
        "bausteine": [
            {"chunk_id": b.chunk_id, "reviews": b.reviews, "lapses": b.lapses, "interval": b.interval,
             "ease_factor": b.ease_factor, "next_review": str(b.next_review)}
            for b in bricks
        ],
        "bausteine_spoken": [
            {"chunk_id": u.chunk_id, "conversation_id": u.conversation_id, "at": str(u.created_at)}
            for u in brick_uses
        ],
        "bausteine_sentences": [
            {"source": s.source, "sentence": s.sentence, "original": s.original, "removed": s.hidden,
             "at": str(s.said_at)}
            for s in brick_sentences
        ],
    }


async def reset_learning_state(db: AsyncSession, user: User) -> None:
    """Clear cards, notebook, practice log and bricks, then add the three starter cards again."""
    await cards_repo.delete_all(db, user.id)
    await bricks_repo.delete_all(db, user.id)
    await mistakes_repo.delete_all(db, user.id)
    await events_repo.delete_all(db, user.id)
    await db.commit()
    for card in STARTER_CARDS:
        db.add(
            Flashcard(
                user_id=user.id,
                study_plan_id=1,
                word=card["word"],
                definition=card["translation"],
                translation=card["translation"],
                example_sentence=card["example"],
                ease_factor=2.5,
                interval=0,
                repetitions=0,
                next_review=date.today(),
            )
        )
    await db.commit()
