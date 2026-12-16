"""
attendance.py - Attendance marking logic for NCBA Smart Attendance.

NCBA&E (Al Hamra University), Multan
Subject: Advance Programming | Language: Python

Rules (simple, easy to explain in class):
    - A student who arrives within 15 minutes after the class
      start time is Present.
    - A student who arrives after those 15 minutes is Late.
    - A student who is never marked for that class on that day
      is Absent (marked by the teacher at the end of class).
    - Attendance % = (Present + Late) / counted classes x 100.
      Late still counts as attended, but it is shown separately.
      Approved Leave is shown separately and is NOT counted in the
      denominator, so an approved absence does not punish the %.
    - Below 75% = red warning (low attendance).

Times are plain "HH:MM" strings, e.g. "09:00", "09:20", "17:05".
"""

from datetime import datetime, timedelta

LATE_AFTER_MINUTES = 15
LOW_ATTENDANCE_LIMIT = 75.0


def time_to_minutes(time_text):
    """Convert 'HH:MM' to minutes after midnight. '09:30' -> 570."""
    hours, minutes = time_text.strip().split(":")
    return int(hours) * 60 + int(minutes)


def minutes_to_time(minutes):
    """Convert minutes after midnight back to 'HH:MM'."""
    return "%02d:%02d" % (minutes // 60, minutes % 60)


def get_status(arrival_time, class_start_time,
               late_after_minutes=LATE_AFTER_MINUTES):
    """Return 'Present' or 'Late' for one arrival time.

    arrival_time and class_start_time are 'HH:MM' strings.
    Example: start 09:00, arrive 09:10 -> Present.
             start 09:00, arrive 09:20 -> Late.
    """
    arrival = time_to_minutes(arrival_time)
    start = time_to_minutes(class_start_time)
    if arrival <= start + late_after_minutes:
        return "Present"
    return "Late"


def get_now_time():
    """Return the current time as 'HH:MM'."""
    return datetime.now().strftime("%H:%M")


def get_today_date():
    """Return today's date as 'YYYY-MM-DD'."""
    return datetime.now().strftime("%Y-%m-%d")


def calculate_percentage(summary):
    """Calculate attendance % from a summary dict.

    summary has keys: total, present, late, absent and leave.
    Approved Leave is excluded from the denominator.
    Returns 0.0 when there are no counted classes yet.
    """
    counted = (summary.get("present", 0) + summary.get("late", 0)
               + summary.get("absent", 0))
    if counted == 0:
        return 0.0
    attended = summary.get("present", 0) + summary.get("late", 0)
    return round(attended / counted * 100, 1)


def is_low_attendance(percentage):
    """True when attendance is below 75% (red warning)."""
    return percentage < LOW_ATTENDANCE_LIMIT


def mark_absent_for_missing(db, class_id, date, student_ids,
                            actor_name="Teacher",
                            actor_role="Teacher"):
    """Mark Absent for students with no row for this class/date.

    Call this at the end of a class. Returns how many were
    marked Absent. db is the database module (database.py).
    """
    already = db.get_attendance_for_date(class_id, date)
    marked_ids = {row["student_id"] for row in already}
    count = 0
    for student_id in student_ids:
        if student_id not in marked_ids:
            db.mark_attendance(student_id, class_id, date,
                               "23:59", "Absent", "Manual",
                               actor_name=actor_name,
                               actor_role=actor_role)
            count += 1
    return count


def build_absence_alert(class_info, date, absent_students):
    """Build a ready-to-send absence alert for WhatsApp / email.

    absent_students is a list of dicts with name and roll_no.
    Students on approved Leave must already be excluded by the
    caller (database.get_absent_or_unmarked_students does that).
    """
    subject = class_info.get("subject", "Class") if class_info else "Class"
    semester = class_info.get("semester") if class_info else None
    teacher = class_info.get("teacher") if class_info else None
    lines = [
        "NCBA&E (Al Hamra University), Multan",
        "Smart Attendance - Absence Alert",
        "",
        "Class: %s%s" % (subject,
                          " (Semester %s)" % semester if semester else ""),
        "Date: %s" % date,
    ]
    if teacher:
        lines.append("Teacher: %s" % teacher)
    lines.append("")
    if not absent_students:
        lines.append("Good news: no student is absent in this class "
                     "today.")
    else:
        lines.append("The following student(s) were absent today:")
        for number, student in enumerate(absent_students, 1):
            lines.append("%d. %s (%s)" % (
                number, student.get("name", "Student"),
                student.get("roll_no") or "Roll No TBD"))
        lines.extend([
            "",
            "Please contact the class teacher if there is a valid "
            "reason, or submit a leave request in the Smart "
            "Attendance System.",
        ])
    lines.extend(["", "- NCBA Smart Attendance System"])
    return "\n".join(lines)


def late_deadline(class_start_time,
                  late_after_minutes=LATE_AFTER_MINUTES):
    """Return the last 'HH:MM' time that still counts as Present."""
    start = time_to_minutes(class_start_time)
    return minutes_to_time(start + late_after_minutes)


if __name__ == "__main__":
    print("09:10 vs start 09:00 ->", get_status("09:10", "09:00"))
    print("09:20 vs start 09:00 ->", get_status("09:20", "09:00"))
    print("17:10 vs start 17:00 ->", get_status("17:10", "17:00"))
    print("17:30 vs start 17:00 ->", get_status("17:30", "17:00"))
    print("Late deadline for 09:00 ->", late_deadline("09:00"))
    summary = {"total": 11, "present": 7, "late": 1, "absent": 2, "leave": 1}
    percent = calculate_percentage(summary)
    print("7 present + 1 late out of 10 ->", percent, "%")
    print("Low attendance?", is_low_attendance(percent))
    print("Low attendance at 60%?", is_low_attendance(60.0))
