from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Tuple, Optional

from sqlalchemy import func, case

from app.extensions import db
from app.models import Candidate, Committee, CandidateCommittee, Contribution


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


# -------------------------------------------------------------------
# Shared helpers for candidate funding logic
# -------------------------------------------------------------------
def _get_filtered_candidates(filters: Dict[str, Any]):
    """
    Return candidate rows that match the report filters.
    """
    election_year = filters.get("election_year")
    party = filters.get("party")
    state = filters.get("state")
    candidate_id = filters.get("candidate_id")

    q = db.session.query(
        Candidate.CandID,
        Candidate.CandName,
        Candidate.CandParty,
        Candidate.CandStateAbbr,
        Candidate.CandPCC,
    )

    if election_year:
        q = q.filter(Candidate.CandElectYr == int(election_year))
    if party:
        q = q.filter(Candidate.CandParty == party)
    if state:
        q = q.filter(Candidate.CandStateAbbr == state)
    if candidate_id:
        q = q.filter(Candidate.CandID == candidate_id)

    return q.all()


def _build_candidate_committee_maps(candidate_rows):
    """
    From a list of candidate rows, build:

    - cand_info:  cand_id -> {name, party, state}
    - cand_to_comms: cand_id -> set(comm_ids)
    - comm_to_cands: comm_id -> set(cand_ids)

    using:
      * Candidate.CandPCC
      * Committee.PrimaryCandID
      * CandidateCommittee linkage
    """
    cand_info: Dict[str, Dict[str, Any]] = {}
    cand_to_comms: Dict[str, set] = defaultdict(set)
    comm_to_cands: Dict[str, set] = defaultdict(set)

    cand_ids = [r.CandID for r in candidate_rows]

    # Base info + principal committee from CandPCC
    for r in candidate_rows:
        cand_info[r.CandID] = {
            "cand_id": r.CandID,
            "cand_name": r.CandName,
            "party": r.CandParty,
            "state": r.CandStateAbbr,
        }
        if r.CandPCC:
            cand_to_comms[r.CandID].add(r.CandPCC)
            comm_to_cands[r.CandPCC].add(r.CandID)

    if not cand_ids:
        return cand_info, cand_to_comms, comm_to_cands

    # Committees that declare this candidate as PrimaryCandID
    primary_committees = (
        db.session.query(Committee.CommID, Committee.PrimaryCandID)
        .filter(Committee.PrimaryCandID.in_(cand_ids))
        .all()
    )
    for comm in primary_committees:
        cand_id = comm.PrimaryCandID
        comm_id = comm.CommID
        if cand_id and comm_id:
            cand_to_comms[cand_id].add(comm_id)
            comm_to_cands[comm_id].add(cand_id)

    # CandidateCommittee link table
    link_rows = (
        db.session.query(CandidateCommittee.CandID, CandidateCommittee.CommID)
        .filter(CandidateCommittee.CandID.in_(cand_ids))
        .all()
    )
    for link in link_rows:
        if link.CommID:
            cand_to_comms[link.CandID].add(link.CommID)
            comm_to_cands[link.CommID].add(link.CandID)

    return cand_info, cand_to_comms, comm_to_cands


# --------------------------------------------
# Candidate Funding Report
# --------------------------------------------
def candidate_funding_breakdown(filters: Dict[str, Any]) -> List[dict]:
    """
    Aggregated contributions per candidate based on the *logical direction*
    from the data model:

    - IND: CommID is the recipient committee.
    - COM: CommID is the contributing committee, OtherID is the recipient
      (candidate or committee).

    For a given candidate, we treat as receipts:
      * IND rows where CommID is any of the candidate's committees
      * COM rows where OtherID is:
          - the candidate's own ID, OR
          - any of the candidate's committees
    """

    candidate_rows = _get_filtered_candidates(filters)
    if not candidate_rows:
        return []

    cand_info, cand_to_comms, comm_to_cands = _build_candidate_committee_maps(
        candidate_rows
    )

    cand_ids = list(cand_info.keys())
    all_comm_ids = set(comm_to_cands.keys())

    # Source filter
    source = filters.get("source")
    include_ind = source in (None, "", "ALL", "IND")
    include_com = source in (None, "", "ALL", "COM")

    # Prepare stats bucket per candidate
    stats: Dict[str, Dict[str, Any]] = {}
    for cid, info in cand_info.items():
        stats[cid] = {
            "cand_id": cid,
            "cand_name": info["cand_name"],
            "party": info["party"],
            "state": info["state"],
            "total_amount": 0.0,
            "total_count": 0,
            "ind_amount": 0.0,
            "com_amount": 0.0,
        }

    # Map committee -> candidates for quick lookup
    committee_to_candidates = comm_to_cands

    # ----------------- IND receipts -----------------
    if include_ind and all_comm_ids:
        ind_q = (
            db.session.query(
                Contribution.CommID,
                Contribution.TranAmount,
            )
            .filter(
                Contribution.Source == "IND",
                Contribution.CommID.in_(all_comm_ids),
            )
        )

        for comm_id, amount in ind_q.all():
            amt = float(amount or 0)
            for cand_id in committee_to_candidates.get(comm_id, []):
                s = stats[cand_id]
                s["total_amount"] += amt
                s["total_count"] += 1
                s["ind_amount"] += amt

    # ----------------- COM receipts -----------------
    if include_com:
        # Recipients can be candidate IDs or candidate committees
        recipient_ids = set(cand_ids) | all_comm_ids
        if recipient_ids:
            com_q = (
                db.session.query(
                    Contribution.OtherID,
                    Contribution.TranAmount,
                )
                .filter(
                    Contribution.Source == "COM",
                    Contribution.OtherID.in_(recipient_ids),
                )
            )

            for other_id, amount in com_q.all():
                amt = float(amount or 0)
                target_cands = set()

                # As committee recipient
                if other_id in committee_to_candidates:
                    target_cands.update(committee_to_candidates[other_id])

                # Direct to candidate ID
                if other_id in stats:
                    target_cands.add(other_id)

                for cand_id in target_cands:
                    s = stats[cand_id]
                    s["total_amount"] += amt
                    s["total_count"] += 1
                    s["com_amount"] += amt

    # Convert to list, sort by total_amount desc, limit 100
    result = list(stats.values())
    result.sort(key=lambda r: r["total_amount"], reverse=True)
    return result[:100]


def candidate_funding_totals(breakdown: List[dict]) -> dict:
    total_amount = sum(r["total_amount"] for r in breakdown)
    total_count = sum(r["total_count"] for r in breakdown)
    total_ind = sum(r["ind_amount"] for r in breakdown)
    total_com = sum(r["com_amount"] for r in breakdown)

    avg_amount = (total_amount / total_count) if total_count else 0.0
    largest = max((r["total_amount"] for r in breakdown), default=0.0)

    return {
        "total_amount": total_amount,
        "total_count": total_count,
        "total_ind": total_ind,
        "total_com": total_com,
        "avg_amount": avg_amount,
        "largest": largest,
    }


def candidate_top_states(filters: Dict[str, Any]) -> List[Tuple[str, float]]:
    """
    Top states by total contribution amount benefiting the filtered candidates.

    We use the same direction rules as candidate_funding_breakdown, but
    aggregate by Contribution.State instead of by candidate.
    """
    candidate_rows = _get_filtered_candidates(filters)
    if not candidate_rows:
        return []

    cand_info, cand_to_comms, comm_to_cands = _build_candidate_committee_maps(
        candidate_rows
    )

    cand_ids = list(cand_info.keys())
    all_comm_ids = set(comm_to_cands.keys())

    source = filters.get("source")
    include_ind = source in (None, "", "ALL", "IND")
    include_com = source in (None, "", "ALL", "COM")

    state_totals: Dict[str, float] = defaultdict(float)

    # ----------------- IND receipts -----------------
    if include_ind and all_comm_ids:
        ind_q = (
            db.session.query(
                Contribution.State,
                func.coalesce(Contribution.TranAmount, 0),
            )
            .filter(
                Contribution.Source == "IND",
                Contribution.CommID.in_(all_comm_ids),
                Contribution.State.isnot(None),
            )
        )
        for state, amount in ind_q.all():
            state_totals[state] += float(amount or 0)

    # ----------------- COM receipts -----------------
    if include_com:
        recipient_ids = set(cand_ids) | all_comm_ids
        if recipient_ids:
            com_q = (
                db.session.query(
                    Contribution.State,
                    func.coalesce(Contribution.TranAmount, 0),
                    Contribution.OtherID,
                )
                .filter(
                    Contribution.Source == "COM",
                    Contribution.OtherID.in_(recipient_ids),
                    Contribution.State.isnot(None),
                )
            )
            # Each qualifying COM row represents money into at least one
            # of the filtered candidates' networks, so we count it once.
            for state, amount, _other_id in com_q.all():
                state_totals[state] += float(amount or 0)

    # Sort and return top 10
    top = sorted(state_totals.items(), key=lambda x: x[1], reverse=True)[:10]
    return [(state, amt) for state, amt in top]


# --------------------------------------------
# Committee Activity Report
# --------------------------------------------
def _build_committees_base(filters: Dict[str, Any]):
    """
    Base query for committees matching ID/type filters; returned as subquery
    so we can easily join contribution aggregates onto it.
    """
    comm_id = filters.get("committee_id")
    comm_type = filters.get("comm_type")

    q = db.session.query(
        Committee.CommID.label("CommID"),
        Committee.CommName.label("CommName"),
        Committee.CommType.label("CommType"),
    )

    if comm_id:
        q = q.filter(Committee.CommID == comm_id)
    if comm_type:
        q = q.filter(Committee.CommType == comm_type)

    return q.subquery(name="comm_base")


def _apply_committee_contrib_filters(q, filters: Dict[str, Any]):
    """
    Apply state + date range filters based on contribution fields.
    """
    state = filters.get("state")
    if state:
        q = q.filter(Contribution.State == state)

    start_date = _parse_date(filters.get("start_date"))
    if start_date is not None:
        q = q.filter(Contribution.TranDate >= start_date)

    end_date = _parse_date(filters.get("end_date"))
    if end_date is not None:
        q = q.filter(Contribution.TranDate <= end_date)

    return q


def committee_activity_breakdown(filters: Dict[str, Any]) -> List[dict]:
    """
    Aggregated contributions per committee following the data model:

    For a given committee K:

      Inflows:
        - Source='IND' and CommID = K          (individuals giving to K)
        - Source='COM' and OtherID = K        (other committees/candidates giving to K)

      Outflows:
        - Source='COM' and CommID = K         (K giving to others)

    IND vs COM totals are based on inflows only:
      - ind_amount = sum of IND inflows
      - com_amount = sum of COM inflows
    """
    comm_base = _build_committees_base(filters)

    source = filters.get("source")
    include_ind = source in (None, "", "ALL", "IND")
    include_com = source in (None, "", "ALL", "COM")

    # ---------- IND inflows (only inflow, no outflow) ----------
    ind_inflows_sub = None
    if include_ind:
        q_ind = (
            db.session.query(
                Contribution.CommID.label("comm_id"),
                func.coalesce(func.sum(Contribution.TranAmount), 0).label("amount"),
                func.count(Contribution.RecordID).label("count"),
            )
            .join(comm_base, Contribution.CommID == comm_base.c.CommID)
            .filter(Contribution.Source == "IND")
        )
        q_ind = _apply_committee_contrib_filters(q_ind, filters)
        q_ind = q_ind.group_by(Contribution.CommID)
        ind_inflows_sub = q_ind.subquery(name="ind_inflows")

    # ---------- COM inflows (OtherID == committee) ----------
    com_inflows_sub = None
    if include_com:
        q_com_in = (
            db.session.query(
                Contribution.OtherID.label("comm_id"),
                func.coalesce(func.sum(Contribution.TranAmount), 0).label("amount"),
                func.count(Contribution.RecordID).label("count"),
            )
            .join(comm_base, Contribution.OtherID == comm_base.c.CommID)
            .filter(Contribution.Source == "COM")
        )
        q_com_in = _apply_committee_contrib_filters(q_com_in, filters)
        q_com_in = q_com_in.group_by(Contribution.OtherID)
        com_inflows_sub = q_com_in.subquery(name="com_inflows")

    # ---------- COM outflows (CommID == committee) ----------
    com_outflows_sub = None
    if include_com:
        q_com_out = (
            db.session.query(
                Contribution.CommID.label("comm_id"),
                func.coalesce(func.sum(Contribution.TranAmount), 0).label("amount"),
                func.count(Contribution.RecordID).label("count"),
            )
            .join(comm_base, Contribution.CommID == comm_base.c.CommID)
            .filter(Contribution.Source == "COM")
        )
        q_com_out = _apply_committee_contrib_filters(q_com_out, filters)
        q_com_out = q_com_out.group_by(Contribution.CommID)
        com_outflows_sub = q_com_out.subquery(name="com_outflows")

    # ---------- Assemble final per-committee view ----------
    ind_amount_col = (
        func.coalesce(ind_inflows_sub.c.amount, 0) if ind_inflows_sub is not None else 0
    )
    com_in_amount_col = (
        func.coalesce(com_inflows_sub.c.amount, 0) if com_inflows_sub is not None else 0
    )
    com_out_amount_col = (
        func.coalesce(com_outflows_sub.c.amount, 0) if com_outflows_sub is not None else 0
    )

    ind_count_col = (
        func.coalesce(ind_inflows_sub.c.count, 0) if ind_inflows_sub is not None else 0
    )
    com_in_count_col = (
        func.coalesce(com_inflows_sub.c.count, 0) if com_inflows_sub is not None else 0
    )
    com_out_count_col = (
        func.coalesce(com_outflows_sub.c.count, 0) if com_outflows_sub is not None else 0
    )

    inflows_expr = ind_amount_col + com_in_amount_col
    outflows_expr = com_out_amount_col
    net_expr = inflows_expr - outflows_expr
    txn_count_expr = ind_count_col + com_in_count_col + com_out_count_col

    q = db.session.query(
        comm_base.c.CommID.label("comm_id"),
        comm_base.c.CommName.label("comm_name"),
        comm_base.c.CommType.label("comm_type"),
        inflows_expr.label("inflows"),
        outflows_expr.label("outflows"),
        net_expr.label("net_amount"),
        txn_count_expr.label("txn_count"),
        ind_amount_col.label("ind_amount"),
        com_in_amount_col.label("com_amount"),
    )

    if ind_inflows_sub is not None:
        q = q.outerjoin(ind_inflows_sub, comm_base.c.CommID == ind_inflows_sub.c.comm_id)
    if com_inflows_sub is not None:
        q = q.outerjoin(com_inflows_sub, comm_base.c.CommID == com_inflows_sub.c.comm_id)
    if com_outflows_sub is not None:
        q = q.outerjoin(com_outflows_sub, comm_base.c.CommID == com_outflows_sub.c.comm_id)

    q = q.order_by(inflows_expr.desc())
    rows = q.limit(100).all()

    return [
        {
            "comm_id": r.comm_id,
            "comm_name": r.comm_name,
            "comm_type": r.comm_type,
            "inflows": float(r.inflows or 0),
            "outflows": float(r.outflows or 0),
            "net_amount": float(r.net_amount or 0),
            "txn_count": int(r.txn_count or 0),
            "ind_amount": float(r.ind_amount or 0),
            "com_amount": float(r.com_amount or 0),
        }
        for r in rows
    ]


def committee_activity_totals(breakdown: List[dict]) -> dict:
    """
    Aggregate totals from the per-committee breakdown, including
    overall IND vs COM amounts for the IND/COM totals card.
    """
    total_inflows = sum(r["inflows"] for r in breakdown)
    total_outflows = sum(r["outflows"] for r in breakdown)
    net = total_inflows - total_outflows
    total_txn = sum(r["txn_count"] for r in breakdown)

    total_ind = sum(r["ind_amount"] for r in breakdown)
    total_com = sum(r["com_amount"] for r in breakdown)

    avg_size = (total_inflows / total_txn) if total_txn else 0.0

    return {
        "total_inflows": total_inflows,
        "total_outflows": total_outflows,
        "net": net,
        "total_txn": total_txn,
        "avg_size": avg_size,
        "total_ind": total_ind,
        "total_com": total_com,
    }


def committee_monthly_trend(filters: Dict[str, Any]) -> List[dict]:
    """
    Monthly inflows vs outflows (for the filtered committee universe),
    using the same direction rules as committee_activity_breakdown.
    """
    comm_base = _build_committees_base(filters)

    source = filters.get("source")
    include_ind = source in (None, "", "ALL", "IND")
    include_com = source in (None, "", "ALL", "COM")

    # Helper to aggregate a query by month
    def _month_sum(q):
        q = _apply_committee_contrib_filters(q, filters)
        q = q.filter(Contribution.TranDate.isnot(None))
        q = q.group_by(func.date_format(Contribution.TranDate, "%Y-%m"))
        return q.all()

    inflows_by_month: Dict[str, float] = defaultdict(float)
    outflows_by_month: Dict[str, float] = defaultdict(float)

    # IND inflows
    if include_ind:
        q_ind = (
            db.session.query(
                func.date_format(Contribution.TranDate, "%Y-%m").label("month"),
                func.coalesce(func.sum(Contribution.TranAmount), 0).label("amount"),
            )
            .join(comm_base, Contribution.CommID == comm_base.c.CommID)
            .filter(Contribution.Source == "IND")
        )
        for month, amount in _month_sum(q_ind):
            inflows_by_month[month] += float(amount or 0)

    # COM inflows (OtherID == committee)
    if include_com:
        q_com_in = (
            db.session.query(
                func.date_format(Contribution.TranDate, "%Y-%m").label("month"),
                func.coalesce(func.sum(Contribution.TranAmount), 0).label("amount"),
            )
            .join(comm_base, Contribution.OtherID == comm_base.c.CommID)
            .filter(Contribution.Source == "COM")
        )
        for month, amount in _month_sum(q_com_in):
            inflows_by_month[month] += float(amount or 0)

        # COM outflows (CommID == committee)
        q_com_out = (
            db.session.query(
                func.date_format(Contribution.TranDate, "%Y-%m").label("month"),
                func.coalesce(func.sum(Contribution.TranAmount), 0).label("amount"),
            )
            .join(comm_base, Contribution.CommID == comm_base.c.CommID)
            .filter(Contribution.Source == "COM")
        )
        for month, amount in _month_sum(q_com_out):
            outflows_by_month[month] += float(amount or 0)

    # Merge months in order
    all_months = sorted(set(inflows_by_month.keys()) | set(outflows_by_month.keys()))
    result = []
    for m in all_months:
        result.append(
            {
                "month": m,
                "inflows": inflows_by_month.get(m, 0.0),
                "outflows": outflows_by_month.get(m, 0.0),
            }
        )
    return result