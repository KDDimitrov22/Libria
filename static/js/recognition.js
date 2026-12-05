const upload = document.querySelector("[data-scan]");
const statusLine = document.querySelector("#scan-status");
const openCamera = document.querySelector("#open-camera");
const panel = document.querySelector("#camera-panel");
const video = document.querySelector("#camera-video");
const takePhoto = document.querySelector("#take-photo");
const cover = upload.elements.cover;
const cameraFile = upload.elements.camera;
const preview = document.querySelector("#photo-preview");
let generation = 0;
let stream;
let previewUrl;

function closeCamera() {
  generation++;
  stream?.getTracks().forEach(track => track.stop());
  stream = null;
  video.srcObject = null;
  panel.hidden = true;
  openCamera.disabled = false;
  takePhoto.disabled = true;
}

function clearPreview() {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  preview.hidden = true;
  preview.removeAttribute("src");
}

function chooseImage(blob, filename) {
  const transfer = new DataTransfer();
  transfer.items.add(new File([blob], filename, {type: blob.type}));
  cover.files = transfer.files;
  cameraFile.value = "";
  clearPreview();
  previewUrl = URL.createObjectURL(blob);
  preview.src = previewUrl;
  preview.hidden = false;
  closeCamera();
  upload.querySelector("[type=submit]").focus();
}

// Draw a neutral sample jacket. Recognition receives only the image pixels.
function sampleCover(title, author) {
  const canvas = document.createElement("canvas");
  canvas.width = 900;
  const ctx = canvas.getContext("2d");
  function lines(text, font) {
    ctx.font = font;
    const result = [];
    let line = "";
    for (const word of text.split(/\s+/)) {
      if (line && ctx.measureText(line + " " + word).width > 760) {
        result.push(line);
        line = "";
      }
      line = line ? line + " " + word : word;
    }
    return [...result, line];
  }
  const titleFont = "bold 64px Georgia";
  const authorFont = "42px Georgia";
  const titleLines = lines(title, titleFont);
  const authorLines = lines(author, authorFont);
  canvas.height = Math.max(1000, 400 + titleLines.length * 82 + authorLines.length * 58);
  ctx.fillStyle = "#f6f2e9";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = "#ac8138";
  ctx.lineWidth = 3;
  ctx.strokeRect(32, 32, canvas.width - 64, canvas.height - 64);
  ctx.fillStyle = "#173d36";
  ctx.font = titleFont;
  let y = 220;
  for (const line of titleLines) { ctx.fillText(line, 70, y, 760); y += 82; }
  ctx.font = authorFont;
  y += 80;
  for (const line of authorLines) { ctx.fillText(line, 70, y, 760); y += 58; }
  return canvas;
}

if (typeof DataTransfer === "function") {
  for (const button of document.querySelectorAll(".example-choice")) {
    button.hidden = false;
    button.addEventListener("click", () => {
      closeCamera();
      const attempt = generation;
      sampleCover(button.dataset.title, button.dataset.author).toBlob(blob => {
        if (attempt !== generation) return;
        if (!blob) {
          statusLine.textContent = "Could not prepare the sample. Choose a cover photo instead.";
          return;
        }
        chooseImage(blob, "sample-cover.png");
        statusLine.textContent = "Sample ready. Select Find book to identify it.";
      }, "image/png");
    });
  }
}

if (navigator.mediaDevices?.getUserMedia && typeof DataTransfer === "function") {
  openCamera.hidden = false;
  document.querySelector("#device-picker").hidden = true;
}
openCamera.addEventListener("click", async () => {
  const attempt = ++generation;
  openCamera.disabled = true;
  panel.hidden = false;
  statusLine.textContent = "Allow camera access to photograph the cover.";
  try {
    const incoming = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 } }, audio: false
    });
    if (attempt !== generation) {
      incoming.getTracks().forEach(track => track.stop());
      return;
    }
    stream = incoming;
    video.srcObject = stream;
    await video.play();
    if (attempt !== generation) return;
    takePhoto.disabled = false;
    statusLine.textContent = "Frame the cover, then select Take photo.";
    takePhoto.focus();
  } catch {
    if (attempt !== generation) return;
    closeCamera();
    document.querySelector("#device-picker").hidden = false;
    statusLine.textContent = "Camera unavailable. Check your camera permission or choose a photo.";
  }
});
document.querySelector("#close-camera").addEventListener("click", () => {
  closeCamera();
  statusLine.textContent = "";
  openCamera.focus();
});
takePhoto.addEventListener("click", async () => {
  const attempt = generation;
  takePhoto.disabled = true;
  try {
    const canvas = document.createElement("canvas");
    const scale = Math.min(1, 2000 / Math.max(video.videoWidth, video.videoHeight));
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.9));
    if (attempt !== generation) return;
    if (!blob) throw new Error("Capture unavailable");
    chooseImage(blob, "book-cover.jpg");
    statusLine.textContent = "Photo ready. Select Find book or open the camera to retake it.";
  } catch {
    closeCamera();
    document.querySelector("#device-picker").hidden = false;
    statusLine.textContent = "Could not capture the photo. Try again or choose a photo.";
  }
});
for (const [chosen, other] of [[cover, cameraFile], [cameraFile, cover]]) {
  chosen.addEventListener("change", () => {
    if (chosen.files.length) other.value = "";
    clearPreview();
    closeCamera();
    statusLine.textContent = "";
  });
}
window.addEventListener("pagehide", closeCamera);
window.addEventListener("pageshow", () => {
  upload.removeAttribute("aria-busy");
  upload.querySelector("[type=submit]").disabled = false;
});
upload?.addEventListener("submit", (event) => {
  const files = [...upload.querySelectorAll("input[type=file]")].flatMap(input => [...input.files]);
  const status = document.querySelector("#scan-status");
  if (files.length !== 1 || files[0].size > 8 * 1024 * 1024) {
    event.preventDefault();
    status.textContent = "Choose one JPEG or PNG of up to 8 MiB.";
    return;
  }
  status.textContent = "Reading your photograph and checking the catalogue…";
  upload.setAttribute("aria-busy", "true");
  closeCamera();
  upload.querySelector("[type=submit]").disabled = true;
});
