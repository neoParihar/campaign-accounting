from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, SubmitField
from wtforms.validators import Optional, Length


class CandidateFundingFilterForm(FlaskForm):
    election_year = SelectField(
        "Election Year",
        choices=[
            ("", "All"),
            ("2020", "2020"),
            ("2022", "2022"),
            ("2024", "2024"),
            ("2026", "2026"),
        ],
        default="",
        validators=[Optional()],
    )
    party = SelectField(
        "Party",
        choices=[
            ("", "All"),
            ("DEM", "DEM"),
            ("REP", "REP"),
            ("LIB", "LIB"),
            ("GRN", "GRN"),
            ("IND", "IND"),
        ],
        default="",
        validators=[Optional()],
    )
    state = StringField("State", validators=[Optional(), Length(max=2)])
    candidate_id = StringField("Candidate ID", validators=[Optional(), Length(max=9)])
    source = SelectField(
        "Source",
        choices=[
            ("ALL", "All"),
            ("IND", "Individuals"),
            ("COM", "Committees"),
        ],
        default="ALL",
        validators=[Optional()],
    )
    submit = SubmitField("Apply Filters")


class CommitteeActivityFilterForm(FlaskForm):
    committee_id = StringField("Committee ID", validators=[Optional(), Length(max=9)])
    comm_type = StringField("Committee Type", validators=[Optional(), Length(max=1)])
    state = StringField("State (Contrib)", validators=[Optional(), Length(max=2)])
    source = SelectField(
        "Source",
        choices=[
            ("ALL", "All"),
            ("IND", "Individuals"),
            ("COM", "Committees"),
        ],
        default="ALL",
        validators=[Optional()],
    )
    start_date = StringField("Start Date (YYYY-MM-DD)", validators=[Optional()])
    end_date = StringField("End Date (YYYY-MM-DD)", validators=[Optional()])
    submit = SubmitField("Apply Filters")