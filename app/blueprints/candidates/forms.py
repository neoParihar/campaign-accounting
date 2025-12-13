from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, SelectField, SubmitField
from wtforms.validators import (
    DataRequired,
    Optional,
    Length,
    NumberRange,
    ValidationError,
)

from app.models import Committee


def _blank_to_none(value):
    """Convert empty strings from the browser into None."""
    return value or None


def _state_filter(value):
    """Normalize US state abbreviations: uppercase, blank -> None."""
    if not value:
        return None
    value = value.strip().upper()
    return value or None


PARTY_CHOICES = [
    ("", "— Select party —"),
    ("DEM", "DEM"),
    ("REP", "REP"),
    ("LIB", "LIB"),
    ("GRN", "GRN"),
    ("IND", "Independent"),
]

OFFICE_CHOICES = [
    ("", "— Select office (optional) —"),
    ("H", "House (H)"),
    ("S", "Senate (S)"),
    ("P", "President (P)"),
]

INCUMBENT_CHOICES = [
    ("", "— Select incumbent status (optional) —"),
    ("I", "Incumbent (I)"),
    ("C", "Challenger (C)"),
    ("O", "Open seat (O)"),
]

STATUS_CHOICES = [
    ("", "— Select status (optional) —"),
    ("C", "Candidate (C)"),
    ("F", "Future (F)"),
    ("N", "Not running (N)"),
    ("W", "Withdrawn (W)"),
]

US_STATE_CHOICES = [
    ("", "— Select state (optional) —"),
    ("AL", "AL"), ("AK", "AK"), ("AZ", "AZ"), ("AR", "AR"),
    ("CA", "CA"), ("CO", "CO"), ("CT", "CT"), ("DE", "DE"),
    ("DC", "DC"), ("FL", "FL"), ("GA", "GA"), ("HI", "HI"),
    ("ID", "ID"), ("IL", "IL"), ("IN", "IN"), ("IA", "IA"),
    ("KS", "KS"), ("KY", "KY"), ("LA", "LA"), ("ME", "ME"),
    ("MD", "MD"), ("MA", "MA"), ("MI", "MI"), ("MN", "MN"),
    ("MS", "MS"), ("MO", "MO"), ("MT", "MT"), ("NE", "NE"),
    ("NV", "NV"), ("NH", "NH"), ("NJ", "NJ"), ("NM", "NM"),
    ("NY", "NY"), ("NC", "NC"), ("ND", "ND"), ("OH", "OH"),
    ("OK", "OK"), ("OR", "OR"), ("PA", "PA"), ("RI", "RI"),
    ("SC", "SC"), ("SD", "SD"), ("TN", "TN"), ("TX", "TX"),
    ("UT", "UT"), ("VT", "VT"), ("VA", "VA"), ("WA", "WA"),
    ("WV", "WV"), ("WI", "WI"), ("WY", "WY"),
]


class CandidateForm(FlaskForm):
    CandID = StringField(
        "Candidate ID *",
        validators=[DataRequired(), Length(max=9)],
        render_kw={"placeholder": "e.g. H0CA12345"},
    )

    CandName = StringField(
        "Name *",
        validators=[DataRequired(), Length(max=200)],
        render_kw={"placeholder": "e.g. Jane Q. Doe"},
    )

    CandParty = SelectField(
        "Party",
        choices=PARTY_CHOICES,
        validators=[Optional()],
        filters=[_blank_to_none],
    )

    CandElectYr = IntegerField(
        "Election Year",
        validators=[Optional(), NumberRange(min=1976, max=2100)],
        filters=[_blank_to_none],
        render_kw={"placeholder": "e.g. 2024"},
    )

    CandStateAbbr = SelectField(
        "State",
        choices=US_STATE_CHOICES,
        validators=[Optional()],
        filters=[_blank_to_none],
    )

    CandOffice = SelectField(
        "Office",
        choices=OFFICE_CHOICES,
        validators=[Optional()],
        filters=[_blank_to_none],
    )

    CandOfficeDist = IntegerField(
        "District",
        validators=[Optional()],
        filters=[_blank_to_none],
        render_kw={"placeholder": "e.g. 12"},
    )

    CandIncumbent = SelectField(
        "Incumbent Status",
        choices=INCUMBENT_CHOICES,
        validators=[Optional()],
        filters=[_blank_to_none],
    )

    CandStatus = SelectField(
        "Status",
        choices=STATUS_CHOICES,
        validators=[Optional()],
        filters=[_blank_to_none],
    )

    CandPCC = StringField(
        "Principal Committee ID",
        validators=[Optional(), Length(max=9)],
        filters=[_blank_to_none],
        render_kw={"placeholder": "Start typing to search, or leave blank"},
    )

    submit = SubmitField("Save")

    # ---- Custom field-level validation ----
    def validate_CandPCC(self, field):
        """
        If a Principal Committee ID is provided, ensure it exists
        in the Committees table. If left blank, it's allowed (nullable FK).
        """
        value = field.data

        # Blank (or converted to None by filter) is OK
        if not value:
            return

        committee = Committee.query.get(value)
        if committee is None:
            raise ValidationError(
                "Principal Committee ID does not exist. "
                "Enter a valid Committee ID from the Committees table, "
                "or leave this field blank."
            )


class ConfirmDeleteForm(FlaskForm):
    """Simple form used only for delete confirmations (CSRF-protected)."""
    submit = SubmitField("Delete")
