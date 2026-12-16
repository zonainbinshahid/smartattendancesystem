"""
face_engine.py - Face detection, LBPH recognition and liveness check.

NCBA&E (Al Hamra University), Multan
Subject: Advance Programming | Language: Python

Install with:
    pip install -r requirements.txt

requirements.txt uses opencv-contrib-python<5 because:
    - cv2.face (the LBPH recognizer) ships only in the contrib
      build, not in plain opencv-python.
    - The <5 pin stays: OpenCV 5 removed cv2.CascadeClassifier,
      which this file uses for Haar face detection.

Training photos live in:
    photos/<student_id>/photo_1.jpg ... photo_5.jpg

One clear, front-facing photo per student is enough to train:
the trainer makes small variations of that one photo (flip,
brightness, slight shift/turn) so recognition is steadier.
More photos still help, but they are not required. The folder name is
the database student_id, so Armeen Abdullah (whose roll number was
not given) can still be trained without inventing a roll number.

Honest limit: recognition only works after real student photos are
added and "Train Faces" is clicked. With no training data the app
must say so and use capture-and-select / QR marking instead.
Liveness is a simple blink/eyes demo check, not a security proof.
"""

import json
import os

try:
    import cv2
except ImportError:
    # OpenCV is not installed. The app must still open on a fresh
    # laptop: database, tabs and QR / roll-number marking all work,
    # only the camera step is skipped with a clear message.
    cv2 = None

OPENCV_AVAILABLE = cv2 is not None

# LBPH confidence is a distance: LOWER is a better match.
# 70 is a careful demo threshold; unknown faces usually score worse.
RECOGNITION_MAX_CONFIDENCE = 70
FACE_SIZE = (200, 200)
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png")


def load_cascade(filename):
    """Load a Haar cascade file that ships with OpenCV.

    Returns None when OpenCV is missing or too new (OpenCV 5
    removed CascadeClassifier) - the app then runs without the
    camera instead of crashing.
    """
    if cv2 is None:
        return None
    try:
        path = os.path.join(cv2.data.haarcascades, filename)
        cascade = cv2.CascadeClassifier(path)
    except (AttributeError, cv2.error):
        return None
    if cascade.empty():
        return None
    return cascade


class FaceEngine:
    """Detects faces, recognises trained students, checks liveness."""

    def __init__(self, photos_dir="photos", model_path="trainer.yml",
                 dataset_dir=None):
        # dataset_dir is accepted only for older callers. New code
        # should pass photos_dir; main.py migrates any old
        # dataset/<roll_no> photos into photos/<student_id>.
        self.photos_dir = photos_dir or dataset_dir or "photos"
        self.dataset_dir = dataset_dir
        self.model_path = model_path
        self.face_cascade = load_cascade(
            "haarcascade_frontalface_default.xml")
        self.eye_cascade = load_cascade("haarcascade_eye.xml")
        self.recognizer = None
        self.labels = {}  # LBPH label number -> student_id
        self._try_load_recognizer()

    # ---------------------------------------------------------- recognizer

    @property
    def available(self):
        """True if OpenCV + cascades loaded, so the camera can run."""
        return (cv2 is not None and self.face_cascade is not None
                and self.eye_cascade is not None)

    def _try_load_recognizer(self):
        """Try to create the LBPH recognizer. Return True if it works."""
        if cv2 is None:
            self.recognizer = None
            return False
        try:
            self.recognizer = cv2.face.LBPHFaceRecognizer_create()
        except AttributeError:
            # cv2.face is missing - plain opencv-python only.
            self.recognizer = None
        return self.recognizer is not None

    @property
    def recognition_available(self):
        """True if LBPH recognition can be used on this computer."""
        return self.recognizer is not None

    @property
    def trained_student_count(self):
        """How many students are in the loaded/trained model."""
        return len(set(self.labels.values()))

    @property
    def has_training_data(self):
        """True only when a model with at least one student is loaded."""
        return self.recognition_available and self.trained_student_count > 0

    def photo_counts(self):
        """Return {student_id: photo count} from photos/<student_id>/."""
        counts = {}
        if not os.path.isdir(self.photos_dir):
            return counts
        for name in sorted(os.listdir(self.photos_dir)):
            folder = os.path.join(self.photos_dir, name)
            if not os.path.isdir(folder):
                continue
            try:
                student_id = int(name)
            except ValueError:
                continue
            counts[student_id] = len([
                f for f in os.listdir(folder)
                if f.lower().endswith(IMAGE_EXTENSIONS)])
        return counts

    def training_status(self):
        """Small status dict for the GUI ('Train Faces' area)."""
        counts = self.photo_counts()
        return {
            "opencv_available": OPENCV_AVAILABLE,
            "recognition_available": self.recognition_available,
            "students_with_photos": len(
                [n for n in counts.values() if n > 0]),
            "students_ready": len(
                [n for n in counts.values() if n >= 1]),
            "total_photos": sum(counts.values()),
            "trained_students": self.trained_student_count,
            "model_exists": os.path.exists(self.model_path),
        }

    def _prepare_face(self, grey_face):
        """Resize/equalize one grey face crop for LBPH."""
        if cv2 is None or grey_face is None or grey_face.size == 0:
            return None
        face = cv2.resize(grey_face, FACE_SIZE)
        return cv2.equalizeHist(face)


    def _augment_face(self, prepared):
        """Small variations of one prepared face for steadier training.

        One front photo per student is enough: LBPH learns better
        from a few slightly different copies (mirror, brighter,
        darker, small shifts and turns) than from a single image.
        Returns a list that always starts with the original.
        """
        if cv2 is None or prepared is None:
            return []
        variants = [prepared]
        variants.append(cv2.flip(prepared, 1))
        variants.append(cv2.convertScaleAbs(prepared, alpha=1.15, beta=18))
        variants.append(cv2.convertScaleAbs(prepared, alpha=0.85, beta=-18))
        h, w = prepared.shape[:2]
        for dx, dy in ((6, 0), (-6, 0), (0, 6), (0, -6)):
            m = cv2.getRotationMatrix2D((w / 2, h / 2), 0, 1.0)
            m[0, 2] += dx
            m[1, 2] += dy
            variants.append(cv2.warpAffine(prepared, m, (w, h),
                                           borderMode=cv2.BORDER_REPLICATE))
        for angle in (5, -5):
            m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
            variants.append(cv2.warpAffine(prepared, m, (w, h),
                                           borderMode=cv2.BORDER_REPLICATE))
        zoom = prepared[int(h * 0.05):int(h * 0.95), int(w * 0.05):int(w * 0.95)]
        variants.append(cv2.resize(zoom, FACE_SIZE))
        variants.append(cv2.GaussianBlur(prepared, (3, 3), 0))
        return variants

    def train_faces(self):
        """Train LBPH from photos/<student_id>/*.jpg.

        Returns {"students": n, "photos": n, "faces": n}.
        A photo with no detectable face is skipped. If no usable
        face exists, the old model (if any) is left untouched.
        """
        result = {"students": 0, "photos": 0, "faces": 0}
        if self.recognizer is None or cv2 is None:
            return result
        if not os.path.isdir(self.photos_dir):
            return result

        faces = []
        labels = []
        label_map = {}
        next_label = 0
        for student_id in sorted(self.photo_counts()):
            folder = os.path.join(self.photos_dir, str(student_id))
            student_faces = 0
            for filename in sorted(os.listdir(folder)):
                if not filename.lower().endswith(IMAGE_EXTENSIONS):
                    continue
                img = cv2.imread(os.path.join(folder, filename),
                                 cv2.IMREAD_GRAYSCALE)
                if img is None:
                    continue
                result["photos"] += 1
                found = self.detect_faces(img)
                if not found:
                    # A tightly cropped training photo may already be
                    # just a face; use the whole image as a fallback.
                    prepared = self._prepare_face(img)
                    if prepared is not None:
                        for variant in self._augment_face(prepared):
                            faces.append(variant)
                            labels.append(next_label)
                        student_faces += 1
                    continue
                # Largest face only: one student per training photo.
                x, y, w, h = max(found, key=lambda b: b[2] * b[3])
                prepared = self._prepare_face(img[y:y + h, x:x + w])
                if prepared is not None:
                    for variant in self._augment_face(prepared):
                        faces.append(variant)
                        labels.append(next_label)
                    student_faces += 1
            if student_faces:
                label_map[next_label] = student_id
                next_label += 1

        if not faces:
            return result
        import numpy as np
        self.recognizer.train(faces, np.array(labels))
        self.labels = label_map
        self.recognizer.save(self.model_path)
        labels_path = self.model_path + ".labels.json"
        with open(labels_path, "w", encoding="utf-8") as f:
            json.dump({str(k): v for k, v in self.labels.items()}, f)
        result["students"] = len(label_map)
        result["faces"] = len(faces)
        return result

    def train(self):
        """Backward-compatible wrapper: return number of faces used."""
        return self.train_faces()["faces"]

    def load_model(self):
        """Load a previously trained model + student_id label map."""
        if self.recognizer is None:
            return False
        if not os.path.exists(self.model_path):
            return False
        try:
            self.recognizer.read(self.model_path)
        except Exception:
            return False
        labels_path = self.model_path + ".labels.json"
        if os.path.exists(labels_path):
            try:
                with open(labels_path, encoding="utf-8") as f:
                    self.labels = {int(k): int(v)
                                   for k, v in json.load(f).items()}
            except (ValueError, TypeError, json.JSONDecodeError):
                self.labels = {}
        return self.trained_student_count > 0

    def recognize_face(self, grey_face):
        """Recognise one grey face crop.

        Returns (student_id or None, confidence). Lower confidence
        is better. A match is accepted only at confidence <= 70.
        """
        if not self.has_training_data or cv2 is None:
            return None, 0
        prepared = self._prepare_face(grey_face)
        if prepared is None:
            return None, 0
        try:
            label, confidence = self.recognizer.predict(prepared)
        except Exception:
            return None, 0
        if confidence > RECOGNITION_MAX_CONFIDENCE:
            return None, confidence
        return self.labels.get(label), confidence

    def recognize(self, frame):
        """Recognise the largest face in a colour camera frame.

        Returns (student_id or None, confidence, face_box or None).
        """
        grey, faces = self.detect_faces_from_frame(frame)
        if grey is None or not faces:
            return None, 0, None
        x, y, w, h = max(faces, key=lambda b: b[2] * b[3])
        student_id, confidence = self.recognize_face(
            grey[y:y + h, x:x + w])
        return student_id, confidence, (x, y, w, h)

    def predict(self, face_image):
        """Backward-compatible name for recognize_face()."""
        return self.recognize_face(face_image)

    # ----------------------------------------------------------- detection

    def detect_faces(self, grey_image):
        """Return a list of (x, y, w, h) face boxes in a grey image."""
        if self.face_cascade is None or grey_image is None:
            return []
        faces = self.face_cascade.detectMultiScale(
            grey_image, scaleFactor=1.1, minNeighbors=5,
            minSize=(60, 60))
        return [tuple(f) for f in faces]

    def detect_eyes(self, grey_face):
        """Return a list of (x, y, w, h) eye boxes inside one face."""
        if self.eye_cascade is None or grey_face is None:
            return []
        eyes = self.eye_cascade.detectMultiScale(
            grey_face, scaleFactor=1.1, minNeighbors=5,
            minSize=(20, 20))
        return [tuple(e) for e in eyes]

    def detect_faces_from_frame(self, frame):
        """Detect faces in a colour camera frame.

        Returns (grey_image, faces) so the caller can draw boxes.
        Returns (None, []) when OpenCV is not installed.
        """
        if cv2 is None or frame is None:
            return None, []
        grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return grey, self.detect_faces(grey)

    # ------------------------------------------------------------ liveness

    @staticmethod
    def check_blink(eye_counts):
        """Simple blink check from a list of eye counts per frame.

        Example: [2, 2, 0, 2] means two eyes, then no eyes, then
        two eyes again - that is counted as one blink.
        This is a DEMO check only, not a security proof.
        """
        found_eyes = False
        for count in eye_counts:
            if count >= 1:
                found_eyes = True
            elif found_eyes and count == 0:
                return True
        return False

    def liveness_from_frames(self, frames):
        """Run the blink check over a short list of camera frames."""
        if len(frames) < 3:
            return False
        eye_counts = []
        for frame in frames:
            grey, faces = self.detect_faces_from_frame(frame)
            if not faces:
                eye_counts.append(0)
                continue
            x, y, w, h = faces[0]
            eyes = self.detect_eyes(grey[y:y + h, x:x + w])
            eye_counts.append(len(eyes))
        return self.check_blink(eye_counts)


def open_camera(index=0):
    """Open the webcam. Returns a cv2.VideoCapture, or None.

    None means: no OpenCV installed, or no camera found. The caller
    shows a clear message and the app keeps working. A normal 4:3
    capture size is requested; the GUI preview preserves the real
    frame aspect ratio instead of stretching it to 16:9.
    """
    if cv2 is None:
        return None
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        return None
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return cap


if __name__ == "__main__":
    engine = FaceEngine()
    print("OpenCV installed:", OPENCV_AVAILABLE)
    print("Face cascade loaded:", engine.face_cascade is not None)
    print("Eye cascade loaded:", engine.eye_cascade is not None)
    print("LBPH recognition available:", engine.recognition_available)
    print("Training status:", engine.training_status())
    if not OPENCV_AVAILABLE:
        print("Tip: pip install -r requirements.txt "
              "to enable the camera.")
    elif not engine.recognition_available:
        print("Tip: pip install opencv-contrib-python<5 "
              "for LBPH recognition.")
    print("Blink check [2, 2, 0, 2] ->", engine.check_blink([2, 2, 0, 2]))
    print("Blink check [2, 2, 2, 2] ->", engine.check_blink([2, 2, 2, 2]))
