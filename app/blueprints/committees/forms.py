from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, SubmitField
from wtforms.validators import DataRequired, Optional, Length, ValidationError

from app.models import Candidate


def _blank_to_none(value):
    """Convert empty strings from the browser into None."""
    return value or None


DESIGNATION_CHOICES = [
    ("", "— Select designation (optional) —"),
    ("A", "Authorized"),
    ("J", "Joint Fundraising"),
    ("U", "Unauthorized"),
]

TYPE_CHOICES = [
    ("", "— Select committee type (optional) —"),
    ("P", "Party Committee"),
    ("C", "Candidate Committee"),
    ("N", "Non-party"),
    ("O", "Other"),
]

FILING_FREQ_CHOICES = [
    ("", "— Select filing frequency (optional) —"),
    ("M", "Monthly"),
    ("Q", "Quarterly"),
    ("A", "Ad hoc"),
]

PARTY_CHOICES = [
    ("", "— Select party (optional) —"),
    ("DEM", "DEM"),
    ("REP", "REP"),
    ("LIB", "LIB"),
    ("GRN", "GRN"),
    ("IND", "IND"),
]


class CommitteeForm(FlaskForm):
    CommID = StringField(
        "Committee ID *",
        validators=[DataRequired(), Length(max=9)],
        render_kw={"placeholder": "e.g. C00123456"},
    )

    CommName = StringField(
        "Committee Name *",
        validators=[DataRequired(), Length(max=200)],
        render_kw={"placeholder": "e.g. Friends of Jane Doe"},
    )

    Designation = SelectField(
        "Designation",
        choices=DESIGNATION_CHOICES,
        validators=[Optional()],
        filters=[_blank_to_none],
    )

    CommType = SelectField(
        "Committee Type",
        choices=TYPE_CHOICES,
        validators=[Optional()],
        filters=[_blank_to_none],
    )

    CommParty = SelectField(
        "Party",
        choices=PARTY_CHOICES,
        validators=[Optional()],
        filters=[_blank_to_none],
    )

    FilingFreq = SelectField(
        "Filing Frequency",
        choices=FILING_FREQ_CHOICES,
        validators=[Optional()],
        filters=[_blank_to_none],
    )

    InterestGrpCategory = StringField(
        "Interest Group Category",
        validators=[Optional(), Length(max=1)],
        filters=[_blank_to_none],
        render_kw={"placeholder": "Single-letter code (optional)"},
    )

    ConnOrgName = StringField(
        "Connected Organization Name",
        validators=[Optional(), Length(max=200)],
        filters=[_blank_to_none],
        render_kw={"placeholder": "If applicable, e.g. Example Corp PAC"},
    )

    PrimaryCandID = StringField(
        "Primary Candidate ID",
        validators=[Optional(), Length(max=9)],
        filters=[_blank_to_none],
        render_kw={"placeholder": "Start typing to search, or leave blank"},
    )

    submit = SubmitField("Save")

    # ---- Custom validation for FK-like field ----
    def validate_PrimaryCandID(self, field):
        """
        If a Primary Candidate ID is provided, ensure it exists
        in the Candidates table. If left blank, it's allowed (nullable FK).
        """
        value = field.data

        if not value:
            # Blank -> treated as None, which is valid (nullable FK)
            return

        candidate = Candidate.query.get(value)
        if candidate is None:
            raise ValidationError(
                "Primary Candidate ID does not exist. "
                "Enter a valid Candidate ID from the Candidates table, "
                "or leave this field blank."
            )


class ConfirmDeleteForm(FlaskForm):
    """Simple form used only for delete confirmations (CSRF-protected)."""
    submit = SubmitField("Delete")
