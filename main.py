"""
main.py - NCBA Smart Attendance System with Face Recognition.

NCBA&E (Al Hamra University), Multan
Subject: Advance Programming | Language: Python

Run it with:
    python main.py

Group members:
    Zonain bin Shahid - BS Artificial Intelligence, MTN-25-16170
    Naveen Zahra      - BSCS, MTN-16220
    Armeen Abdullah   - program and roll no. not given (shown as TBD)

How the app is organised (easy to explain in class):
    main.py       - this file: windows, buttons, tabs (Tkinter only)
    database.py   - SQLite university database: levels, departments,
                    programs, teachers, students, classes, timetable,
                    attendance, users, audit log, leave requests
                    (13 tables, foreign keys ON)
    seed_data.py  - the real Fall-2026 timetable + 13 real students
    csv_import.py - bulk import of real student lists (BS/MPhil/PhD)
    face_engine.py - OpenCV face detection + LBPH recognition + blink
    attendance.py - Present / Late / Absent rules and %
    register.py   - checking student details and saving photos

The app has 10 tabs: Dashboard, Analytics, Register Student,
Take Attendance, Leave Requests, Classes & Timetable, Reports,
University & Import, Audit Log (Admin), Future / Settings.

Camera flow: click Start Camera and allow camera access; live
capturing/preview then starts automatically. If student photos in
photos/<student_id>/ have been trained with "Train Faces", a
recognised student is marked Present/Late automatically. With no
training data the app says so honestly and the teacher uses
capture-and-select or QR / roll number marking.
"""

import csv
import os
import shutil
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    import cv2
except ImportError:
    # Fresh laptop without OpenCV yet: the app must still open.
    # Only the camera step is skipped, with a clear message.
    # Install everything with: pip install -r requirements.txt
    cv2 = None

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None

import attendance as att
import csv_import
import database as db
import register as reg
from face_engine import FaceEngine, open_camera

# NCBA&E logo colours (from the university logo)
GREEN = "#006E40"
PURPLE = "#913591"
GOLD = "#D5A66A"
LIGHT_GREY = "#F2F2F2"
RED = "#C0392B"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PHOTOS_DIR = os.path.join(BASE_DIR, "photos")
# Old versions saved training photos in dataset/<roll_no>/.
# train_recognizer() copies any such photos into
# photos/<student_id>/ before training, so nothing is lost.
DATASET_DIR = os.path.join(BASE_DIR, "dataset")
MODEL_PATH = os.path.join(BASE_DIR, "trainer.yml")


class AttendanceApp(tk.Tk):
    """The main Tkinter window with one tab per job."""

    def __init__(self):
        super().__init__()
        self.title("NCBA Smart Attendance System - Face Recognition")
        self.geometry("1120x740")
        self.configure(bg="white")

        db.init_db()
        self.engine = FaceEngine(photos_dir=PHOTOS_DIR,
                                 model_path=MODEL_PATH,
                                 dataset_dir=DATASET_DIR)
        self.engine.load_model()

        # Camera state (shared by the Register and Attendance tabs)
        self.cap = None
        self.camera_on = False
        self.current_frame = None
        self.blink_frames = []
        self.last_saved_student_id = None
        self._last_recognition_check = 0.0
        self._last_unknown_status = 0.0
        self._auto_marked = set()  # (class_id, date, student_id)

        # Future-feature toggles (on/off switches, saved for this run)
        self.multi_teacher = tk.BooleanVar(value=True)
        self.qr_backup = tk.BooleanVar(value=True)
        self.auto_alert = tk.BooleanVar(value=True)
        self.timetable_link = tk.BooleanVar(value=False)
        self.mobile_notes = tk.BooleanVar(value=True)

        self._build_header()
        self._build_tabs()
        self.refresh_dashboard()

    # ------------------------------------------------------------ header

    def _build_header(self):
        header = tk.Frame(self, bg=GREEN, height=70)
        header.pack(fill="x")
        tk.Label(header, text="NCBA&E (Al Hamra University), Multan",
                 bg=GREEN, fg="white",
                 font=("Arial", 11, "bold")).pack(pady=(8, 0))
        tk.Label(header,
                 text="Smart Attendance System with Face Recognition",
                 bg=GREEN, fg="white",
                 font=("Arial", 14, "bold")).pack()
        tk.Label(header,
                 text="Advance Programming (Python)  |  "
                      "Zonain bin Shahid  |  Naveen Zahra  |  "
                      "Armeen Abdullah",
                 bg=GREEN, fg=GOLD, font=("Arial", 9)).pack(pady=(0, 8))
        actor_row = tk.Frame(header, bg=GREEN)
        actor_row.pack(pady=(0, 8))
        tk.Label(actor_row, text="Acting as (for audit log):",
                 bg=GREEN, fg="white", font=("Arial", 9, "bold")).pack(
                     side="left", padx=3)
        self.combo_actor = ttk.Combobox(
            actor_row, values=["Teacher", "Admin"], state="readonly",
            width=12)
        self.combo_actor.pack(side="left", padx=3)
        self.combo_actor.current(0)
        self.combo_actor.bind(
            "<<ComboboxSelected>>",
            lambda _event: self.refresh_audit_log()
            if hasattr(self, "list_audit") else None)

    def _build_tabs(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self.tab_dashboard = ttk.Frame(self.notebook)
        self.tab_analytics = ttk.Frame(self.notebook)
        self.tab_register = ttk.Frame(self.notebook)
        self.tab_attendance = ttk.Frame(self.notebook)
        self.tab_leave = ttk.Frame(self.notebook)
        self.tab_classes = ttk.Frame(self.notebook)
        self.tab_reports = ttk.Frame(self.notebook)
        self.tab_university = ttk.Frame(self.notebook)
        self.tab_audit = ttk.Frame(self.notebook)
        self.tab_future = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_dashboard, text="Dashboard")
        self.notebook.add(self.tab_analytics, text="Analytics")
        self.notebook.add(self.tab_register, text="Register Student")
        self.notebook.add(self.tab_attendance, text="Take Attendance")
        self.notebook.add(self.tab_leave, text="Leave Requests")
        self.notebook.add(self.tab_classes, text="Classes & Timetable")
        self.notebook.add(self.tab_reports, text="Reports")
        self.notebook.add(self.tab_university,
                          text="University & Import")
        self.notebook.add(self.tab_audit, text="Audit Log")
        self.notebook.add(self.tab_future, text="Future / Settings")

        self._build_dashboard_tab()
        self._build_analytics_tab()
        self._build_register_tab()
        self._build_attendance_tab()
        self._build_leave_tab()
        self._build_classes_tab()
        self._build_reports_tab()
        self._build_university_tab()
        self._build_audit_tab()
        self._build_future_tab()
        self.notebook.bind("<<NotebookTabChanged>>",
                           self._on_tab_changed)

    def _actor_role(self):
        role = self.combo_actor.get() if hasattr(
            self, "combo_actor") else "Teacher"
        return role if role in ("Admin", "Teacher") else "Teacher"

    def _actor_name(self):
        return self._actor_role()

    def _on_tab_changed(self, _event=None):
        current = self.notebook.select()
        if current == str(self.tab_analytics):
            self.refresh_analytics()
        elif current == str(self.tab_audit):
            self.refresh_audit_log()
        elif current == str(self.tab_leave):
            self.refresh_leave_requests()

    # ---------------------------------------------------------- dashboard

    def _build_dashboard_tab(self):
        frame = self.tab_dashboard
        tk.Label(frame, text="Dashboard", font=("Arial", 14, "bold"),
                 fg=PURPLE).pack(anchor="w", padx=10, pady=8)

        # University intro (verified/general wording only - no
        # invented history, ranking or numbers).
        intro = tk.Frame(frame, bg="white",
                         highlightbackground=GOLD,
                         highlightthickness=2)
        intro.pack(fill="x", padx=10, pady=(0, 8))
        tk.Frame(intro, bg=GREEN, width=8).pack(side="left",
                                                fill="y")
        intro_body = tk.Frame(intro, bg="white")
        intro_body.pack(side="left", fill="both", expand=True,
                        padx=10, pady=8)
        tk.Label(intro_body,
                 text="NCBA&E (Al Hamra University), Multan",
                 bg="white", fg=PURPLE,
                 font=("Arial", 13, "bold")).pack(anchor="w")
        tk.Label(
            intro_body,
            text="Welcome to the Smart Attendance System. "
                 "This system helps teachers mark class "
                 "attendance, keep student records, view "
                 "reports and follow the university timetable "
                 "in one place.",
            bg="white", wraplength=980, justify="left",
            font=("Arial", 11)).pack(anchor="w", pady=(3, 0))
        tk.Label(
            intro_body,
            text="Departments: Computer Science  |  "
                 "Business Administration (BBA, Semesters 1-8)",
            bg="white", fg=GREEN,
            font=("Arial", 11, "bold")).pack(anchor="w",
                                             pady=(5, 0))
        tk.Label(
            intro_body,
            text="Real timetable data loaded in this system is "
                 "from Computer Science. Business Administration "
                 "/ BBA classes are 0 for now and will appear "
                 "when Admin adds real classes and imports real "
                 "student lists.",
            bg="white", wraplength=980, justify="left",
            font=("Arial", 10)).pack(anchor="w", pady=(2, 0))

        self.lbl_stats = tk.Label(frame, text="", font=("Arial", 11),
                                  justify="left")
        self.lbl_stats.pack(anchor="w", padx=10)

        tk.Button(frame, text="Load University Data "
                  "(real timetable + class)",
                  bg=GREEN, fg="white",
                  command=self.seed_sample_data).pack(
                      anchor="w", padx=10, pady=5)
        tk.Button(frame, text="Train Faces",
                  bg=PURPLE, fg="white",
                  command=self.train_recognizer).pack(
                      anchor="w", padx=10, pady=5)
        self.lbl_train_status = tk.Label(
            frame, text="", wraplength=900, justify="left")
        self.lbl_train_status.pack(anchor="w", padx=10, pady=2)
        tk.Button(frame, text="Refresh Dashboard",
                  command=self.refresh_dashboard).pack(
                      anchor="w", padx=10, pady=5)

        tk.Label(frame, text="Low attendance warnings (below 75%):",
                 font=("Arial", 11, "bold"), fg=RED).pack(
                     anchor="w", padx=10, pady=(10, 0))
        self.list_warnings = tk.Listbox(frame, height=4)
        self.list_warnings.pack(fill="x", padx=10, pady=5)

    def seed_sample_data(self):
        added_students = db.seed_sample_students()
        added_classes = db.seed_sample_classes()
        db.seed_default_class_enrolment()
        messagebox.showinfo(
            "University Data",
            "Students added: %d\nClasses in database: %d\n\n"
            "The database holds the real Fall-2026 timetable "
            "(34 teachers, 242 timetable rows) and the 13 real "
            "Semester 4 students. Business Administration / BBA "
            "(Semesters 1-8) is structure only with 0 classes "
            "until Admin adds real classes and imports real "
            "lists. Other levels and programs are empty until "
            "the university imports its real lists - "
            "see the University & Import tab." % (added_students,
                                                  added_classes))
        self.refresh_dashboard()
        self.refresh_student_lists()

    def _face_status_text(self):
        status = self.engine.training_status()
        if not status["opencv_available"]:
            return ("Face training: OpenCV is not installed yet. "
                    "Run: pip install -r requirements.txt")
        if not status["recognition_available"]:
            return ("Face training: LBPH is not available. Install "
                    "opencv-contrib-python<5 (see requirements.txt).")
        if status["trained_students"]:
            return ("Face recognition READY: %d student(s) trained "
                    "from %d photo(s). Start the camera in Take "
                    "Attendance; recognised students are marked "
                    "automatically."
                    % (status["trained_students"],
                       status["total_photos"]))
        if status["students_with_photos"]:
            return ("Face photos found for %d student(s) (%d photo(s); "
                    "%d student(s) ready to train). Click Train Faces "
                    "to enable automatic recognition."
                    % (status["students_with_photos"],
                       status["total_photos"],
                       status["students_ready"]))
        return ("Face recognition is NOT trained yet: no student "
                "photos found in photos/<student_id>/. Add one clear "
                "front photo per student, then click Train Faces. Until "
                "then use capture-and-select or QR / roll number.")

    def refresh_face_status(self):
        text = self._face_status_text()
        if hasattr(self, "lbl_train_status"):
            self.lbl_train_status.config(text=text)
        if hasattr(self, "lbl_att_face_status"):
            self.lbl_att_face_status.config(text=text)

    def _migrate_legacy_dataset_photos(self):
        """Copy old dataset/<roll_no> photos to photos/<student_id>/."""
        copied = 0
        if not os.path.isdir(DATASET_DIR):
            return copied
        for roll_no in sorted(os.listdir(DATASET_DIR)):
            source = os.path.join(DATASET_DIR, roll_no)
            if not os.path.isdir(source):
                continue
            student = db.get_student_by_roll(roll_no)
            if student is None:
                continue
            target = os.path.join(PHOTOS_DIR, str(student["id"]))
            os.makedirs(target, exist_ok=True)
            existing = len([f for f in os.listdir(target)
                            if f.lower().endswith(
                                (".jpg", ".jpeg", ".png"))])
            for filename in sorted(os.listdir(source)):
                if not filename.lower().endswith(
                        (".jpg", ".jpeg", ".png")):
                    continue
                existing += 1
                shutil.copy2(
                    os.path.join(source, filename),
                    os.path.join(target, "photo_%d.jpg" % existing))
                copied += 1
        return copied

    def train_recognizer(self):
        if cv2 is None:
            messagebox.showwarning(
                "OpenCV Not Installed",
                "OpenCV is not installed on this laptop yet.\n"
                "Run: pip install -r requirements.txt\n"
                "The app still works - use capture-and-select or "
                "the QR / Roll No box to mark attendance.")
            return
        if not self.engine.recognition_available:
            messagebox.showwarning(
                "Recognition Not Available",
                "LBPH needs opencv-contrib-python<5.\n"
                "Run: pip install -r requirements.txt\n"
                "Face DETECTION still works without it.")
            return
        copied = self._migrate_legacy_dataset_photos()
        result = self.engine.train_faces()
        self.refresh_face_status()
        if result["students"] == 0:
            messagebox.showwarning(
                "Train Faces",
                "No usable training faces were found.\n\n"
                "Add one clear front-facing photo per student in:\n"
                "photos/<student_id>/\n\n"
                "Example: photos/1/photo_1.jpg\n"
                "Then click Train Faces again. Recognition is not "
                "claimed until real photos are trained.")
            return
        messagebox.showinfo(
            "Train Faces",
            "Training complete.\n"
            "Students trained: %d\nPhotos read: %d\n"
            "Faces used: %d%s\n\n"
            "Now open Take Attendance, select the class and click "
            "Start Camera. After camera access is allowed, live "
            "capturing starts automatically and a recognised "
            "student is marked Present/Late with the time."
            % (result["students"], result["photos"], result["faces"],
               ("\nOld dataset photos copied: %d" % copied)
               if copied else ""))

    def refresh_dashboard(self):
        students = db.get_students()
        stats = db.get_database_stats()
        by_level = db.get_student_count_by_level()
        today = att.get_today_date()
        today_count = 0
        for c in db.get_classes():
            today_count += len(db.get_attendance_for_date(c["id"], today))
        self.lbl_stats.config(
            text="Total students: %d  (BS: %d, MPhil: %d, PhD: %d)\n"
                 "Teachers: %d  |  Programs: %d  |  Classes: %d\n"
                 "Timetable entries: %d\n"
                 "Attendance marked today (%s): %d"
                 % (len(students), by_level.get("BS", 0),
                    by_level.get("MPhil", 0), by_level.get("PhD", 0),
                    stats["teachers"], stats["programs"],
                    stats["classes"], stats["timetable_entries"],
                    today, today_count))
        self.list_warnings.delete(0, tk.END)
        for s in students:
            summary = db.get_attendance_summary(s["id"])
            percent = att.calculate_percentage(summary)
            if summary["total"] > 0 and att.is_low_attendance(percent):
                self.list_warnings.insert(
                    tk.END, "%s (%s) - %.1f%% - LOW ATTENDANCE"
                    % (s["name"], s["roll_no"] or "TBD", percent))

        self.refresh_face_status()

    # ----------------------------------------------------------- register

    def _build_register_tab(self):
        frame = self.tab_register
        tk.Label(frame, text="Register a Student",
                 font=("Arial", 14, "bold"), fg=PURPLE).pack(
                     anchor="w", padx=10, pady=8)

        body = tk.Frame(frame)
        body.pack(fill="both", expand=True, padx=10)
        left = tk.Frame(body)
        left.pack(side="left", anchor="n")
        form = tk.Frame(left)
        form.pack(anchor="w")
        tk.Label(form, text="Full Name:").grid(row=0, column=0, sticky="w")
        self.entry_name = tk.Entry(form, width=40)
        self.entry_name.grid(row=0, column=1, pady=3)
        tk.Label(form, text="Roll No:").grid(row=1, column=0, sticky="w")
        self.entry_roll = tk.Entry(form, width=40)
        self.entry_roll.grid(row=1, column=1, pady=3)
        tk.Label(form, text="Program:").grid(row=2, column=0, sticky="w")
        self.entry_program = tk.Entry(form, width=40)
        self.entry_program.grid(row=2, column=1, pady=3)
        tk.Label(form, text="Level:").grid(row=3, column=0, sticky="w")
        self.combo_level = ttk.Combobox(
            form, values=["BS", "MPhil", "PhD"], state="readonly",
            width=38)
        self.combo_level.grid(row=3, column=1, pady=3)
        self.combo_level.current(0)
        tk.Label(form, text="Department:").grid(
            row=4, column=0, sticky="w")
        self.entry_department = tk.Entry(form, width=40)
        self.entry_department.grid(row=4, column=1, pady=3)
        self.entry_department.insert(0, "Computer Science")
        tk.Label(form, text="Semester (1-8):").grid(
            row=5, column=0, sticky="w")
        self.entry_semester = tk.Entry(form, width=40)
        self.entry_semester.grid(row=5, column=1, pady=3)
        tk.Label(form, text="Email:").grid(row=6, column=0, sticky="w")
        self.entry_email = tk.Entry(form, width=40)
        self.entry_email.grid(row=6, column=1, pady=3)
        tk.Label(form, text="Phone:").grid(row=7, column=0, sticky="w")
        self.entry_phone = tk.Entry(form, width=40)
        self.entry_phone.grid(row=7, column=1, pady=3)

        tk.Button(left, text="Save Student", bg=GREEN, fg="white",
                  command=self.save_student).pack(
                      anchor="w", pady=8)
        right = tk.Frame(body)
        right.pack(side="left", anchor="n", padx=(24, 0))
        tk.Label(right,
                 text="Face photos: first Save Student (or type an "
                      "existing student's roll no / exact name), click "
                      "'Start Camera', allow camera access, keep the "
                      "face inside the gold guide frame, then click "
                      "'Capture Photo' once (one clear front photo is "
                      "enough; more photos help). Photos save in "
                      "photos/<student_id>/. Then use Train Faces on "
                      "the Dashboard.",
                 wraplength=460, justify="left").pack(anchor="w")

        self.lbl_camera = tk.Label(right, bg="black", width=56, height=21)
        self.lbl_camera.pack(pady=5)
        btns = tk.Frame(right)
        btns.pack(anchor="w")
        tk.Button(btns, text="Start Camera",
                  command=self.start_camera).pack(side="left", padx=3)
        tk.Button(btns, text="Capture Photo",
                  command=self.capture_photo).pack(side="left", padx=3)
        tk.Button(btns, text="Stop Camera",
                  command=self.stop_camera).pack(side="left", padx=3)
        self.lbl_photo_status = tk.Label(right, text="",
                                         wraplength=460,
                                         justify="left")
        self.lbl_photo_status.pack(anchor="w", pady=5)

    def save_student(self):
        name = self.entry_name.get()
        roll = self.entry_roll.get()
        program = self.entry_program.get()
        level = self.combo_level.get()
        department = self.entry_department.get()
        semester = self.entry_semester.get().strip()
        email = self.entry_email.get()
        phone = self.entry_phone.get()
        student_id, problems = reg.register_student(
            db, name, roll, program, level=level,
            department=department,
            semester=semester if semester else None,
            email=email, phone=phone)
        if problems:
            messagebox.showerror("Cannot Save", "\n".join(problems))
            return
        self.last_saved_student_id = student_id
        messagebox.showinfo(
            "Saved",
            "Student saved. ID: %d\n\nNow capture one clear front face photo "
            "below. They will save in photos/%d/."
            % (student_id, student_id))
        # Keep name/roll/program on screen so Capture Photo knows
        # which student the photos belong to.
        self.entry_semester.delete(0, tk.END)
        self.entry_email.delete(0, tk.END)
        self.entry_phone.delete(0, tk.END)
        self.refresh_dashboard()
        self.refresh_student_lists()

    # ------------------------------------------------------------- camera

    def start_camera(self):
        if self.camera_on:
            return
        if cv2 is None or Image is None or ImageTk is None:
            messagebox.showwarning(
                "Camera Step Skipped",
                "OpenCV / Pillow is not installed on this laptop "
                "yet, so the camera step is skipped.\n\n"
                "Install it with:\n"
                "pip install -r requirements.txt\n\n"
                "Everything else works: use the QR / Roll No box "
                "to mark attendance.")
            return
        if not self.engine.available:
            messagebox.showwarning(
                "Camera Step Skipped",
                "The face-detection files could not load "
                "(OpenCV version problem?).\n\n"
                "Install the pinned version with:\n"
                "pip install -r requirements.txt\n\n"
                "Everything else works: use the QR / Roll No box "
                "to mark attendance.")
            return
        self.cap = open_camera(0)
        if self.cap is None:
            messagebox.showerror("Camera",
                                 "Webcam not found. Check the camera "
                                 "and try again, or mark attendance "
                                 "with the QR / Roll No box.")
            return
        self.camera_on = True
        # Camera access is granted at this point, so live capturing
        # starts automatically - no second click is needed.
        if hasattr(self, "lbl_att_status"):
            if self.engine.has_training_data:
                self.lbl_att_status.config(
                    text="Camera access granted - live capturing "
                         "started automatically. Face recognition is "
                         "active for %d trained student(s). A "
                         "recognised enrolled student will be marked "
                         "Present/Late automatically."
                         % self.engine.trained_student_count)
            else:
                self.lbl_att_status.config(
                    text="Camera access granted - live capturing "
                         "started automatically. Face recognition is "
                         "not trained yet (no trained student photos), "
                         "so select the student below and click "
                         "'Capture & Mark Selected', or use QR / "
                         "Roll No.")
        self.refresh_face_status()
        self._camera_loop()

    def _preview_photo(self, frame, max_width=420, max_height=315):
        """Convert a camera frame to a Tk photo WITHOUT stretching.

        The old preview forced every frame to 480x270 (16:9). A normal
        640x480 (4:3) webcam frame was stretched sideways, so faces
        looked wide. Here one scale factor is used for both width and
        height, preserving the camera's real aspect ratio.
        """
        height, width = frame.shape[:2]
        scale = min(max_width / float(width),
                    max_height / float(height))
        new_width = max(1, int(round(width * scale)))
        new_height = max(1, int(round(height * scale)))
        img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        resized = Image.fromarray(img).resize((new_width, new_height))
        return ImageTk.PhotoImage(resized)

    def _draw_face_guide(self, frame):
        """Draw a centred gold guide frame on the preview copy."""
        height, width = frame.shape[:2]
        guide_w = int(width * 0.42)
        guide_h = int(height * 0.68)
        x1 = (width - guide_w) // 2
        y1 = (height - guide_h) // 2
        x2, y2 = x1 + guide_w, y1 + guide_h
        # OpenCV colours are BGR: this is NCBA gold #D5A66A.
        cv2.ellipse(frame, (width // 2, height // 2),
                    (guide_w // 2, guide_h // 2), 0, 0, 360,
                    (106, 166, 213), 3)
        cv2.putText(frame, "Keep face inside frame",
                    (max(10, x1 - 35), max(25, y1 - 12)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65,
                    (106, 166, 213), 2, cv2.LINE_AA)
        return frame

    def _camera_loop(self):
        if not self.camera_on or self.cap is None or cv2 is None:
            return
        ok, frame = self.cap.read()
        if ok and frame is not None:
            self.current_frame = frame.copy()
            preview = frame.copy()
            grey, faces = self.engine.detect_faces_from_frame(preview)
            for (x, y, w, h) in faces:
                cv2.rectangle(preview, (x, y), (x + w, y + h),
                              (64, 110, 0), 2)  # NCBA green in BGR
            self._draw_face_guide(preview)
            photo = self._preview_photo(preview)
            for label in (getattr(self, "lbl_camera", None),
                          getattr(self, "lbl_att_camera", None)):
                if label is not None:
                    label.config(image=photo)
                    label.image = photo
            self._maybe_auto_recognize(frame)
        self.after(40, self._camera_loop)

    def _maybe_auto_recognize(self, frame):
        """Auto-mark a recognised student on the Attendance tab."""
        if not self.engine.has_training_data:
            return
        if self.notebook.select() != str(self.tab_attendance):
            return
        now = time.time()
        if now - self._last_recognition_check < 0.7:
            return
        self._last_recognition_check = now
        cls = self._selected_class()
        if cls is None:
            return
        student_id, confidence, _box = self.engine.recognize(frame)
        if student_id is None:
            if now - self._last_unknown_status > 4:
                self._last_unknown_status = now
                self.lbl_att_status.config(
                    text="Live capturing is on. Face not recognised "
                         "yet - keep one trained student's face "
                         "inside the gold guide frame in good light, "
                         "or use capture-and-select / QR below.")
            return
        student = db.get_student(student_id)
        if student is None:
            return
        enrolled_ids = {row["id"] for row in
                        db.get_students_for_class(cls["id"])}
        if student_id not in enrolled_ids:
            self.lbl_att_status.config(
                text="Recognised %s, but this student is not "
                     "enrolled in the selected class, so attendance "
                     "was not marked." % student["name"])
            return
        today = att.get_today_date()
        key = (cls["id"], today, student_id)
        existing = [row for row in db.get_attendance_for_date(
            cls["id"], today) if row["student_id"] == student_id]
        if existing and existing[0]["status"] in (
                "Present", "Late", "Leave"):
            if key not in self._auto_marked:
                self._auto_marked.add(key)
                self.lbl_att_status.config(
                    text="Recognised %s (%s) - already marked %s "
                         "today at %s."
                         % (student["name"],
                            student["roll_no"] or "Roll No TBD",
                            existing[0]["status"], existing[0]["time"]))
            return
        if key in self._auto_marked:
            return
        now_time = att.get_now_time()
        status = att.get_status(now_time, cls["start_time"])
        db.mark_attendance(student_id, cls["id"], today, now_time,
                           status, "Face",
                           actor_name=self._actor_name(),
                           actor_role=self._actor_role())
        self._auto_marked.add(key)
        self.lbl_att_status.config(
            text="Recognised %s (%s) - marked %s at %s "
                 "(face match confidence %.1f; lower is better)."
                 % (student["name"],
                    student["roll_no"] or "Roll No TBD",
                    status, now_time, confidence))
        self.refresh_dashboard()
        self.refresh_analytics()
        self.generate_absence_alert(show_message=False)

    def stop_camera(self):
        self.camera_on = False
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.current_frame = None
        for label in (getattr(self, "lbl_camera", None),
                      getattr(self, "lbl_att_camera", None)):
            if label is not None:
                label.config(image="")
                label.image = None

    def capture_photo(self):
        student = None
        if self.last_saved_student_id:
            student = db.get_student(self.last_saved_student_id)
        roll = self.entry_roll.get().strip()
        name = self.entry_name.get().strip()
        if student is None and roll:
            student = db.get_student_by_roll(roll)
        if student is None and name:
            student = db.get_student_by_name(name)
        if student is None:
            messagebox.showerror(
                "Save Student First",
                "Save the student first, or type an existing "
                "student's roll number / exact name. Photos are "
                "stored by student ID in photos/<student_id>/.")
            return
        if self.current_frame is None:
            messagebox.showerror(
                "Camera",
                "Start the camera and allow camera access first. "
                "Live capturing starts automatically after access "
                "is granted.")
            return
        path = reg.save_face_photo(self.current_frame, PHOTOS_DIR,
                                   student["id"])
        if path:
            db.update_student_photo(student["id"], path)
            count = self.engine.photo_counts().get(student["id"], 0)
            self.lbl_photo_status.config(
                text="Photo %d saved for %s: %s. One clear front photo is enough, "
                     "then click Train Faces on the Dashboard."
                     % (count, student["name"], path))
            self.refresh_face_status()
        else:
            messagebox.showerror("Photo", "Photo could not be saved.")

    # --------------------------------------------------------- attendance

    def _build_attendance_tab(self):
        frame = self.tab_attendance
        tk.Label(frame, text="Take Attendance",
                 font=("Arial", 14, "bold"), fg=PURPLE).pack(
                     anchor="w", padx=10, pady=8)

        tk.Label(frame, text="Select Class:").pack(anchor="w", padx=10)
        self.combo_class = ttk.Combobox(frame, width=80, state="readonly")
        self.combo_class.pack(anchor="w", padx=10, pady=3)
        self.combo_class.bind(
            "<<ComboboxSelected>>",
            lambda _event: (self.refresh_attendance_students(),
                            self.generate_absence_alert(
                                show_message=False)))
        self.refresh_class_list()

        self.lbl_att_face_status = tk.Label(
            frame, text=self._face_status_text(), wraplength=1000,
            justify="left", fg=GREEN)
        self.lbl_att_face_status.pack(anchor="w", padx=10, pady=4)
        tk.Label(
            frame,
            text="How attendance is marked: select the class, click "
                 "Start Camera and allow camera access. Live "
                 "capturing/preview starts automatically. Keep the "
                 "student's face inside the gold guide frame. If "
                 "faces are trained, recognition marks the enrolled "
                 "student Present/Late automatically with the time. "
                 "If faces are not trained yet, select the student "
                 "and use Capture & Mark Selected, or QR / Roll No.",
            wraplength=1000, justify="left").pack(
                anchor="w", padx=10, pady=4)

        body = tk.Frame(frame)
        body.pack(fill="both", expand=True, padx=10, pady=4)
        left = tk.Frame(body)
        left.pack(side="left", anchor="n")
        self.lbl_att_camera = tk.Label(left, bg="black", width=56,
                                       height=21)
        self.lbl_att_camera.pack()
        btns = tk.Frame(left)
        btns.pack(anchor="w", pady=5)
        tk.Button(btns, text="Start Camera", bg=GREEN, fg="white",
                  command=self.start_camera).pack(side="left", padx=3)
        tk.Button(btns, text="Recognise Now",
                  command=self.mark_attendance_by_face).pack(
                      side="left", padx=3)
        tk.Button(btns, text="Stop Camera",
                  command=self.stop_camera).pack(side="left", padx=3)
        tk.Button(btns, text="Train Faces", bg=PURPLE, fg="white",
                  command=self.train_recognizer).pack(
                      side="left", padx=3)
        self.lbl_att_status = tk.Label(
            left, text="Camera is off. Select the class, then click "
                       "Start Camera and allow camera access.",
            wraplength=430, justify="left")
        self.lbl_att_status.pack(anchor="w", pady=6)

        right = tk.Frame(body)
        right.pack(side="left", anchor="n", padx=(18, 0))
        tk.Label(right, text="Capture-and-select (honest fallback):",
                 font=("Arial", 11, "bold")).pack(anchor="w")
        tk.Label(right,
                 text="Use this when face recognition is not trained "
                      "yet. The camera photo is captured, but the "
                      "teacher confirms who the student is.",
                 wraplength=430, justify="left").pack(anchor="w")
        self.combo_att_student = ttk.Combobox(
            right, width=48, state="readonly")
        self.combo_att_student.pack(anchor="w", pady=4)
        tk.Button(right, text="Capture & Mark Selected",
                  bg=GREEN, fg="white",
                  command=self.capture_and_mark_selected).pack(
                      anchor="w", pady=3)

        tk.Label(right, text="QR Backup - type roll number and mark:",
                 font=("Arial", 11, "bold")).pack(
                     anchor="w", pady=(12, 0))
        qr = tk.Frame(right)
        qr.pack(anchor="w")
        self.entry_qr_roll = tk.Entry(qr, width=25)
        self.entry_qr_roll.pack(side="left", padx=3)
        tk.Button(qr, text="Mark by QR / Roll No",
                  command=self.mark_attendance_by_qr).pack(
                      side="left", padx=3)

        tk.Button(right, text="Mark Remaining Students Absent",
                  bg=GOLD, command=self.mark_remaining_absent).pack(
                      anchor="w", pady=(12, 4))

        tk.Label(right, text="Absence alert (WhatsApp / email ready):",
                 font=("Arial", 11, "bold")).pack(anchor="w")
        self.txt_absence_alert = tk.Text(right, width=58, height=11,
                                         wrap="word")
        self.txt_absence_alert.pack(anchor="w", pady=3)
        alert_btns = tk.Frame(right)
        alert_btns.pack(anchor="w")
        tk.Button(alert_btns, text="Generate Alert",
                  command=lambda: self.generate_absence_alert()).pack(
                      side="left", padx=3)
        tk.Button(alert_btns, text="Copy Alert",
                  command=self.copy_absence_alert).pack(
                      side="left", padx=3)
        tk.Button(alert_btns, text="Save Alert .txt",
                  command=self.save_absence_alert).pack(
                      side="left", padx=3)
        self.refresh_attendance_students()
        self.generate_absence_alert(show_message=False)

    def _selected_class(self):
        text = self.combo_class.get()
        if not text:
            return None
        class_id = int(text.split(" - ")[0].replace("ID ", ""))
        return db.get_class(class_id)

    def refresh_class_list(self):
        current = self.combo_class.get() if hasattr(
            self, "combo_class") else ""
        values = []
        for c in db.get_classes():
            values.append("ID %d - %s (%s) - %s - starts %s"
                          % (c["id"], c["subject"], c["shift"],
                             c["teacher"] or "Teacher TBD",
                             c["start_time"]))
        self.combo_class["values"] = values
        if current in values:
            self.combo_class.set(current)
        elif values:
            # Default to the Semester 4 demo class when it exists.
            default = db.get_default_class()
            chosen = 0
            if default:
                prefix = "ID %d - " % default["id"]
                for index, value in enumerate(values):
                    if value.startswith(prefix):
                        chosen = index
                        break
            self.combo_class.current(chosen)
        if hasattr(self, "combo_att_student"):
            self.refresh_attendance_students()

    def refresh_attendance_students(self):
        if not hasattr(self, "combo_att_student"):
            return
        cls = self._selected_class()
        values = []
        if cls is not None:
            for student in db.get_students_for_class(cls["id"]):
                values.append("ID %d - %s (%s)" % (
                    student["id"], student["name"],
                    student["roll_no"] or "Roll No TBD"))
        self.combo_att_student["values"] = values
        if values:
            self.combo_att_student.current(0)
        else:
            self.combo_att_student.set("")

    def _selected_attendance_student(self):
        text = self.combo_att_student.get()
        if not text:
            return None
        student_id = int(text.split(" - ")[0].replace("ID ", ""))
        return db.get_student(student_id)

    def refresh_student_lists(self):
        self.refresh_class_list()
        self.refresh_student_combo()
        self.refresh_class_listbox()
        self.refresh_university()
        self.refresh_leave_combos()
        self.refresh_leave_requests()
        self.refresh_analytics()
        self.refresh_audit_log()
        self.generate_absence_alert(show_message=False)

    def _mark_student(self, student, cls, method):
        now = att.get_now_time()
        status = att.get_status(now, cls["start_time"])
        db.mark_attendance(student["id"], cls["id"],
                           att.get_today_date(), now, status, method,
                           actor_name=self._actor_name(),
                           actor_role=self._actor_role())
        self.lbl_att_status.config(
            text="%s (%s) marked %s at %s by %s."
                 % (student["name"],
                    student["roll_no"] or "Roll No TBD",
                    status, now, method))
        self.refresh_dashboard()
        self.refresh_analytics()
        self.refresh_audit_log()
        self.generate_absence_alert(show_message=False)
        return status

    def mark_attendance_by_face(self):
        cls = self._selected_class()
        if cls is None:
            messagebox.showerror("Class", "Select a class first.")
            return
        if self.current_frame is None:
            messagebox.showerror(
                "Camera",
                "Start the camera and allow camera access first. "
                "Live capturing starts automatically after access "
                "is granted. If this laptop has no camera, use "
                "capture-and-select or QR / Roll No.")
            return
        if not self.engine.has_training_data:
            self.lbl_att_status.config(
                text="Face recognition is not trained yet, so the "
                     "camera cannot identify the student by face. "
                     "Add one clear front photo per student in "
                     "photos/<student_id>/, click Train Faces, or "
                     "use Capture & Mark Selected below.")
            return
        student_id, confidence, _box = self.engine.recognize(
            self.current_frame)
        if student_id is None:
            self.lbl_att_status.config(
                text="Face not recognised with good confidence. "
                     "Keep one trained student's face inside the "
                     "gold guide frame in good light, or use "
                     "capture-and-select / QR.")
            return
        student = db.get_student(student_id)
        enrolled_ids = {row["id"] for row in
                        db.get_students_for_class(cls["id"])}
        if student is None or student_id not in enrolled_ids:
            self.lbl_att_status.config(
                text="Recognised student is not enrolled in the "
                     "selected class, so attendance was not marked.")
            return
        status = self._mark_student(student, cls, "Face")
        self.lbl_att_status.config(
            text="Recognised %s (%s) - marked %s at %s "
                 "(face match confidence %.1f; lower is better)."
                 % (student["name"],
                    student["roll_no"] or "Roll No TBD", status,
                    att.get_now_time(), confidence))

    def capture_and_mark_selected(self):
        cls = self._selected_class()
        student = self._selected_attendance_student()
        if cls is None:
            messagebox.showerror("Class", "Select a class first.")
            return
        if student is None:
            messagebox.showerror(
                "Student",
                "No enrolled student is selected. This class may "
                "have no students yet.")
            return
        if self.current_frame is None:
            messagebox.showerror(
                "Camera",
                "Start the camera and allow camera access first, "
                "so the student's photo can be captured. Live "
                "capturing starts automatically after access.")
            return
        self._mark_student(student, cls, "Capture")
        self.lbl_att_status.config(
            text="Photo captured. Teacher-confirmed student %s (%s) "
                 "marked at %s. This is capture-and-select, not "
                 "automatic face recognition."
                 % (student["name"],
                    student["roll_no"] or "Roll No TBD",
                    att.get_now_time()))

    def _mark_one(self, roll_no, cls, method):
        student = db.get_student_by_roll(roll_no)
        if student is None:
            messagebox.showerror("Student",
                                 "No student with roll no: " + roll_no)
            return
        enrolled_ids = {row["id"] for row in
                        db.get_students_for_class(cls["id"])}
        if student["id"] not in enrolled_ids:
            messagebox.showerror(
                "Student",
                "%s is not enrolled in the selected class."
                % student["name"])
            return
        self._mark_student(student, cls, method)

    def mark_attendance_by_qr(self):
        cls = self._selected_class()
        if cls is None:
            messagebox.showerror("Class", "Select a class first.")
            return
        roll = self.entry_qr_roll.get().strip()
        if not roll:
            messagebox.showerror("Roll No",
                                 "Type a roll number first.")
            return
        self._mark_one(roll, cls, "QR")

    def mark_remaining_absent(self):
        cls = self._selected_class()
        if cls is None:
            messagebox.showerror("Class", "Select a class first.")
            return
        # Only students ENROLLED in this class are marked Absent.
        # Approved Leave already has a row, so it is not overwritten.
        students = db.get_students_for_class(cls["id"])
        if not students:
            messagebox.showinfo(
                "Absent",
                "No students are enrolled in this class yet.\n"
                "Enrol students first (University & Import tab), "
                "or import the class list by CSV.")
            return
        count = att.mark_absent_for_missing(
            db, cls["id"], att.get_today_date(),
            [s["id"] for s in students],
            actor_name=self._actor_name(),
            actor_role=self._actor_role())
        messagebox.showinfo(
            "Absent",
            "%d students marked Absent.\n\nThe absence alert below "
            "is ready to copy for WhatsApp / email." % count)
        self.refresh_dashboard()
        self.refresh_analytics()
        self.refresh_audit_log()
        self.generate_absence_alert(show_message=False)

    def generate_absence_alert(self, show_message=True):
        if not hasattr(self, "txt_absence_alert"):
            return ""
        cls = self._selected_class()
        if cls is None:
            text = "Select a class to generate the absence alert."
        else:
            today = att.get_today_date()
            absent = db.get_absent_or_unmarked_students(
                cls["id"], today)
            text = att.build_absence_alert(cls, today, absent)
        self.txt_absence_alert.delete("1.0", tk.END)
        self.txt_absence_alert.insert("1.0", text)
        if show_message:
            self.lbl_att_status.config(
                text="Absence alert generated. Copy it for WhatsApp "
                     "/ email, or save it as a .txt file.")
        return text

    def copy_absence_alert(self):
        text = self.txt_absence_alert.get("1.0", tk.END).strip()
        if not text:
            text = self.generate_absence_alert(show_message=False)
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
        messagebox.showinfo(
            "Absence Alert",
            "Alert copied. Paste it into WhatsApp or email.")

    def save_absence_alert(self):
        text = self.txt_absence_alert.get("1.0", tk.END).strip()
        if not text:
            text = self.generate_absence_alert(show_message=False)
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="absence-alert-%s.txt" % att.get_today_date())
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        messagebox.showinfo("Absence Alert",
                            "Alert saved to:\n" + path)

    # ----------------------------------------------------------- analytics

    def _build_analytics_tab(self):
        frame = self.tab_analytics
        tk.Label(frame, text="Analytics Dashboard",
                 font=("Arial", 14, "bold"), fg=PURPLE).pack(
                     anchor="w", padx=10, pady=(6, 2))
        tk.Label(
            frame,
            text="Today's Present / Late / Absent / Leave, class-wise "
                 "attendance %, the last 7 days trend, and students "
                 "below 75%. Approved Leave is excluded from the "
                 "percentage denominator.",
            wraplength=1000, justify="left").pack(anchor="w", padx=10)
        tk.Button(frame, text="Refresh Analytics", bg=GREEN,
                  fg="white", command=self.refresh_analytics).pack(
                      anchor="w", padx=10, pady=3)
        body = tk.Frame(frame)
        body.pack(fill="both", expand=True, padx=10, pady=2)
        self.canvas_analytics = tk.Canvas(
            body, width=760, height=480, bg="white",
            highlightthickness=1, highlightbackground=GOLD)
        self.canvas_analytics.pack(side="left", anchor="n")
        right = tk.Frame(body)
        right.pack(side="left", anchor="n", padx=(14, 0))
        tk.Label(right, text="Below 75% - needs attention:",
                 font=("Arial", 11, "bold"), fg=RED).pack(anchor="w")
        self.list_below_75 = tk.Listbox(right, width=42, height=24)
        self.list_below_75.pack(fill="y", expand=True)
        self.refresh_analytics()

    def _draw_bar(self, canvas, x, y, width, height, value,
                  maximum, colour, label):
        canvas.create_text(x, y + height / 2, text=label, anchor="w",
                           font=("Arial", 9))
        bar_x = x + 105
        bar_width = max(40, width - 165)
        canvas.create_rectangle(bar_x, y, bar_x + bar_width,
                                y + height, outline="#CCCCCC",
                                fill="#F7F7F7")
        filled = 0
        if maximum > 0:
            filled = int(bar_width * min(value, maximum) / maximum)
        if filled:
            canvas.create_rectangle(bar_x, y, bar_x + filled,
                                    y + height, outline=colour,
                                    fill=colour)
        canvas.create_text(bar_x + bar_width + 8, y + height / 2,
                           text=str(value), anchor="w",
                           font=("Arial", 9, "bold"))

    def refresh_analytics(self):
        if not hasattr(self, "canvas_analytics"):
            return
        data = db.get_analytics_summary(att.get_today_date())
        canvas = self.canvas_analytics
        canvas.delete("all")
        # NCBA colour strip.
        canvas.create_rectangle(0, 0, 254, 8, outline=GREEN, fill=GREEN)
        canvas.create_rectangle(254, 0, 507, 8, outline=PURPLE,
                                fill=PURPLE)
        canvas.create_rectangle(507, 0, 760, 8, outline=GOLD, fill=GOLD)

        today = data["today"]
        canvas.create_text(18, 30, anchor="w",
                           text="Today (%s) - %d marked, %.1f%% attended"
                                % (data["date"], today["total"],
                                   today["percentage"]),
                           font=("Arial", 13, "bold"), fill=GREEN)
        maximum = max(today["Present"], today["Late"],
                      today["Absent"], today["Leave"], 1)
        rows = [("Present", today["Present"], GREEN),
                ("Late", today["Late"], GOLD),
                ("Absent", today["Absent"], RED),
                ("Leave", today["Leave"], PURPLE)]
        y = 52
        for label, value, colour in rows:
            self._draw_bar(canvas, 18, y, 700, 18, value, maximum,
                           colour, label)
            y += 24
        if today["total"] == 0:
            canvas.create_text(
                18, y + 4, anchor="w",
                text="No attendance marked today yet. Mark a class in "
                     "Take Attendance and refresh.",
                font=("Arial", 9, "italic"), fill="#555555")
            y += 22

        y += 12
        canvas.create_text(18, y, anchor="w",
                           text="Class-wise attendance %",
                           font=("Arial", 13, "bold"), fill=PURPLE)
        y += 24
        if not data["classes"]:
            canvas.create_text(
                18, y, anchor="w",
                text="No class attendance data yet.",
                font=("Arial", 9, "italic"), fill="#555555")
            y += 22
        for item in data["classes"][:6]:
            label = "%s S%s" % (item["subject"][:24],
                                item["semester"] or "-")
            self._draw_bar(canvas, 18, y, 700, 18,
                           round(item["percentage"]), 100,
                           GREEN if item["percentage"] >= 75 else RED,
                           label)
            canvas.create_text(
                728, y + 9, anchor="w", text="%",
                font=("Arial", 9, "bold"))
            y += 24

        y += 12
        canvas.create_text(18, y, anchor="w",
                           text="Last 7 days trend (% attended)",
                           font=("Arial", 13, "bold"), fill=GREEN)
        y += 18
        chart_x, chart_y = 55, y
        chart_w, chart_h = 650, 68
        canvas.create_line(chart_x, chart_y, chart_x,
                           chart_y + chart_h, fill="#999999")
        canvas.create_line(chart_x, chart_y + chart_h,
                           chart_x + chart_w, chart_y + chart_h,
                           fill="#999999")
        # 75% warning line.
        y75 = chart_y + chart_h - int(chart_h * 0.75)
        canvas.create_line(chart_x, y75, chart_x + chart_w, y75,
                           fill=RED, dash=(4, 3))
        canvas.create_text(chart_x - 6, y75, anchor="e", text="75%",
                           font=("Arial", 8), fill=RED)
        points = []
        weekly = data["weekly"]
        for index, day in enumerate(weekly):
            x = chart_x + int(chart_w * index / max(1, len(weekly) - 1))
            yy = chart_y + chart_h - int(
                chart_h * day["percentage"] / 100.0)
            points.extend([x, yy])
            canvas.create_oval(x - 4, yy - 4, x + 4, yy + 4,
                               outline=PURPLE, fill=GOLD)
            canvas.create_text(x, chart_y + chart_h + 14,
                               text=day["day"], font=("Arial", 8))
            canvas.create_text(x, yy - 12,
                               text="%.0f%%" % day["percentage"],
                               font=("Arial", 8, "bold"), fill=PURPLE)
        if len(points) >= 4:
            canvas.create_line(*points, fill=PURPLE, width=2,
                               smooth=True)

        self.list_below_75.delete(0, tk.END)
        if not data["below_threshold"]:
            self.list_below_75.insert(
                tk.END, "No student is below 75% yet.")
            self.list_below_75.insert(
                tk.END, "(Students with no counted classes are")
            self.list_below_75.insert(
                tk.END, "not warned.)")
        for item in data["below_threshold"]:
            self.list_below_75.insert(
                tk.END, "%s (%s) - %.1f%%" % (
                    item["name"], item["roll_no"] or "Roll No TBD",
                    item["percentage"]))
            self.list_below_75.insert(
                tk.END, "    P %d | Late %d | A %d | Leave %d" % (
                    item["present"], item["late"], item["absent"],
                    item["leave"]))

    # --------------------------------------------------------------- leave

    def _build_leave_tab(self):
        frame = self.tab_leave
        tk.Label(frame, text="Leave Requests",
                 font=("Arial", 14, "bold"), fg=PURPLE).pack(
                     anchor="w", padx=10, pady=8)
        tk.Label(
            frame,
            text="Student leave request: choose the student and "
                 "class, enter the date and reason, then submit. "
                 "Teacher/Admin approves or rejects below. Approved "
                 "leave appears as Leave in attendance and reports, "
                 "not Absent.",
            wraplength=1000, justify="left").pack(anchor="w", padx=10)
        form = tk.Frame(frame)
        form.pack(anchor="w", padx=10, pady=6)
        tk.Label(form, text="Student:").grid(row=0, column=0, sticky="w")
        self.combo_leave_student = ttk.Combobox(
            form, width=55, state="readonly")
        self.combo_leave_student.grid(row=0, column=1, pady=3)
        tk.Label(form, text="Class:").grid(row=1, column=0, sticky="w")
        self.combo_leave_class = ttk.Combobox(
            form, width=55, state="readonly")
        self.combo_leave_class.grid(row=1, column=1, pady=3)
        tk.Label(form, text="Date (YYYY-MM-DD):").grid(
            row=2, column=0, sticky="w")
        self.entry_leave_date = tk.Entry(form, width=25)
        self.entry_leave_date.grid(row=2, column=1, sticky="w", pady=3)
        self.entry_leave_date.insert(0, att.get_today_date())
        tk.Label(form, text="Reason:").grid(row=3, column=0, sticky="w")
        self.entry_leave_reason = tk.Entry(form, width=55)
        self.entry_leave_reason.grid(row=3, column=1, pady=3)
        tk.Button(frame, text="Submit Leave Request", bg=GREEN,
                  fg="white", command=self.submit_leave_request).pack(
                      anchor="w", padx=10, pady=4)
        self.lbl_leave_status = tk.Label(frame, text="",
                                         wraplength=1000,
                                         justify="left")
        self.lbl_leave_status.pack(anchor="w", padx=10)
        tk.Label(frame, text="Requests (select one, then approve/reject):",
                 font=("Arial", 11, "bold")).pack(
                     anchor="w", padx=10, pady=(8, 0))
        self.list_leave = tk.Listbox(frame, height=10)
        self.list_leave.pack(fill="x", padx=10, pady=4)
        btns = tk.Frame(frame)
        btns.pack(anchor="w", padx=10)
        tk.Button(btns, text="Approve Selected", bg=GREEN, fg="white",
                  command=lambda: self.review_selected_leave(
                      "Approved")).pack(side="left", padx=3)
        tk.Button(btns, text="Reject Selected", bg=RED, fg="white",
                  command=lambda: self.review_selected_leave(
                      "Rejected")).pack(side="left", padx=3)
        tk.Button(btns, text="Refresh Requests",
                  command=self.refresh_leave_requests).pack(
                      side="left", padx=3)
        self.refresh_leave_combos()
        self.refresh_leave_requests()

    def refresh_leave_combos(self):
        if not hasattr(self, "combo_leave_student"):
            return
        student_values = [
            "ID %d - %s (%s)" % (s["id"], s["name"],
                                 s["roll_no"] or "Roll No TBD")
            for s in db.get_students()]
        self.combo_leave_student["values"] = student_values
        if student_values and not self.combo_leave_student.get():
            self.combo_leave_student.current(0)
        class_values = [
            "ID %d - %s (Semester %s) - starts %s" % (
                c["id"], c["subject"], c["semester"] or "-",
                c["start_time"])
            for c in db.get_classes()]
        self.combo_leave_class["values"] = class_values
        if class_values and not self.combo_leave_class.get():
            default = db.get_default_class()
            chosen = 0
            if default:
                prefix = "ID %d - " % default["id"]
                for index, value in enumerate(class_values):
                    if value.startswith(prefix):
                        chosen = index
                        break
            self.combo_leave_class.current(chosen)

    @staticmethod
    def _combo_id(combo):
        text = combo.get()
        if not text:
            return None
        return int(text.split(" - ")[0].replace("ID ", ""))

    def submit_leave_request(self):
        student_id = self._combo_id(self.combo_leave_student)
        class_id = self._combo_id(self.combo_leave_class)
        date = self.entry_leave_date.get().strip()
        reason = self.entry_leave_reason.get().strip()
        if student_id is None or class_id is None:
            messagebox.showerror("Leave", "Choose student and class.")
            return
        request_id = db.create_leave_request(
            student_id, class_id, date, reason)
        if request_id is None:
            messagebox.showerror(
                "Leave Request",
                "Request could not be created. Check the date "
                "(YYYY-MM-DD) and reason, make sure the student is "
                "enrolled in the class, and that no Pending/Approved "
                "request already exists for that date.")
            return
        self.entry_leave_reason.delete(0, tk.END)
        self.lbl_leave_status.config(
            text="Leave request #%d submitted as Pending. Teacher/"
                 "Admin can approve or reject it below."
                 % request_id)
        self.refresh_leave_requests()

    def refresh_leave_requests(self):
        if not hasattr(self, "list_leave"):
            return
        self._leave_rows = db.get_leave_requests()
        self.list_leave.delete(0, tk.END)
        if not self._leave_rows:
            self.list_leave.insert(tk.END, "No leave requests yet.")
            return
        for row in self._leave_rows:
            self.list_leave.insert(
                tk.END,
                "#%d [%s] %s (%s) - %s Semester %s - %s - %s" % (
                    row["id"], row["status"], row["student_name"],
                    row["roll_no"] or "Roll No TBD",
                    row["class_subject"], row["class_semester"] or "-",
                    row["date"], row["reason"]))

    def review_selected_leave(self, decision):
        selection = self.list_leave.curselection()
        if not selection or not getattr(self, "_leave_rows", None):
            messagebox.showerror("Leave", "Select a request first.")
            return
        row = self._leave_rows[selection[0]]
        ok = db.review_leave_request(
            row["id"], decision, reviewer_name=self._actor_name(),
            reviewer_role=self._actor_role())
        if not ok:
            messagebox.showerror("Leave", "Decision could not be saved.")
            return
        self.lbl_leave_status.config(
            text="Leave request #%d %s by %s. %s"
                 % (row["id"], decision, self._actor_role(),
                    "Attendance now shows Leave for that date."
                    if decision == "Approved" else
                    "Attendance was restored if it had been Leave."))
        self.refresh_leave_requests()
        self.refresh_dashboard()
        self.refresh_analytics()
        self.refresh_audit_log()
        self.generate_absence_alert(show_message=False)

    # --------------------------------------------------------------- audit

    def _build_audit_tab(self):
        frame = self.tab_audit
        tk.Label(frame, text="Audit Log (Admin)",
                 font=("Arial", 14, "bold"), fg=PURPLE).pack(
                     anchor="w", padx=10, pady=8)
        tk.Label(
            frame,
            text="Every attendance mark/change and leave decision is "
                 "recorded: who did it, when, and old status -> new "
                 "status. Switch 'Acting as' in the header to Admin "
                 "to view this log.",
            wraplength=1000, justify="left").pack(anchor="w", padx=10)
        tk.Button(frame, text="Refresh Audit Log",
                  command=self.refresh_audit_log).pack(
                      anchor="w", padx=10, pady=5)
        self.lbl_audit_status = tk.Label(frame, text="")
        self.lbl_audit_status.pack(anchor="w", padx=10)
        columns = ("time", "actor", "action", "student", "class",
                   "date", "change", "method")
        self.tree_audit = ttk.Treeview(frame, columns=columns,
                                       show="headings", height=18)
        headings = {
            "time": "When", "actor": "Who", "action": "Action",
            "student": "Student", "class": "Class", "date": "Date",
            "change": "Old -> New", "method": "Method"}
        widths = {"time": 145, "actor": 90, "action": 150,
                  "student": 180, "class": 190, "date": 90,
                  "change": 120, "method": 80}
        for column in columns:
            self.tree_audit.heading(column, text=headings[column])
            self.tree_audit.column(column, width=widths[column],
                                   anchor="w")
        self.tree_audit.pack(fill="both", expand=True, padx=10, pady=5)
        self.refresh_audit_log()

    def refresh_audit_log(self):
        if not hasattr(self, "tree_audit"):
            return
        for item in self.tree_audit.get_children():
            self.tree_audit.delete(item)
        if self._actor_role() != "Admin":
            self.lbl_audit_status.config(
                text="Admin view only. Switch 'Acting as' to Admin "
                     "in the header, then refresh.")
            return
        rows = db.get_audit_log(limit=200)
        self.lbl_audit_status.config(
            text="%d audit record(s), newest first." % len(rows))
        for row in rows:
            self.tree_audit.insert("", tk.END, values=(
                row["created_at"],
                "%s (%s)" % (row["actor_name"], row["actor_role"]),
                row["action"],
                "%s (%s)" % (row["student_name"] or "-",
                             row["roll_no"] or "Roll No TBD"),
                "%s S%s" % (row["class_subject"] or "-",
                            row["class_semester"] or "-"),
                row["attendance_date"] or "-",
                "%s -> %s" % (row["old_status"] or "None",
                               row["new_status"] or "None"),
                row["method"] or "-"))

    # ------------------------------------------------------------ classes

    def _build_classes_tab(self):
        frame = self.tab_classes
        tk.Label(frame, text="Classes & Timetable",
                 font=("Arial", 14, "bold"), fg=PURPLE).pack(
                     anchor="w", padx=10, pady=8)
        form = tk.Frame(frame)
        form.pack(anchor="w", padx=10)
        tk.Label(form, text="Subject:").grid(row=0, column=0, sticky="w")
        self.entry_subject = tk.Entry(form, width=35)
        self.entry_subject.grid(row=0, column=1, pady=3)
        tk.Label(form, text="Shift:").grid(row=1, column=0, sticky="w")
        self.combo_shift = ttk.Combobox(
            form, values=["Morning", "Evening"], state="readonly")
        self.combo_shift.grid(row=1, column=1, pady=3)
        self.combo_shift.current(0)
        tk.Label(form, text="Teacher:").grid(row=2, column=0, sticky="w")
        self.entry_teacher = tk.Entry(form, width=35)
        self.entry_teacher.grid(row=2, column=1, pady=3)
        tk.Label(form, text="Start Time (HH:MM):").grid(
            row=3, column=0, sticky="w")
        self.entry_start = tk.Entry(form, width=35)
        self.entry_start.grid(row=3, column=1, pady=3)
        self.entry_start.insert(0, "09:00")
        tk.Label(form, text="Department:").grid(
            row=4, column=0, sticky="w")
        self.combo_class_department = ttk.Combobox(
            form, values=["Computer Science",
                          "Business Administration"],
            state="readonly", width=33)
        self.combo_class_department.grid(row=4, column=1, pady=3)
        self.combo_class_department.current(0)
        tk.Label(form, text="Semester (1-8):").grid(
            row=5, column=0, sticky="w")
        self.combo_class_semester = ttk.Combobox(
            form, values=["", "1", "2", "3", "4", "5", "6",
                          "7", "8"],
            state="readonly", width=33)
        self.combo_class_semester.grid(row=5, column=1, pady=3)
        self.combo_class_semester.current(0)
        tk.Label(form, text="Program (optional, e.g. BBA):").grid(
            row=6, column=0, sticky="w")
        self.entry_class_program = tk.Entry(form, width=35)
        self.entry_class_program.grid(row=6, column=1, pady=3)
        self.lbl_department_summary = tk.Label(
            frame, text="", wraplength=980, justify="left",
            font=("Arial", 10, "bold"), fg=GREEN)
        self.lbl_department_summary.pack(anchor="w", padx=10,
                                         pady=(5, 0))
        tk.Button(frame, text="Add Class", bg=GREEN, fg="white",
                  command=self.save_class).pack(
                      anchor="w", padx=10, pady=8)
        tk.Label(frame,
                 text="Timetable link (future): this table is the class "
                      "timetable. Later it can link to the university "
                      "timetable so the class and start time are picked "
                      "automatically.",
                 wraplength=700, justify="left").pack(
                     anchor="w", padx=10)
        self.list_classes = tk.Listbox(frame, height=6)
        self.list_classes.pack(fill="x", padx=10, pady=8)
        self.refresh_class_listbox()

    def save_class(self):
        subject = self.entry_subject.get()
        shift = self.combo_shift.get()
        teacher = self.entry_teacher.get()
        start = self.entry_start.get().strip() or "09:00"
        department = self.combo_class_department.get()
        semester = self.combo_class_semester.get().strip()
        program = self.entry_class_program.get().strip()
        if not subject.strip():
            messagebox.showerror("Subject", "Type a subject first.")
            return
        db.add_class(subject, shift, teacher, start,
                     department=department or None,
                     semester=int(semester) if semester else None,
                     program=program or None)
        self.refresh_class_listbox()
        self.refresh_class_list()
        self.refresh_university()
        self.refresh_dashboard()

    def refresh_class_listbox(self):
        if hasattr(self, "lbl_department_summary"):
            parts = []
            for dept in db.get_department_structure():
                if dept["name"] == "Business Administration":
                    parts.append(
                        "Business Administration (BBA, "
                        "Semesters 1-8): %d classes"
                        % dept["class_count"])
                else:
                    parts.append(
                        "%s: %d classes, %d programs"
                        % (dept["name"], dept["class_count"],
                           dept["program_count"]))
            self.lbl_department_summary.config(
                text="Departments: " + "  |  ".join(parts)
                     + ". BBA classes appear here when Admin "
                       "adds real classes.")
        self.list_classes.delete(0, tk.END)
        for c in db.get_classes():
            self.list_classes.insert(
                tk.END, "%s - %s - Semester %s - %s shift - %s "
                        "- starts %s"
                % (c["subject"],
                   c["department"] or "Department TBD",
                   c["semester"] or "-", c["shift"],
                   c["teacher"] or "Teacher TBD", c["start_time"]))

    # ------------------------------------------------------------ reports

    def _build_reports_tab(self):
        frame = self.tab_reports
        tk.Label(frame, text="Reports",
                 font=("Arial", 14, "bold"), fg=PURPLE).pack(
                     anchor="w", padx=10, pady=8)
        tk.Label(frame, text="Select Student:").pack(anchor="w", padx=10)
        self.combo_student = ttk.Combobox(frame, width=60,
                                          state="readonly")
        self.combo_student.pack(anchor="w", padx=10, pady=3)
        self.refresh_student_combo()
        tk.Button(frame, text="Show Report",
                  command=self.show_report).pack(
                      anchor="w", padx=10, pady=5)
        self.lbl_report = tk.Label(frame, text="", justify="left",
                                   font=("Arial", 11))
        self.lbl_report.pack(anchor="w", padx=10, pady=5)
        tk.Button(frame, text="Export Attendance to CSV",
                  bg=GREEN, fg="white",
                  command=self.export_csv).pack(anchor="w", padx=10, pady=5)

    def refresh_student_combo(self):
        values = []
        for s in db.get_students():
            values.append("ID %d - %s (%s)"
                          % (s["id"], s["name"], s["roll_no"] or "TBD"))
        self.combo_student["values"] = values
        if values:
            self.combo_student.current(0)

    def show_report(self):
        text = self.combo_student.get()
        if not text:
            messagebox.showerror("Student", "Add a student first.")
            return
        student_id = int(text.split(" - ")[0].replace("ID ", ""))
        student = db.get_student(student_id)
        summary = db.get_attendance_summary(student_id)
        percent = att.calculate_percentage(summary)
        warning = ""
        if summary["total"] > 0 and att.is_low_attendance(percent):
            warning = "\nWARNING: Below 75% - low attendance!"
        self.lbl_report.config(
            text="%s (%s)\nTotal classes: %d\nPresent: %d\nLate: %d\n"
                 "Absent: %d\nLeave (approved): %d\n"
                 "Attendance: %.1f%%%s"
                 % (student["name"], student["roll_no"] or "TBD",
                    summary["total"], summary["present"],
                    summary["late"], summary["absent"],
                    summary.get("leave", 0), percent, warning))

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Name", "Roll No", "Total", "Present",
                             "Late", "Absent", "Leave",
                             "Attendance %"])
            for s in db.get_students():
                summary = db.get_attendance_summary(s["id"])
                percent = att.calculate_percentage(summary)
                writer.writerow([s["name"], s["roll_no"] or "TBD",
                                 summary["total"], summary["present"],
                                 summary["late"], summary["absent"],
                                 summary.get("leave", 0), percent])
        messagebox.showinfo("CSV", "Report saved to:\n" + path)

    # -------------------------------------------------------- university

    def _build_university_tab(self):
        # Scrollable tab: departments/programs/classes/teachers/
        # import/users do not all fit in one window height.
        outer = self.tab_university
        canvas = tk.Canvas(outer, highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical",
                                  command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        frame = tk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=frame,
                                         anchor="nw")
        self.university_canvas = canvas

        def _resize_university(event):
            canvas.itemconfigure(window_id, width=event.width)
            canvas.configure(scrollregion=canvas.bbox("all"))

        canvas.bind("<Configure>", _resize_university)
        frame.bind(
            "<Configure>",
            lambda _event: canvas.configure(
                scrollregion=canvas.bbox("all")))
        tk.Label(frame, text="University Database & CSV Import",
                 font=("Arial", 14, "bold"), fg=PURPLE).pack(
                     anchor="w", padx=10, pady=8)
        tk.Label(frame,
                 text="One portable SQLite file (attendance.db). It holds "
                      "the whole university structure - levels, "
                      "departments, programs, teachers, classes, "
                      "timetable and attendance. Real data only: the "
                      "Fall-2026 Computer Science timetable and the "
                      "13 Semester 4 students. Business "
                      "Administration / BBA (Semesters 1-8) is "
                      "structure only with 0 classes until Admin "
                      "adds real classes and imports real student "
                      "lists by CSV. Everything else is empty until "
                      "the university imports its real lists by CSV.",
                 wraplength=980, justify="left").pack(
                     anchor="w", padx=10)
        self.lbl_db_stats = tk.Label(frame, text="", font=("Arial", 11),
                                     justify="left")
        self.lbl_db_stats.pack(anchor="w", padx=10, pady=5)

        # Departments browse (Computer Science + Business / BBA)
        tk.Label(frame, text="Departments & Programs:",
                 font=("Arial", 11, "bold"), fg=GREEN).pack(
                     anchor="w", padx=10)
        self.list_departments = tk.Listbox(frame, height=2)
        self.list_departments.pack(fill="x", padx=10, pady=5)

        # Levels + department browse
        tk.Label(frame,
                 text="Programs - pick level and department:",
                 font=("Arial", 11, "bold")).pack(anchor="w", padx=10)
        level_row = tk.Frame(frame)
        level_row.pack(anchor="w", padx=10)
        self.combo_uni_level = ttk.Combobox(
            level_row, values=["BS", "MPhil", "PhD"], state="readonly",
            width=12)
        self.combo_uni_level.pack(side="left", padx=3)
        self.combo_uni_level.current(0)
        self.combo_uni_program_dept = ttk.Combobox(
            level_row,
            values=["All Departments", "Computer Science",
                    "Business Administration"],
            state="readonly", width=25)
        self.combo_uni_program_dept.pack(side="left", padx=3)
        self.combo_uni_program_dept.current(0)
        self.combo_uni_program_dept.bind(
            "<<ComboboxSelected>>",
            lambda _event: self.refresh_programs_list())
        tk.Button(level_row, text="Show Programs",
                  command=self.refresh_programs_list).pack(
                      side="left", padx=3)
        self.list_programs = tk.Listbox(frame, height=4)
        self.list_programs.pack(fill="x", padx=10, pady=5)

        # Department + semester browse
        tk.Label(frame,
                 text="Classes by department and semester:",
                 font=("Arial", 11, "bold")).pack(anchor="w", padx=10)
        browse_row = tk.Frame(frame)
        browse_row.pack(anchor="w", padx=10)
        self.combo_uni_dept = ttk.Combobox(
            browse_row, values=["Computer Science",
                                "Business Administration"],
            state="readonly", width=25)
        self.combo_uni_dept.pack(side="left", padx=3)
        self.combo_uni_dept.current(0)
        self.combo_uni_sem = ttk.Combobox(
            browse_row, values=["1", "2", "3", "4", "5", "6", "7", "8"],
            state="readonly", width=5)
        self.combo_uni_sem.pack(side="left", padx=3)
        self.combo_uni_sem.current(3)
        self.combo_uni_dept.bind(
            "<<ComboboxSelected>>",
            lambda _event: self.refresh_uni_classes())
        self.combo_uni_sem.bind(
            "<<ComboboxSelected>>",
            lambda _event: self.refresh_uni_classes())
        tk.Button(browse_row, text="Show Classes",
                  command=self.refresh_uni_classes).pack(
                      side="left", padx=3)
        self.list_uni_classes = tk.Listbox(frame, height=4)
        self.list_uni_classes.pack(fill="x", padx=10, pady=5)

        # Teachers
        tk.Label(frame, text="Teachers (Fall-2026 timetable):",
                 font=("Arial", 11, "bold")).pack(anchor="w", padx=10)
        self.list_teachers = tk.Listbox(frame, height=3)
        self.list_teachers.pack(fill="x", padx=10, pady=5)

        # CSV import
        tk.Label(frame, text="Import real student lists (CSV):",
                 font=("Arial", 11, "bold")).pack(anchor="w", padx=10)
        tk.Label(frame,
                 text="Columns: name, roll_no, program, level, "
                      "department, semester, email, phone. "
                      "Bad rows are skipped with a reason - nothing "
                      "is invented and nothing is overwritten.",
                 wraplength=820, justify="left").pack(
                     anchor="w", padx=10)
        import_row = tk.Frame(frame)
        import_row.pack(anchor="w", padx=10, pady=5)
        tk.Button(import_row, text="Download Template CSV",
                  command=self.download_csv_template).pack(
                      side="left", padx=3)
        tk.Button(import_row, text="Choose CSV File & Import",
                  bg=GREEN, fg="white",
                  command=self.import_csv_file).pack(side="left", padx=3)
        self.lbl_import = tk.Label(frame, text="", wraplength=820,
                                   justify="left")
        self.lbl_import.pack(anchor="w", padx=10, pady=5)

        # Users & roles
        tk.Label(frame, text="Logins (demo only, password 1234):",
                 font=("Arial", 11, "bold")).pack(anchor="w", padx=10)
        self.list_users = tk.Listbox(frame, height=2)
        self.list_users.pack(fill="x", padx=10, pady=5)
        self.refresh_university()

    def refresh_university(self):
        stats = db.get_database_stats()
        by_level = db.get_student_count_by_level()
        self.lbl_db_stats.config(
            text="Database file: attendance.db (SQLite, portable)\n"
                 "Students: %d  (BS: %d, MPhil: %d, PhD: %d)  |  "
                 "Teachers: %d  |  Programs: %d  |  Classes: %d  |  "
                 "Timetable rows: %d"
                 % (stats["students"], by_level.get("BS", 0),
                    by_level.get("MPhil", 0), by_level.get("PhD", 0),
                    stats["teachers"], stats["programs"],
                    stats["classes"], stats["timetable_entries"]))
        if hasattr(self, "list_departments"):
            self.list_departments.delete(0, tk.END)
            for dept in db.get_department_structure():
                semester_text = ", ".join(
                    "S%d:%d" % (semester, count)
                    for semester, count in sorted(
                        dept["semester_class_counts"].items()))
                if dept["name"] == "Business Administration":
                    self.list_departments.insert(
                        tk.END,
                        "Business Administration (BA) - Program: "
                        "BBA - Semesters 1-8 structure - "
                        "Classes: %d (%s) - Students: %d - "
                        "Admin can add real BBA classes and "
                        "import real student lists by CSV."
                        % (dept["class_count"], semester_text,
                           dept["student_count"]))
                else:
                    self.list_departments.insert(
                        tk.END,
                        "%s (%s) - Programs: %d - "
                        "Classes: %d (%s) - Students: %d"
                        % (dept["name"], dept["code"] or "-",
                           dept["program_count"],
                           dept["class_count"], semester_text,
                           dept["student_count"]))
        self.refresh_programs_list()
        self.refresh_uni_classes()
        self.list_teachers.delete(0, tk.END)
        for t in db.get_teachers():
            self.list_teachers.insert(
                tk.END, "%s (%s) - %d classes"
                % (t["name"], t["email"] or "no email",
                   t["class_count"]))
        self.list_users.delete(0, tk.END)
        for u in db.get_users():
            self.list_users.insert(
                tk.END, "%s - %s - %s%s"
                % (u["name"], u["email"], u["role"],
                   "" if u["active"] else " (disabled)"))

    def refresh_programs_list(self):
        level = self.combo_uni_level.get()
        levels = db.get_levels()
        level_id = None
        for row in levels:
            if row["name"] == level:
                level_id = row["id"]
        department_id = None
        if hasattr(self, "combo_uni_program_dept"):
            chosen_dept = self.combo_uni_program_dept.get()
            if chosen_dept != "All Departments":
                for row in db.get_departments():
                    if row["name"] == chosen_dept:
                        department_id = row["id"]
        self.list_programs.delete(0, tk.END)
        programs = db.get_programs(level_id=level_id,
                                   department_id=department_id)
        if not programs:
            self.list_programs.insert(
                tk.END, "No programs yet for %s - import the real "
                        "list by CSV." % level)
            return
        for p in programs:
            if p["name"] == "BBA":
                note = (" - Semesters 1-8 structure - "
                        "Department classes: %d - no BBA "
                        "students yet; Admin can add real "
                        "classes and import real lists by CSV"
                        % p.get("department_class_count", 0))
            elif p["student_count"]:
                note = ""
            else:
                note = " (no students yet - import via CSV)"
            self.list_programs.insert(
                tk.END, "%s (%s, %s) - %d students%s"
                % (p["name"], p["department"] or "Department TBD",
                   p["level"] or level, p["student_count"], note))

    def refresh_uni_classes(self):
        dept = self.combo_uni_dept.get()
        try:
            semester = int(self.combo_uni_sem.get())
        except ValueError:
            semester = 4
        departments = db.get_departments()
        dept_id = None
        for row in departments:
            if row["name"] == dept:
                dept_id = row["id"]
        self.list_uni_classes.delete(0, tk.END)
        classes = db.get_classes(department_id=dept_id,
                                 semester=semester)
        if not classes:
            if dept == "Business Administration":
                message = (
                    "No classes for Business Administration / "
                    "BBA Semester %d yet. BBA Semesters 1-8 "
                    "structure is ready; Admin can add a real "
                    "class in Classes & Timetable and import "
                    "real student lists by CSV. No BBA class, "
                    "student, teacher or subject is invented."
                    % semester)
            else:
                message = (
                    "No classes for %s Semester %d yet. Admin "
                    "can add a real class or import real "
                    "student lists by CSV." % (dept, semester))
            self.list_uni_classes.insert(tk.END, message)
            return
        for c in classes:
            enrolled = len(db.get_students_for_class(c["id"]))
            self.list_uni_classes.insert(
                tk.END, "%s - %s - starts %s - %d student%s"
                % (c["subject"], c["teacher"] or "Teacher TBD",
                   c["start_time"], enrolled,
                   "" if enrolled == 1 else "s"))

    def download_csv_template(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
            initialfile="students_template.csv")
        if not path:
            return
        csv_import.write_template_csv(path)
        messagebox.showinfo("Template",
                            "Template saved to:\n" + path)

    def import_csv_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        report = csv_import.import_students_csv(path)
        lines = ["Rows read: %d  |  Added: %d  |  Skipped: %d"
                 % (report["total"], report["added"],
                    report["skipped"])]
        if report["new_programs"]:
            lines.append("New programs created: "
                         + ", ".join(report["new_programs"]))
        for row_number, reason in report["errors"][:10]:
            lines.append("Row %d: %s" % (row_number, reason))
        if len(report["errors"]) > 10:
            lines.append("... and %d more skipped rows"
                         % (len(report["errors"]) - 10))
        self.lbl_import.config(text="\n".join(lines))
        self.refresh_dashboard()
        self.refresh_university()
        self.refresh_student_lists()

    # ------------------------------------------------------- future tab

    def _build_future_tab(self):
        frame = self.tab_future
        tk.Label(frame, text="Future Scope / Settings",
                 font=("Arial", 14, "bold"), fg=PURPLE).pack(
                     anchor="w", padx=10, pady=8)
        tk.Label(frame,
                 text="These features are built in as toggles now, and "
                      "can be expanded later without changing the "
                      "main attendance flow.",
                 wraplength=700, justify="left").pack(anchor="w", padx=10)
        checks = [
            ("Multi-teacher: every teacher sees only their own classes",
             self.multi_teacher),
            ("QR backup attendance (works when face is not recognised)",
             self.qr_backup),
            ("Absence alerts + below-75% warnings (Analytics tab)",
             self.auto_alert),
            ("Timetable link: pick class and start time automatically",
             self.timetable_link),
            ("Mobile-friendly: same screens work on a phone browser "
             "in the web demo version", self.mobile_notes),
        ]
        for text, var in checks:
            tk.Checkbutton(frame, text=text, variable=var).pack(
                anchor="w", padx=10, pady=3)
        tk.Label(frame,
                 text="Now built in: analytics charts, absence alerts, "
                      "leave requests, audit log and LBPH face "
                      "recognition after Train Faces. Future ideas: "
                      "one central server database for Python/web/APK, "
                      "door camera, university portal link, and direct "
                      "SMS/WhatsApp API sending.",
                 wraplength=700, justify="left").pack(
                     anchor="w", padx=10, pady=10)

    # -------------------------------------------------------------- close

    def destroy(self):
        self.stop_camera()
        super().destroy()


if __name__ == "__main__":
    app = AttendanceApp()
    app.mainloop()
