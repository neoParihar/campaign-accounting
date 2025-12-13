from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Optional

from flask import current_app
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Contribution, Committee


def _parse_decimal(value: Optional[str]) -> Optional[Decimal]:
    if not value:
        return None
    try:
        return Decimal(value)
    except (InvalidOperation, TypeError):
        return None


def _parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _normalize_state(value: Optional[str]) -> Optional[str]:
    """Uppercase state codes and turn blanks into None."""
    if not value:
        return None
    value = value.strip().upper()
    return value or None


def _blank_to_none(value: Any) -> Any:
    """Convert empty-string-ish values to None, leave others as-is."""
    if value == "" or value is None:
        return None
    return value


def _normalize_contrib_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize common Contribution fields:
    - blank strings -> None for nullable fields
    - state uppercased
    """
    nullable_fields = [
        "CommID",
        "AmendStatus",
        "ReportType",
        "TranPGI",
        "TranType",
        "EntityType",
        "Name",
        "City",
        "Occupation",
        "OtherID",
    ]

    for key in nullable_fields:
        if key in data:
            data[key] = _blank_to_none(data.get(key))

    # State normalization
    if "State" in data:
        data["State"] = _normalize_state(data.get("State"))

    return data


def list_contributions(page: int, per_page: int, filters: Dict[str, Any]):
    """Return paginated contributions with filters applied."""
    query = Contribution.query

    source = filters.get("source")
    if source in ("IND", "COM"):
        query = query.filter(Contribution.Source == source)

    search = filters.get("search")
    if search:
        like = f"%{search}%"
        query = query.filter(
            (Contribution.Name.ilike(like))
            | (Contribution.OtherID.ilike(like))
            | (Contribution.CommID.ilike(like))
        )

    state = filters.get("state")
    if state:
        query = query.filter(Contribution.State == state)

    comm_id = filters.get("comm_id")
    if comm_id:
        # Committee involved either as contributor (CommID) or as recipient (OtherID)
        query = query.filter(
            or_(
                Contribution.CommID == comm_id,
                Contribution.OtherID == comm_id,
            )
        )

    min_amount = _parse_decimal(filters.get("min_amount"))
    if min_amount is not None:
        query = query.filter(Contribution.TranAmount >= min_amount)

    max_amount = _parse_decimal(filters.get("max_amount"))
    if max_amount is not None:
        query = query.filter(Contribution.TranAmount <= max_amount)

    start_date = _parse_date(filters.get("start_date"))
    if start_date is not None:
        query = query.filter(Contribution.TranDate >= start_date)

    end_date = _parse_date(filters.get("end_date"))
    if end_date is not None:
        query = query.filter(Contribution.TranDate <= end_date)

    query = query.order_by(Contribution.TranDate.desc(), Contribution.RecordID.desc())
    return query.paginate(page=page, per_page=per_page)


def get_contribution(record_id: int) -> Contribution:
    return Contribution.query.get_or_404(record_id)


def _next_record_id() -> int:
    last_id = db.session.query(func.max(Contribution.RecordID)).scalar() or 0
    return int(last_id) + 1


def create_ind_contribution(data: Dict[str, Any]) -> Contribution:
    """
    Create IND contribution (individual contributor → committee recipient).
    OtherID is always NULL for individual contributions.
    """
    data = _normalize_contrib_data(data)

    contrib = Contribution()
    contrib.RecordID = _next_record_id()
    contrib.CommID = data.get("CommID")
    contrib.AmendStatus = data.get("AmendStatus")
    contrib.ReportType = data.get("ReportType")
    contrib.TranPGI = data.get("TranPGI")
    contrib.TranType = data.get("TranType")
    contrib.EntityType = data.get("EntityType")
    contrib.Name = data.get("Name")
    contrib.City = data.get("City")
    contrib.State = data.get("State")
    contrib.Occupation = data.get("Occupation")
    contrib.OtherID = None  # IND contributions never have OtherID
    contrib.TranDate = data.get("TranDate")
    contrib.TranAmount = data.get("TranAmount")
    contrib.Source = "IND"

    db.session.add(contrib)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.exception("Error creating IND contribution")
        raise

    return contrib


def create_com_contribution(data: Dict[str, Any]) -> Contribution:
    """
    Create COM contribution (committee contributor → committee/candidate recipient).
    CommID is the contributor committee; OtherID is the recipient ID (optional).
    """
    data = _normalize_contrib_data(data)

    contrib = Contribution()
    contrib.RecordID = _next_record_id()
    contrib.CommID = data.get("CommID")  # contributor committee
    contrib.AmendStatus = data.get("AmendStatus")
    contrib.ReportType = data.get("ReportType")
    contrib.TranPGI = data.get("TranPGI")
    contrib.TranType = data.get("TranType")
    contrib.EntityType = data.get("EntityType")
    contrib.Name = data.get("Name")  # recipient name
    contrib.City = data.get("City")
    contrib.State = data.get("State")
    contrib.Occupation = data.get("Occupation")
    contrib.OtherID = data.get("OtherID")  # recipient ID (committee/candidate)
    contrib.TranDate = data.get("TranDate")
    contrib.TranAmount = data.get("TranAmount")
    contrib.Source = "COM"

    db.session.add(contrib)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.exception("Error creating COM contribution")
        raise

    return contrib


def update_contribution(contrib: Contribution, data: Dict[str, Any]) -> Contribution:
    """
    Update fields (except RecordID and Source).
    Data is normalized first so blanks become None and states are uppercase.
    """
    data = _normalize_contrib_data(data)

    for field in [
        "CommID",
        "AmendStatus",
        "ReportType",
        "TranPGI",
        "TranType",
        "EntityType",
        "Name",
        "City",
        "State",
        "Occupation",
        "OtherID",
        "TranDate",
        "TranAmount",
    ]:
        if field in data:
            setattr(contrib, field, data[field])

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.exception("Error updating contribution")
        raise

    return contrib


def delete_contribution(contrib: Contribution):
    db.session.delete(contrib)
    db.session.commit()


def committee_choices():
    """Return list of (CommID, 'CommID - CommName') for dropdowns."""
    committees = Committee.query.order_by(Committee.CommName).limit(500).all()
    return [
        (c.CommID, f"{c.CommID} - {c.CommName[:60] if c.CommName else ''}")
        for c in committees
    ]
