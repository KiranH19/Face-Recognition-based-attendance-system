from datetime import datetime
from pathlib import Path

import cv2

from database import execute_db, query_db
from train_model import CASCADE_PATH, MODEL_PATH, ensure_lbph_available


CONFIDENCE_THRESHOLD = 70


def get_student_name(student_id):
    student = query_db(
        "SELECT name, roll_number FROM students WHERE id = ?",
        (student_id,),
        one=True,
    )
    if student:
        return f"{student['name']} ({student['roll_number']})"
    return "Unknown"


def mark_attendance(student_id):
    """Mark a student present once per day."""
    now = datetime.now()
    attendance_date = now.strftime("%Y-%m-%d")
    attendance_time = now.strftime("%H:%M:%S")

    existing = query_db(
        """
        SELECT id FROM attendance
        WHERE student_id = ? AND attendance_date = ?
        """,
        (student_id, attendance_date),
        one=True,
    )
    if existing:
        return False, "Already marked today"

    execute_db(
        """
        INSERT INTO attendance (student_id, attendance_date, attendance_time)
        VALUES (?, ?, ?)
        """,
        (student_id, attendance_date, attendance_time),
    )
    return True, f"Marked at {attendance_time}"


def recognize_faces():
    """Open webcam, recognize trained faces, and mark attendance."""
    ensure_lbph_available()
    if not Path(MODEL_PATH).exists():
        raise RuntimeError("No trained model found. Train the model first.")

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(str(MODEL_PATH))
    face_detector = cv2.CascadeClassifier(CASCADE_PATH)

    camera = cv2.VideoCapture(0)
    if not camera.isOpened():
        raise RuntimeError("Unable to access webcam.")

    marked = []

    try:
        while True:
            success, frame = camera.read()
            if not success:
                break

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_detector.detectMultiScale(
                gray,
                scaleFactor=1.2,
                minNeighbors=5,
                minSize=(80, 80),
            )

            for (x, y, w, h) in faces:
                student_id, confidence = recognizer.predict(gray[y : y + h, x : x + w])
                is_match = confidence < CONFIDENCE_THRESHOLD

                if is_match:
                    name = get_student_name(student_id)
                    was_marked, message = mark_attendance(student_id)
                    label = f"{name} - {message}"
                    color = (0, 180, 0) if was_marked else (0, 145, 255)
                    if was_marked:
                        marked.append(name)
                else:
                    label = "Unknown"
                    color = (0, 0, 255)

                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
                cv2.putText(
                    frame,
                    label,
                    (x, y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    color,
                    2,
                )

            cv2.imshow("Face Attendance - Press Q to close", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        camera.release()
        cv2.destroyAllWindows()

    return marked


if __name__ == "__main__":
    recognize_faces()
