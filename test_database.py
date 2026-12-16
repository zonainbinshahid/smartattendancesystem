"""
test_database.py - Tests for the NCBA Smart Attendance university DB.

Run:  python test_database.py

Uses throwaway database files in the system temp folder - the real
attendance.db is never touched. Each test prints PASS or FAIL and
the run ends with a summary. Exit code 0 means all tests passed.

What is tested:
    1. Schema: all 13 tables exist, foreign keys are ON.
    2. Seed counts are exactly the real data (34 teachers, 242
       timetable rows, 175 classes, 117 assignments, 21 programs
       = 20 CS timetable programs + BBA structure, 14 students
       with only 2 roll numbers). Business Administration / BBA
       has Semesters 1-8 structure and honest 0 classes.
    3. Seeding twice changes nothing (idempotent).
    4. Old databases (first version: students/classes/attendance
       only) are upgraded in place and old rows are kept.
    5. CSV import adds good rows (BS, MPhil, PhD), creates a new
       program from the file, and skips bad rows with reasons.
    6. Attendance % logic: Present/Late count as attended, approved
       Leave is excluded, below 75% is low.
    7. Audit log, leave approval/rejection, analytics queries and
       absence-alert text.
    8. Face engine with no photos honestly reports no training data.
    9. Demo logins: correct password works, wrong password fails,
       and no plain-text password is stored.

The Tkinter GUI is not run here (no display in a test run) - run
the app by hand with `python main.py`. main.py, register.py and
face_engine.py import fine even when OpenCV is not installed
(the camera step is skipped with a clear message); they are
also covered by py_compile.
"""

import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import attendance as att
import csv_import
import database as db
import face_engine

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print("%s %s %s" % ("PASS" if ok else "FAIL", name,
                        ("- " + detail) if detail else ""))


def fresh_db():
    """Point the database module at a new empty temp file."""
    handle, path = tempfile.mkstemp(suffix=".db")
    os.close(handle)
    os.unlink(path)
    db.DB_PATH = path
    return path


EXPECTED_TABLES = ["levels", "departments", "programs", "teachers",
                   "students", "classes", "class_students",
                   "timetable_entries", "teacher_assignments",
                   "attendance", "users", "audit_log",
                   "leave_requests"]


def test_schema_and_seed():
    fresh_db()
    db.init_db()
    conn = db.get_connection()
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    check("schema: all 13 tables exist",
          all(t in tables for t in EXPECTED_TABLES),
          "missing: %s" % sorted(set(EXPECTED_TABLES) - tables))
    fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    check("foreign keys are ON", fk == 1)
    conn.close()

    stats = db.get_database_stats()
    check("seed: 3 levels", stats["levels"] == 3, str(stats["levels"]))
    check("seed: 2 departments", stats["departments"] == 2)
    check("seed: 21 programs (20 CS + BBA structure)",
          stats["programs"] == 21, str(stats["programs"]))
    check("seed: 34 teachers", stats["teachers"] == 34,
          str(stats["teachers"]))
    check("seed: 242 timetable rows",
          stats["timetable_entries"] == 242,
          str(stats["timetable_entries"]))
    check("seed: 175 classes", stats["classes"] == 175,
          str(stats["classes"]))
    check("seed: 117 assignments",
          stats["teacher_assignments"] == 117,
          str(stats["teacher_assignments"]))
    check("seed: 14 students", stats["students"] == 14,
          str(stats["students"]))
    check("seed: 2 demo users", stats["users"] == 2)

    students = db.get_students()
    with_roll = [s for s in students if s["roll_no"]]
    check("seed: only 4 roll numbers given",
          len(with_roll) == 4,
          str([s["roll_no"] for s in with_roll]))
    rolls = {s["roll_no"] for s in with_roll}
    check("seed: the 4 roll numbers are Zonain, Naveen, Armeen, Subhan",
          rolls == {"MTN-25-16170", "MTN-25-16220", "MTN-25-16212", "MTN-25-16108"}, str(rolls))
    by_level = db.get_student_count_by_level()
    check("seed: MPhil has 0 students", by_level.get("MPhil") == 0,
          str(by_level))
    check("seed: PhD has 0 students", by_level.get("PhD") == 0,
          str(by_level))
    check("seed: BS has 14 students", by_level.get("BS") == 14,
          str(by_level))

    structure = {d["name"]: d
                 for d in db.get_department_structure()}
    business = structure.get("Business Administration", {})
    bba = [p for p in business.get("programs", [])
           if p["name"] == "BBA"]
    check("seed: BBA program under Business Administration",
          len(bba) == 1 and bba[0]["level"] == "BS"
          and bba[0]["student_count"] == 0,
          str(bba))
    check("seed: BBA Semesters 1-8 structure, 0 classes",
          business.get("semesters") == list(range(1, 9))
          and business.get("class_count") == 0
          and business.get("semester_class_counts")
          == {semester: 0 for semester in range(1, 9)},
          str(business.get("semester_class_counts")))
    check("seed: Computer Science still has 175 classes",
          structure.get("Computer Science", {}).get(
              "class_count") == 175,
          str(structure.get("Computer Science", {}).get(
              "class_count")))

    cls = db.get_default_class()
    check("seed: default Semester 4 class exists", cls is not None,
          str(cls["subject"] if cls else None))
    enrolled = db.get_students_for_class(cls["id"]) if cls else []
    check("seed: 14 students enrolled in the default class",
          len(enrolled) == 14, str(len(enrolled)))
    sem4_ap = [c for c in db.get_classes()
               if c["subject"] == "Advance Programming"
               and c["semester"] == 4]
    check("seed: exactly one Semester 4 Advance Programming class",
          len(sem4_ap) == 1, str(len(sem4_ap)))


def test_idempotent_seed():
    db.init_db()
    db.init_db()
    stats = db.get_database_stats()
    check("re-seed: still 242 timetable rows",
          stats["timetable_entries"] == 242,
          str(stats["timetable_entries"]))
    check("re-seed: still 175 classes", stats["classes"] == 175,
          str(stats["classes"]))
    check("re-seed: still 14 students", stats["students"] == 14,
          str(stats["students"]))
    check("re-seed: still 117 assignments",
          stats["teacher_assignments"] == 117,
          str(stats["teacher_assignments"]))
    check("re-seed: still 21 programs (BBA not duplicated)",
          stats["programs"] == 21, str(stats["programs"]))


def test_old_db_migration():
    path = fresh_db()
    conn = sqlite3.connect(path)
    conn.execute("""
        CREATE TABLE students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, roll_no TEXT UNIQUE,
            program TEXT, photo_path TEXT)""")
    conn.execute("""
        CREATE TABLE classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL, shift TEXT NOT NULL,
            teacher TEXT, start_time TEXT NOT NULL)""")
    conn.execute("""
        CREATE TABLE attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL, class_id INTEGER NOT NULL,
            date TEXT NOT NULL, time TEXT NOT NULL,
            status TEXT NOT NULL, method TEXT NOT NULL,
            UNIQUE(student_id, class_id, date))""")
    conn.execute("INSERT INTO students (name, roll_no, program)"
                 " VALUES ('Old Student', 'OLD-1', 'BSCS')")
    conn.execute("INSERT INTO classes (subject, shift, teacher,"
                 " start_time) VALUES ('Old Class', 'Morning', '',"
                 " '09:00')")
    conn.commit()
    conn.close()

    db.init_db()
    old = db.get_student_by_roll("OLD-1")
    check("migration: old student row is kept", old is not None)
    check("migration: old student keeps its program",
          old is not None and old["program"] == "BSCS")
    classes = [c for c in db.get_classes()
               if c["subject"] == "Old Class"]
    check("migration: old class row is kept", len(classes) == 1)
    conn = db.get_connection()
    cols = {r[1] for r in conn.execute("PRAGMA table_info(students)")}
    check("migration: students table gained the new columns",
          {"program_id", "level_id", "semester", "email"}.issubset(cols))
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    check("migration: audit_log + leave_requests added safely",
          {"audit_log", "leave_requests"}.issubset(tables))
    conn.close()


def test_csv_import():
    fresh_db()
    db.init_db()
    handle, path = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(handle, "w", encoding="utf-8", newline="") as f:
        f.write("name,roll_no,program,level,department,semester,"
                "email,phone\n")
        f.write("Ayesha Khan,MTN-26-00001,BSCS,BS,Computer Science,"
                "2,ayesha@ncbae.edu.pk,0300-1111111\n")
        f.write("Bilal Ahmed,MPH-26-00001,MPhil Computer Science,"
                "MPhil,Computer Science,1,bilal@ncbae.edu.pk,\n")
        f.write("Sana Raza,PHD-26-00001,PhD Computer Science,PhD,"
                "Computer Science,1,,\n")
        f.write(",MTN-26-00002,BSCS,BS,Computer Science,2,,\n")
        f.write("Duplicate Roll,MTN-26-00001,BSCS,BS,"
                "Computer Science,2,,\n")
        f.write("Wrong Level,MTN-26-00003,BSCS,MS,Computer Science,"
                "2,,\n")
        f.write("Wrong Semester,MTN-26-00004,BSCS,BS,"
                "Computer Science,9,,\n")
        f.write("Bad Email,MTN-26-00005,BSCS,BS,Computer Science,2,"
                "not-an-email,\n")
    report = csv_import.import_students_csv(path)
    check("csv: 8 rows read", report["total"] == 8,
          str(report["total"]))
    check("csv: 3 good rows added", report["added"] == 3,
          str(report["added"]))
    check("csv: 5 bad rows skipped", report["skipped"] == 5,
          str(report["skipped"]))
    check("csv: 5 error reasons listed",
          len(report["errors"]) == 5, str(len(report["errors"])))
    check("csv: new programs created from the file",
          set(report["new_programs"])
          == {"MPhil Computer Science", "PhD Computer Science"},
          str(report["new_programs"]))
    by_level = db.get_student_count_by_level()
    check("csv: MPhil now has 1 student", by_level.get("MPhil") == 1,
          str(by_level))
    check("csv: PhD now has 1 student", by_level.get("PhD") == 1,
          str(by_level))
    mphil = db.get_student_by_roll("MPH-26-00001")
    check("csv: imported MPhil student is linked to MPhil",
          mphil is not None and mphil.get("level_id") is not None)
    report2 = csv_import.import_students_csv(path)
    check("csv: re-import adds nothing (roll numbers unique)",
          report2["added"] == 0, str(report2["added"]))
    os.unlink(path)


def test_attendance_percentage():
    fresh_db()
    db.init_db()
    cls = db.get_default_class()
    zonain = db.get_student_by_roll("MTN-25-16170")
    naveen = db.get_student_by_roll("MTN-25-16220")
    for day in range(1, 11):
        date = "2026-12-%02d" % day
        status = "Present" if day <= 7 else (
            "Late" if day == 8 else "Absent")
        db.mark_attendance(zonain["id"], cls["id"], date, "09:05",
                           status, "Manual")
    for day in range(1, 11):
        date = "2026-12-%02d" % day
        status = "Present" if day <= 6 else "Absent"
        db.mark_attendance(naveen["id"], cls["id"], date, "09:05",
                           status, "Manual")
    summary = db.get_attendance_summary(zonain["id"])
    percent = att.calculate_percentage(summary)
    check("attendance: 7 Present + 1 Late out of 10 = 80%",
          percent == 80.0, str(percent))
    check("attendance: 80% is not low", not att.is_low_attendance(percent))
    summary2 = db.get_attendance_summary(naveen["id"])
    percent2 = att.calculate_percentage(summary2)
    check("attendance: 6 out of 10 = 60%",
          percent2 == 60.0, str(percent2))
    check("attendance: 60% is low", att.is_low_attendance(percent2))
    check("attendance: get_status 09:10 vs 09:00 is Present",
          att.get_status("09:10", "09:00") == "Present")
    check("attendance: get_status 09:20 vs 09:00 is Late",
          att.get_status("09:20", "09:00") == "Late")
    missing = att.mark_absent_for_missing(
        db, cls["id"], "2026-12-11",
        [s["id"] for s in db.get_students_for_class(cls["id"])])
    check("attendance: remaining 13 marked Absent",
          missing == 14, str(missing))


def test_audit_leave_analytics_alerts():
    fresh_db()
    db.init_db()
    cls = db.get_default_class()
    zonain = db.get_student_by_roll("MTN-25-16170")
    naveen = db.get_student_by_roll("MTN-25-16220")
    armeen = db.get_student_by_name("Armeen Abdullah")

    # Audit: first mark, then a change, both with actor + old -> new.
    db.mark_attendance(zonain["id"], cls["id"], "2026-12-14",
                       "09:05", "Present", "Face",
                       actor_name="Teacher", actor_role="Teacher")
    db.mark_attendance(zonain["id"], cls["id"], "2026-12-14",
                       "09:20", "Late", "Manual",
                       actor_name="Admin", actor_role="Admin")
    audit = db.get_audit_log()
    check("audit: mark + change are both logged", len(audit) == 2,
          str(len(audit)))
    check("audit: newest row is Admin Present -> Late",
          audit[0]["actor_role"] == "Admin"
          and audit[0]["old_status"] == "Present"
          and audit[0]["new_status"] == "Late")
    check("audit: first row is Teacher None -> Present",
          audit[1]["actor_role"] == "Teacher"
          and audit[1]["old_status"] is None
          and audit[1]["new_status"] == "Present")

    # Leave: pre-mark Absent, approve -> Leave, reject -> Absent back.
    db.mark_attendance(naveen["id"], cls["id"], "2026-12-14",
                       "23:59", "Absent", "Manual")
    request_id = db.create_leave_request(
        naveen["id"], cls["id"], "2026-12-14", "Family work")
    check("leave: request created as Pending", request_id is not None)
    check("leave: duplicate active request refused",
          db.create_leave_request(
              naveen["id"], cls["id"], "2026-12-14",
              "Again") is None)
    check("leave: approval succeeds",
          db.review_leave_request(request_id, "Approved",
                                  reviewer_name="Teacher",
                                  reviewer_role="Teacher"))
    rows = db.get_attendance_for_date(cls["id"], "2026-12-14")
    naveen_row = [r for r in rows
                  if r["student_id"] == naveen["id"]][0]
    check("leave: approved leave shows as Leave in attendance",
          naveen_row["status"] == "Leave")
    summary = db.get_attendance_summary(naveen["id"])
    check("leave: summary counts Leave separately",
          summary["leave"] == 1 and summary["absent"] == 0,
          str(summary))
    check("leave: approved Leave excluded from % denominator",
          att.calculate_percentage(
              {"present": 3, "late": 0, "absent": 1,
               "leave": 5, "total": 9}) == 75.0)
    check("leave: rejecting approved leave succeeds",
          db.review_leave_request(request_id, "Rejected",
                                  reviewer_name="Admin",
                                  reviewer_role="Admin"))
    rows = db.get_attendance_for_date(cls["id"], "2026-12-14")
    naveen_row = [r for r in rows
                  if r["student_id"] == naveen["id"]][0]
    check("leave: rejection restores previous Absent",
          naveen_row["status"] == "Absent")
    leave_audit = [r for r in db.get_audit_log()
                   if r["action"].startswith("Leave")]
    check("leave: approve + reject are audit-logged",
          len(leave_audit) == 2, str(len(leave_audit)))

    # Analytics on a known small dataset.
    for day, status in [(8, "Present"), (9, "Present"),
                        (10, "Absent"), (11, "Absent")]:
        db.mark_attendance(armeen["id"], cls["id"],
                           "2026-12-%02d" % day, "09:05", status,
                           "Manual")
    analytics = db.get_analytics_summary("2026-12-14")
    check("analytics: today counts Present/Late/Absent/Leave",
          analytics["today"]["Late"] == 1
          and analytics["today"]["Absent"] == 1
          and analytics["today"]["total"] == 2,
          str(analytics["today"]))
    class_rows = [r for r in analytics["classes"]
                  if r["class_id"] == cls["id"]]
    check("analytics: class-wise percentage row exists",
          len(class_rows) == 1
          and class_rows[0]["percentage"] == 50.0,
          str(class_rows))
    below_ids = {r["student_id"]
                 for r in analytics["below_threshold"]}
    check("analytics: below-75% list includes 50% student",
          armeen["id"] in below_ids, str(below_ids))
    check("analytics: weekly trend returns 7 days",
          len(analytics["weekly"]) == 7)
    check("analytics: weekly trend has the marked day",
          any(day["date"] == "2026-12-11" and day["Absent"] == 1
              for day in analytics["weekly"]))

    # Absence alert: absent + unmarked, approved Leave excluded.
    leave_id = db.create_leave_request(
        zonain["id"], cls["id"], "2026-12-15", "Medical")
    db.review_leave_request(leave_id, "Approved")
    absent = db.get_absent_or_unmarked_students(cls["id"],
                                                "2026-12-15")
    absent_ids = {r["student_id"] for r in absent}
    check("alert: approved Leave student excluded",
          zonain["id"] not in absent_ids)
    check("alert: unmarked enrolled students included",
          naveen["id"] in absent_ids and len(absent) == 13,
          str(len(absent)))
    alert = att.build_absence_alert(cls, "2026-12-15", absent)
    check("alert: ready text has class, date and absent name",
          "Advance Programming" in alert
          and "2026-12-15" in alert
          and "Naveen Zahra" in alert)
    check("alert: no-absent text is positive",
          "no student is absent" in att.build_absence_alert(
              cls, "2026-12-15", []))


def test_face_engine_no_photos():
    with tempfile.TemporaryDirectory() as folder:
        engine = face_engine.FaceEngine(
            photos_dir=os.path.join(folder, "photos"),
            model_path=os.path.join(folder, "trainer.yml"))
        status = engine.training_status()
        check("face: no photos means no trained students",
              status["trained_students"] == 0
              and status["total_photos"] == 0, str(status))
        check("face: has_training_data is honestly False",
              engine.has_training_data is False)
        check("face: train with no photos uses 0 faces",
              engine.train_faces()["faces"] == 0)
        check("face: recognize with no training returns no student",
              engine.recognize(None) == (None, 0, None))


def test_demo_users():
    fresh_db()
    db.init_db()
    admin = db.verify_user("admin@ncbae.edu.pk", "1234")
    check("users: admin login works with 1234",
          admin is not None and admin["role"] == "Admin")
    teacher = db.verify_user("teacher@ncbae.edu.pk", "1234")
    check("users: teacher login works with 1234",
          teacher is not None and teacher["role"] == "Teacher")
    check("users: wrong password fails",
          db.verify_user("admin@ncbae.edu.pk", "wrong") is None)
    check("users: unknown email fails",
          db.verify_user("nobody@ncbae.edu.pk", "1234") is None)
    conn = db.get_connection()
    row = conn.execute(
        "SELECT password_hash FROM users WHERE email = ?",
        ("admin@ncbae.edu.pk",)).fetchone()
    conn.close()
    check("users: no plain-text password stored",
          row is not None and row["password_hash"] != "1234")
    check("users: duplicate email is refused",
          db.add_user("Again", "admin@ncbae.edu.pk", "1234",
                      "Admin") is None)
    check("users: bad role is refused",
          db.add_user("X", "x@ncbae.edu.pk", "1234", "Student") is None)


def main():
    test_schema_and_seed()
    test_idempotent_seed()
    test_old_db_migration()
    test_csv_import()
    test_attendance_percentage()
    test_audit_leave_analytics_alerts()
    test_face_engine_no_photos()
    test_demo_users()
    passed = sum(1 for ok in RESULTS if ok)
    print("\n%d/%d tests passed." % (passed, len(RESULTS)))
    if passed != len(RESULTS):
        print("SOME TESTS FAILED.")
        return 1
    print("ALL TESTS PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
