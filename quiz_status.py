"""Read one ILIAS quiz's metadata without opening or editing an attempt."""

from __future__ import annotations

from typing import Annotated, Literal, TypedDict

from pydantic import Field
from tue_api_wrapper.sdk import TuebingenAuthenticatedClient, UniversityCredentials


class QuizStatus(TypedDict):
    title: str
    url: str
    opens_at: str | None
    closes_at: str | None
    completed_attempts: int | None
    status: Literal["recorded_attempt", "no_attempt", "status_unavailable"]


def ilias_quiz_status(quiz_id: Annotated[int, Field(gt=0)]) -> QuizStatus:
    """Read dates and completed attempts for one ILIAS test object ref_id.

    Dates are the labels displayed by ILIAS, not necessarily course deadlines.
    A recorded attempt does not establish a score or exam admission.
    """
    client = TuebingenAuthenticatedClient(UniversityCredentials.from_env("/dev/null"))
    try:
        quiz = client.ilias.quiz(str(quiz_id))
    finally:
        client.close()
    attempts = quiz.completed_attempts
    if attempts is None:
        status = "status_unavailable"
    elif attempts == 0:
        status = "no_attempt"
    else:
        status = "recorded_attempt"
    return {
        "title": quiz.title,
        "url": f"https://ovidius.uni-tuebingen.de/goto.php/tst/{quiz_id}",
        "opens_at": quiz.opens_at,
        "closes_at": quiz.closes_at,
        "completed_attempts": attempts,
        "status": status,
    }
