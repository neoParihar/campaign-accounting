from flask import render_template, request, redirect, url_for, flash
from sqlalchemy.exc import IntegrityError

from . import bp
from .forms import (
    ContributionFilterForm,
    ContributionINDForm,
    ContributionCOMForm,
    ConfirmDeleteForm,
    populate_committee_choices,
)
from .services import (
    list_contributions,
    get_contribution,
    create_ind_contribution,
    create_com_contribution,
    update_contribution,
    delete_contribution,
    committee_choices,  # <-- added for filter dropdown
)


# ----------------- LIST + FILTERS -----------------
@bp.route("/")
def index():
    page = request.args.get("page", 1, type=int)
    per_page = 20

    filter_form = ContributionFilterForm(request.args)

    # The form already normalizes some fields (state, blanks -> None),
    # but we keep the mapping explicit for clarity.
    filters = {
        "search": filter_form.search.data or "",
        "source": filter_form.source.data if filter_form.source.data != "ALL" else "",
        "state": filter_form.state.data or "",
        "comm_id": filter_form.comm_id.data or "",
        "min_amount": filter_form.min_amount.data or "",
        "max_amount": filter_form.max_amount.data or "",
        "start_date": filter_form.start_date.data or "",
        "end_date": filter_form.end_date.data or "",
    }

    pagination = list_contributions(page, per_page, filters)
    contributions = pagination.items

    # Re-use the same committee choices as the contribution forms
    # for the filter dropdown (ID + name label).
    committee_filter_choices = committee_choices()

    return render_template(
        "contributions/list.html",
        filter_form=filter_form,
        pagination=pagination,
        contributions=contributions,
        committee_choices=committee_filter_choices,
    )


# ----------------- DETAIL -----------------
@bp.route("/<int:record_id>")
def detail(record_id):
    contrib = get_contribution(record_id)

    # Simple derived view info based on Source
    if contrib.Source == "IND":
        contributor_label = "Individual Contributor"
        contributor_name = contrib.Name
        recipient_label = "Recipient Committee"
        recipient_id = contrib.CommID
    else:  # COM
        contributor_label = "Contributor Committee"
        contributor_name = contrib.CommID
        recipient_label = "Recipient"
        recipient_id = contrib.OtherID or contrib.Name

    return render_template(
        "contributions/detail.html",
        contrib=contrib,
        contributor_label=contributor_label,
        contributor_name=contributor_name,
        recipient_label=recipient_label,
        recipient_id=recipient_id,
    )


# ----------------- CREATE IND -----------------
@bp.route("/create/ind", methods=["GET", "POST"])
def create_ind():
    form = ContributionINDForm()
    populate_committee_choices(form)

    if form.validate_on_submit():
        data = {
            "CommID": form.CommID.data,
            "TranDate": form.TranDate.data,
            "TranAmount": form.TranAmount.data,
            "Name": form.Name.data,
            "City": form.City.data,
            "State": form.State.data,
            "Occupation": form.Occupation.data,
            "AmendStatus": form.AmendStatus.data,
            "ReportType": form.ReportType.data,
            "TranPGI": form.TranPGI.data,
            "TranType": form.TranType.data,
            "EntityType": form.EntityType.data,
        }
        try:
            contrib = create_ind_contribution(data)
        except IntegrityError:
            # Likely an FK issue with CommID, or similar constraint
            flash(
                "Could not save the contribution due to a database constraint. "
                "Please verify the selected committee and try again.",
                "danger",
            )
        else:
            flash("Individual contribution created.", "success")
            return redirect(url_for("contributions.detail", record_id=contrib.RecordID))

    return render_template("contributions/create_ind.html", form=form)


# ----------------- CREATE COM -----------------
@bp.route("/create/com", methods=["GET", "POST"])
def create_com():
    form = ContributionCOMForm()
    populate_committee_choices(form)

    if form.validate_on_submit():
        data = {
            "CommID": form.CommID.data,
            "TranDate": form.TranDate.data,
            "TranAmount": form.TranAmount.data,
            "Name": form.Name.data,
            "City": form.City.data,
            "State": form.State.data,
            "Occupation": form.Occupation.data,
            "OtherID": form.OtherID.data,
            "AmendStatus": form.AmendStatus.data,
            "ReportType": form.ReportType.data,
            "TranPGI": form.TranPGI.data,
            "TranType": form.TranType.data,
            "EntityType": form.EntityType.data,
        }
        try:
            contrib = create_com_contribution(data)
        except IntegrityError:
            flash(
                "Could not save the contribution due to a database constraint. "
                "Please verify the committee and recipient IDs and try again.",
                "danger",
            )
        else:
            flash("Committee contribution created.", "success")
            return redirect(url_for("contributions.detail", record_id=contrib.RecordID))

    return render_template("contributions/create_com.html", form=form)


# ----------------- EDIT -----------------
@bp.route("/<int:record_id>/edit", methods=["GET", "POST"])
def edit(record_id):
    contrib = get_contribution(record_id)

    # Pre-populate form based on Source
    if contrib.Source == "IND":
        form = ContributionINDForm(
            CommID=contrib.CommID,
            TranDate=contrib.TranDate,
            TranAmount=contrib.TranAmount,
            Name=contrib.Name,
            City=contrib.City,
            State=contrib.State,
            Occupation=contrib.Occupation,
            AmendStatus=contrib.AmendStatus,
            ReportType=contrib.ReportType,
            TranPGI=contrib.TranPGI,
            TranType=contrib.TranType,
            EntityType=contrib.EntityType,
        )
        populate_committee_choices(form)
        template = "contributions/edit_ind.html"
    else:
        form = ContributionCOMForm(
            CommID=contrib.CommID,
            TranDate=contrib.TranDate,
            TranAmount=contrib.TranAmount,
            Name=contrib.Name,
            City=contrib.City,
            State=contrib.State,
            Occupation=contrib.Occupation,
            OtherID=contrib.OtherID,
            AmendStatus=contrib.AmendStatus,
            ReportType=contrib.ReportType,
            TranPGI=contrib.TranPGI,
            TranType=contrib.TranType,
            EntityType=contrib.EntityType,
        )
        populate_committee_choices(form)
        template = "contributions/edit_com.html"

    if form.validate_on_submit():
        if contrib.Source == "IND":
            data = {
                "CommID": form.CommID.data,
                "TranDate": form.TranDate.data,
                "TranAmount": form.TranAmount.data,
                "Name": form.Name.data,
                "City": form.City.data,
                "State": form.State.data,
                "Occupation": form.Occupation.data,
                "AmendStatus": form.AmendStatus.data,
                "ReportType": form.ReportType.data,
                "TranPGI": form.TranPGI.data,
                "TranType": form.TranType.data,
                "EntityType": form.EntityType.data,
                "OtherID": None,
            }
        else:
            data = {
                "CommID": form.CommID.data,
                "TranDate": form.TranDate.data,
                "TranAmount": form.TranAmount.data,
                "Name": form.Name.data,
                "City": form.City.data,
                "State": form.State.data,
                "Occupation": form.Occupation.data,
                "OtherID": form.OtherID.data,
                "AmendStatus": form.AmendStatus.data,
                "ReportType": form.ReportType.data,
                "TranPGI": form.TranPGI.data,
                "TranType": form.TranType.data,
                "EntityType": form.EntityType.data,
            }

        try:
            update_contribution(contrib, data)
        except IntegrityError:
            flash(
                "Could not update the contribution due to a database constraint. "
                "Please verify the committee and recipient IDs and try again.",
                "danger",
            )
        else:
            flash("Contribution updated.", "success")
            return redirect(url_for("contributions.detail", record_id=contrib.RecordID))

    return render_template(template, form=form, contrib=contrib)


# ----------------- DELETE -----------------
@bp.route("/<int:record_id>/delete", methods=["GET", "POST"])
def delete(record_id):
    contrib = get_contribution(record_id)
    form = ConfirmDeleteForm()

    if form.validate_on_submit():
        delete_contribution(contrib)
        flash("Contribution deleted.", "success")
        return redirect(url_for("contributions.index"))

    return render_template("contributions/delete.html", contrib=contrib, form=form)