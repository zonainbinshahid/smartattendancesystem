"""
register.py - Student registration logic for NCBA Smart Attendance.

NCBA&E (Al Hamra University), Multan
Subject: Advance Programming | Language: Python

This file has NO Tkinter code - it only checks the data and saves
it. The windows and buttons are in main.py. Keeping it separate
makes the logic easy to test and easy to explain in class.
"""

import os

try:
    import cv2
except ImportError:
    # No OpenCV on this laptop yet. Registration still works;
    # only saving camera photos is skipped (returns None).
    # Install it with: pip install -r requirements.txt
    cv2 = None


def validate_student(name, roll_no, program, level=None,
                     department=None, semester=None, email=None,
                     phone=None):
    """Check one student's details. Returns a list of problems.

    An empty list means the data is OK.
    Roll number may be empty only for a student whose roll no.
    was not given (Armeen Abdullah) - the app shows it as TBD.
    Level must be BS, MPhil or PhD when given; semester must be
    1-8 when given; email must look like an email when given.
    """
    problems = []
    if not name or not name.strip():
        problems.append("Name is required.")
    if len(name.strip()) < 3:
        problems.append("Name is too short.")
    if roll_no and len(roll_no.strip()) < 3:
        problems.append("Roll number is too short.")
    if program and len(program.strip()) < 2:
        problems.append("Program name is too short.")
    if level and level.strip() not in ("BS", "MPhil", "PhD"):
        problems.append("Level must be BS, MPhil or PhD.")
    if department and len(department.strip()) < 2:
        problems.append("Department name is too short.")
    if semester not in (None, ""):
        try:
            number = int(semester)
            if number < 1 or number > 8:
                problems.append("Semester must be 1-8.")
        except (TypeError, ValueError):
            problems.append("Semester must be a number 1-8.")
    if email and ("@" not in email or "." not in email.split("@")[-1]):
        problems.append("Email does not look like an email.")
    return problems


def register_student(db, name, roll_no, program, photo_path=None,
                     level=None, department=None, semester=None,
                     email=None, phone=None):
    """Validate and save one student. Returns (student_id, problems).

    student_id is None when validation fails or the roll number
    already exists. db is the database module (database.py).
    """
    problems = validate_student(name, roll_no, program, level,
                                department, semester, email, phone)
    if problems:
        return None, problems
    student_id = db.add_student(name, roll_no, program, photo_path,
                                level=level, department=department,
                                semester=semester, email=email,
                                phone=phone)
    if student_id is None:
        return None, ["This roll number already exists."]
    return student_id, []


def save_face_photo(frame, photos_dir, student_id):
    """Save one camera frame as a face photo for training.

    Saves to photos/<student_id>/photo_1.jpg (then photo_2, ...).
    Returns the saved file path, or None if saving failed.
    The database student_id is the folder name, so a student whose
    roll number was not given can still be trained honestly.
    """
    if student_id in (None, "") or cv2 is None or frame is None:
        return None
    folder = os.path.join(photos_dir, str(student_id))
    os.makedirs(folder, exist_ok=True)
    number = len([f for f in os.listdir(folder)
                  if f.lower().endswith((".jpg", ".jpeg", ".png"))]) + 1
    path = os.path.join(folder, "photo_%d.jpg" % number)
    ok = cv2.imwrite(path, frame)
    return path if ok else None


def capture_face_photo(cap, face_engine):
    """Take one photo from the webcam, with a face in it.

    Returns (frame, face_box) or (None, None) when no face
    was found. The caller shows the frame in the GUI.
    """
    ok, frame = cap.read()
    if not ok or frame is None:
        return None, None
    grey, faces = face_engine.detect_faces_from_frame(frame)
    if not faces:
        return frame, None
    return frame, faces[0]


if __name__ == "__main__":
    print("Empty name ->", validate_student("", "MTN-1", "BS AI"))
    print("Good data ->",
          validate_student("Zonain bin Shahid", "MTN-25-16170",
                           "BS Artificial Intelligence"))
    print("No roll no. (Armeen) ->",
          validate_student("Armeen Abdullah", "", ""))
