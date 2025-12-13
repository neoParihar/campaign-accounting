from sqlalchemy import or_

from app.extensions import db
from app.models import Committee, Contribution


def list_committees(page: int, per_page: int, filters: dict):
    """
    Paginated committee list with filters:
    - search: name or ID
    - comm_type: CommType
    - comm_party: CommParty
    - filing: FilingFreq
    """
    q = Committee.query

    search = (filters.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        q = q.filter(
            or_(
                Committee.CommName.ilike(like),
                Committee.CommID.ilike(like),
            )
        )

    comm_type = (filters.get("comm_type") or "").strip()
    if comm_type:
        q = q.filter(Committee.CommType == comm_type)

    comm_party = (filters.get("comm_party") or "").strip()
    if comm_party:
        q = q.filter(Committee.CommParty == comm_party)

    filing = (filters.get("filing") or "").strip()
    if filing:
        q = q.filter(Committee.FilingFreq == filing)

    q = q.order_by(Committee.CommName.asc())

    return q.paginate(page=page, per_page=per_page, error_out=False)


def get_committee(comm_id: str) -> Committee:
    return Committee.query.get_or_404(comm_id)


def create_committee(data: dict) -> Committee:
    committee = Committee(**data)
    db.session.add(committee)
    db.session.commit()
    return committee


def update_committee(committee: Committee, data: dict) -> Committee:
    for key, value in data.items():
        setattr(committee, key, value)
    db.session.commit()
    return committee


def delete_committee(committee: Committee) -> None:
    db.session.delete(committee)
    db.session.commit()


def committee_activity_metrics(comm_id: str):
    """
    Simple helper to show total contributions for a committee
    on the detail page. Adjust if you already had a different implementation.
    """
    q = db.session.query(
        db.func.count(Contribution.RecordID),
        db.func.coalesce(db.func.sum(Contribution.TranAmount), 0),
    ).filter(Contribution.CommID == comm_id)

    total_count, total_amount = q.one()
    return int(total_count or 0), float(total_amount or 0.0)