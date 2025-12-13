from flask import render_template
from sqlalchemy import func
import time

from . import bp
from ...extensions import db
from ...models import Candidate, Committee, Contribution

# -------------------------------------------------------------------
# Simple in-process cache for expensive dashboard stats
# -------------------------------------------------------------------
_DASHBOARD_CACHE = {
    "timestamp": None,
    "total_candidates": 0,
    "total_committees": 0,
    "total_contributions": 0,
    "total_amount": 0.0,
}

# How long to keep cached stats (in seconds)
# 600 = 10 minutes; change if you want fresher or more cached values
_DASHBOARD_CACHE_TTL = 3600


def _get_dashboard_stats():
    """Compute or return cached dashboard metrics.

    This avoids running full-table aggregates on Contributions
    on every single request, which is very expensive on a large
    FEC dataset and a small Azure MySQL tier.
    """
    now = time.time()
    ts = _DASHBOARD_CACHE["timestamp"]

    if ts is not None and (now - ts) < _DASHBOARD_CACHE_TTL:
        # Return cached values
        return (
            _DASHBOARD_CACHE["total_candidates"],
            _DASHBOARD_CACHE["total_committees"],
            _DASHBOARD_CACHE["total_contributions"],
            _DASHBOARD_CACHE["total_amount"],
        )

    # Recompute stats from the database
    total_candidates = db.session.query(func.count(Candidate.CandID)).scalar() or 0
    total_committees = db.session.query(func.count(Committee.CommID)).scalar() or 0

    # Single aggregate query for contributions: COUNT + SUM together
    total_contributions, total_amount = (
        db.session.query(
            func.count(Contribution.RecordID),
            func.coalesce(func.sum(Contribution.TranAmount), 0),
        )
        .one()
    )

    # Store in cache
    _DASHBOARD_CACHE.update(
        {
            "timestamp": now,
            "total_candidates": int(total_candidates),
            "total_committees": int(total_committees),
            "total_contributions": int(total_contributions or 0),
            "total_amount": float(total_amount or 0),
        }
    )

    return (
        _DASHBOARD_CACHE["total_candidates"],
        _DASHBOARD_CACHE["total_committees"],
        _DASHBOARD_CACHE["total_contributions"],
        _DASHBOARD_CACHE["total_amount"],
    )


@bp.route("/")
def home():
    """Home dashboard with basic metrics."""
    (
        total_candidates,
        total_committees,
        total_contributions,
        total_amount,
    ) = _get_dashboard_stats()

    # Recent contributions – this should be relatively cheap if you add
    # an index on TranDate:
    #   ALTER TABLE Contributions ADD INDEX idx_contributions_trandate (TranDate);
    recent_contributions = (
        db.session.query(Contribution)
        .order_by(Contribution.TranDate.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "main/home.html",
        total_candidates=total_candidates,
        total_committees=total_committees,
        total_contributions=total_contributions,
        total_amount=total_amount,
        recent_contributions=recent_contributions,
    )
