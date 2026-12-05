const card = document.querySelector(".journal-level");
if (card) {
  const meter = card.querySelector("progress");
  const key = "libria-level-" + card.dataset.reader;
  try {
    const previous = JSON.parse(sessionStorage.getItem(key));
    const level = Number(card.dataset.level);
    if (previous && level > previous.level) {
      card.querySelector("[role=status]").textContent = "Congratulations on reaching level " + level + "!";
      card.classList.add("level-up");
    }
    const target = meter.value;
    if (previous && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const start = previous.level === level ? previous.percent * meter.max / 100 : 0;
      const began = performance.now();
      function animate(time) {
        const part = Math.min(1, (time - began) / 420);
        meter.value = start + (target - start) * part;
        if (part < 1) requestAnimationFrame(animate);
      }
      requestAnimationFrame(animate);
    }
    sessionStorage.setItem(key, JSON.stringify({level, percent: Number(card.dataset.percent)}));
  } catch { /* The server-rendered meter also works with browser storage disabled. */ }
}
