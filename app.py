from flask import Flask, render_template, request, jsonify
import mysql.connector
import os
from dotenv import load_dotenv

app = Flask(__name__)


def get_db_connection():
    load_dotenv()
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DATABASE"),
    )


@app.route("/")
def home():
    return render_template("candidates.html")


@app.route("/candidates/data")
def get_candidates():
    """Paginated candidates table."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    page = int(request.args.get("page", 1))
    limit = 10
    offset = (page - 1) * limit

    cursor.execute("SELECT COUNT(*) AS total FROM Candidates;")
    total = cursor.fetchone()["total"]
    total_pages = (total + limit - 1) // limit

    cursor.execute(
        "SELECT * FROM Candidates ORDER BY CandName LIMIT %s OFFSET %s;",
        (limit, offset),
    )
    rows = cursor.fetchall()
    conn.close()

    return jsonify({"rows": rows, "page": page, "total_pages": total_pages})


@app.route("/candidates/search")
def search_candidates():
    """Search by CandID or CandName (autocomplete)."""
    q = request.args.get("q", "").strip()
    if len(q) < 4:
        return jsonify([])

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    like = f"%{q}%"
    cursor.execute(
        """SELECT CandID, CandName, CandParty, CandStateAbbr 
           FROM Candidates WHERE CandID LIKE %s OR CandName LIKE %s LIMIT 10;""",
        (like, like),
    )
    data = cursor.fetchall()
    conn.close()
    return jsonify(data)


@app.route("/candidates/report/<cand_id>")
def candidate_report(cand_id):
    """Return full candidate info."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM Candidates WHERE CandID = %s;", (cand_id,))
    data = cursor.fetchone()
    conn.close()

    if not data:
        return jsonify({"error": "Candidate not found"}), 404
    return jsonify(data)


@app.route("/candidates/add", methods=["POST"])
def add_candidate():
    data = request.json
    cand_id = data.get("CandID")
    if not cand_id:
        return jsonify({"error": "Candidate ID cannot be null"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    # Check for duplicate
    cursor.execute("SELECT 1 FROM Candidates WHERE CandID = %s;", (cand_id,))
    if cursor.fetchone():
        conn.close()
        return jsonify({"error": "Candidate ID already exists"}), 400

    cursor.execute("SELECT COUNT(*) FROM Committees WHERE CommID = %s", (cand_pcc,))
    exists = cursor.fetchone()[0] > 0
    if not exists:
        flash(
            "Error: The provided CandPCC does not exist in the Committees table.",
            "danger",
        )
        return redirect(url_for("candidates"))

    query = """INSERT INTO Candidates (CandID, CandName, CandParty, CandElectYr, CandStateAbbr, 
                CandOffice, CandOfficeDist, CandIncumbent, CandStatus, CandPCC)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s);"""
    vals = (
        cand_id,
        data.get("CandName"),
        data.get("CandParty"),
        data.get("CandElectYr"),
        data.get("CandStateAbbr"),
        data.get("CandOffice"),
        data.get("CandOfficeDist"),
        data.get("CandIncumbent"),
        data.get("CandStatus"),
        data.get("CandPCC"),
    )
    cursor.execute(query, vals)
    conn.commit()
    conn.close()
    return jsonify({"success": "Candidate added successfully"})


@app.route("/candidates/update/<cand_id>", methods=["PUT"])
def update_candidate(cand_id):
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT 1 FROM Candidates WHERE CandID = %s;", (cand_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"error": "Candidate not found"}), 404

    query = """UPDATE Candidates 
               SET CandName=%s, CandParty=%s, CandElectYr=%s, CandStateAbbr=%s,
                   CandOffice=%s, CandOfficeDist=%s, CandIncumbent=%s,
                   CandStatus=%s, CandPCC=%s
               WHERE CandID=%s;"""
    vals = (
        data.get("CandName"),
        data.get("CandParty"),
        data.get("CandElectYr"),
        data.get("CandStateAbbr"),
        data.get("CandOffice"),
        data.get("CandOfficeDist"),
        data.get("CandIncumbent"),
        data.get("CandStatus"),
        data.get("CandPCC"),
        cand_id,
    )
    cursor.execute(query, vals)
    conn.commit()
    conn.close()
    return jsonify({"success": "Candidate updated successfully"})


@app.route("/candidates/delete/<cand_id>", methods=["DELETE"])
def delete_candidate(cand_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM Candidates WHERE CandID = %s;", (cand_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"error": "Candidate not found"}), 404

    cursor.execute("DELETE FROM Candidates WHERE CandID = %s;", (cand_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": "Candidate deleted successfully"})


if __name__ == "__main__":
    app.run(debug=True)
