-- NCBA&E Smart Attendance System — Database Creation Script
-- Ye file database banane ka SQL code hai (13 tables).
-- Python code (database.py) yehi tables khud bana kar data seed kar deta hai,
-- is liye aam tor par is file ko alag se chalane ki zaroorat nahi.
-- Purani attendance.db par bhi init_db() audit_log aur leave_requests
-- tables safely add kar deta hai; purana data delete nahi hota.
-- Business Administration / BBA ke liye koi nayi table nahi hai:
-- BBA sirf programs table mein structure row hai (Semesters 1-8),
-- classes 0 hain jab tak Admin asal classes/lists add na kare.
-- Viva/presentation mein database design dikhane ke liye ye script hai.

CREATE TABLE attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students (id),
            class_id INTEGER NOT NULL REFERENCES classes (id),
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT NOT NULL,
            method TEXT NOT NULL,
            UNIQUE(student_id, class_id, date)
        );

CREATE TABLE audit_log (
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
        );

CREATE TABLE class_students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER NOT NULL REFERENCES classes (id),
            student_id INTEGER NOT NULL REFERENCES students (id),
            UNIQUE(class_id, student_id)
        );

CREATE TABLE classes (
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
        );

CREATE TABLE departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            code TEXT
        );

CREATE TABLE leave_requests (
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
        );

CREATE TABLE levels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        );

CREATE TABLE programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            level_id INTEGER REFERENCES levels (id),
            department_id INTEGER REFERENCES departments (id),
            duration_years INTEGER
        );

CREATE TABLE students (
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
        );

CREATE TABLE teacher_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER NOT NULL REFERENCES teachers (id),
            subject TEXT NOT NULL,
            department TEXT,
            semester INTEGER,
            UNIQUE(teacher_id, subject, department, semester)
        );

CREATE TABLE teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE,
            department_id INTEGER REFERENCES departments (id),
            phone TEXT
        );

CREATE TABLE timetable_entries (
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
        );

CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('Admin', 'Teacher')),
            active INTEGER NOT NULL DEFAULT 1
        );

CREATE UNIQUE INDEX idx_leave_active_once
        ON leave_requests (student_id, class_id, date)
        WHERE status IN ('Pending', 'Approved');

