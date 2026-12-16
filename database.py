"""
database.py - University database for NCBA Smart Attendance System.

NCBA&E (Al Hamra University), Multan
Subject: Advance Programming | Language: Python

This is ONE portable SQLite file (attendance.db, created at runtime
next to this file). It holds the whole university structure:

    levels               - BS, MPhil, PhD
    departments          - Computer Science, Business Administration
    programs             - degree programs (BSCS, BSIT, BSAI, BBA, ...)
    teachers             - the 34 real timetable teachers
    students             - name, roll no, program, level, department,
                           semester, email, phone, face photo path
    classes              - subject, shift, teacher, department,
                           semester, start time, room
    class_students       - which students belong to which class
    timetable_entries    - the full Fall-2026 timetable (242 rows)
    teacher_assignments  - which teacher may open which class
    attendance           - one row per student, per class, per day
    users                - Admin / Teacher logins (salted SHA-256)
    audit_log            - who marked/changed attendance and when
    leave_requests       - student leave requests + approval decision

Relations (foreign keys are ON):
    student -> program, department, level (one program each)
    class   -> teacher, department, program, semester
    attendance -> student + class + date (one row each, UNIQUE)
    timetable entry -> teacher, program label, semester

WHAT IS REAL AND WHAT IS EMPTY (read this before the viva):
    Real, seeded from the Fall-2026 timetable PDF:
        34 teachers, 242 timetable rows, 175 classes,
        117 teacher assignments, 20 timetable programs (all BS,
        CS Dept) plus the BBA program structure under Business
        Administration (21 programs total), and the 13 real
        Semester 4 students. (The timetable's
        Semester 4 Advance Programming 11:00 row is merged into
        the 09:00 class the 13 students belong to, so that class
        appears once, not twice.)
    EMPTY on purpose - no data exists for them yet, nothing is
    invented: MPhil and PhD have no programs and no students;
    Business Administration / BBA has Semesters 1-8 structure
    only and 0 classes, students, teachers and subjects (the
    timetable PDF is CS-only); every program except the
    Semester 4 class has no students.
    The university loads its real BS / MPhil / PhD lists with the
    CSV import (see csv_import.py and the "University & Import"
    tab). Empty lists are shown as "no students yet".

The database file is NOT committed to GitHub - see .gitignore.

Group members (from the approved proposal):
    Zonain bin Shahid - BS Artificial Intelligence, MTN-25-16170
    Naveen Zahra      - BSCS, MTN-16220
    Armeen Abdullah   - program and roll no. NOT given, so they are
                        stored as empty (shown as TBD in the app).
                        Do NOT invent them.
"""

import hashlib
import os
import re
import secrets
import sqlite3
from datetime import date as _date, datetime, timedelta

import seed_data

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "attendance.db")

# The Semester 4 class every demo runs on. The 13 real students
# are enrolled in this class.
DEFAULT_CLASS = {
    "subject": "Advance Programming",
    "department": "Computer Science",
    "semester": 4,
    "shift": "Morning",
    "teacher": "Ms. Somia Razzaq",
    "start_time": "09:00",
    "room": "Room#32",
}

# Full program names the user gave -> timetable program labels.
# Only used to link a typed program name to a seeded program row.
PROGRAM_ALIASES = {
    "bs artificial intelligence": "BSAI",
    "bs computer science": "BSCS",
    "bs information technology": "BSIT",
    "bs software engineering": "BSSE",
    "bs cyber security": "BS CYS",
    "bs data science": "BSDS",
    "bachelor of business administration": "BBA",
}

DEMO_USERS = [
    # (name, email, password, role) - DEMO ONLY, password 1234.
    ("Admin", "admin@ncbae.edu.pk", "1234", "Admin"),
    ("Teacher", "teacher@ncbae.edu.pk", "1234", "Teacher"),
]


def get_connection():
    """Return a new SQLite connection to attendance.db.

    Foreign keys are switched ON for every connection, so the
    relations above are enforced by the database itself.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _table_columns(conn, table):
    rows = conn.execute(
        "PRAGMA table_info(%s)" % table).fetchall()
    return {row["name"] for row in rows}


def _add_column_if_missing(conn, table, column, definition):
    if column not in _table_columns(conn, table):
        conn.execute("ALTER TABLE %s ADD COLUMN %s %s"
                     % (table, column, definition))


def init_db():
    """Create the tables if they do not exist yet.

    Old databases (students / classes / attendance only, from the
    first version of this app) are upgraded in place: the missing
    columns are added and the old rows are kept. Nothing is deleted.
    Reference data (levels, departments, programs, teachers,
    timetable, classes, assignments, demo users) is seeded here,
    idempotently - running init_db twice changes nothing.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS levels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            code TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            level_id INTEGER REFERENCES levels (id),
            department_id INTEGER REFERENCES departments (id),
            duration_years INTEGER
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE,
            department_id INTEGER REFERENCES departments (id),
            phone TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            roll_no TEXT UNIQUE,
            program TEXT,
            photo_path TEXT,
            program_id INTEGER REFERENCES programs (id),
            department_id INTEGER REFERENCES departments (id),
            level_id INTEGER REFERENCES levels (id),
            semester INTEGER,
            email TEXT,
            phone TEXT,
            program_text TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            shift TEXT NOT NULL,
            teacher TEXT,
            start_time TEXT NOT NULL,
            teacher_id INTEGER REFERENCES teachers (id),
            department TEXT,
            department_id INTEGER REFERENCES departments (id),
            semester INTEGER,
            program_id INTEGER REFERENCES programs (id),
            room TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS class_students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER NOT NULL REFERENCES classes (id),
            student_id INTEGER NOT NULL REFERENCES students (id),
            UNIQUE(class_id, student_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS timetable_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            program TEXT NOT NULL,
            semester INTEGER,
            session TEXT,
            day TEXT NOT NULL,
            half INTEGER,
            start_time TEXT,
            end_time TEXT,
            subject TEXT NOT NULL,
            teacher TEXT,
            teacher_id INTEGER REFERENCES teachers (id),
            room TEXT,
            UNIQUE(program, semester, session, day, half,
                   start_time, subject, teacher, room)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS teacher_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER NOT NULL REFERENCES teachers (id),
            subject TEXT NOT NULL,
            department TEXT,
            semester INTEGER,
            UNIQUE(teacher_id, subject, department, semester)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students (id),
            class_id INTEGER NOT NULL REFERENCES classes (id),
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT NOT NULL,
            method TEXT NOT NULL,
            UNIQUE(student_id, class_id, date)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_name TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            action TEXT NOT NULL,
            student_id INTEGER REFERENCES students (id),
            class_id INTEGER REFERENCES classes (id),
            attendance_date TEXT,
            old_status TEXT,
            new_status TEXT,
            method TEXT,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS leave_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students (id),
            class_id INTEGER NOT NULL REFERENCES classes (id),
            date TEXT NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending'
                CHECK (status IN ('Pending', 'Approved', 'Rejected')),
            requested_at TEXT NOT NULL,
            reviewed_by TEXT,
            reviewed_at TEXT,
            review_note TEXT,
            previous_status TEXT,
            previous_method TEXT,
            previous_time TEXT
        )
    """)
    cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_leave_active_once
        ON leave_requests (student_id, class_id, date)
        WHERE status IN ('Pending', 'Approved')
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('Admin', 'Teacher')),
            active INTEGER NOT NULL DEFAULT 1
        )
    """)

    # ---- upgrade old databases (first version had fewer columns)
    _add_column_if_missing(conn, "students", "program_id",
                           "INTEGER REFERENCES programs (id)")
    _add_column_if_missing(conn, "students", "department_id",
                           "INTEGER REFERENCES departments (id)")
    _add_column_if_missing(conn, "students", "level_id",
                           "INTEGER REFERENCES levels (id)")
    _add_column_if_missing(conn, "students", "semester", "INTEGER")
    _add_column_if_missing(conn, "students", "email", "TEXT")
    _add_column_if_missing(conn, "students", "phone", "TEXT")
    _add_column_if_missing(conn, "students", "program_text", "TEXT")
    _add_column_if_missing(conn, "classes", "teacher_id",
                           "INTEGER REFERENCES teachers (id)")
    _add_column_if_missing(conn, "classes", "department", "TEXT")
    _add_column_if_missing(conn, "classes", "department_id",
                           "INTEGER REFERENCES departments (id)")
    _add_column_if_missing(conn, "classes", "semester", "INTEGER")
    _add_column_if_missing(conn, "classes", "program_id",
                           "INTEGER REFERENCES programs (id)")
    _add_column_if_missing(conn, "classes", "room", "TEXT")
    conn.commit()

    # Old student rows: copy the free-text program into program_text
    # so it is not lost, then link it to a program row if it matches.
    conn.execute("UPDATE students SET program_text = program "
                 "WHERE program_text IS NULL AND program IS NOT NULL")
    conn.commit()
    conn.close()

    seed_reference_data()
    _repair_legacy_rows()
    _merge_duplicate_advance_programming()
    seed_sample_students()
    seed_default_class_enrolment()


def _repair_legacy_rows():
    """Repair rows from the first version of this app.

    - The old demo class (Advance Programming 09:00, no semester)
      becomes the real Semester 4 class.
    - Class teacher names are linked to teacher rows.
    - Student program text is linked to program rows.
    Runs after seeding, so the reference rows exist to link to.
    """
    conn = get_connection()
    conn.execute("""
        UPDATE classes SET semester = 4,
            department = 'Computer Science',
            teacher = 'Ms. Somia Razzaq', room = 'Room#32'
        WHERE semester IS NULL AND subject = 'Advance Programming'
          AND start_time = '09:00'""")
    for row in conn.execute(
            "SELECT id, teacher FROM classes"
            " WHERE teacher_id IS NULL AND teacher <> ''").fetchall():
        teacher_id = get_teacher_id(conn, row["teacher"])
        if teacher_id:
            conn.execute("UPDATE classes SET teacher_id = ?"
                         " WHERE id = ?", (teacher_id, row["id"]))
    for row in conn.execute(
            "SELECT id, program_text FROM students"
            " WHERE program_id IS NULL"
            " AND program_text IS NOT NULL").fetchall():
        program_id = get_program_id(conn, row["program_text"])
        if program_id:
            prow = conn.execute(
                "SELECT level_id, department_id FROM programs"
                " WHERE id = ?", (program_id,)).fetchone()
            conn.execute(
                "UPDATE students SET program_id = ?,"
                " level_id = COALESCE(level_id, ?),"
                " department_id = COALESCE(department_id, ?)"
                " WHERE id = ?",
                (program_id, prow["level_id"], prow["department_id"],
                 row["id"]))
    conn.commit()
    conn.close()


def _merge_duplicate_advance_programming():
    """Merge the duplicate Semester 4 Advance Programming classes.

    Older databases hold this class twice: the 09:00 class the 13
    real students are enrolled in, and an empty 11:00 row seeded
    from the timetable (the second half of the same Friday class).
    Opening the empty one looks broken, so merge them into the
    09:00 class: enrolments and attendance rows move over (on a
    same student/date conflict the 09:00 class row wins), the
    duplicate row is deleted, and the surviving class carries the
    timetable teacher (Ms. Somia Razzaq) and room (Room#32).
    Fresh databases never create the duplicate (seed_reference_data
    skips that row), so here this is a no-op. Idempotent.
    """
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM classes WHERE subject = ? AND semester = ?"
        " ORDER BY (start_time <> '09:00'), id",
        (DEFAULT_CLASS["subject"], DEFAULT_CLASS["semester"])).fetchall()
    if not rows:
        conn.close()
        return
    survivor = rows[0]
    for dup in rows[1:]:
        conn.execute(
            "INSERT OR IGNORE INTO class_students (class_id, student_id)"
            " SELECT ?, student_id FROM class_students"
            " WHERE class_id = ?", (survivor["id"], dup["id"]))
        conn.execute(
            "INSERT OR IGNORE INTO attendance"
            " (student_id, class_id, date, time, status, method)"
            " SELECT student_id, ?, date, time, status, method"
            " FROM attendance WHERE class_id = ?",
            (survivor["id"], dup["id"]))
        conn.execute("DELETE FROM class_students WHERE class_id = ?",
                     (dup["id"],))
        conn.execute("DELETE FROM attendance WHERE class_id = ?",
                     (dup["id"],))
        conn.execute("DELETE FROM classes WHERE id = ?", (dup["id"],))
    # The surviving class carries the timetable details. A real
    # teacher name already set by the Admin is kept; only the
    # placeholder / empty values are replaced.
    teacher = survivor["teacher"]
    if teacher in (None, "", "Teacher"):
        teacher = DEFAULT_CLASS["teacher"]
    conn.execute(
        "UPDATE classes SET teacher = ?, teacher_id = ?,"
        " department = ?, department_id = ?,"
        " room = COALESCE(NULLIF(room, ''), ?)"
        " WHERE id = ?",
        (teacher, get_teacher_id(conn, teacher),
         DEFAULT_CLASS["department"],
         get_department_id(conn, DEFAULT_CLASS["department"]),
         DEFAULT_CLASS["room"], survivor["id"]))
    conn.commit()
    conn.close()


# ------------------------------------------------------- reference data

def get_level_id(conn, name):
    row = conn.execute("SELECT id FROM levels WHERE name = ?",
                       (name,)).fetchone()
    return row["id"] if row else None


def get_department_id(conn, name):
    row = conn.execute("SELECT id FROM departments WHERE name = ?",
                       (name,)).fetchone()
    return row["id"] if row else None


def get_program_id(conn, name):
    """Find a program id by name or by known full-name alias.

    Returns None when the name matches no seeded program.
    """
    if not name:
        return None
    clean = name.strip()
    row = conn.execute(
        "SELECT id FROM programs WHERE lower(name) = lower(?)",
        (clean,)).fetchone()
    if row:
        return row["id"]
    label = PROGRAM_ALIASES.get(clean.lower())
    if label:
        row = conn.execute("SELECT id FROM programs WHERE name = ?",
                           (label,)).fetchone()
        if row:
            return row["id"]
    return None


def get_teacher_id(conn, name):
    if not name:
        return None
    row = conn.execute(
        "SELECT id FROM teachers WHERE name = ?", (name.strip(),)
    ).fetchone()
    return row["id"] if row else None


def _semester_number(label):
    """'Semester 4' -> 4. Returns None when it cannot be parsed."""
    if label is None:
        return None
    match = re.search(r"(\d+)", str(label))
    return int(match.group(1)) if match else None


def seed_reference_data():
    """Seed levels, departments, programs, teachers, timetable,
    classes, assignments and demo users. Idempotent: running it
    twice adds nothing the second time."""
    conn = get_connection()
    cur = conn.cursor()

    for level in seed_data.LEVELS:
        cur.execute("INSERT OR IGNORE INTO levels (name) VALUES (?)",
                    (level,))
    for name, code in seed_data.DEPARTMENTS:
        cur.execute("INSERT OR IGNORE INTO departments (name, code)"
                    " VALUES (?, ?)", (name, code))
    conn.commit()

    cs_id = get_department_id(conn, "Computer Science")
    bs_id = get_level_id(conn, "BS")
    for program in seed_data.PROGRAMS:
        cur.execute(
            "INSERT OR IGNORE INTO programs"
            " (name, level_id, department_id) VALUES (?, ?, ?)",
            (program, bs_id, cs_id))
    # Structure-only programs (BBA): program name + department
    # only. No classes/students/teachers/subjects are seeded -
    # the timetable PDF is CS-only, so BBA stays at 0 classes
    # until Admin adds real classes / imports real lists.
    for program, level_name, department_name in getattr(
            seed_data, "STRUCTURE_PROGRAMS", []):
        cur.execute(
            "INSERT OR IGNORE INTO programs"
            " (name, level_id, department_id) VALUES (?, ?, ?)",
            (program, get_level_id(conn, level_name),
             get_department_id(conn, department_name)))
    conn.commit()

    for name, email in seed_data.TEACHERS:
        cur.execute(
            "INSERT OR IGNORE INTO teachers (name, email, department_id)"
            " VALUES (?, ?, ?)", (name, email, cs_id))
    conn.commit()

    for entry in seed_data.TIMETABLE_ENTRIES:
        (program, sem_label, session, day, half,
         start, end, subject, teacher, room) = entry
        cur.execute(
            "INSERT OR IGNORE INTO timetable_entries"
            " (program, semester, session, day, half, start_time,"
            "  end_time, subject, teacher, teacher_id, room)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (program, _semester_number(sem_label), session, day,
             int(half), start, end, subject, teacher,
             get_teacher_id(conn, teacher), room))
    conn.commit()

    for row in seed_data.CLASSES:
        subject, department, sem_label, shift, teacher, start = row
        # The Semester 4 Advance Programming 11:00 timetable row is
        # the second half of the same class the 13 students belong
        # to (09:00, seeded as DEFAULT_CLASS below). Seeding it as
        # a separate class made Semester 4 show Advance
        # Programming twice - once with the students, once empty.
        # Skip it here; _merge_duplicate_advance_programming()
        # repairs databases that already have the duplicate row.
        if (subject == DEFAULT_CLASS["subject"]
                and _semester_number(sem_label) == DEFAULT_CLASS["semester"]
                and start == "11:00"):
            continue
        dept_name = ("Computer Science" if department == "CS Department"
                     else department)
        cur.execute(
            "INSERT OR IGNORE INTO classes"
            " (subject, shift, teacher, start_time, teacher_id,"
            "  department, department_id, semester)"
            " SELECT ?, ?, ?, ?, ?, ?, ?, ?"
            " WHERE NOT EXISTS (SELECT 1 FROM classes"
            "  WHERE subject = ? AND teacher = ? AND start_time = ?"
            "  AND semester = ?)",
            (subject, shift, teacher, start,
             get_teacher_id(conn, teacher), dept_name, cs_id,
             _semester_number(sem_label),
             subject, teacher, start, _semester_number(sem_label)))
    conn.commit()

    # The base Semester 4 class (09:00, Ms. Somia Razzaq). The
    # timetable CLASSES list skips it because the app seeds it here.
    # The NOT EXISTS check also matches an old demo row without a
    # semester, so an upgraded database is repaired, not duplicated.
    base = DEFAULT_CLASS
    cur.execute(
        "INSERT OR IGNORE INTO classes"
        " (subject, shift, teacher, start_time, teacher_id,"
        "  department, department_id, semester, room)"
        " SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?"
        " WHERE NOT EXISTS (SELECT 1 FROM classes"
        "  WHERE subject = ? AND start_time = ?"
        "  AND (semester = ? OR semester IS NULL))",
        (base["subject"], base["shift"], base["teacher"],
         base["start_time"], get_teacher_id(conn, base["teacher"]),
         base["department"], cs_id, base["semester"], base["room"],
         base["subject"], base["start_time"], base["semester"]))
    conn.commit()

    for email, subject, department, sem_label in \
            seed_data.TEACHER_ASSIGNMENTS:
        dept_name = ("Computer Science" if department == "CS Department"
                     else department)
        teacher = conn.execute(
            "SELECT id FROM teachers WHERE email = ?",
            (email,)).fetchone()
        if teacher is None:
            continue
        cur.execute(
            "INSERT OR IGNORE INTO teacher_assignments"
            " (teacher_id, subject, department, semester)"
            " VALUES (?, ?, ?, ?)",
            (teacher["id"], subject, dept_name,
             _semester_number(sem_label)))
    conn.commit()

    for name, email, password, role in DEMO_USERS:
        if conn.execute("SELECT 1 FROM users WHERE email = ?",
                        (email,)).fetchone():
            continue
        salt = secrets.token_hex(8)
        password_hash = _hash_password(password, salt)
        cur.execute(
            "INSERT INTO users (name, email, password_hash, salt, role)"
            " VALUES (?, ?, ?, ?, ?)",
            (name, email, password_hash, salt, role))
    conn.commit()
    conn.close()


def _hash_password(password, salt):
    """Salted SHA-256 hash. The plain password is never stored."""
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


def verify_user(email, password):
    """Check one login. Returns the user dict (without the hash)
    when the email + password + active flag are all good, else None.
    """
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE email = ?",
                       (email.strip().lower(),)).fetchone()
    conn.close()
    if row is None or not row["active"]:
        return None
    if _hash_password(password, row["salt"]) != row["password_hash"]:
        return None
    user = dict(row)
    user.pop("password_hash", None)
    user.pop("salt", None)
    return user


def get_users():
    """Return all login users (never with password hashes)."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, name, email, role, active FROM users"
        " ORDER BY role, name").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def add_user(name, email, password, role):
    """Add one Admin / Teacher login. Returns the id or None."""
    if role not in ("Admin", "Teacher"):
        return None
    conn = get_connection()
    try:
        salt = secrets.token_hex(8)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (name, email, password_hash, salt, role)"
            " VALUES (?, ?, ?, ?, ?)",
            (name.strip(), email.strip().lower(),
             _hash_password(password, salt), salt, role))
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


# ------------------------------------------------------------ lookups

def get_levels():
    """Return all levels (BS, MPhil, PhD) with student counts."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT l.id, l.name,
               COUNT(s.id) AS student_count
        FROM levels l
        LEFT JOIN students s ON s.level_id = l.id
        GROUP BY l.id, l.name ORDER BY l.id
    """).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_departments():
    """Return all departments with program/student/class counts."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT d.id, d.name, d.code,
               (SELECT COUNT(*) FROM programs p
                 WHERE p.department_id = d.id) AS program_count,
               (SELECT COUNT(*) FROM students s
                 WHERE s.department_id = d.id) AS student_count,
               (SELECT COUNT(*) FROM classes c
                 WHERE c.department_id = d.id) AS class_count
        FROM departments d ORDER BY d.name
    """).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_programs(level_id=None, department_id=None):
    """Return programs, optionally filtered, with student counts."""
    conn = get_connection()
    sql = """
        SELECT p.id, p.name, l.name AS level, d.name AS department,
               p.duration_years,
               (SELECT COUNT(*) FROM students s
                 WHERE s.program_id = p.id) AS student_count,
               (SELECT COUNT(*) FROM classes c
                 WHERE c.department_id = p.department_id)
                   AS department_class_count
        FROM programs p
        LEFT JOIN levels l ON l.id = p.level_id
        LEFT JOIN departments d ON d.id = p.department_id
    """
    args = []
    where = []
    if level_id is not None:
        where.append("p.level_id = ?")
        args.append(level_id)
    if department_id is not None:
        where.append("p.department_id = ?")
        args.append(department_id)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY p.name"
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_department_structure():
    """Departments with programs + Semesters 1-8 class counts.

    This is what the Departments/Programs view shows. Business
    Administration / BBA appears with its Semesters 1-8
    structure and honest 0 counts until Admin adds real classes
    and imports real student lists - nothing is invented here.
    """
    structure = []
    for dept in get_departments():
        semester_counts = {}
        for semester in range(1, 9):
            semester_counts[semester] = len(get_classes(
                department_id=dept["id"], semester=semester))
        entry = dict(dept)
        entry["programs"] = get_programs(department_id=dept["id"])
        entry["semester_class_counts"] = semester_counts
        entry["semesters"] = list(range(1, 9))
        structure.append(entry)
    return structure


def add_program(name, level_name="BS", department_name="Computer Science",
                duration_years=None):
    """Add one program (used by CSV import for lists the university
    sends). Returns the program id, or the existing id."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO levels (name) VALUES (?)",
                (level_name,))
    cur.execute("INSERT OR IGNORE INTO departments (name) VALUES (?)",
                (department_name,))
    conn.commit()
    level_id = get_level_id(conn, level_name)
    dept_id = get_department_id(conn, department_name)
    cur.execute(
        "INSERT OR IGNORE INTO programs"
        " (name, level_id, department_id, duration_years)"
        " VALUES (?, ?, ?, ?)",
        (name.strip(), level_id, dept_id, duration_years))
    conn.commit()
    row = conn.execute("SELECT id FROM programs WHERE name = ?",
                       (name.strip(),)).fetchone()
    conn.close()
    return row["id"] if row else None


def add_department(name, code=None):
    """Add one department. Returns the id, or the existing id."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO departments (name, code)"
                " VALUES (?, ?)", (name.strip(), code))
    conn.commit()
    row = conn.execute("SELECT id FROM departments WHERE name = ?",
                       (name.strip(),)).fetchone()
    conn.close()
    return row["id"] if row else None


def get_teachers():
    """Return all teachers with their class counts."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT t.id, t.name, t.email, d.name AS department,
               (SELECT COUNT(*) FROM classes c
                 WHERE c.teacher_id = t.id) AS class_count,
               (SELECT COUNT(*) FROM teacher_assignments a
                 WHERE a.teacher_id = t.id) AS assignment_count
        FROM teachers t
        LEFT JOIN departments d ON d.id = t.department_id
        ORDER BY t.name
    """).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_teacher(teacher_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM teachers WHERE id = ?",
                       (teacher_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_teacher_by_email(email):
    conn = get_connection()
    row = conn.execute("SELECT * FROM teachers WHERE email = ?",
                       (email,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_timetable(program=None, day=None, teacher_id=None):
    """Return timetable entries, optionally filtered."""
    conn = get_connection()
    sql = """
        SELECT e.*, t.name AS teacher_name
        FROM timetable_entries e
        LEFT JOIN teachers t ON t.id = e.teacher_id
    """
    args = []
    where = []
    if program:
        where.append("e.program = ?")
        args.append(program)
    if day:
        where.append("e.day = ?")
        args.append(day)
    if teacher_id is not None:
        where.append("e.teacher_id = ?")
        args.append(teacher_id)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += (" ORDER BY CASE e.day WHEN 'Monday' THEN 1"
            " WHEN 'Tuesday' THEN 2 WHEN 'Wednesday' THEN 3"
            " WHEN 'Thursday' THEN 4 WHEN 'Friday' THEN 5"
            " WHEN 'Saturday' THEN 6 ELSE 7 END,"
            " e.start_time")
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_assigned_classes(teacher_id):
    """Return the classes one teacher may open (their assignments)."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT c.* FROM classes c
        JOIN teacher_assignments a
          ON a.subject = c.subject
         AND a.semester = c.semester
         AND a.teacher_id = ?
        ORDER BY c.semester, c.subject, c.start_time
    """, (teacher_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_database_stats():
    """Return one row count per table (for the Dashboard)."""
    conn = get_connection()
    stats = {}
    for table in ("levels", "departments", "programs", "teachers",
                  "students", "classes", "class_students",
                  "timetable_entries", "teacher_assignments",
                  "attendance", "users", "audit_log",
                  "leave_requests"):
        stats[table] = conn.execute(
            "SELECT COUNT(*) AS n FROM %s" % table).fetchone()["n"]
    conn.close()
    return stats


# ---------------------------------------------------------------- students

def _student_display(row):
    """Turn one students row into a dict with a readable program."""
    student = dict(row)
    program = student.get("program_text") or student.get("program")
    student["program"] = program
    return student


def add_student(name, roll_no, program=None, photo_path=None,
                level=None, department=None, semester=None,
                email=None, phone=None):
    """Add one student. Returns the new student id, or None on error.

    roll_no may be None (for students whose roll no. was not given
    - shown as TBD). SQLite allows more than one NULL in a UNIQUE
    column, so several students may have no roll number.
    program may be a program name ("BSCS", "BS Artificial
    Intelligence") - it is linked to a program row when it matches,
    otherwise it is kept as free text and linked later.
    """
    conn = get_connection()
    cur = conn.cursor()
    program_id = get_program_id(conn, program)
    level_id = get_level_id(conn, level) if level else None
    dept_id = get_department_id(conn, department) if department else None
    if program_id is not None and level_id is None:
        row = conn.execute(
            "SELECT level_id, department_id FROM programs WHERE id = ?",
            (program_id,)).fetchone()
        if row:
            level_id = row["level_id"]
            dept_id = dept_id or row["department_id"]
    try:
        cur.execute(
            "INSERT INTO students (name, roll_no, program, photo_path,"
            " program_id, department_id, level_id, semester, email,"
            " phone, program_text)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (name.strip(), roll_no.strip() if roll_no else None,
             program.strip() if program else None, photo_path,
             program_id, dept_id, level_id,
             int(semester) if semester not in (None, "") else None,
             email.strip() if email else None,
             phone.strip() if phone else None,
             program.strip() if program else None),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        # Roll number already exists.
        return None
    finally:
        conn.close()


def get_students(program_id=None, level_id=None, department_id=None,
                 semester=None):
    """Return students, optionally filtered, ordered by name.

    Each dict carries the readable program name in "program".
    """
    conn = get_connection()
    sql = """
        SELECT s.*, p.name AS program_name, l.name AS level_name,
               d.name AS department_name
        FROM students s
        LEFT JOIN programs p ON p.id = s.program_id
        LEFT JOIN levels l ON l.id = s.level_id
        LEFT JOIN departments d ON d.id = s.department_id
    """
    args = []
    where = []
    if program_id is not None:
        where.append("s.program_id = ?")
        args.append(program_id)
    if level_id is not None:
        where.append("s.level_id = ?")
        args.append(level_id)
    if department_id is not None:
        where.append("s.department_id = ?")
        args.append(department_id)
    if semester is not None:
        where.append("s.semester = ?")
        args.append(semester)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY s.name"
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    students = []
    for row in rows:
        student = _student_display(row)
        if row["program_name"]:
            student["program"] = row["program_name"]
        student["level"] = row["level_name"]
        student["department"] = row["department_name"]
        students.append(student)
    return students


def get_student(student_id):
    """Return one student as a dict, or None."""
    conn = get_connection()
    row = conn.execute("""
        SELECT s.*, p.name AS program_name, l.name AS level_name,
               d.name AS department_name
        FROM students s
        LEFT JOIN programs p ON p.id = s.program_id
        LEFT JOIN levels l ON l.id = s.level_id
        LEFT JOIN departments d ON d.id = s.department_id
        WHERE s.id = ?
    """, (student_id,)).fetchone()
    conn.close()
    if not row:
        return None
    student = _student_display(row)
    if row["program_name"]:
        student["program"] = row["program_name"]
    student["level"] = row["level_name"]
    student["department"] = row["department_name"]
    return student


def get_student_by_name(name):
    """Return one student by exact name, or None.

    Used to avoid adding the same roll-less student twice.
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM students WHERE name = ?", (name.strip(),)
    ).fetchone()
    conn.close()
    return _student_display(row) if row else None


def get_student_by_roll(roll_no):
    """Return one student by roll number, or None."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM students WHERE roll_no = ?",
        (roll_no,)).fetchone()
    conn.close()
    return _student_display(row) if row else None


def update_student_photo(student_id, photo_path):
    """Save the path of a student's captured face photo."""
    conn = get_connection()
    conn.execute(
        "UPDATE students SET photo_path = ? WHERE id = ?",
        (photo_path, student_id))
    conn.commit()
    conn.close()


def get_student_count_by_level():
    """Return {level name: student count} for BS / MPhil / PhD."""
    counts = {}
    for level in get_levels():
        counts[level["name"]] = level["student_count"]
    return counts


# -------------------------------------------------------------- enrolment

def enrol_student(class_id, student_id):
    """Enrol one student in one class. Returns True if added."""
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO class_students (class_id, student_id)"
            " VALUES (?, ?)", (class_id, student_id))
        conn.commit()
        return True
    finally:
        conn.close()


def unenrol_student(class_id, student_id):
    """Remove one student from one class."""
    conn = get_connection()
    conn.execute(
        "DELETE FROM class_students WHERE class_id = ? AND student_id = ?",
        (class_id, student_id))
    conn.commit()
    conn.close()


def get_students_for_class(class_id):
    """Return the students enrolled in one class, ordered by name."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT s.*, p.name AS program_name
        FROM class_students cs
        JOIN students s ON s.id = cs.student_id
        LEFT JOIN programs p ON p.id = s.program_id
        WHERE cs.class_id = ?
        ORDER BY s.name
    """, (class_id,)).fetchall()
    conn.close()
    students = []
    for row in rows:
        student = _student_display(row)
        if row["program_name"]:
            student["program"] = row["program_name"]
        students.append(student)
    return students


def get_classes_for_student(student_id):
    """Return the classes one student is enrolled in."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT c.* FROM class_students cs
        JOIN classes c ON c.id = cs.class_id
        WHERE cs.student_id = ?
        ORDER BY c.semester, c.subject
    """, (student_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ----------------------------------------------------------------- classes

def add_class(subject, shift, teacher, start_time,
              department=None, semester=None, program=None, room=None):
    """Add one class. shift is 'Morning' or 'Evening'.

    start_time is 'HH:MM', e.g. '09:00' for morning, '17:00' evening.
    teacher is linked to a teacher row when the name matches.
    Returns the new class id.
    """
    conn = get_connection()
    cur = conn.cursor()
    teacher_id = get_teacher_id(conn, teacher)
    dept_id = get_department_id(conn, department) if department else None
    program_id = get_program_id(conn, program) if program else None
    cur.execute(
        "INSERT INTO classes (subject, shift, teacher, start_time,"
        " teacher_id, department, department_id, semester, program_id,"
        " room) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (subject.strip(), shift, teacher.strip() if teacher else "",
         start_time, teacher_id, department, dept_id,
         int(semester) if semester not in (None, "") else None,
         program_id, room),
    )
    conn.commit()
    class_id = cur.lastrowid
    conn.close()
    return class_id


def get_classes(department_id=None, semester=None, teacher_id=None):
    """Return all classes, optionally filtered.

    Ordered by semester, then subject, then start time, so the
    Semester 4 class the demo uses is easy to find.
    """
    conn = get_connection()
    sql = "SELECT * FROM classes"
    args = []
    where = []
    if department_id is not None:
        where.append("department_id = ?")
        args.append(department_id)
    if semester is not None:
        where.append("semester = ?")
        args.append(semester)
    if teacher_id is not None:
        where.append("teacher_id = ?")
        args.append(teacher_id)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY semester, subject, start_time"
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_class(class_id):
    """Return one class as a dict, or None."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_default_class():
    """Return the Semester 4 Advance Programming 09:00 class."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM classes WHERE subject = ? AND semester = ?"
        " AND start_time = ?",
        (DEFAULT_CLASS["subject"], DEFAULT_CLASS["semester"],
         DEFAULT_CLASS["start_time"])).fetchone()
    conn.close()
    return dict(row) if row else None


# -------------------------------------------------------------- attendance

def _record_audit(conn, actor_name, actor_role, action, student_id,
                  class_id, attendance_date, old_status, new_status,
                  method):
    """Insert one audit row on an already-open connection."""
    conn.execute("""
        INSERT INTO audit_log
            (actor_name, actor_role, action, student_id, class_id,
             attendance_date, old_status, new_status, method,
             created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (actor_name or "Teacher", actor_role or "Teacher", action,
          student_id, class_id, attendance_date, old_status,
          new_status, method,
          datetime.now().strftime("%Y-%m-%d %H:%M:%S")))


def mark_attendance(student_id, class_id, date, time, status, method,
                    actor_name="Teacher", actor_role="Teacher"):
    """Mark one student's attendance for one class on one date.

    status is 'Present', 'Late', 'Absent' or 'Leave'.
    method is 'Face', 'Capture', 'QR', 'Manual' or 'Leave'.
    If a row already exists for that student/class/date, it is updated
    instead of making a second row. Every mark/change is written to
    audit_log with the actor and old -> new status.
    Returns {"old_status": ..., "new_status": ...}.
    """
    conn = get_connection()
    old = conn.execute(
        "SELECT status FROM attendance WHERE student_id = ?"
        " AND class_id = ? AND date = ?",
        (student_id, class_id, date)).fetchone()
    old_status = old["status"] if old else None
    conn.execute("""
        INSERT INTO attendance
            (student_id, class_id, date, time, status, method)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(student_id, class_id, date) DO UPDATE SET
            time = excluded.time,
            status = excluded.status,
            method = excluded.method
    """, (student_id, class_id, date, time, status, method))
    _record_audit(
        conn, actor_name, actor_role,
        "Attendance marked" if old_status is None
        else "Attendance changed",
        student_id, class_id, date, old_status, status, method)
    conn.commit()
    conn.close()
    return {"old_status": old_status, "new_status": status}


def get_audit_log(limit=200):
    """Return newest audit rows with student/class names (Admin view)."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.*, s.name AS student_name, s.roll_no,
               c.subject AS class_subject, c.semester AS class_semester
        FROM audit_log a
        LEFT JOIN students s ON s.id = a.student_id
        LEFT JOIN classes c ON c.id = a.class_id
        ORDER BY a.id DESC LIMIT ?
    """, (int(limit),)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_attendance_for_date(class_id, date):
    """Return all attendance rows for one class on one date."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.*, s.name, s.roll_no
        FROM attendance a
        JOIN students s ON s.id = a.student_id
        WHERE a.class_id = ? AND a.date = ?
        ORDER BY s.name
    """, (class_id, date)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_student_attendance(student_id):
    """Return all attendance rows for one student."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.*, c.subject, c.shift
        FROM attendance a
        JOIN classes c ON c.id = a.class_id
        WHERE a.student_id = ?
        ORDER BY a.date DESC
    """, (student_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_attendance_summary(student_id):
    """Return total / present / late / absent / leave for one student."""
    rows = get_student_attendance(student_id)
    total = len(rows)
    present = sum(1 for r in rows if r["status"] == "Present")
    late = sum(1 for r in rows if r["status"] == "Late")
    absent = sum(1 for r in rows if r["status"] == "Absent")
    leave = sum(1 for r in rows if r["status"] == "Leave")
    return {
        "total": total,
        "present": present,
        "late": late,
        "absent": absent,
        "leave": leave,
    }


# ------------------------------------------------------- leave requests

def create_leave_request(student_id, class_id, date, reason):
    """Create a Pending leave request. Returns its id or None.

    The student must be enrolled in the class. A second Pending or
    Approved request for the same student/class/date is refused.
    """
    if not reason or not reason.strip():
        return None
    try:
        _date.fromisoformat(date)
    except (TypeError, ValueError):
        return None
    conn = get_connection()
    enrolled = conn.execute(
        "SELECT 1 FROM class_students WHERE student_id = ?"
        " AND class_id = ?", (student_id, class_id)).fetchone()
    if enrolled is None:
        conn.close()
        return None
    try:
        cur = conn.execute("""
            INSERT INTO leave_requests
                (student_id, class_id, date, reason, status,
                 requested_at)
            VALUES (?, ?, ?, ?, 'Pending', ?)
        """, (student_id, class_id, date, reason.strip(),
              datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_leave_requests(status=None):
    """Return leave requests with student/class details, newest first."""
    conn = get_connection()
    sql = """
        SELECT l.*, s.name AS student_name, s.roll_no,
               c.subject AS class_subject, c.semester AS class_semester,
               c.start_time AS class_start_time
        FROM leave_requests l
        JOIN students s ON s.id = l.student_id
        JOIN classes c ON c.id = l.class_id
    """
    args = []
    if status:
        sql += " WHERE l.status = ?"
        args.append(status)
    sql += " ORDER BY l.date DESC, l.id DESC"
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def review_leave_request(request_id, decision, reviewer_name="Teacher",
                         reviewer_role="Teacher", review_note=""):
    """Approve or reject one leave request.

    Approved leave writes status 'Leave' into attendance (so reports
    and analytics show Leave, not Absent). Rejecting a request that
    was previously approved restores the attendance row that existed
    before approval, or removes the Leave row if there was none.
    Every decision is audit-logged. Returns True on success.
    """
    if decision not in ("Approved", "Rejected"):
        return False
    conn = get_connection()
    leave = conn.execute(
        "SELECT * FROM leave_requests WHERE id = ?",
        (request_id,)).fetchone()
    if leave is None:
        conn.close()
        return False
    existing = conn.execute(
        "SELECT * FROM attendance WHERE student_id = ?"
        " AND class_id = ? AND date = ?",
        (leave["student_id"], leave["class_id"],
         leave["date"])).fetchone()
    old_status = existing["status"] if existing else None
    previous_status = leave["previous_status"]
    previous_method = leave["previous_method"]
    previous_time = leave["previous_time"]
    new_status = old_status

    if decision == "Approved":
        if leave["status"] != "Approved":
            previous_status = old_status
            previous_method = existing["method"] if existing else None
            previous_time = existing["time"] if existing else None
        cls = conn.execute("SELECT start_time FROM classes WHERE id = ?",
                           (leave["class_id"],)).fetchone()
        leave_time = cls["start_time"] if cls else "09:00"
        conn.execute("""
            INSERT INTO attendance
                (student_id, class_id, date, time, status, method)
            VALUES (?, ?, ?, ?, 'Leave', 'Leave')
            ON CONFLICT(student_id, class_id, date) DO UPDATE SET
                time = excluded.time, status = 'Leave',
                method = 'Leave'
        """, (leave["student_id"], leave["class_id"], leave["date"],
              leave_time))
        new_status = "Leave"
    elif leave["status"] == "Approved":
        # Undo the approved Leave and restore what was there before.
        if previous_status:
            conn.execute("""
                UPDATE attendance SET status = ?, method = ?, time = ?
                WHERE student_id = ? AND class_id = ? AND date = ?
            """, (previous_status, previous_method or "Manual",
                  previous_time or "09:00", leave["student_id"],
                  leave["class_id"], leave["date"]))
            new_status = previous_status
        else:
            conn.execute(
                "DELETE FROM attendance WHERE student_id = ?"
                " AND class_id = ? AND date = ?",
                (leave["student_id"], leave["class_id"], leave["date"]))
            new_status = None

    conn.execute("""
        UPDATE leave_requests
        SET status = ?, reviewed_by = ?, reviewed_at = ?,
            review_note = ?, previous_status = ?,
            previous_method = ?, previous_time = ?
        WHERE id = ?
    """, (decision, reviewer_name,
          datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
          review_note.strip() if review_note else None,
          previous_status, previous_method, previous_time, request_id))
    _record_audit(conn, reviewer_name, reviewer_role,
                  "Leave " + decision.lower(), leave["student_id"],
                  leave["class_id"], leave["date"], old_status,
                  new_status, "Leave")
    conn.commit()
    conn.close()
    return True


# ------------------------------------------------------------- analytics

def _percentage_from_counts(present, late, absent):
    counted = present + late + absent
    if counted == 0:
        return 0.0
    return round((present + late) / counted * 100, 1)


def get_status_counts_for_date(date):
    """Return Present/Late/Absent/Leave counts for one date."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT status, COUNT(*) AS n FROM attendance"
        " WHERE date = ? GROUP BY status", (date,)).fetchall()
    conn.close()
    counts = {"Present": 0, "Late": 0, "Absent": 0, "Leave": 0}
    for row in rows:
        if row["status"] in counts:
            counts[row["status"]] = row["n"]
    counts["total"] = sum(counts.values())
    counts["percentage"] = _percentage_from_counts(
        counts["Present"], counts["Late"], counts["Absent"])
    return counts


def get_class_attendance_percentages(limit=8):
    """Class-wise attendance % for classes that have attendance rows.

    Approved Leave is excluded from the percentage denominator.
    """
    conn = get_connection()
    rows = conn.execute("""
        SELECT c.id AS class_id, c.subject, c.semester, c.start_time,
               COUNT(a.id) AS total,
               SUM(a.status = 'Present') AS present,
               SUM(a.status = 'Late') AS late,
               SUM(a.status = 'Absent') AS absent,
               SUM(a.status = 'Leave') AS leave_count
        FROM classes c
        JOIN attendance a ON a.class_id = c.id
        GROUP BY c.id, c.subject, c.semester, c.start_time
        ORDER BY total DESC, c.subject
        LIMIT ?
    """, (int(limit),)).fetchall()
    conn.close()
    result = []
    for row in rows:
        item = dict(row)
        for key in ("present", "late", "absent", "leave_count"):
            item[key] = int(item[key] or 0)
        item["leave"] = item.pop("leave_count")
        item["percentage"] = _percentage_from_counts(
            item["present"], item["late"], item["absent"])
        result.append(item)
    return result


def get_below_threshold_students(threshold=75.0):
    """Students below the attendance threshold (Leave excluded)."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT s.id AS student_id, s.name, s.roll_no, s.semester,
               COUNT(a.id) AS total,
               SUM(a.status = 'Present') AS present,
               SUM(a.status = 'Late') AS late,
               SUM(a.status = 'Absent') AS absent,
               SUM(a.status = 'Leave') AS leave_count
        FROM students s
        JOIN attendance a ON a.student_id = s.id
        GROUP BY s.id, s.name, s.roll_no, s.semester
        ORDER BY s.name
    """).fetchall()
    conn.close()
    result = []
    for row in rows:
        item = dict(row)
        for key in ("present", "late", "absent", "leave_count"):
            item[key] = int(item[key] or 0)
        item["leave"] = item.pop("leave_count")
        counted = item["present"] + item["late"] + item["absent"]
        if counted == 0:
            continue
        item["percentage"] = _percentage_from_counts(
            item["present"], item["late"], item["absent"])
        if item["percentage"] < threshold:
            result.append(item)
    return sorted(result, key=lambda x: (x["percentage"], x["name"]))


def get_weekly_trend(days=7, end_date=None):
    """Last N days of attendance counts + %, including empty days."""
    try:
        end = _date.fromisoformat(end_date) if end_date else _date.today()
    except ValueError:
        end = _date.today()
    result = []
    for offset in range(days - 1, -1, -1):
        day = end - timedelta(days=offset)
        counts = get_status_counts_for_date(day.isoformat())
        counts["date"] = day.isoformat()
        counts["day"] = day.strftime("%a")
        result.append(counts)
    return result


def get_analytics_summary(date):
    """All data the Analytics dashboard tab needs, in one dict."""
    return {
        "date": date,
        "today": get_status_counts_for_date(date),
        "classes": get_class_attendance_percentages(limit=8),
        "below_threshold": get_below_threshold_students(75.0),
        "weekly": get_weekly_trend(days=7, end_date=date),
    }


def get_absent_or_unmarked_students(class_id, date):
    """Enrolled students marked Absent, or not marked yet, for alerts.

    Students on approved Leave are not included.
    """
    conn = get_connection()
    rows = conn.execute("""
        SELECT s.id AS student_id, s.name, s.roll_no, s.email, s.phone,
               a.status AS attendance_status
        FROM class_students cs
        JOIN students s ON s.id = cs.student_id
        LEFT JOIN attendance a
          ON a.student_id = s.id AND a.class_id = cs.class_id
         AND a.date = ?
        WHERE cs.class_id = ?
          AND (a.id IS NULL OR a.status = 'Absent')
        ORDER BY s.name
    """, (date, class_id)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ------------------------------------------------------------ sample data

def seed_sample_students():
    """Add the 13 real Semester 4 students (names only).

    Roll numbers only for Zonain bin Shahid and Naveen Zahra - the
    only two ever given. Photos are captured at runtime with the
    webcam, so no photo files are included here. Idempotent: run
    this twice and nothing is added the second time.
    Returns the number of students actually added.
    """
    added = 0
    for name, roll_no, program in seed_data.CLASS_STUDENTS_13:
        if roll_no and get_student_by_roll(roll_no):
            continue
        if not roll_no and get_student_by_name(name):
            continue
        if add_student(name, roll_no, program, level="BS",
                       department="Computer Science",
                       semester=4) is not None:
            added += 1
    return added


def seed_default_class_enrolment():
    """Enrol the 13 Semester 4 students in their class."""
    cls = get_default_class()
    if cls is None:
        return 0
    for student in get_students(semester=4):
        enrol_student(cls["id"], student["id"])
    # enrol_student uses INSERT OR IGNORE, so this is the true count:
    return len(get_students_for_class(cls["id"]))


def seed_sample_classes():
    """Seed the timetable classes (175 with the base class).

    Kept for the Dashboard button: returns how many classes exist
    in total after seeding.
    """
    seed_reference_data()
    return len(get_classes())


if __name__ == "__main__":
    init_db()
    stats = get_database_stats()
    print("Database ready:", DB_PATH)
    for table, count in stats.items():
        print("  %-20s %d" % (table, count))
    print("Students by level:", get_student_count_by_level())
