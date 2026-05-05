from pathlib import Path

import cv2
import numpy as np
from PIL import Image


BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "dataset"
TRAINER_DIR = BASE_DIR / "trainer"
MODEL_PATH = TRAINER_DIR / "trainer.yml"
CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"


def ensure_lbph_available():
    if not hasattr(cv2, "face"):
        raise RuntimeError(
            "OpenCV LBPH recognizer is unavailable. Install opencv-contrib-python."
        )


def get_images_and_labels():
    """Read dataset images and return face arrays with their student IDs."""
    DATASET_DIR.mkdir(exist_ok=True)
    image_paths = sorted(DATASET_DIR.glob("student.*.*.jpg"))
    face_samples = []
    ids = []

    for image_path in image_paths:
        try:
            gray_image = Image.open(image_path).convert("L")
            image_np = np.array(gray_image, "uint8")
            student_id = int(image_path.name.split(".")[1])
            face_samples.append(image_np)
            ids.append(student_id)
        except (IndexError, ValueError, OSError):
            continue

    return face_samples, ids


def train_model():
    """Train and save the LBPH face recognition model."""
    ensure_lbph_available()
    TRAINER_DIR.mkdir(exist_ok=True)

    faces, ids = get_images_and_labels()
    if not faces:
        raise RuntimeError("No face images found. Add a student and capture images first.")

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(faces, np.array(ids))
    recognizer.write(str(MODEL_PATH))
    return len(set(ids)), len(faces)


if __name__ == "__main__":
    students, images = train_model()
    print(f"Training complete: {students} student(s), {images} image(s).")
