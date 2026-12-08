// Small progressive enhancements; the app works without JavaScript.
document.addEventListener("submit", (event) => {
  const form = event.target;
  const text = form.dataset.loadingText;
  if (!text || event.defaultPrevented) return;
  const button = form.querySelector("button[type=submit]");
  if (button) {
    button.disabled = true;
    button.textContent = text;
  }
});

document.addEventListener("change", (event) => {
  const input = event.target;
  if (!(input instanceof HTMLInputElement) || input.type !== "file") return;
  const title = input.closest(".file-drop")?.querySelector(".file-drop-title");
  if (!title) return;
  const names = Array.from(input.files || []).map((file) => file.name);
  title.textContent = names.length ? names.join(", ") : "PDF fayllarni tanlang";
});
