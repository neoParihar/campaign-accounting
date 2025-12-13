from flask import render_template, request, redirect, url_for, flash, current_app
from sqlalchemy.exc import IntegrityError

from . import bp
from .forms import CandidateForm, ConfirmDeleteForm
from .services import (
    list_candidates,
    get_candidate,
    create_candidate,
    update_candidate,
    delete_candidate,
    candidate_total_contributions,
)
from app.models import Committee


def _committee_suggestions(limit: int = 200):
    """
    Lightweight helper to provide a subset of committees for the
    Principal Committee ID datalist on candidate forms.
    """
    return (
        Committee.query
        .with_entities(Committee.CommID, Committee.CommName)
        .order_by(Committee.CommName)
        .limit(limit)
        .all()
    )


# ---------------------------------------
# LIST
# ---------------------------------------
@bp.route("/")
def index():
    page = request.args.get("page", 1, type=int)

    filters = {
        "search": (request.args.get("search") or "").strip(),
        "party": (request.args.get("party") or "").strip().upper(),
        "state": (request.args.get("state") or "").strip().upper(),
        "office": (request.args.get("office") or "").strip().upper(),
        "election_year": request.args.get("election_year", type=int),
    }

    pagination = list_candidates(page, 20, filters)

    return render_template(
        "candidates/list.html",
        pagination=pagination,
        candidates=pagination.items,
        search=filters["search"],
        party=filters["party"],
        state=filters["state"],
        office=filters["office"],
        election_year=filters["election_year"],
    )


# ---------------------------------------
# DETAIL
# ---------------------------------------
@bp.route("/<cand_id>")
def detail(cand_id):
    candidate = get_candidate(cand_id)
    total_count, total_amount = candidate_total_contributions(cand_id)

    return render_template(
        "candidates/detail.html",
        candidate=candidate,
        total_count=total_count,
        total_amount=total_amount,
    )


# ---------------------------------------
# CREATE
# ---------------------------------------
@bp.route("/create", methods=["GET", "POST"])
def create():
    form = CandidateForm()
    committee_suggestions = _committee_suggestions()

    if form.validate_on_submit():
        data = {
            k: v
            for k, v in form.data.items()
            if k not in ("submit", "csrf_token")
        }

        # Normalise empty PCC → None to avoid FK errors
        if not data.get("CandPCC"):
            data["CandPCC"] = None

        try:
            candidate = create_candidate(data)
        except IntegrityError:
            # Most likely: invalid CandPCC or other FK/constraint issue
            current_app.logger.exception("Error creating candidate")
            flash(
                "Could not save candidate. "
                "Please ensure the Principal Committee ID exists in Committees "
                "or leave it blank.",
                "danger",
            )
            return render_template(
                "candidates/create.html",
                form=form,
                committee_suggestions=committee_suggestions,
            )

        current_app.logger.info(
            "Created candidate %s (%s)", candidate.CandName, candidate.CandID
        )
        flash("Candidate created successfully.", "success")
        return redirect(url_for("candidates.detail", cand_id=candidate.CandID))

    return render_template(
        "candidates/create.html",
        form=form,
        committee_suggestions=committee_suggestions,
    )


# ---------------------------------------
# EDIT
# ---------------------------------------
@bp.route("/<cand_id>/edit", methods=["GET", "POST"])
def edit(cand_id):
    candidate = get_candidate(cand_id)
    form = CandidateForm(obj=candidate)
    committee_suggestions = _committee_suggestions()

    # Prevent ID changes (preserve any existing render_kw)
    render_kw = form.CandID.render_kw or {}
    render_kw["readonly"] = True
    form.CandID.render_kw = render_kw

    if form.validate_on_submit():
        data = {
            k: v
            for k, v in form.data.items()
            if k not in ("submit", "csrf_token", "CandID")
        }

        if not data.get("CandPCC"):
            data["CandPCC"] = None

        try:
            update_candidate(candidate, data)
        except IntegrityError:
            current_app.logger.exception("Error updating candidate")
            flash(
                "Could not update candidate. "
                "Please ensure the Principal Committee ID exists in Committees "
                "or leave it blank.",
                "danger",
            )
            return render_template(
                "candidates/edit.html",
                form=form,
                candidate=candidate,
                committee_suggestions=committee_suggestions,
            )

        flash("Candidate updated successfully.", "success")
        return redirect(url_for("candidates.detail", cand_id=candidate.CandID))

    return render_template(
        "candidates/edit.html",
        form=form,
        candidate=candidate,
        committee_suggestions=committee_suggestions,
    )


# ---------------------------------------
# DELETE
# ---------------------------------------
@bp.route("/<cand_id>/delete", methods=["GET", "POST"])
def delete(cand_id):
    candidate = get_candidate(cand_id)
    form = ConfirmDeleteForm()

    if form.validate_on_submit():
        delete_candidate(candidate)
        flash("Candidate deleted.", "success")
        return redirect(url_for("candidates.index"))

    return render_template("candidates/delete.html", candidate=candidate, form=form)
