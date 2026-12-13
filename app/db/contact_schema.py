"""DP-042 additive private contacts; base and transaction DDL stay frozen."""

SQL = """CREATE TABLE IF NOT EXISTS member_contacts (
    person_id INTEGER PRIMARY KEY,
    email TEXT NOT NULL CHECK(length(email) BETWEEN 3 AND 254),
    FOREIGN KEY(person_id) REFERENCES people(id)
)"""


def initialize(conn):
    conn.execute(SQL)
