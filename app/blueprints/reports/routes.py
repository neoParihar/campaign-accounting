from flask import render_template, request
import time

from . import bp
from .forms import CandidateFundingFilterForm, CommitteeActivityFilterForm
from .services import (
    candidate_funding_breakdown,
    candidate_funding_totals,
    candidate_top_states,
    committee_activity_breakdown,
    committee_activity_totals,
    committee_monthly_trend,
)

# -------------------------------------------------------------------
# Simple in-memory caches for report results (per process)
# -------------------------------------------------------------------
_CANDIDATE_FUNDING_CACHE = {}
_COMMITTEE_ACTIVITY_CACHE = {}

# Cache TTL in seconds (adjust as you like)
# 600 = 10 minutes; 60 = 1 minute, etc.
REPORT_CACHE_TTL = 3600


@bp.route("/")
def home():
    return render_template("reports/home.html")


# ----------------- Candidate Funding Report -----------------
@bp.route("/candidate-funding")
def candidate_funding():
    form = CandidateFundingFilterForm(request.args)

    filters = {
        "election_year": form.election_year.data or "",
        "party": form.party.data or "",
        "state": (form.state.data or "").upper(),
        "candidate_id": form.candidate_id.data or "",
        "source": form.source.data or "ALL",
    }

    # Build a cache key based on filter combination
    cache_key = (
        filters["election_year"],
        filters["party"],
        filters["state"],
        filters["candidate_id"],
        filters["source"],
    )

    now = time.time()
    cached = _CANDIDATE_FUNDING_CACHE.get(cache_key)

    # Serve from cache if still fresh
    if cached and (now - cached["timestamp"] < REPORT_CACHE_TTL):
        breakdown = cached["breakdown"]
        totals = cached["totals"]
        top_states = cached["top_states"]
    else:
        # Heavy work: run services to compute report
        breakdown = candidate_funding_breakdown(filters)
        totals = candidate_funding_totals(breakdown)
        top_states = candidate_top_states(filters)

        _CANDIDATE_FUNDING_CACHE[cache_key] = {
            "timestamp": now,
            "breakdown": breakdown,
            "totals": totals,
            "top_states": top_states,
        }

    return render_template(
        "reports/candidate_funding.html",
        form=form,
        breakdown=breakdown,
        totals=totals,
        top_states=top_states,
    )


# ----------------- Committee Activity Report -----------------
@bp.route("/committee-activity")
def committee_activity():
    form = CommitteeActivityFilterForm(request.args)

    filters = {
        "committee_id": form.committee_id.data or "",
        "comm_type": form.comm_type.data or "",
        "state": (form.state.data or "").upper(),
        "source": form.source.data or "ALL",
        "start_date": form.start_date.data or "",
        "end_date": form.end_date.data or "",
    }

    # Build a cache key based on filter combination
    cache_key = (
        filters["committee_id"],
        filters["comm_type"],
        filters["state"],
        filters["source"],
        str(filters["start_date"]),
        str(filters["end_date"]),
    )

    now = time.time()
    cached = _COMMITTEE_ACTIVITY_CACHE.get(cache_key)

    if cached and (now - cached["timestamp"] < REPORT_CACHE_TTL):
        breakdown = cached["breakdown"]
        totals = cached["totals"]
        monthly = cached["monthly"]
    else:
        breakdown = committee_activity_breakdown(filters)
        totals = committee_activity_totals(breakdown)
        monthly = committee_monthly_trend(filters)

        _COMMITTEE_ACTIVITY_CACHE[cache_key] = {
            "timestamp": now,
            "breakdown": breakdown,
            "totals": totals,
            "monthly": monthly,
        }

    return render_template(
        "reports/committee_activity.html",
        form=form,
        breakdown=breakdown,
        totals=totals,
        monthly=monthly,
    )