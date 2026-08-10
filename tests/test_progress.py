from __future__ import annotations

from dataclasses import dataclass

from tuebingen_plugin.progress import derive_academic_progress


@dataclass(frozen=True)
class _Exam:
    title: str
    status: str | None
    cp: str | None
    grade: str | None = None


def test_progress_counts_only_explicit_passed_numeric_credit() -> None:
    result = derive_academic_progress(
        [
            _Exam("Passed code", "BE", "6", "1,7"),
            _Exam("Passed text", "Bestanden", "3,5"),
            _Exam("Failed", "NB", "9"),
            _Exam("No result", None, "12"),
            _Exam("Ambiguous credit", "BE", None),
        ]
    )

    assert result["earned_credits"] == 9.5
    assert result["enrolled_credits"] is None
    assert result["planned_credits"] is None
    assert [record["title"] for record in result["evidence"]] == [
        "Passed code",
        "Passed text",
    ]


def test_progress_deduplicates_identical_evidence_and_never_uses_title() -> None:
    record = _Exam("Definitely Passed 30 CP", None, "30")
    passed = _Exam("Module", "passed", "6.0")

    result = derive_academic_progress([record, passed, passed])

    assert result["earned_credits"] == 6
    assert result["evidence"] == [
        {"title": "Module", "status": "passed", "cp": "6.0", "grade": None}
    ]


def test_progress_preserves_ambiguous_account_totals_without_reporting_zero() -> None:
    result = derive_academic_progress(
        [
            _Exam(
                "Zählkonto M.Sc. Informatik / Computer Science",
                "PV",
                "9.0",
                "1.86",
            )
        ]
    )

    assert result["earned_credits"] is None
    assert result["verified_passed_credits"] == 0
    assert result["evidence"] == []
    assert result["records"] == [
        {
            "title": "Zählkonto M.Sc. Informatik / Computer Science",
            "status": "PV",
            "cp": "9.0",
            "grade": "1.86",
        }
    ]
