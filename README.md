# Face Recognition Based Attendance System

A complete local attendance system built with Python, Flask, OpenCV LBPH Face Recognizer, SQLite, HTML, CSS, and JavaScript.

## Features

- Admin login
- Add student details
- Capture face images from the browser webcam
- Train an LBPH face recognition model
- Mark attendance through webcam recognition
- Prevent duplicate attendance for the same student on the same day
- View students and attendance records
- Delete stale or incorrect student records
- Filter attendance by date or student
- Export attendance to CSV
- Auto-create SQLite database and default admin

## Project Structure

```text
face-attendance-system/
|-- app.py
|-- database.py
|-- train_model.py
|-- recognize.py
|-- requirements.txt
|-- README.md
|-- dataset/
|-- trainer/
|-- static/
|   |-- style.css
|   `-- script.js
`-- templates/
    |-- login.html
    |-- dashboard.html
    |-- add_student.html
    |-- attendance.html
    `-- students.html
```

## Setup

1. Create and activate a virtual environment.

```bash
python3 -m venv venv
source venv/bin/activate
```

On Windows:

```bash
python -m venv venv
venv\Scripts\activate
```

2. Install dependencies.

```bash
pip install -r requirements.txt
```

3. Run the Flask app.

```bash
python app.py
```

4. Open the app in your browser.

```text
http://127.0.0.1:5000
```

## Default Admin Login

```text
Username: admin
Password: admin123
```

Change the default password in `database.py` before using this outside a demo or classroom environment.

## How To Use

1. Log in as admin.
2. Go to **Add Student** and enter the student details.
3. Click **Start Camera**, allow browser camera permission, then click **Capture Samples**.
4. Click **Save Student** after 30 samples are captured.
5. Go to the dashboard and click **Train Model**.
6. Click **Mark Attendance**, start the browser camera, then capture attendance samples.
7. Click **Recognize and Mark** to submit the samples for recognition.
8. Open **Attendance** to view, filter, or export records.

## Notes

- This project uses OpenCV LBPH, so `opencv-contrib-python` is required.
- Webcam access must be allowed by your operating system.
- Use good lighting while capturing face images.
- Attendance is stored in `attendance.db`, which is created automatically.
- Face images are stored in `dataset/`.
- The trained model is stored in `trainer/trainer.yml`.

## Troubleshooting

### `module cv2 has no attribute face`

Install the contrib package:

```bash
pip install opencv-contrib-python
```

### Camera does not open

- Close other apps using the camera.
- Check browser camera permissions for `127.0.0.1`.
- Try restarting the Flask app.

### Recognition is not accurate

- Capture images in better lighting.
- Keep the face centered during capture.
- Add more samples by re-adding or extending the capture count in `app.py`.
- Train the model again after changing the dataset.
