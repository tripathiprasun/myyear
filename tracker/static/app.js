const root = document.documentElement;
try { root.style.colorScheme = localStorage.theme || ""; } catch (e) {}
function theme() {
  const dark = (root.style.colorScheme || (matchMedia("(prefers-color-scheme:dark)").matches ? "dark" : "light")) === "dark";
  root.style.colorScheme = dark ? "light" : "dark";
  try { localStorage.theme = root.style.colorScheme; } catch (e) {}
}

// shrink large photos before upload so the database and backups stay small
document.addEventListener("change", async (ev) => {
  const input = ev.target, form = input.closest("form[data-photo]");
  if (!form || input.type !== "file" || !input.files[0]) return;
  const button = form.querySelector("button"); button.disabled = true;
  try {
    const img = await createImageBitmap(input.files[0]);
    const k = Math.min(1, 1600 / Math.max(img.width, img.height));
    const c = document.createElement("canvas"); c.width = img.width * k; c.height = img.height * k;
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    const blob = await new Promise((r) => c.toBlob(r, "image/jpeg", 0.85));
    const box = new DataTransfer(); box.items.add(new File([blob], "photo.jpg", { type: "image/jpeg" }));
    input.files = box.files;
  } catch (e) {}
  button.disabled = false;
});
