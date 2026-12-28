"""The worklist: answers kept, outcomes added later, and how often each was right."""

from ..core.errors import ConflictError, InvalidInputError, NotFoundError
from ..domain.entities import CLASSES, MOST_CASES, UNSURE, AuditEvent, Case, Page
from ..domain.ports import AuditLog, CaseRepository


class CaseService:
    def __init__(self, cases: CaseRepository, audit: AuditLog, actor: str):
        self._cases, self._audit, self._actor = cases, audit, actor

    def keep(self, case: Case) -> Case:
        if self._cases.search(0, 1).total >= MOST_CASES:
            raise ConflictError("Your worklist is full. Delete a case first.")
        saved = self._cases.add(case)
        self._audit.record(AuditEvent(self._actor, "case_saved", f"id={saved.id} task={saved.task}"))
        return saved

    def search(self, offset: int, limit: int) -> Page[Case]:
        return self._cases.search(offset, limit)

    def get(self, case_id: int) -> Case:
        if found := self._cases.get(case_id):
            return found
        raise NotFoundError

    def set_outcome(self, case_id: int, outcome: str) -> Case:
        if outcome not in CLASSES.get(self.get(case_id).task, ()):
            raise InvalidInputError("{field} is not one of the allowed choices.", field="Outcome")
        if found := self._cases.set_outcome(case_id, outcome):
            self._audit.record(AuditEvent(self._actor, "outcome_added", f"id={case_id}"))
            return found
        raise NotFoundError

    def remove(self, case_id: int) -> None:
        if not self._cases.remove(case_id):
            raise NotFoundError
        self._audit.record(AuditEvent(self._actor, "case_deleted", f"id={case_id}"))

    def agreement(self) -> dict:
        """Against known outcomes, on the owner's own patients: the model and the first reading."""
        known = [case for case in self._cases.all() if case.outcome]
        tally = {}
        for name, verdict in (("model", lambda c: c.answer), ("reader", lambda c: c.reading)):
            said = [(verdict(c), c.outcome, CLASSES[c.task][0]) for c in known if verdict(c)]
            tally[name] = {
                "cases": len(said),
                "right": sum(answer == truth for answer, truth, _ in said),
                "unsure": sum(answer == UNSURE for answer, _, _ in said),
                "missed": sum(answer == safe != truth for answer, truth, safe in said),
                "to_find": sum(truth != safe for _, truth, safe in said),
            }
        return {"with_outcome": len(known), **tally}
