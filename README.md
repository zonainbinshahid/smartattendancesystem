# NCBA Smart Attendance System with Face Recognition

NCBA&E (Al Hamra University), Multan
Subject: Advance Programming | Language: Python

Group members:
- Zonain bin Shahid — BS Artificial Intelligence, MTN-25-16170
- Naveen Zahra — BSCS, MTN-16220
- Armeen Abdullah — program and roll no. not given (shown as TBD)

## Run it in VS Code (laptop steps)

1. Download `NCBA-Smart-Attendance-System.zip` and extract it.
2. Open VS Code, then **File → Open Folder** and select the
   extracted `code` folder (the folder that contains `main.py`).
3. Open the VS Code terminal (**Terminal → New Terminal**) and
   install the libraries once:

   ```bash
   pip install -r requirements.txt
   ```

   (On some laptops the command is `py -m pip install -r
   requirements.txt`. You also need Python 3.10 or newer, with
   "Add Python to PATH" ticked during the Python install.)
4. Run the app:

   ```bash
   python main.py
   ```

   (Or open `main.py` in VS Code and press the ▶ Run button.)
5. First run creates `attendance.db` automatically and loads the
   real data: 13 Semester 4 students, 34 teachers, the full
   Fall-2026 timetable (242 rows, 175 classes). No setup needed.

**Demo logins** (shown in the app's University & Import tab,
password `1234` for both — demo only, change before real use):

- Teacher: `teacher@ncbae.edu.pk` / `1234`
- Admin: `admin@ncbae.edu.pk` / `1234`

**If OpenCV or a camera is missing:** the app still opens and
everything except the camera works — database, all 10 tabs,
register, reports, CSV import, and marking attendance with the
QR / Roll No box. Clicking **Start Camera** shows a clear
"Camera Step Skipped" message telling you to run
`pip install -r requirements.txt`. If OpenCV is installed but
the laptop has no webcam, you get a "Webcam not found" message
instead. The camera is only needed for face photo capture and
the face-scan demo step.

**Code samajhna hai?** Read `CODE_EXPLAINED.md` in this folder —
har file, database tables aur viva questions simple Roman Urdu
mein samjhaye gaye hain.

## What it does

A teacher opens the app, selects a class, clicks **Start Camera**
and allows camera access. Live capturing/preview then starts
automatically. If student faces have been trained, a recognised
enrolled student is marked Present/Late automatically with the
time. If faces are not trained yet, the app says so honestly and
the teacher uses capture-and-select or QR / roll number marking.

- Student registration with name, roll number, program, and a
  photo taken with the webcam.
- Face detection with OpenCV Haar cascade, real LBPH recognition
  after one clear front photo per student is saved in
  `photos/<student_id>/` and **Train Faces** is clicked. The
  Dashboard/Attendance status shows how many students are trained.
  No photos = no recognition claim; capture-and-select is used.
- Camera preview preserves the real aspect ratio (no wide/stretched
  face) and shows a gold face guide frame.
- Liveness/blink helpers are a simple demo check, not a security
  guarantee.
- Class select: subject, Morning / Evening shift, teacher,
  start time.
- Present if the student arrives within 15 minutes after the
  class start time, Late after that, Absent if never marked.
  Approved Leave shows as Leave and is excluded from the %
  denominator.
- **Analytics tab:** Tkinter Canvas charts for today
  Present/Late/Absent/Leave, class-wise attendance %, last-7-days
  trend, and below-75% students (NCBA green/purple/gold).
- **Leave Requests tab:** student/class/date/reason request,
  Teacher/Admin approve or reject.
- **Absence alerts:** after marking, a ready-to-send WhatsApp/email
  text lists absent/unmarked students; copy it or save `.txt`.
- **Audit Log tab (Admin):** who marked/changed attendance or
  reviewed leave, when, and old status -> new status.
- Reports and CSV export include Leave.

## How to install

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate  # Mac / Linux
pip install -r requirements.txt
```

`requirements.txt` installs `opencv-contrib-python<5` because
`cv2.face` (LBPH) ships only in the contrib build, not plain
`opencv-python`. The `<5` pin must stay: OpenCV 5 removed the
Haar cascade API (`cv2.CascadeClassifier`) this app uses. If
OpenCV is missing, the app still opens and tells you to use
capture-and-select / QR marking.

## How to run

```bash
python main.py
```

The file `attendance.db` is created automatically on first run.
It is not committed to GitHub.

## The University Database (one portable SQLite file)

The database is a single file, `attendance.db`, in the same folder
as the code. Copy the file and the whole database moves with it -
no server, no setup. It holds the whole university structure, not
just one class:

```
levels ──< programs ──< students
                │           │
departments ────┘           ├──< class_students >── classes
   │                        │                         │
   └──< teachers ──< classes                         ├──< attendance
                │                                     │
                └──< teacher_assignments              └──< timetable_entries
users (Admin / Teacher logins, salted SHA-256)
audit_log (who marked/changed attendance, old -> new status)
leave_requests (student leave + Teacher/Admin decision)
```

Tables and relations:

| Table | What it holds | Links to |
| --- | --- | --- |
| `levels` | BS, MPhil, PhD | — |
| `departments` | Computer Science, Business Administration | — |
| `programs` | Degree programs (BSCS, BSIT, BSAI, ... 20 from the CS timetable + BBA structure = 21) | level, department |
| `teachers` | The 34 real timetable teachers (name, email) | department |
| `students` | Name, roll no, program, level, department, semester, email, phone, face photo path | program, department, level |
| `classes` | Subject, shift, teacher, department, semester, start time, room | teacher, department, program |
| `class_students` | Which students belong to which class | class, student |
| `timetable_entries` | The full Fall-2026 timetable: 242 rows (program, semester, session, day, time, subject, teacher, room) | teacher |
| `teacher_assignments` | Which teacher may open which class (117 rows) | teacher |
| `attendance` | One row per student, per class, per day: Present / Late / Absent / Leave, time, method | student, class |
| `users` | Admin / Teacher logins (salted SHA-256, demo password 1234) | — |
| `audit_log` | Who marked/changed attendance or reviewed leave, when, old -> new status | student, class |
| `leave_requests` | Student, class, date, reason, Pending/Approved/Rejected, reviewer | student, class |

Foreign keys are switched ON, so the database itself enforces the
relations: a student belongs to one program + department +
semester, a class belongs to one subject + teacher + semester,
and an attendance row belongs to one student + one class + one
date (a student cannot be marked twice for the same class/day).

### What is real and what is empty (honest numbers)

Seeded from the real Fall-2026 timetable PDF (NCBA&E Multan, CS
Department) and the real class list:

- 34 teachers, 242 timetable rows, 175 classes, 117 teacher
  assignments, 20 timetable programs (all BS, Computer Science)
  plus BBA program structure under Business Administration
  (21 programs total).
- Dashboard par NCBA&E (Al Hamra University), Multan ka short
  university intro aur dono departments (Computer Science aur
  Business Administration / BBA, Semesters 1-8) saaf dikhte
  hain.
- 13 real Semester 4 students, enrolled in Advance Programming
  (Semester 4, 09:00, Ms. Somia Razzaq). Roll numbers exist only
  for Zonain bin Shahid (MTN-25-16170) and Naveen Zahra
  (MTN-16220) - the only two ever given. The other 11 have no
  roll number, no program and no email yet (shown as TBD).

Empty on purpose - no data exists for them, nothing is invented:

- MPhil and PhD: no programs, no students (0 each).
- Business Administration / BBA: Semesters 1-8 structure only,
  0 classes, 0 students, 0 teachers and 0 subjects. The
  timetable PDF is CS-only, so nothing BBA is invented; Admin
  adds real BBA classes in Classes & Timetable and imports
  real BBA student lists by CSV.
- Every other program and semester: classes and timetable rows
  exist, but no students - shown in the app as
  "no students yet - import via CSV".

### How the university adds its real student lists (CSV import)

1. Open the **University & Import** tab and click
   **Download Template CSV**. The file
   `students_template.csv` has the exact columns:
   `name, roll_no, program, level, department, semester, email,
   phone`.
2. Fill one row per student. `level` must be BS, MPhil or PhD;
   `semester` is 1-8; `roll_no` must be unique.
3. Click **Choose CSV File & Import**. Good rows are added, bad
   rows are skipped with a reason (missing name, duplicate roll
   number, wrong level, bad semester, bad email). The report says
   exactly what was added and what was skipped, so the file can
   be fixed and re-imported. Re-importing the same file adds
   nothing the second time.
4. A program or department named in the file that is not in the
   database yet is created from the file (the university's own
   list defines it). Nothing is ever deleted by an import.

You can also import from the command line:

```bash
python csv_import.py students.csv
python csv_import.py --template my_template.csv
```

### Moving to a server database later

The schema uses plain, standard SQL (INTEGER, TEXT, foreign
keys, UNIQUE) and the app talks to the database only through
`database.py`. To move to a server database (PostgreSQL or
MySQL) later, the university copies the same tables and changes
only the connection in `database.py` - the attendance logic,
the face engine and the screens do not change. The SQLite file
is the working database until then, and it is the file the
university receives at handover.

## How to demo in 2 minutes (class demo)

1. Open the app. Click **Dashboard** → **Load University Data
   (real timetable + class)**. The 13 real Semester 4 students,
   34 teachers and the full Fall-2026 timetable load into the
   database (the app seeds them automatically on first run).
2. Go to **Register Student**. Save the student (or type an
   existing student's roll no / exact name), click **Start
   Camera**, allow access, keep the face inside the gold guide
   frame, and click **Capture Photo** once (one clear front photo is enough; more photos help). Photos save in
   `photos/<student_id>/`.
3. Click **Train Faces** on the Dashboard. The status line shows
   how many students are trained.
4. Go to **Take Attendance**. Select the class, click **Start
   Camera** and allow access. Live capturing starts
   automatically; a recognised enrolled student is marked
   Present/Late with the time and their name is shown.
5. If faces are not trained yet, select the student and click
   **Capture & Mark Selected**, or use QR / Roll No. The app does
   not claim recognition without trained photos.
6. Click **Mark Remaining Students Absent**, then copy/save the
   absence alert for WhatsApp/email.
7. Show **Analytics** charts, a **Leave Request** approval, the
   **Audit Log** as Admin, and **Reports** attendance %.

## Files

| File | What it does |
| --- | --- |
| `main.py` | Tkinter windows, buttons, 10 tabs, camera preview |
| `database.py` | SQLite university database (13 tables, foreign keys) |
| `seed_data.py` | Real Fall-2026 timetable + 13 real students |
| `csv_import.py` | Bulk import of real student lists (BS/MPhil/PhD) |
| `students_template.csv` | Template for the CSV import |
| `test_database.py` | Database tests (run: `python test_database.py`) |
| `face_engine.py` | OpenCV face detection, LBPH, blink check |
| `attendance.py` | Present / Late / Absent / Leave rules, %, absence alert text |
| `register.py` | Checking student details, saving photos |
| `requirements.txt` | opencv-contrib-python<5, numpy, Pillow |
| `CODE_EXPLAINED.md` | Code explained in simple Roman Urdu + viva Q&A |
| `README.md` | This file |

## Honest limits

- Needs a webcam and good light. Dark rooms and blurry photos
  give bad results.
- The blink check is simple and can be fooled by a photo. It
  is a demo, not a security system.
- Face recognition needs one clear front photo per student in
  `photos/<student_id>/` and **Train Faces** before it works.
  Without photos it honestly falls back to capture-and-select.
- Absence alerts are ready-to-send text (copy/save); direct
  WhatsApp/SMS API sending is future scope.
- Python, web and APK data are not yet one central synced
  database; that is future scope.
- Sample data only. This is a student demo project. It is NOT
  connected to the university official system. The database holds
  the real timetable and the 13 real Semester 4 students; MPhil,
  PhD and all other programs have no student lists yet, and the
  app never invents them - the university loads its real lists
  with the CSV import.
- No passwords, API keys, or secrets are in this code. The two
  demo logins (admin@ncbae.edu.pk / teacher@ncbae.edu.pk,
  password 1234) are stored as salted SHA-256 hashes, and are
  for the class demo only - change them before real use.
