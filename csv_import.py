"""
csv_import.py - Bulk import of real student lists for NCBA Smart
Attendance System.

NCBA&E (Al Hamra University), Multan
Subject: Advance Programming | Language: Python

This is how the university loads its REAL student lists (BS, MPhil,
PhD) into the database. The system ships with only the 13 real
Semester 4 students - every other program/semester/level is empty
on purpose. Nobody invents student names or roll numbers here.

How it works:
    1. The university fills in the template CSV (see
       students_template.csv, or the "Download Template CSV"
       button in the app). One row per student.
    2. import_students_csv() checks every row. Good rows are
       added, bad rows are SKIPPED with a clear reason.
    3. The report says exactly what was added, what was skipped
       and why - so the university can fix its file and re-import.

Template columns (exact order):
    name, roll_no, program, level, department, semester, email, phone

Rules:
    - name: required, at least 3 characters.
    - roll_no: required, at least 3 characters, must be unique
      (in the database and inside the file). A duplicate is
      skipped, never overwritten.
    - program: required. If the program is not in the database
      yet, it is created under the given level + department
      (the university's own list defines it - it is not invented
      by the app).
    - level: must be BS, MPhil or PhD (any capitalisation).
    - department: required. Created if it does not exist yet.
    - semester: a number from 1 to 8.
    - email: optional, but must look like an email when given.
    - phone: optional, any text.

No data is ever deleted by an import. Re-importing the same file
adds nothing the second time (roll numbers are unique).
"""

import csv

import database as db

TEMPLATE_COLUMNS = ["name", "roll_no", "program", "level",
                    "department", "semester", "email", "phone"]

REQUIRED_COLUMNS = ["name", "roll_no", "program", "level",
                    "department", "semester"]

LEVELS = ("BS", "MPhil", "PhD")


def write_template_csv(path):
    """Write a template CSV with the exact columns plus one
    example row (clearly marked as an example to delete)."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(TEMPLATE_COLUMNS)
        writer.writerow(["Example Student - DELETE THIS ROW",
                         "MTN-00-00000", "BSCS", "BS",
                         "Computer Science", "1",
                         "example@ncbae.edu.pk", "0300-0000000"])
    return path


def _check_row(row, seen_rolls):
    """Check one CSV row. Returns a list of problems (empty = OK).

    row is a dict keyed by the template column names.
    seen_rolls is the set of roll numbers already in this file.
    """
    problems = []
    name = (row.get("name") or "").strip()
    roll = (row.get("roll_no") or "").strip()
    program = (row.get("program") or "").strip()
    level = (row.get("level") or "").strip()
    department = (row.get("department") or "").strip()
    semester = (row.get("semester") or "").strip()
    email = (row.get("email") or "").strip()

    if len(name) < 3:
        problems.append("name is missing or too short")
    if len(roll) < 3:
        problems.append("roll_no is missing or too short")
    elif roll in seen_rolls:
        problems.append("roll_no '%s' appears twice in this file" % roll)
    if not program:
        problems.append("program is missing")
    if level not in LEVELS and level.lower() not in ("bs", "mphil", "phd"):
        problems.append("level must be BS, MPhil or PhD (got '%s')"
                        % level)
    if not department:
        problems.append("department is missing")
    if semester:
        try:
            number = int(semester)
            if number < 1 or number > 8:
                problems.append("semester must be 1-8 (got '%s')"
                                % semester)
        except ValueError:
            problems.append("semester is not a number (got '%s')"
                            % semester)
    else:
        problems.append("semester is missing")
    if email and ("@" not in email or "." not in email.split("@")[-1]):
        problems.append("email does not look like an email")
    return problems


def _normalise_level(level):
    """'bs' -> 'BS', 'mphil' -> 'MPhil', 'phd' -> 'PhD'."""
    for proper in LEVELS:
        if level.strip().lower() == proper.lower():
            return proper
    return level.strip()


def import_students_csv(path):
    """Import students from a CSV file.

    Returns a report dict:
        {"total": rows read (not counting the header),
         "added": rows added,
         "skipped": rows skipped,
         "errors": [(row_number, reason), ...],
         "new_programs": [program names created by this import]}
    Row numbers count from 2 (row 1 is the header).
    """
    report = {"total": 0, "added": 0, "skipped": 0, "errors": [],
              "new_programs": []}
    seen_rolls = set()
    known_programs = {p["name"].lower() for p in db.get_programs()}

    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            report["errors"].append((1, "file is empty"))
            return report
        missing = [c for c in REQUIRED_COLUMNS
                   if c not in (reader.fieldnames or [])]
        if missing:
            report["errors"].append(
                (1, "missing columns: " + ", ".join(missing)))
            return report
        for number, row in enumerate(reader, start=2):
            report["total"] += 1
            problems = _check_row(row, seen_rolls)
            roll = (row.get("roll_no") or "").strip()
            seen_rolls.add(roll)
            if problems:
                report["skipped"] += 1
                report["errors"].append((number, "; ".join(problems)))
                continue
            if db.get_student_by_roll(roll) is not None:
                report["skipped"] += 1
                report["errors"].append(
                    (number, "roll_no '%s' already in the database"
                     % roll))
                continue
            program = (row.get("program") or "").strip()
            level = _normalise_level(row.get("level") or "")
            department = (row.get("department") or "").strip()
            if program.lower() not in known_programs:
                db.add_program(program, level, department)
                known_programs.add(program.lower())
                report["new_programs"].append(program)
            student_id = db.add_student(
                (row.get("name") or "").strip(), roll, program,
                level=level, department=department,
                semester=int((row.get("semester") or "").strip()),
                email=(row.get("email") or "").strip() or None,
                phone=(row.get("phone") or "").strip() or None)
            if student_id is None:
                report["skipped"] += 1
                report["errors"].append(
                    (number, "could not save (roll_no already exists)"))
            else:
                report["added"] += 1
    return report


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python csv_import.py <students.csv>")
        print("   or: python csv_import.py --template <out.csv>")
        sys.exit(1)
    if sys.argv[1] == "--template":
        out = sys.argv[2] if len(sys.argv) > 2 else "students_template.csv"
        write_template_csv(out)
        print("Template written to:", out)
    else:
        db.init_db()
        report = import_students_csv(sys.argv[1])
        print("Rows read: %d" % report["total"])
        print("Added:     %d" % report["added"])
        print("Skipped:   %d" % report["skipped"])
        if report["new_programs"]:
            print("New programs created:",
                  ", ".join(report["new_programs"]))
        for row_number, reason in report["errors"]:
            print("Row %d: %s" % (row_number, reason))
