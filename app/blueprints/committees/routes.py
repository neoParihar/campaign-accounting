from flask import render_template, request, redirect, url_for, flash, current_app
from sqlalchemy.exc import IntegrityError

from . import bp
from .forms import CommitteeForm, ConfirmDeleteForm
from .services import (
    list_committees,
    get_committee,
    create_committee,
    update_committee,
    delete_committee,
    committee_activity_metrics,
)
from app.models import Candidate


def _candidate_suggestions(limit: int = 200):
    """
    Provide a subset of candidates for the Primary Candidate ID
    datalist on committee forms.
    """
    return (
        Candidate.query
        .with_entities(Candidate.CandID, Candidate.CandName)
        .order_by(Candidate.CandName)
        .limit(limit)
        .all()
    )


# ----------------- LIST -----------------
@bp.route("/")
def index():
    page = request.args.get("page", 1, type=int)

    filters = {
        "search": (request.args.get("search") or "").strip(),
        "comm_type": (request.args.get("comm_type") or "").strip().upper(),
        "comm_party": (request.args.get("comm_party") or "").strip().upper(),
        "filing": (request.args.get("filing") or "").strip().upper(),
    }

    pagination = list_committees(page, 20, filters)
    return render_template(
        "committees/list.html",
        pagination=pagination,
        committees=pagination.items,
        search=filters["search"],
        comm_type=filters["comm_type"],
        comm_party=filters["comm_party"],
        filing=filters["filing"],
    )


# ----------------- DETAIL -----------------
@bp.route("/<comm_id>")
def detail(comm_id):
    committee = get_committee(comm_id)
    total_count, total_amount = committee_activity_metrics(comm_id)

    return render_template(
        "committees/detail.html",
        committee=committee,
        total_count=total_count,
        total_amount=total_amount,
    )


# ----------------- CREATE -----------------
@bp.route("/create", methods=["GET", "POST"])
def create():
    form = CommitteeForm()
    candidate_suggestions = _candidate_suggestions()

    if form.validate_on_submit():
        data = {
            k: v
            for k, v in form.data.items()
            if k not in ("submit", "csrf_token")
        }

        # Normalise empty PrimaryCandID → None to avoid FK errors
        if not data.get("PrimaryCandID"):
            data["PrimaryCandID"] = None

        try:
            committee = create_committee(data)
        except IntegrityError:
            # Most likely: invalid PrimaryCandID or other FK/constraint issue
            current_app.logger.exception("Error creating committee")
            flash(
                "Could not save committee. "
                "Please ensure the Primary Candidate ID exists in Candidates "
                "or leave it blank.",
                "danger",
            )
            return render_template(
                "committees/create.html",
                form=form,
                candidate_suggestions=candidate_suggestions,
            )

        flash("Committee created successfully.", "success")
        return redirect(url_for("committees.detail", comm_id=committee.CommID))

    return render_template(
        "committees/create.html",
        form=form,
        candidate_suggestions=candidate_suggestions,
    )


# ----------------- EDIT -----------------
@bp.route("/<comm_id>/edit", methods=["GET", "POST"])
def edit(comm_id):
    committee = get_committee(comm_id)
    form = CommitteeForm(obj=committee)
    candidate_suggestions = _candidate_suggestions()

    # ID should not be editable (preserve any existing render_kw)
    render_kw = form.CommID.render_kw or {}
    render_kw["readonly"] = True
    form.CommID.render_kw = render_kw

    if form.validate_on_submit():
        data = {
            k: v
            for k, v in form.data.items()
            if k not in ("submit", "csrf_token", "CommID")
        }

        if not data.get("PrimaryCandID"):
            data["PrimaryCandID"] = None

        try:
            update_committee(committee, data)
        except IntegrityError:
            current_app.logger.exception("Error updating committee")
            flash(
                "Could not update committee. "
                "Please ensure the Primary Candidate ID exists in Candidates "
                "or leave it blank.",
                "danger",
            )
            return render_template(
                "committees/edit.html",
                form=form,
                committee=committee,
                candidate_suggestions=candidate_suggestions,
            )

        flash("Committee updated successfully.", "success")
        return redirect(url_for("committees.detail", comm_id=committee.CommID))

    return render_template(
        "committees/edit.html",
        form=form,
        committee=committee,
        candidate_suggestions=candidate_suggestions,
    )


# ----------------- DELETE -----------------
@bp.route("/<comm_id>/delete", methods=["GET", "POST"])
def delete(comm_id):
    committee = get_committee(comm_id)
    form = ConfirmDeleteForm()

    if form.validate_on_submit():
        delete_committee(committee)
        flash("Committee deleted.", "success")
        return redirect(url_for("committees.index"))

    return render_template("committees/delete.html", committee=committee, form=form)
