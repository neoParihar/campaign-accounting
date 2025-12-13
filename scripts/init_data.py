import os
from pathlib import Path
import zipfile

import mysql.connector
import pandas as pd
from dotenv import load_dotenv
from tqdm import tqdm
import requests


# -----------------------------
# Download configuration
# -----------------------------
DOWNLOAD_DIR = Path("./data")
FILES = [
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/cn26.zip",
        "save_as": "candidate_master.zip",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/cm26.zip",
        "save_as": "committee_master26.zip",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/pas226.zip",
        "save_as": "comm26.zip",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/ccl26.zip",
        "save_as": "candcom.zip",
    },
    {
        "url": "https://www.fec.gov/files/bulk-downloads/2026/indiv26.zip",
        "save_as": "indiv26.zip",
    },
]


# -----------------------------
# Helper functions
# -----------------------------
def download_file(url: str, dest_path: Path):
    """Download a file with a progress bar."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    chunk_size = 1024 * 1024  # 1 MB

    with requests.get(url, stream=True) as response:
        response.raise_for_status()

        total_size = int(response.headers.get("content-length", 0))
        content_type = response.headers.get("content-type", "unknown")
        print(f"Downloading {url}")
        print(f"  -> Content-Type: {content_type}")
        print(f"  -> Content-Length: {total_size} bytes")

        with (
            open(dest_path, "wb") as f,
            tqdm(
                total=total_size,
                unit="B",
                unit_scale=True,
                unit_divisor=1024,
                desc=f"Saving {dest_path.name}",
            ) as bar,
        ):
            for chunk in response.iter_content(chunk_size=chunk_size):
                if not chunk:
                    continue
                f.write(chunk)
                bar.update(len(chunk))


def unzip_file(zip_path: Path, extract_to: Path):
    """Unzip a file into the given directory."""
    with zipfile.ZipFile(zip_path, "r") as z:
        names = z.namelist()
        print(f"Files in {zip_path.name}: {names}")

        extract_to.mkdir(parents=True, exist_ok=True)
        z.extractall(extract_to)


def download_all():
    """Download and unzip all required FEC bulk files."""
    for info in FILES:
        url = info["url"]
        save_as = DOWNLOAD_DIR / info["save_as"]

        if save_as.exists():
            print(f"{save_as} already exists, skipping download.")
        else:
            download_file(url, save_as)

        if save_as.suffix == ".zip":
            unzip_file(save_as, DOWNLOAD_DIR)

    print("All downloads and unzips finished.")


# -----------------------------
# DB connection
# -----------------------------
def get_connection():
    """Create a MySQL connection using .env variables."""
    load_dotenv()
    try:
        conn = mysql.connector.connect(
            user=os.getenv("DB_USER"),
            host=os.getenv("DB_HOST", "localhost"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DATABASE"),
        )
        if conn.is_connected():
            print("Connected to MySQL database")
        return conn
    except mysql.connector.Error as e:
        print("Error while connecting:", e)
        raise


# -----------------------------
# Data loading logic
# -----------------------------
def load_core_tables(conn):
    """Create schema and load Candidates, Committees, CandidateCommittee, Contributions."""
    cursor = conn.cursor()

    # Drop tables if they exist (one-time init)
    cursor.execute("DROP TABLE IF EXISTS Contributions")
    cursor.execute("DROP TABLE IF EXISTS CandidateCommittee")
    cursor.execute("DROP TABLE IF EXISTS Committees")
    cursor.execute("DROP TABLE IF EXISTS Candidates")

    # Create schema matching app.models
    cursor.execute("""
        CREATE TABLE Candidates (
            CandID VARCHAR(9) PRIMARY KEY,
            CandName VARCHAR(200),
            CandParty VARCHAR(3),
            CandElectYr INT,
            CandStateAbbr VARCHAR(2),
            CandOffice VARCHAR(1),
            CandOfficeDist INT,
            CandIncumbent VARCHAR(1),
            CandStatus VARCHAR(1),
            CandPCC VARCHAR(9)
        );
    """)

    cursor.execute("""
        CREATE TABLE Committees (
            CommID VARCHAR(9) PRIMARY KEY,
            CommName VARCHAR(200),
            Designation VARCHAR(1),
            CommType VARCHAR(1),
            CommParty VARCHAR(3),
            FilingFreq VARCHAR(1),
            InterestGrpCategory VARCHAR(1),
            ConnOrgName VARCHAR(200),
            PrimaryCandID VARCHAR(9)
        );
    """)

    cursor.execute("""
        CREATE TABLE CandidateCommittee (
            LinkageID INT PRIMARY KEY,
            CandID VARCHAR(9),
            CommID VARCHAR(9)
        );
    """)

    cursor.execute("""
        CREATE TABLE Contributions (
            RecordID BIGINT UNSIGNED PRIMARY KEY,
            CommID VARCHAR(9),
            AmendStatus VARCHAR(1),
            ReportType VARCHAR(3),
            TranPGI VARCHAR(5),
            TranType VARCHAR(3),
            EntityType VARCHAR(3),
            Name VARCHAR(200),
            City VARCHAR(30),
            State VARCHAR(2),
            Occupation VARCHAR(38),
            OtherID VARCHAR(9),
            TranDate DATE,
            TranAmount DECIMAL(14,2),
            Source VARCHAR(3)
        );
    """)
    conn.commit()
    print("Core tables created.")

    # ---------------------------------------------------------
    # ADD INDEXES FOR PERFORMANCE
    # ---------------------------------------------------------
    print("Adding performance indexes...")

    index_statements = [
        "ALTER TABLE Candidates ADD INDEX idx_candidates_filters (CandElectYr, CandParty, CandStateAbbr)",
        "ALTER TABLE Candidates ADD INDEX idx_candidates_office (CandOffice, CandOfficeDist)",
        "ALTER TABLE Candidates ADD INDEX idx_candidates_pcc (CandPCC)",
        "ALTER TABLE Committees ADD INDEX idx_committees_primarycand (PrimaryCandID)",
        "ALTER TABLE Committees ADD INDEX idx_committees_type (CommType)",
        "ALTER TABLE Committees ADD INDEX idx_committees_type_id (CommType, CommID)",
        "ALTER TABLE CandidateCommittee ADD INDEX idx_candcomm_pair (CandID, CommID)",
        "ALTER TABLE Contributions ADD INDEX idx_contrib_commid (CommID)",
        "ALTER TABLE Contributions ADD INDEX idx_contrib_otherid (OtherID)",
        "ALTER TABLE Contributions ADD INDEX idx_contrib_sourcecomm (Source, CommID)",
        "ALTER TABLE Contributions ADD INDEX idx_contrib_sourceother (Source, OtherID)",
        "ALTER TABLE Contributions ADD INDEX idx_contrib_trandate (TranDate)",
        "ALTER TABLE Contributions ADD INDEX idx_contrib_state (State)",
    ]

    for stmt in index_statements:
        try:
            cursor.execute(stmt)
            print(f"Index created: {stmt}")
        except mysql.connector.Error as e:
            print(f"Index already exists or failed: {stmt} → {e}")

    conn.commit()
    print("All index creation completed.")

    # ------------------------
    # Load Candidates
    # ------------------------
    candidates = pd.read_csv(
        "data/cn.txt",
        sep="|",
        header=None,
        names=[
            "cand_id",
            "cand_name",
            "cand_pty_affiliation",
            "cand_election_yr",
            "cand_office_st",
            "cand_office",
            "cand_office_district",
            "cand_ici",
            "cand_status",
            "cand_pcc",
            "cand_st1",
            "cand_st2",
            "cand_city",
            "cand_st",
            "cand_zip",
        ],
        dtype=str,
    )

    candidate_db = candidates[
        [
            "cand_id",
            "cand_name",
            "cand_pty_affiliation",
            "cand_election_yr",
            "cand_office_st",
            "cand_office",
            "cand_office_district",
            "cand_ici",
            "cand_status",
            "cand_pcc",
        ]
    ].copy()

    cand_data = [
        tuple(None if pd.isna(x) else x for x in row) for row in candidate_db.to_numpy()
    ]

    cand_query = """
        INSERT INTO Candidates(
            CandID, CandName, CandParty, CandElectYr, CandStateAbbr,
            CandOffice, CandOfficeDist, CandIncumbent, CandStatus, CandPCC
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
    """
    cursor.executemany(cand_query, cand_data)
    conn.commit()
    print(f"Inserted {len(cand_data)} candidates.")

    # ------------------------
    # Load Committees
    # ------------------------
    committees = pd.read_csv(
        "data/cm.txt",
        sep="|",
        header=None,
        names=[
            "comm_id",
            "comm_name",
            "tres_name",
            "comm_st1",
            "comm_st2",
            "comm_city",
            "comm_state",
            "comm_zip",
            "comm_design",
            "comm_type",
            "comm_pty",
            "comm_filing",
            "org_interest",
            "org_name",
            "cand_id",
        ],
        dtype=str,
    )

    committees_db = committees[
        [
            "comm_id",
            "comm_name",
            "comm_design",
            "comm_type",
            "comm_pty",
            "comm_filing",
            "org_interest",
            "org_name",
            "cand_id",
        ]
    ].copy()

    committees_data = [
        tuple(None if pd.isna(x) else x for x in row)
        for row in committees_db.to_numpy()
    ]

    comm_query = """
        INSERT INTO Committees (
            CommID, CommName, Designation, CommType, CommParty,
            FilingFreq, InterestGrpCategory, ConnOrgName, PrimaryCandID
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
    """
    cursor.executemany(comm_query, committees_data)
    conn.commit()
    print(f"Inserted {len(committees_data)} committees.")

    # ------------------------
    # Load CandidateCommittee
    # ------------------------
    candcomm = pd.read_csv(
        "data/ccl.txt",
        sep="|",
        header=None,
        names=[
            "cand_id",
            "cand_elect_yr",
            "FEC_elect_yr",
            "comm_id",
            "comm_type",
            "comm_design",
            "link_id",
        ],
        dtype=str,
    )

    candcomm_db = candcomm[["link_id", "cand_id", "comm_id"]].copy()
    candcomm_data = [
        tuple(None if pd.isna(x) else x for x in row) for row in candcomm_db.to_numpy()
    ]

    candcomm_query = """
        INSERT INTO CandidateCommittee (LinkageID, CandID, CommID)
        VALUES (%s, %s, %s);
    """
    cursor.executemany(candcomm_query, candcomm_data)
    conn.commit()
    print(f"Inserted {len(candcomm_data)} candidate-committee links.")

    # ------------------------
    # Load Contributions (COM + IND)
    # ------------------------
    comContrib = pd.read_csv(
        "data/itpas2.txt",
        sep="|",
        header=None,
        names=[
            "comm_id",
            "amend_status",
            "report_type",
            "PGI",
            "img",
            "tran_type",
            "entity_type",
            "name",
            "city",
            "state",
            "zip",
            "employer",
            "occupation",
            "tran_date",
            "tran_amnt",
            "other_id",
            "cand_id",
            "tran_id",
            "file_num",
            "memo_cd",
            "memo_txt",
            "sub_id",
        ],
        dtype=str,
    )

    comContrib_db = comContrib[
        [
            "sub_id",
            "comm_id",
            "amend_status",
            "report_type",
            "PGI",
            "tran_type",
            "entity_type",
            "name",
            "city",
            "state",
            "occupation",
            "other_id",
            "tran_date",
            "tran_amnt",
        ]
    ].copy()

    # Format date and add source
    comContrib_db["tran_date"] = pd.to_datetime(
        comContrib_db["tran_date"], format="%m%d%Y", errors="coerce"
    ).dt.strftime("%Y-%m-%d")
    comContrib_db["source"] = "COM"

    comContrib_data = [
        tuple(None if pd.isna(x) else x for x in row)
        for row in comContrib_db.to_numpy()
    ]

    indContrib = pd.read_csv(
        "data/itcont.txt",
        sep="|",
        header=None,
        names=[
            "filer_id",
            "amend_status",
            "report_type",
            "PGI",
            "image_num",
            "tran_type",
            "entity_type",
            "contributor",
            "contrib_city",
            "contrib_state",
            "contrib_zip",
            "employer",
            "occupation",
            "tran_date",
            "tran_amnt",
            "other_id",
            "tran_id",
            "file_num",
            "memo_cd",
            "memo_text",
            "sub_id",
        ],
        dtype=str,
    )

    indContrib_db = indContrib[
        [
            "sub_id",
            "filer_id",
            "amend_status",
            "report_type",
            "PGI",
            "tran_type",
            "entity_type",
            "contributor",
            "contrib_city",
            "contrib_state",
            "occupation",
            "other_id",
            "tran_date",
            "tran_amnt",
        ]
    ].copy()

    indContrib_db["tran_date"] = pd.to_datetime(
        indContrib_db["tran_date"], format="%m%d%Y", errors="coerce"
    ).dt.strftime("%Y-%m-%d")
    indContrib_db["source"] = "IND"

    indContrib_data = [
        tuple(None if pd.isna(x) else x for x in row)
        for row in indContrib_db.to_numpy()
    ]

    contrib_query = """
        INSERT INTO Contributions (
            RecordID, CommID, AmendStatus, ReportType, TranPGI,
            TranType, EntityType, Name, City, State,
            Occupation, OtherID, TranDate, TranAmount, Source
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
    """

    BATCH_SIZE = 100000

    print("Inserting IND contributions...")
    for i in range(0, len(indContrib_data), BATCH_SIZE):
        batch = indContrib_data[i : i + BATCH_SIZE]
        cursor.executemany(contrib_query, batch)
        conn.commit()
        print(f"  -> Inserted {i + len(batch)} IND rows so far...")

    print("Inserting COM contributions...")
    for i in range(0, len(comContrib_data), BATCH_SIZE):
        batch = comContrib_data[i : i + BATCH_SIZE]
        cursor.executemany(contrib_query, batch)
        conn.commit()
        print(f"  -> Inserted {i + len(batch)} COM rows so far...")

    # ------------------------
    # Clean inconsistent data and add FKs
    # ------------------------
    print("Cleaning inconsistent data and adding foreign keys...")

    cursor.execute("""
        UPDATE Candidates SET CandPCC = NULL
        WHERE CandPCC NOT IN (SELECT CommID FROM Committees);
    """)
    cursor.execute("""
        UPDATE Committees SET PrimaryCandID = NULL
        WHERE PrimaryCandID NOT IN (SELECT CandID FROM Candidates);
    """)
    cursor.execute("""
        DELETE FROM CandidateCommittee
        WHERE CandID NOT IN (SELECT CandID FROM Candidates)
           OR CommID NOT IN (SELECT CommID FROM Committees);
    """)
    cursor.execute("""
        DELETE FROM Contributions
        WHERE CommID NOT IN (SELECT CommID FROM Committees);
    """)

    cursor.execute("""
        ALTER TABLE Candidates ADD CONSTRAINT fk_pcc
        FOREIGN KEY (CandPCC) REFERENCES Committees (CommID);
    """)
    cursor.execute("""
        ALTER TABLE Committees ADD CONSTRAINT fk_primaryCand
        FOREIGN KEY (PrimaryCandID) REFERENCES Candidates (CandID);
    """)
    cursor.execute("""
        ALTER TABLE CandidateCommittee ADD CONSTRAINT fk_ccCandID
        FOREIGN KEY (CandID) REFERENCES Candidates (CandID);
    """)
    cursor.execute("""
        ALTER TABLE CandidateCommittee ADD CONSTRAINT fk_ccCommID
        FOREIGN KEY (CommID) REFERENCES Committees (CommID);
    """)
    cursor.execute("""
        ALTER TABLE Contributions ADD CONSTRAINT fk_icCommID
        FOREIGN KEY (CommID) REFERENCES Committees (CommID);
    """)
    conn.commit()
    cursor.close()
    print("Data load complete.")


# -----------------------------
# Main entry point
# -----------------------------
if __name__ == "__main__":
    # 1. Download & unzip raw FEC files (if not already present)
    download_all()

    # 2. Connect and load data
    connection = get_connection()
    try:
        load_core_tables(connection)
    finally:
        connection.close()

