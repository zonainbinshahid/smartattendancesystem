# Code Explained — NCBA Smart Attendance System

Ye file Friday ki presentation aur viva ke liye hai. Poora code
simple Roman Urdu mein samjhaya gaya hai, technical words English
mein rakhe hain taake viva mein wohi words bol sako jo code mein
likhe hain.

**Project ek line mein:** Ye ek Python desktop app hai jo teacher
ko class ki attendance face se (camera) ya roll number se mark
karne deti hai, aur poori university ka data ek hi SQLite
database file (`attendance.db`) mein rakhti hai — levels,
departments, programs, teachers, students, classes, timetable
aur attendance.

**Group:** Zonain bin Shahid (BS AI, MTN-25-16170), Naveen Zahra
(BSCS, MTN-16220), Armeen Abdullah (program/roll no. nahi diya
gaya, is liye app mein TBD dikhta hai — hum ne kuch invent nahi
kiya).

---

## 1. App run kaise hoti hai (laptop par)

1. ZIP download karo, extract karo.
2. VS Code mein `code` folder kholo (jis folder mein `main.py` hai).
3. Terminal mein ek dafa: `pip install -r requirements.txt`
4. Phir: `python main.py`
5. Pehli dafa run par `attendance.db` khud ban jati hai aur real
   data khud load ho jata hai (seeding). Kuch setup nahi karna.

Demo logins (password dono ka `1234`, sirf demo ke liye):
Teacher `teacher@ncbae.edu.pk`, Admin `admin@ncbae.edu.pk`.

Agar laptop par OpenCV install na ho ya camera na ho, app phir
bhi khulti hai. Sirf camera wala step skip ho jata hai aur saaf
message aata hai ke `pip install -r requirements.txt` chalao.
Attendance phir QR / Roll No box se mark ho jati hai.

---

## 2. Har file kya karti hai

### `main.py` — app ki window aur buttons (GUI)

- Ye **Tkinter** se bani hui main window hai. Tkinter Python ki
  apni GUI library hai, alag se install nahi karni padti.
- Is mein **10 tabs** hain: Dashboard, Analytics, Register
  Student, Take Attendance, Leave Requests, Classes & Timetable,
  Reports, University & Import, Audit Log, Future / Settings.
- App khulte hi ye `db.init_db()` chalata hai — matlab database
  banti hai aur real data seed ho jata hai. Dashboard ke top
  par NCBA&E (Al Hamra University), Multan ka short intro hai
  (sirf general/verified baatein, koi invented history ya
  ranking nahi) aur dono departments saaf likhe hain:
  Computer Science aur Business Administration (BBA,
  Semesters 1-8). Us ke neeche total students, teachers,
  programs, classes aur timetable entries ki tadaad dikhti
  hai.
- Camera ka live preview bhi yahin chalta hai: **Start Camera**
  par access allow karte hi live capturing khud start ho jati hai.
  Preview asal aspect ratio mein dikhta hai — pehle frame ko
  480x270 par zabardasti stretch karne se chehra wide lagta tha,
  ab width/height ek hi scale se chhoti hoti hai aur gold guide
  frame ke andar chehra rakhna hota hai.
- Header mein **Acting as: Teacher/Admin** selector hai taake
  audit log mein likha jaye kis ne attendance mark/change ki.
  Audit Log sirf Admin view mein dikhta hai.
- Note: `main.py` mein sirf screen ka kaam hai. Asal logic
  (database, attendance rules, face check) doosri files mein hai.
  Is ko **separation of concerns** kehte hain — har file ka ek
  hi kaam, taake code samajhna aur test karna asaan ho.

### `database.py` — poora database (sab se important file)

- Ye **SQLite** database hai. SQLite ek halki si database hai jo
  ek hi file (`attendance.db`) mein rehti hai — koi server nahi,
  koi setup nahi. File copy karo, poora database saath chala
  jata hai. Isi liye ye university ko handover karne ke liye
  asaan hai.
- `init_db()` tables banata hai (agar pehle se hain to kuch nahi
  badalta), phir reference data seed karta hai. Ye **idempotent**
  hai — matlab jitni dafa bhi chalao, data duplicate nahi hota.
- Har connection par `PRAGMA foreign_keys = ON` hai, matlab
  database khud relations ki hifazat karta hai (ghalat link wala
  data save hi nahi hoga).
- Passwords plain text mein save nahi hote. **Salted SHA-256
  hashing** use hoti hai: har user ka ek random salt banta hai,
  phir `sha256(salt + password)` save hota hai. Login par wohi
  hisaab dobara karke match kiya jata hai.
- Agar purani version ki database file mil jaye (sirf students /
  classes / attendance wali), to ye usay **migrate** kar deta
  hai — naye columns add ho jate hain, purana data delete nahi
  hota.

### `seed_data.py` — asal (real) data

- Is mein Fall-2026 timetable PDF se nikala gaya **real data**
  hai: 242 timetable rows, 34 teachers, classes, teacher
  assignments aur hamari Semester 4 class ke 13 real students.
- Roll numbers sirf do ke hain (Zonain MTN-25-16170, Naveen
  MTN-16220) kyunke sirf yehi diye gaye thay. Baaki 11 ke roll
  number khaali hain — hum ne invent nahi kiye.
- MPhil aur PhD ke students is file mein **nahi** hain, kyunke
  un ki asal lists hamare paas nahi hain. Wo khaali start hote
  hain aur university CSV import se apni asal lists daalegi.

### `attendance.py` — attendance ke rules

- Sirf logic hai, koi window nahi. Is liye isay test karna
  sab se asaan hai.
- Rules neeche section 4 mein detail se diye hain.

### `face_engine.py` — camera, face detection, recognition

- **Face detection:** OpenCV ka **Haar cascade** model face
  dhoondta hai aur us ke gird box banata hai.
- **Face recognition:** **LBPH** algorithm pehchanta hai ke ye
  face kis student ka hai. LBPH sirf `opencv-contrib-python`
  mein hota hai, is liye requirements mein wohi hai. Agar OpenCV
  install na ho, app crash nahi hoti — camera step skip hota hai
  aur capture-and-select / QR se kaam chalta hai.
- **Liveness check (blink):** student ko aankh jhapkani (blink)
  hoti hai — pehle aankhein nazar aayein, phir ghayab, phir
  wapas. Is se photo dikha kar proxy lagana mushkil ho jata hai.
  Sach ye hai ke ye ek simple demo check hai, security ki
  guarantee nahi — viva mein ye sach bolna hai.
- Training: har student ki ek saaf front photo kaafi hai (trainer usi ki chhoti variations bana leta hai)
  `photos/<student_id>/` folder mein save hoti hain. Student ID
  folder is liye hai taake jis ka roll number nahi diya gaya
  (Armeen) us ki photos bhi baghair roll invent kiye train ho
  saken. **Train Faces** button model (`trainer.yml`) banata hai
  aur status batata hai kitne students trained hain.
- Camera access milte hi live capturing start hoti hai. Trained
  student pehchana jaye to naam screen par aata hai aur
  Present/Late time ke saath khud mark ho jata hai. Photos na
  hon to app saaf kehti hai recognition trained nahi hai aur
  teacher **Capture & Mark Selected** use karta hai — jhoota
  claim nahi.
- Recognition ka confidence number hota hai — LBPH mein number
  jitna chhota, match utna pakka. 70 se zyada ho to match
  reject ho jata hai.

### `register.py` — student ki details check karna

- `validate_student()` har field check karta hai: naam kam az
  kam 3 characters, level sirf BS / MPhil / PhD, semester 1–8,
  email sahi format mein. Ghalti ho to problems ki list wapas
  aati hai aur screen par dikhti hai.
- `save_face_photo()` camera ki photo ko
  `photos/<student_id>/photo_1.jpg` jaisi file mein save karta hai.
- Is file mein bhi koi Tkinter nahi — sirf logic, taake test
  asaan ho.

### `csv_import.py` — ek saath bohat saare students add karna

- University apni asal student list (BS / MPhil / PhD) ek CSV
  file se load kar sakti hai. Detail section 6 mein hai.

### `students_template.csv` — import ki template file

- Is mein exact columns diye hain aur ek example row hai jo
  delete karni hoti hai.

### `test_database.py` — automatic tests (80 tests)

- `python test_database.py` chalao to 80 tests chalte hain:
  schema, seed counts, dobara seed par duplicate na hona, purani
  database ki migration, CSV import, attendance percentage,
  audit log, leave approve/reject, analytics, absence alert,
  bina photos ke face engine ki imaandaar status, aur demo
  logins. Sab PASS aana chahiye.
- Tests asal `attendance.db` ko haath nahi lagate — temp file
  use karte hain.

### `requirements.txt` — libraries ki list

- `opencv-contrib-python<5`, `numpy`, `Pillow`. Contrib build
  is liye ke `cv2.face` (LBPH) sirf usi mein hota hai, plain
  `opencv-python` mein nahi. `<5` pin is liye ke OpenCV 5 ne
  Haar cascade API (`cv2.CascadeClassifier`) hata diya tha.
  Dono baatein viva mein bolne wali hain.

---

## 3. Database ki 13 tables aur un ke relations

Database mein **13 tables** hain. (Agar koi database browser
ek extra table dikhaye to wo `sqlite_sequence` hai — SQLite ki apni
internal table jo AUTOINCREMENT ids ginne ke liye hoti hai,
hamari banayi hui nahi.)

| Table | Is mein kya hai | Kis se link hai |
| --- | --- | --- |
| `levels` | BS, MPhil, PhD (3 rows) | — |
| `departments` | Computer Science, Business Administration | — |
| `programs` | Degree programs — CS timetable ke 20 program labels + BBA structure = 21 | level, department |
| `teachers` | Timetable ke 34 real teachers (naam, email) | department |
| `students` | Naam, roll no, program, level, department, semester, email, phone, photo path | program, department, level |
| `classes` | Subject, shift, teacher, department, semester, start time, room | teacher, department, program |
| `class_students` | Kaun sa student kis class mein hai (enrolment) | class, student |
| `timetable_entries` | Poora Fall-2026 timetable — 242 rows (program, semester, session, din, time, subject, teacher, room) | teacher |
| `teacher_assignments` | Kaun sa teacher kaun si class khol sakta hai (117 rows) | teacher |
| `attendance` | Har student, har class, har din ki ek row: Present / Late / Absent / Leave, time, method | student, class |
| `users` | Admin / Teacher logins (salted SHA-256) | — |
| `audit_log` | Kis ne kab attendance mark/change ki ya leave review ki, old status -> new status | student, class |
| `leave_requests` | Student, class, date, reason, Pending/Approved/Rejected, reviewer | student, class |

Relations simple alfaaz mein:

- Ek **student** ek hi program, ek department aur ek semester
  se link hota hai. Ye link **foreign key** se banta hai —
  `students` table mein `program_id`, `department_id`,
  `level_id` columns hain jo doosri tables ki `id` ki taraf
  ishara karte hain.
- Ek **class** ek subject, ek teacher aur ek semester ki hoti
  hai.
- `class_students` ek **junction table** hai: ek student bohat
  si classes mein ho sakta hai aur ek class mein bohat se
  students — is many-to-many relation ke liye beech mein ye
  table hai.
- `attendance` par **UNIQUE(student_id, class_id, date)** rule
  hai — ek student ek class mein ek din mein do dafa mark hi
  nahi ho sakta. Dobara mark karo to wohi row update ho jati
  hai (isay **upsert** kehte hain).
- `roll_no` bhi UNIQUE hai, lekin khaali (NULL) ho sakta hai —
  is liye jin students ka roll number nahi diya gaya, wo bhi
  save ho jate hain aur app mein TBD dikhte hain.

Real data jo seed hota hai: 3 levels, 2 departments, 21
programs (20 CS timetable programs + BBA structure), 34
teachers, 242 timetable rows, 175 classes, 117 teacher
assignments, 13 students, 2 demo users. MPhil aur PhD ke
students **0** hain — khaali, kyunke asal lists nahi mili.
Business Administration / BBA ke Semesters 1-8 structure
hai lekin classes/students/teachers/subjects **0** hain;
timetable PDF CS-only hai, is liye kuch invent nahi kiya.
Admin asal BBA classes add karega aur asal student lists CSV
se import karega.

---

## 4. Attendance logic kaise kaam karti hai

Ye saara hisaab `attendance.py` mein hai. Rules ye hain:

- **Present:** student class start time ke **15 minute ke andar**
  aa jaye. Misal: class 09:00 ki hai, student 09:10 par mark
  hua → Present.
- **Late:** 15 minute ke baad aaye. Misal: 09:20 par mark hua
  → Late.
- **Absent:** jo student poori class mein mark hi na hua.
  Teacher class ke aakhir mein **Mark Remaining Students
  Absent** dabata hai — sirf usi class mein enrolled students
  Absent hote hain, doosri classes ke nahi.
- **Leave:** approved leave attendance mein **Leave** dikhti
  hai, Absent nahi. Leave percentage ke denominator mein nahi
  gini jati, taake approved chhutti percentage kharab na kare.
- **Attendance %** ka formula:
  `(Present + Late) / (Present + Late + Absent) × 100`.
  Late bhi "aaya hua" gina jata hai, lekin report mein alag
  dikhta hai. Misal: 7 Present + 1 Late + 2 Absent + 1 Leave
  = 80%.
- **75% rule:** agar percentage 75 se neeche ho to Dashboard
  aur Reports mein **red warning** aati hai — low attendance.
  Misal: 10 mein se 6 = 60% → warning.

Mark karne ke tareeqe (**method** column mein save hota hai):

1. **Face** — trained face pehchana gaya, khud mark hua.
2. **Capture** — photo capture hui, teacher ne student select
   karke confirm kiya (jab recognition trained na ho).
3. **QR** — roll number type karke mark kiya.
4. **Manual / Leave** — Absent ya approved leave.

Har mark/change **audit log** mein bhi likha jata hai: kis ne
(Teacher/Admin), kab, aur old status -> new status. Class ke
aakhir mein **absence alert** bhi banta hai — absent students ki
ready list jo copy karke WhatsApp/email par bheji ja sakti hai
ya `.txt` save ho sakti hai. Approved Leave wale alert mein
nahi aate.

**Analytics tab** mein Canvas charts hain: aaj ke
Present/Late/Absent/Leave bars, class-wise percentage bars,
pichhle 7 din ka trend graph (75% wali red line ke saath), aur
below-75% students ki list.

---

## 5. Timetable seeding kaise hoti hai

**Seeding** ka matlab hai: app pehli dafa khulte hi database
mein tayyar real data bhar dena, taake teacher ko kuch type na
karna pade.

1. Asal timetable PDF (NCBA&E Multan, CS Department, Fall-2026)
   ko cell-by-cell parh kar `seed_data.py` mein lists ki shakal
   mein rakha gaya hai — 242 timetable rows, 34 teachers,
   classes aur assignments.
2. App khulte hi `main.py` → `db.init_db()` chalata hai.
3. `init_db()` pehle 13 tables banata hai (`CREATE TABLE IF NOT
   EXISTS` — agar table pehle se hai to kuch nahi hota).
4. Phir `seed_reference_data()` levels, departments, programs,
   teachers, timetable, classes, assignments aur demo users
   daalta hai. Har insert `INSERT OR IGNORE` ya `NOT EXISTS`
   check ke saath hai — is liye dobara run par **duplicate data
   nahi banta**. Isi ko idempotent seeding kehte hain.
5. Phir 13 real Semester 4 students add hote hain aur apni
   Advance Programming class (Semester 4, 09:00, Ms. Somia
   Razzaq) mein enrol ho jate hain.
6. Ek khaas baat: timetable ki classes wali list mein Semester 4
   Advance Programming class alag se seed hoti hai, taake purani
   database upgrade ho to wohi class repair ho jaye, doosri
   copy na bane.

Natija: fresh laptop par sirf `python main.py` chalane se poora
system tayyar milta hai — 13 students, 34 teachers, 242
timetable rows, 175 classes, 117 assignments, 21 programs
(20 CS + BBA structure), levels BS / MPhil / PhD.

Ek sach ye bhi hai: timetable PDF mein sirf **BS aur ADP** ki
classes hain (CS Department ka timetable hai). MPhil / PhD ki
classes us PDF mein nahi hain, is liye un ke students 0 hain.
Ye hum ne invent nahi kiye — university CSV import se apni asal
lists daalegi.

---

## 6. CSV import kaise kaam karta hai

Ye wo tareeqa hai jis se university apni asal student lists
(BS / MPhil / PhD) database mein daalegi.

1. **University & Import** tab mein **Download Template CSV**
   dabao. File ke columns ye hain:
   `name, roll_no, program, level, department, semester, email, phone`
2. Har student ki ek row bharo. Rules:
   - `name` zaroori hai (kam az kam 3 characters).
   - `roll_no` zaroori hai aur **unique** hona chahiye.
   - `level` sirf BS, MPhil ya PhD ho sakta hai.
   - `semester` 1 se 8 ke beech ka number.
   - `email` optional hai, lekin diya jaye to sahi format mein ho.
3. **Choose CSV File & Import** dabao. Code har row check karta
   hai:
   - Sahi rows add ho jati hain.
   - Ghalat rows **skip** ho jati hain aur wajah (reason) report
     mein dikhti hai — misal "roll_no already in the database"
     ya "level must be BS, MPhil or PhD".
   - Agar file mein koi naya program ya department likha ho jo
     database mein nahi hai, to wo file se hi ban jata hai —
     university ki apni list usay define karti hai, app invent
     nahi karti.
4. Wohi file dobara import karo to kuch add nahi hota, kyunke
   roll numbers pehle se maujood hain. Import kabhi data delete
   ya overwrite nahi karta.

Command line se bhi ho sakta hai:
`python csv_import.py students.csv`

---

## 7. Friday demo ka flow (2 minute mein)

1. App kholo — Dashboard par real counts dikhao (13 students,
   34 teachers, 175 classes, 242 timetable entries).
2. **University & Import** tab dikhao — levels BS / MPhil / PhD,
   programs, teachers, aur batao ke MPhil/PhD khaali hain kyunke
   asal lists nahi mili, CSV import se aayengi.
3. **Register Student** mein student save karo, camera access
   allow karke gold guide frame mein chehra rakh kar ek saaf front photo
   lo, Dashboard se **Train Faces** dabao. Status mein trained
   students ki tadaad dikhegi.
4. **Take Attendance** mein class select karo, **Start Camera**
   dabao aur access allow karo — live capturing khud start hogi,
   pehchana gaya student naam ke saath Present/Late mark hoga.
   Photos na hon to **Capture & Mark Selected** dikhao aur sach
   batao ke recognition photos ke baad hi kaam karegi.
5. **Mark Remaining Students Absent** dabao, absence alert copy
   karke dikhao. Phir **Analytics** charts, **Leave Requests**
   approve karke Leave status, Admin ban kar **Audit Log**, aur
   **Reports** percentage dikhao.
6. Agar camera na chale to ghabrana nahi: app khud saaf message
   degi, aur tum QR / Roll No se mark karke demo aage barha
   sakte ho. Ye bhi ek feature hai — system camera ke baghair
   bhi kaam karta hai.

---

## 8. Viva questions — short simple answers

**Q: Ye project kya karta hai?**
A: Teacher class select karke students ki attendance face
(camera) ya roll number se mark karta hai. Register aur proxy
attendance khatam ho jati hai, aur har student ki percentage
khud hisaab ho jati hai.

**Q: Database kaun si use ki hai aur kyun?**
A: SQLite. Ye ek hi file (`attendance.db`) mein rehti hai, koi
server ya setup nahi chahiye. University ko handover karna
asaan hai — file copy karo, poora database saath chala jata
hai. Baad mein PostgreSQL/MySQL par jana ho to sirf
`database.py` ka connection badalna padega, baaki code wohi
rahega.

**Q: Tables kitni hain aur relations kaise hain?**
A: 13 tables hain. Student program/department/level se foreign
key se link hai, class teacher se, attendance student + class
+ date se. `class_students` junction table hai many-to-many
ke liye. Foreign keys ON hain, to ghalat data save hi nahi
hota.

**Q: Present aur Late ka rule kya hai?**
A: Class start ke 15 minute ke andar aao to Present, us ke
baad Late. Jo mark hi na ho wo Absent. Approved Leave alag
dikhti hai aur percentage mein nahi gini jati. Percentage =
(Present + Late) / (Present + Late + Absent) × 100, aur 75%
se neeche red warning aati hai.

**Q: Face recognition kaise kaam karti hai?**
A: Pehle Haar cascade face dhoondta hai (detection), phir LBPH
algorithm pehchanta hai ke ye kis student ka face hai
(recognition). Har student ki ek saaf front photo
`photos/<student_id>/` mein hoti hain, Train Faces se model
banta hai. Camera access ke baad live capturing khud start
hoti hai aur pehchana gaya student khud mark ho jata hai.
Confidence 70 se zyada ho to match reject ho jata hai. Photos
na hon to app recognition ka jhoota claim nahi karti.

**Q: Proxy attendance kaise rukegi?**
A: Face trained student se match hota hai, preview mein naam
dikhta hai, aur har mark audit log mein record hota hai ke kis
ne kab mark kiya. Blink/eyes check simple demo hai, full
security nahi — ye sach bolna hai.

**Q: Agar camera ya OpenCV na ho to?**
A: App phir bhi khulti hai. Camera wala step skip ho jata hai
aur saaf message aata hai. Attendance QR / Roll No box se mark
ho jati hai. LBPH na ho to detection-only mode chalta hai.

**Q: MPhil aur PhD ke students kahan hain?**
A: Un ki asal lists humein nahi mili, is liye hum ne naam
invent nahi kiye. Levels aur structure tayyar hai — university
CSV import se apni asal lists load karegi. Ghalat rows skip ho
jati hain aur wajah report mein dikhti hai.

**Q: Passwords kaise save hote hain?**
A: Plain text mein kabhi nahi. Salted SHA-256 hash save hota
hai — har user ka alag random salt. Demo password 1234 hai,
asal use se pehle badalna hoga.

**Q: Ek student do dafa mark ho jaye to?**
A: Ho hi nahi sakta. Attendance table par
UNIQUE(student, class, date) rule hai — dobara mark karne par
wohi row update ho jati hai, doosri row nahi banti.

**Q: Timetable ka data kahan se aaya?**
A: Asal Fall-2026 timetable PDF se, cell-by-cell parh kar
`seed_data.py` mein rakha hai. App pehli dafa khulte hi khud
seed ho jata hai, aur dobara run par duplicate nahi banta
(idempotent seeding).

**Q: Code ki files alag alag kyun hain?**
A: Separation of concerns. `main.py` sirf screen hai,
`database.py` sirf database, `attendance.py` sirf rules,
`face_engine.py` sirf camera/face. Is se har hissa alag test
ho sakta hai — hamare paas 80 automatic tests hain jo sab
pass hote hain.

**Q: Future scope kya hai?**
A: Analytics, absence alerts, leave, audit log aur face
recognition pipeline ab built-in hain. Future mein ek central
server database (Python/web/APK sync), direct WhatsApp/SMS API,
door camera aur university portal link hai.

---

## 9. Sach wali limits (ye bolne se viva strong hota hai)

- Face recognition ke liye achhi roshni aur har student ki
  ek saaf front photo chahiye. Photos ke baghair recognition
  kaam nahi karegi — tab capture-and-select chalega.
- Absence alert ready text hai; direct WhatsApp/SMS API se
  bhejna abhi future scope hai.
- Python/web/APK ka data abhi ek central database mein sync
  nahi hota.
- Blink check simple hai, photo se dhoka ho sakta hai. Ye demo
  hai, security system nahi.
- Database mein real timetable aur 13 real students hain.
  MPhil, PhD aur baaki programs ki student lists abhi khaali
  hain — university CSV import se daalegi.
- Demo logins ka password 1234 hai, asal use se pehle badalna
  hoga. Code mein koi API key ya secret nahi hai.
- Ye student demo project hai, university ke official system
  se connected nahi hai.
