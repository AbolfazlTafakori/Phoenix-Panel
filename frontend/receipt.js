export function prepare(input) {
  const img = input.closest(".filePick").nextElementSibling;
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "btn btn-glass";
  remove.textContent = "حذف تصویر";
  remove.hidden = true;
  img.after(remove);
  const update = () => {
    if (img.src) URL.revokeObjectURL(img.src);
    remove.hidden = img.hidden = !input.files.length;
    if (!img.hidden) img.src = URL.createObjectURL(input.files[0]);
  };
  const changed = () => input.dispatchEvent(new Event("change", { bubbles: true }));
  remove.onclick = () => {
    input.value = "";
    changed();
  };
  input.onchange = update;
  const form = input.form;
  form.ondragover = (e) => e.preventDefault();
  form.ondrop = (e) => {
    e.preventDefault();
    const files = e.dataTransfer.files;
    if (
      files.length === 1 &&
      ["image/jpeg", "image/png", "image/webp"].includes(files[0].type)
    ) {
      input.files = files;
      changed();
    }
  };
}
export async function compress(form) {
  const file = form.get("file");
  if (!file?.size) {
    form.delete("file");
    return;
  }
  if (file.size < 1024 * 1024) return;
  if (file.size > 15 * 1024 * 1024)
    throw Error("تصویر بزرگ‌تر از 15 مگابایت است.");
  const picture = await createImageBitmap(file);
  try {
    const scale = Math.min(1, 2400 / Math.max(picture.width, picture.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(picture.width * scale);
    canvas.height = Math.round(picture.height * scale);
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(picture, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) =>
      canvas.toBlob(resolve, "image/jpeg", 0.88),
    );
    if (blob && blob.size < file.size) form.set("file", blob, "receipt.jpg");
  } finally {
    picture.close();
  }
}
