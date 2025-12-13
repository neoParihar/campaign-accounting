from datetime import date

from flask_wtf import FlaskForm
from wtforms import (
    StringField,
    DecimalField,
    DateField,
    SelectField,
    SubmitField,
)
from wtforms.validators import (
    DataRequired,
    Optional,
    Length,
    NumberRange,
)

from .services import committee_choices


def _blank_to_none(value):
    """Convert empty strings from the browser into None."""
    return value or None


def _state_filter(value):
    """Normalize US state abbreviations: uppercase, blank -> None."""
    if not value:
        return None
    value = value.strip().upper()
    return value or None


TRAN_TYPE_CHOICES = [
    ("", "— Select transaction type (optional) —"),
    ("RCPT", "Receipt"),
    ("DISB", "Disbursement"),
    ("REF", "Refund"),
]

ENTITY_TYPE_CHOICES = [
    ("", "— Select entity type (optional) —"),
    ("IND", "Individual"),
    ("COM", "Committee"),
    ("PAC", "PAC"),
]

SOURCE_CHOICES = [
    ("ALL", "All"),
    ("IND", "Individuals"),
    ("COM", "Committees"),
]


class ContributionFilterForm(FlaskForm):
    """
    Filter form for the Contributions list.
    """
    search = StringField("Search", validators=[Optional()])

    source = SelectField(
        "Source",
        choices=SOURCE_CHOICES,
        default="ALL",
    )

    state = StringField(
        "State",
        validators=[Optional(), Length(max=2)],
        filters=[_state_filter],
        render_kw={"placeholder": "e.g. CA"},
    )

    comm_id = StringField(
        "Committee ID",
        validators=[Optional(), Length(max=9)],
        filters=[_blank_to_none],
        render_kw={"placeholder": "e.g. C00123456"},
    )

    min_amount = StringField(
        "Min Amount",
        validators=[Optional()],
        filters=[_blank_to_none],
        render_kw={"placeholder": "e.g. 100"},
    )

    max_amount = StringField(
        "Max Amount",
        validators=[Optional()],
        filters=[_blank_to_none],
        render_kw={"placeholder": "e.g. 5000"},
    )

    start_date = StringField(
        "Start Date (YYYY-MM-DD)",
        validators=[Optional()],
        filters=[_blank_to_none],
        render_kw={"placeholder": "YYYY-MM-DD"},
    )

    end_date = StringField(
        "End Date (YYYY-MM-DD)",
        validators=[Optional()],
        filters=[_blank_to_none],
        render_kw={"placeholder": "YYYY-MM-DD"},
    )


class ContributionINDForm(FlaskForm):
    """
    IND: individual → committee contribution.
    CommID is a SelectField, and its choices must be populated
    via populate_committee_choices(form) before rendering.
    """
    CommID = SelectField(
        "Recipient Committee ",
        validators=[DataRequired()],
    )

    TranDate = DateField(
        "Transaction Date",
        validators=[Optional()],
        default=date.today,
    )

    TranAmount = DecimalField(
        "Amount($) ",
        validators=[DataRequired(), NumberRange(min=0)],
        places=2,
        render_kw={"placeholder": "e.g. 250.00"},
    )

    Name = StringField(
        "Contributor Name ",
        validators=[DataRequired(), Length(max=200)],
        render_kw={"placeholder": "Full contributor name"},
    )
    City = StringField(
        "City",
        validators=[Optional(), Length(max=30)],
        render_kw={"placeholder": "e.g. Sacramento"},
    )
    State = StringField(
        "State",
        validators=[Optional(), Length(max=2)],
        filters=[_state_filter],
        render_kw={"placeholder": "e.g. CA"},
    )
    Occupation = StringField(
        "Occupation",
        validators=[Optional(), Length(max=38)],
        render_kw={"placeholder": "Optional"},
    )

    AmendStatus = StringField(
        "Amend Status",
        validators=[Optional(), Length(max=1)],
    )
    ReportType = StringField(
        "Report Type",
        validators=[Optional(), Length(max=3)],
    )
    TranPGI = StringField(
        "Transaction PGI",
        validators=[Optional(), Length(max=5)],
    )
    TranType = StringField(
        "Transaction Type",
        validators=[Optional(), Length(max=3)],
    )
    EntityType = StringField(
        "Entity Type",
        validators=[Optional(), Length(max=3)],
    )

    submit = SubmitField("Save")


class ContributionCOMForm(FlaskForm):
    """
    COM: committee → committee/candidate contribution.
    CommID is a SelectField, and its choices must be populated
    via populate_committee_choices(form) before rendering.
    """
    CommID = SelectField(
        "Contributor Committee ",
        validators=[DataRequired()],
    )

    TranDate = DateField(
        "Transaction Date",
        validators=[Optional()],
        default=date.today,
    )

    TranAmount = DecimalField(
        "Amount ",
        validators=[DataRequired(), NumberRange(min=0)],
        places=2,
        render_kw={"placeholder": "e.g. 5000.00"},
    )

    Name = StringField(
        "Recipient Name ",
        validators=[DataRequired(), Length(max=200)],
        render_kw={"placeholder": "Recipient committee or candidate"},
    )
    City = StringField(
        "Recipient City",
        validators=[Optional(), Length(max=30)],
        render_kw={"placeholder": "e.g. Austin"},
    )
    State = StringField(
        "Recipient State",
        validators=[Optional(), Length(max=2)],
        filters=[_state_filter],
        render_kw={"placeholder": "e.g. TX"},
    )
    Occupation = StringField(
        "Recipient Occupation",
        validators=[Optional(), Length(max=38)],
        render_kw={"placeholder": "Optional"},
    )

    OtherID = StringField(
        "Recipient ID (Committee/Candidate)",
        validators=[Optional(), Length(max=9)],
        filters=[_blank_to_none],
        render_kw={"placeholder": "Linked CandID/CommID (optional)"},
    )

    AmendStatus = StringField(
        "Amend Status",
        validators=[Optional(), Length(max=1)],
    )
    ReportType = StringField(
        "Report Type",
        validators=[Optional(), Length(max=3)],
    )
    TranPGI = StringField(
        "Transaction PGI",
        validators=[Optional(), Length(max=5)],
    )
    TranType = StringField(
        "Transaction Type",
        validators=[Optional(), Length(max=3)],
    )
    EntityType = StringField(
        "Entity Type",
        validators=[Optional(), Length(max=3)],
    )

    submit = SubmitField("Save")


def populate_committee_choices(form):
    """Call this before rendering IND/COM forms."""
    form.CommID.choices = committee_choices()


class ConfirmDeleteForm(FlaskForm):
    """Simple form used only for delete confirmations (CSRF-protected)."""
    submit = SubmitField("Delete")
