const upload = document.querySelector("[data-scan]");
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
  upload.querySelector("button").disabled = true;
});
