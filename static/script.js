document.addEventListener("DOMContentLoaded", () => {
    const toggle = document.querySelector(".menu-toggle");
    const links = document.querySelector(".nav-links");

    if (toggle && links) {
        toggle.addEventListener("click", () => {
            links.classList.toggle("open");
        });
    }

    setupFaceCapture();
    setupAttendanceCapture();

    document.querySelectorAll("form").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
                event.preventDefault();
                return;
            }

            if (form.dataset.requiresFaceCapture === "true") {
                const faceImages = document.querySelector("#faceImages");
                const samples = faceImages && faceImages.value ? JSON.parse(faceImages.value) : [];
                if (samples.length < 30) {
                    event.preventDefault();
                    alert("Please capture 30 face samples before saving.");
                    return;
                }
            }

            if (form.dataset.requiresAttendanceCapture === "true") {
                const attendanceImages = document.querySelector("#attendanceImages");
                const samples = attendanceImages && attendanceImages.value ? JSON.parse(attendanceImages.value) : [];
                if (samples.length < 15) {
                    event.preventDefault();
                    alert("Please capture 15 attendance samples before recognizing.");
                    return;
                }
            }

            const submitButton = form.querySelector("button[type='submit']:not(.danger-btn)");
            if (submitButton) {
                submitButton.dataset.originalText = submitButton.textContent;
                submitButton.textContent = "Please wait...";
                submitButton.disabled = true;
            }
        });
    });
});

function setupFaceCapture() {
    const video = document.querySelector("#cameraPreview");
    const canvas = document.querySelector("#captureCanvas");
    const placeholder = document.querySelector("#cameraPlaceholder");
    const startButton = document.querySelector("#startCameraBtn");
    const captureButton = document.querySelector("#captureFacesBtn");
    const faceImagesInput = document.querySelector("#faceImages");
    const sampleCount = document.querySelector("#sampleCount");

    if (!video || !canvas || !startButton || !captureButton || !faceImagesInput || !sampleCount) {
        return;
    }

    let stream = null;
    const samples = [];
    const targetSamples = 30;

    startButton.addEventListener("click", async () => {
        try {
            stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 640 },
                    height: { ideal: 480 },
                    facingMode: "user"
                },
                audio: false
            });
            video.srcObject = stream;
            placeholder.hidden = true;
            captureButton.disabled = false;
            startButton.textContent = "Camera Ready";
            startButton.disabled = true;
        } catch (error) {
            alert("Camera access failed. Please allow camera permission and try again.");
        }
    });

    captureButton.addEventListener("click", async () => {
        if (!stream) {
            alert("Start the camera first.");
            return;
        }

        samples.length = 0;
        faceImagesInput.value = "";
        captureButton.disabled = true;
        captureButton.textContent = "Capturing...";

        const context = canvas.getContext("2d");
        canvas.width = video.videoWidth || 640;
        canvas.height = video.videoHeight || 480;

        for (let index = 0; index < targetSamples; index += 1) {
            context.drawImage(video, 0, 0, canvas.width, canvas.height);
            samples.push(canvas.toDataURL("image/jpeg", 0.88));
            sampleCount.textContent = `${samples.length} / ${targetSamples}`;
            await wait(140);
        }

        faceImagesInput.value = JSON.stringify(samples);
        captureButton.textContent = "Recapture Samples";
        captureButton.disabled = false;
    });
}

function setupAttendanceCapture() {
    const video = document.querySelector("#attendancePreview");
    const canvas = document.querySelector("#attendanceCanvas");
    const placeholder = document.querySelector("#attendancePlaceholder");
    const startButton = document.querySelector("#startAttendanceCameraBtn");
    const captureButton = document.querySelector("#captureAttendanceBtn");
    const attendanceImagesInput = document.querySelector("#attendanceImages");
    const sampleCount = document.querySelector("#attendanceSampleCount");

    if (!video || !canvas || !startButton || !captureButton || !attendanceImagesInput || !sampleCount) {
        return;
    }

    let stream = null;
    const samples = [];
    const targetSamples = 15;

    startButton.addEventListener("click", async () => {
        try {
            stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 640 },
                    height: { ideal: 480 },
                    facingMode: "user"
                },
                audio: false
            });
            video.srcObject = stream;
            placeholder.hidden = true;
            captureButton.disabled = false;
            startButton.textContent = "Camera Ready";
            startButton.disabled = true;
        } catch (error) {
            alert("Camera access failed. Please allow camera permission and try again.");
        }
    });

    captureButton.addEventListener("click", async () => {
        if (!stream) {
            alert("Start the camera first.");
            return;
        }

        samples.length = 0;
        attendanceImagesInput.value = "";
        captureButton.disabled = true;
        captureButton.textContent = "Capturing...";

        const context = canvas.getContext("2d");
        canvas.width = video.videoWidth || 640;
        canvas.height = video.videoHeight || 480;

        for (let index = 0; index < targetSamples; index += 1) {
            context.drawImage(video, 0, 0, canvas.width, canvas.height);
            samples.push(canvas.toDataURL("image/jpeg", 0.88));
            sampleCount.textContent = `${samples.length} / ${targetSamples}`;
            await wait(120);
        }

        attendanceImagesInput.value = JSON.stringify(samples);
        captureButton.textContent = "Recapture Samples";
        captureButton.disabled = false;
    });
}

function wait(milliseconds) {
    return new Promise((resolve) => {
        window.setTimeout(resolve, milliseconds);
    });
}
