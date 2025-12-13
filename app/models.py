from .extensions import db


class Candidate(db.Model):
    __tablename__ = "Candidates"

    CandID = db.Column(db.String(9), primary_key=True)
    CandName = db.Column(db.String(200), nullable=True)
    CandParty = db.Column(db.String(3), nullable=True)
    CandElectYr = db.Column(db.Integer, nullable=True)
    CandStateAbbr = db.Column(db.String(2), nullable=True)
    CandOffice = db.Column(db.String(1), nullable=True)
    CandOfficeDist = db.Column(db.Integer, nullable=True)
    CandIncumbent = db.Column(db.String(1), nullable=True)
    CandStatus = db.Column(db.String(1), nullable=True)
    CandPCC = db.Column(
        db.String(9),
        db.ForeignKey("Committees.CommID"),
        nullable=True
    )

    # Relationships
    principal_committee = db.relationship(
        "Committee",
        back_populates="candidates_with_pcc",
        foreign_keys=[CandPCC],
    )

    candidate_committees = db.relationship(
        "CandidateCommittee",
        back_populates="candidate",
        cascade="all, delete-orphan"
    )


class Committee(db.Model):
    __tablename__ = "Committees"

    CommID = db.Column(db.String(9), primary_key=True)
    CommName = db.Column(db.String(200), nullable=True)
    Designation = db.Column(db.String(1), nullable=True)
    CommType = db.Column(db.String(1), nullable=True)
    CommParty = db.Column(db.String(3), nullable=True)
    FilingFreq = db.Column(db.String(1), nullable=True)
    InterestGrpCategory = db.Column(db.String(1), nullable=True)
    ConnOrgName = db.Column(db.String(200), nullable=True)
    PrimaryCandID = db.Column(
        db.String(9),
        db.ForeignKey("Candidates.CandID"),
        nullable=True
    )

    # Relationships
    primary_candidate = db.relationship(
        "Candidate",
        backref="primary_for_committees",
        foreign_keys=[PrimaryCandID],
    )

    candidates_with_pcc = db.relationship(
        "Candidate",
        back_populates="principal_committee",
        foreign_keys=[Candidate.CandPCC],
    )

    candidate_committees = db.relationship(
        "CandidateCommittee",
        back_populates="committee",
        cascade="all, delete-orphan"
    )

    contributions = db.relationship(
        "Contribution",
        back_populates="committee",
        cascade="all, delete-orphan"
    )


class CandidateCommittee(db.Model):
    __tablename__ = "CandidateCommittee"

    LinkageID = db.Column(db.Integer, primary_key=True)
    CandID = db.Column(
        db.String(9),
        db.ForeignKey("Candidates.CandID"),
        nullable=False
    )
    CommID = db.Column(
        db.String(9),
        db.ForeignKey("Committees.CommID"),
        nullable=False
    )

    candidate = db.relationship(
        "Candidate",
        back_populates="candidate_committees"
    )
    committee = db.relationship(
        "Committee",
        back_populates="candidate_committees"
    )


class Contribution(db.Model):
    __tablename__ = "Contributions"

    RecordID = db.Column(db.BigInteger, primary_key=True)
    CommID = db.Column(
        db.String(9),
        db.ForeignKey("Committees.CommID"),
        nullable=True
    )
    AmendStatus = db.Column(db.String(1), nullable=True)
    ReportType = db.Column(db.String(3), nullable=True)
    TranPGI = db.Column(db.String(5), nullable=True)
    TranType = db.Column(db.String(3), nullable=True)
    EntityType = db.Column(db.String(3), nullable=True)
    Name = db.Column(db.String(200), nullable=True)
    City = db.Column(db.String(30), nullable=True)
    State = db.Column(db.String(2), nullable=True)
    Occupation = db.Column(db.String(38), nullable=True)
    OtherID = db.Column(db.String(9), nullable=True)
    TranDate = db.Column(db.Date, nullable=True)
    TranAmount = db.Column(db.Numeric(14, 2), nullable=True)
    Source = db.Column(db.String(3), nullable=True)

    committee = db.relationship(
        "Committee",
        back_populates="contributions"
    )