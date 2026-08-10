from __future__ import annotations

from typing import Protocol, cast

from tue_api_wrapper.alma_official_documents import (  # type: ignore[import-untyped]
    download_exam_report,
    download_studyservice_report,
    list_exam_reports,
)
from tue_api_wrapper.client import AlmaClient  # type: ignore[import-untyped]

from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.serialization import serialize


class AlmaDocumentService(Protocol):
    def list_documents(self, client: object) -> list[dict[str, object]]: ...

    def download(self, client: object, document_id: str) -> object: ...


class WrapperAlmaDocuments:
    """Route opaque document references to the wrapper's report-specific flows."""

    def list_documents(self, client: object) -> list[dict[str, object]]:
        alma = cast(AlmaClient, client)
        sources = (
            ("exam", list_exam_reports(alma)),
            ("studyservice", alma.list_studyservice_reports()),
            ("enrolment", alma.list_enrollment_reports()),
        )
        documents: list[dict[str, object]] = []
        seen: set[str] = set()
        for kind, records in sources:
            serialized = serialize(records)
            if not isinstance(serialized, list):
                continue
            for record in serialized:
                if not isinstance(record, dict):
                    continue
                trigger = record.get("trigger_name")
                if not isinstance(trigger, str):
                    continue
                document_id = f"{kind}:{trigger}"
                if document_id in seen:
                    continue
                seen.add(document_id)
                documents.append(
                    {
                        "document_id": document_id,
                        "kind": kind,
                        "label": record.get("label"),
                    }
                )
        return documents

    def download(self, client: object, document_id: str) -> object:
        kind, separator, trigger = document_id.partition(":")
        if not separator or not trigger:
            raise PluginError("document_not_found", "The document reference is invalid.")
        alma = cast(AlmaClient, client)
        if kind == "exam":
            return download_exam_report(alma, trigger_name=trigger)
        if kind == "studyservice":
            return download_studyservice_report(alma, trigger_name=trigger)
        if kind == "enrolment":
            return alma.download_enrollment_report(trigger_name=trigger)
        raise PluginError("document_not_found", "The document reference is invalid.")
