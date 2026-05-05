import base64
import csv
import io
import json
import sqlite3
from functools import wraps

import cv2
import numpy as np
from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database import execute_db, init_db, query_db
from recognize import get_student_name, mark_attendance
from train_model import CASCADE_PATH, DATASET_DIR, MODEL_PATH, ensure_lbph_available, train_model


app = Flask(__name__)
app.secret_key = "change-this-secret-key"
init_db()


def login_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapper


@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        admin = query_db("SELECT * FROM admins WHERE username = ?", (username,), one=True)

        if admin and check_password_hash(admin["password_hash"], password):
            session["admin_id"] = admin["id"]
            session["username"] = admin["username"]
            flash("Logged in successfully.", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    total_students = query_db("SELECT COUNT(*) AS count FROM students", one=True)["count"]
    today_present = query_db(
        "SELECT COUNT(*) AS count FROM attendance WHERE attendance_date = DATE('now', 'localtime')",
        one=True,
    )["count"]
    total_attendance = query_db("SELECT COUNT(*) AS count FROM attendance", one=True)["count"]
    recent_attendance = query_db(
        """
        SELECT attendance.*, students.name, students.roll_number
        FROM attendance
        JOIN students ON students.id = attendance.student_id
        ORDER BY attendance.attendance_date DESC, attendance.attendance_time DESC
        LIMIT 8
        """
    )
    return render_template(
        "dashboard.html",
        total_students=total_students,
        today_present=today_present,
        total_attendance=total_attendance,
        recent_attendance=recent_attendance,
    )


@app.route("/students")
@login_required
def students():
    search = request.args.get("search", "").strip()
    if search:
        rows = query_db(
            """
            SELECT * FROM students
            WHERE name LIKE ? OR roll_number LIKE ? OR department LIKE ?
            ORDER BY created_at DESC
            """,
            (f"%{search}%", f"%{search}%", f"%{search}%"),
        )
    else:
        rows = query_db("SELECT * FROM students ORDER BY created_at DESC")
    return render_template("students.html", students=rows, search=search)


@app.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id):
    student = query_db(
        "SELECT name, roll_number FROM students WHERE id = ?",
        (student_id,),
        one=True,
    )
    if not student:
        flash("Student not found.", "error")
        return redirect(url_for("students"))

    execute_db("DELETE FROM attendance WHERE student_id = ?", (student_id,))
    execute_db("DELETE FROM students WHERE id = ?", (student_id,))
    for image_path in DATASET_DIR.glob(f"student.{student_id}.*.jpg"):
        image_path.unlink(missing_ok=True)

    flash(f"Deleted {student['name']} ({student['roll_number']}).", "success")
    return redirect(url_for("students"))


@app.route("/add-student", methods=["GET", "POST"])
@login_required
def add_student():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        roll_number = request.form.get("roll_number", "").strip()
        department = request.form.get("department", "").strip()
        semester = request.form.get("semester", "").strip()

        if not all([name, roll_number, department, semester]):
            flash("All fields are required.", "error")
            return render_template("add_student.html")

        existing_student = query_db(
            "SELECT name FROM students WHERE roll_number = ?",
            (roll_number,),
            one=True,
        )
        if existing_student:
            flash(
                f"Roll number {roll_number} is already registered for {existing_student['name']}.",
                "error",
            )
            return render_template("add_student.html")

        try:
            student_id = execute_db(
                """
                INSERT INTO students (name, roll_number, department, semester)
                VALUES (?, ?, ?, ?)
                """,
                (name, roll_number, department, semester),
            )
            try:
                captured = save_student_face_samples(
                    student_id,
                    request.form.get("face_images", ""),
                )
            except Exception:
                execute_db("DELETE FROM students WHERE id = ?", (student_id,))
                for image_path in DATASET_DIR.glob(f"student.{student_id}.*.jpg"):
                    image_path.unlink(missing_ok=True)
                raise
            flash(
                f"Student added and {captured} face images captured. Train the model next.",
                "success",
            )
            return redirect(url_for("students"))
        except sqlite3.IntegrityError:
            flash(f"Roll number {roll_number} is already registered.", "error")
        except Exception as exc:
            flash(f"Could not add student: {exc}", "error")

    return render_template("add_student.html")


def save_student_face_samples(student_id, face_images_json, minimum_samples=10):
    """Save browser-captured face samples after detecting and cropping faces."""
    DATASET_DIR.mkdir(exist_ok=True)
    face_detector = cv2.CascadeClassifier(CASCADE_PATH)

    try:
        face_images = json.loads(face_images_json or "[]")
    except json.JSONDecodeError as exc:
        raise RuntimeError("Invalid face capture data. Please capture again.") from exc

    if not face_images:
        raise RuntimeError("No face samples received. Please capture face images first.")

    saved_count = 0
    try:
        for image_data in face_images:
            if "," in image_data:
                image_data = image_data.split(",", 1)[1]

            frame = decode_browser_image(image_data)
            if frame is None:
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_detector.detectMultiScale(
                gray,
                scaleFactor=1.2,
                minNeighbors=5,
                minSize=(80, 80),
            )

            for (x, y, w, h) in faces:
                saved_count += 1
                face_img = gray[y : y + h, x : x + w]
                image_path = DATASET_DIR / f"student.{student_id}.{saved_count}.jpg"
                cv2.imwrite(str(image_path), face_img)
                break

    except Exception as exc:
        execute_db("DELETE FROM students WHERE id = ?", (student_id,))
        for image_path in DATASET_DIR.glob(f"student.{student_id}.*.jpg"):
            image_path.unlink(missing_ok=True)
        raise RuntimeError(f"Could not process face samples: {exc}") from exc

    if saved_count < minimum_samples:
        execute_db("DELETE FROM students WHERE id = ?", (student_id,))
        for image_path in DATASET_DIR.glob(f"student.{student_id}.*.jpg"):
            image_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"Only {saved_count} usable face sample(s) found. Capture again in better lighting."
        )

    return saved_count


def decode_browser_image(image_data):
    """Convert a browser data URL into an OpenCV image."""
    if "," in image_data:
        image_data = image_data.split(",", 1)[1]

    image_bytes = base64.b64decode(image_data)
    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    return cv2.imdecode(image_array, cv2.IMREAD_COLOR)


def recognize_attendance_samples(face_images_json):
    """Recognize browser-captured frames and mark attendance."""
    ensure_lbph_available()
    if not MODEL_PATH.exists():
        raise RuntimeError("No trained model found. Add students, capture faces, then train the model.")

    try:
        face_images = json.loads(face_images_json or "[]")
    except json.JSONDecodeError as exc:
        raise RuntimeError("Invalid attendance capture data. Please capture again.") from exc

    if not face_images:
        raise RuntimeError("No attendance images received. Start the camera and capture samples first.")

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(str(MODEL_PATH))
    face_detector = cv2.CascadeClassifier(CASCADE_PATH)

    recognized = {}
    unknown_faces = 0
    no_face_frames = 0

    for image_data in face_images:
        frame = decode_browser_image(image_data)
        if frame is None:
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_detector.detectMultiScale(
            gray,
            scaleFactor=1.2,
            minNeighbors=5,
            minSize=(80, 80),
        )

        if len(faces) == 0:
            no_face_frames += 1
            continue

        for (x, y, w, h) in faces:
            student_id, confidence = recognizer.predict(gray[y : y + h, x : x + w])
            if confidence < 70:
                # Keep the best confidence for each student across submitted frames.
                if student_id not in recognized or confidence < recognized[student_id]:
                    recognized[student_id] = confidence
            else:
                unknown_faces += 1

    marked = []
    duplicates = []
    for student_id in recognized:
        name = get_student_name(student_id)
        was_marked, _message = mark_attendance(student_id)
        if was_marked:
            marked.append(name)
        else:
            duplicates.append(name)

    return {
        "marked": marked,
        "duplicates": duplicates,
        "unknown_faces": unknown_faces,
        "no_face_frames": no_face_frames,
    }


@app.route("/train")
@login_required
def train():
    try:
        students_count, image_count = train_model()
        flash(
            f"Training complete using {image_count} images for {students_count} student(s).",
            "success",
        )
    except Exception as exc:
        flash(f"Training failed: {exc}", "error")
    return redirect(url_for("dashboard"))


@app.route("/mark-attendance", methods=["GET", "POST"])
@login_required
def mark_attendance_route():
    if request.method == "POST":
        try:
            result = recognize_attendance_samples(request.form.get("attendance_images", ""))
            if result["marked"]:
                flash(
                    f"Attendance marked for: {', '.join(sorted(set(result['marked'])))}",
                    "success",
                )
            elif result["duplicates"]:
                flash(
                    f"Already marked today: {', '.join(sorted(set(result['duplicates'])))}",
                    "info",
                )
            else:
                flash("No trained student face was recognized. Try again with better lighting.", "error")
        except Exception as exc:
            flash(f"Attendance failed: {exc}", "error")
        return redirect(url_for("attendance"))

    return render_template("mark_attendance.html")


@app.route("/attendance")
@login_required
def attendance():
    date = request.args.get("date", "").strip()
    student = request.args.get("student", "").strip()

    query = """
        SELECT attendance.*, students.name, students.roll_number, students.department, students.semester
        FROM attendance
        JOIN students ON students.id = attendance.student_id
        WHERE 1 = 1
    """
    params = []

    if date:
        query += " AND attendance.attendance_date = ?"
        params.append(date)
    if student:
        query += " AND (students.name LIKE ? OR students.roll_number LIKE ?)"
        params.extend([f"%{student}%", f"%{student}%"])

    query += " ORDER BY attendance.attendance_date DESC, attendance.attendance_time DESC"
    rows = query_db(query, params)
    return render_template("attendance.html", attendance=rows, date=date, student=student)


@app.route("/export-attendance")
@login_required
def export_attendance():
    date = request.args.get("date", "").strip()
    student = request.args.get("student", "").strip()

    query = """
        SELECT attendance.attendance_date, attendance.attendance_time, students.name,
               students.roll_number, students.department, students.semester, attendance.status
        FROM attendance
        JOIN students ON students.id = attendance.student_id
        WHERE 1 = 1
    """
    params = []

    if date:
        query += " AND attendance.attendance_date = ?"
        params.append(date)
    if student:
        query += " AND (students.name LIKE ? OR students.roll_number LIKE ?)"
        params.extend([f"%{student}%", f"%{student}%"])

    query += " ORDER BY attendance.attendance_date DESC, attendance.attendance_time DESC"
    rows = query_db(query, params)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Time", "Name", "Roll Number", "Department", "Semester", "Status"])
    for row in rows:
        writer.writerow(
            [
                row["attendance_date"],
                row["attendance_time"],
                row["name"],
                row["roll_number"],
                row["department"],
                row["semester"],
                row["status"],
            ]
        )

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=attendance.csv"},
    )


@app.errorhandler(404)
def not_found(_error):
    flash("Page not found.", "error")
    if session.get("admin_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.context_processor
def inject_user():
    return {"current_user": session.get("username")}


if __name__ == "__main__":
    app.run(debug=True)
