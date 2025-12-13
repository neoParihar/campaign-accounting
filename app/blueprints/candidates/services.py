from sqlalchemy import or_

from app.extensions import db
from app.models import Candidate, Committee, Contribution


# -----------------------------
# LIST / QUERY HELPERS
# -----------------------------
def list_candidates(page: int, per_page: int, filters: dict):
    """
    Paginated candidate list with optional filters:
    - search: ID or name
    - party: CandParty
    - state: CandStateAbbr
    - office: CandOffice
    - election_year: CandElectYr
    """
    q = Candidate.query

    search = (filters.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        q = q.filter(
            or_(
                Candidate.CandName.ilike(like),
                Candidate.CandID.ilike(like),
            )
        )

    party = (filters.get("party") or "").strip()
    if party:
        q = q.filter(Candidate.CandParty == party)

    state = (filters.get("state") or "").strip()
    if state:
        q = q.filter(Candidate.CandStateAbbr == state)

    office = (filters.get("office") or "").strip()
    if office:
        q = q.filter(Candidate.CandOffice == office)

    election_year = filters.get("election_year")
    if election_year:
        q = q.filter(Candidate.CandElectYr == election_year)

    q = q.order_by(Candidate.CandName.asc())

    return q.paginate(page=page, per_page=per_page, error_out=False)


def get_candidate(cand_id: str) -> Candidate:
    return Candidate.query.get_or_404(cand_id)


def create_candidate(data: dict) -> Candidate:
    candidate = Candidate(**data)
    db.session.add(candidate)
    db.session.commit()
    return candidate


def update_candidate(candidate: Candidate, data: dict) -> Candidate:
    for key, value in data.items():
        setattr(candidate, key, value)
    db.session.commit()
    return candidate


def delete_candidate(candidate: Candidate) -> None:
    db.session.delete(candidate)
    db.session.commit()


def candidate_total_contributions(cand_id: str):
    """
    Total contributions for a candidate via committees
    where PrimaryCandID == Candidate.CandID.
    """
    q = (
        db.session.query(
            db.func.count(Contribution.RecordID),
            db.func.coalesce(db.func.sum(Contribution.TranAmount), 0),
        )
        .join(Committee, Committee.CommID == Contribution.CommID)
        .filter(Committee.PrimaryCandID == cand_id)
    )
    total_count, total_amount = q.one()
    return int(total_count or 0), float(total_amount or 0.0)