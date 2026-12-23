export async function api(path, body) {
  const headers = { "X-PV": "1" };
  if (body && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  const r = await fetch("/api/v1/" + path, {
    method: body ? "POST" : "GET",
    headers,
    body,
    cache: "no-store",
  });
  if (r.status === 403) location.reload();
  const result = await r.json().catch(() => ({}));
  if (r.status === 428) {
    await ownerCheck(result.otp);
    throw Error("هویت تأیید شد. برای انجام عملیات دوباره ثبت را بزنید.");
  }
  if (!r.ok) throw Error(result.detail || "درخواست انجام نشد");
  return result;
}
// Bring what is on screen up to date with new markup, touching only what changed:
// focus, scrolling and running transitions survive a live refresh.
function morph(old, next) {
  if (old.nodeName !== next.nodeName || old.childNodes.length !== next.childNodes.length)
    return old.replaceWith(next);
  if (old.nodeType !== 1) {
    if (old.data !== next.data) old.data = next.data;
    return;
  }
  for (const { name, value } of next.attributes)
    if (old.getAttribute(name) !== value) old.setAttribute(name, value);
  if (!next.hasAttribute("disabled")) old.removeAttribute("disabled");
  const parts = [...next.childNodes];
  [...old.childNodes].forEach((node, i) => morph(node, parts[i]));
}
export function refresh(el, html) {
  const box = document.createElement("template");
  box.innerHTML = html.trim();
  if (el && box.content.firstElementChild) morph(el, box.content.firstElementChild);
}
export const money = (x) => Number(x).toLocaleString("en-US") + " تومان";
export const date = (x) =>
  new Date(x * 1000).toLocaleDateString("fa-IR-u-ca-persian-nu-latn", {
    timeZone: "Asia/Tehran",
  }) +
  " · " +
  new Date(x * 1000).toLocaleTimeString("en-GB", {
    timeZone: "Asia/Tehran",
    hour: "2-digit",
    minute: "2-digit",
  });
export function bind(form, submit) {
  form.onsubmit = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    const button = form.querySelector("[type=submit]");
    if (button.disabled) return;
    const values = new FormData(form);
    button.disabled = true;
    try {
      await submit(values);
    } catch (err) {
      form.querySelector("output").textContent = err.message;
    } finally {
      button.disabled = false;
    }
  };
}
export function fields(items, esc) {
  return items
    .map(
      ([name, label, type = "text", value = "", attrs = ""]) =>
        '<label class="field"><span>' +
        label +
        '</span><span class="input"><input name="' +
        name +
        '" type="' +
        type +
        '" value="' +
        esc(String(value)) +
        '" ' +
        attrs +
        "></span></label>",
    )
    .join("");
}
// Label/value rows for dialogs. Values are HTML; empty rows are skipped.
export const facts = (rows) =>
  '<dl class="facts">' +
  rows
    .filter((row) => row && row[1] !== "" && row[1] != null)
    .map(([label, value]) => "<div><dt>" + label + "</dt><dd>" + value + "</dd></div>")
    .join("") +
  "</dl>";
// The native file control follows the browser language, so it is wrapped here.
export const fileField = (label, attrs, name = "file") =>
  '<label class="filePick"><span>' +
  label +
  '</span><input type="file" name="' +
  name +
  '" ' +
  attrs +
  "><b>انتخاب فایل</b><small>فایلی انتخاب نشده است</small></label>";
document.addEventListener("change", (e) => {
  const box = e.target.closest?.(".filePick");
  if (box)
    box.querySelector("small").textContent =
      e.target.files[0]?.name || "فایلی انتخاب نشده است";
});
export const form = (html, label = "ثبت") =>
  '<form id="pvOnline" class="stack">' +
  html +
  '<output role="alert"></output><button type="submit" class="btn btn-primary">' +
  label +
  "</button></form>";
export const bindModal = (fn) => bind(document.querySelector("#pvOnline"), fn);
addEventListener("pagehide", () => document.body.replaceChildren());
addEventListener("pageshow", (e) => {
  if (e.persisted) location.reload();
});

export async function ownerCheck(otp) {
  const dialog = document.createElement("dialog");
  dialog.innerHTML =
    "<h2>تأیید هویت مالک</h2>" +
    form(
      '<label class="field">رمز مالک<input type="password" name="password" required autocomplete="current-password"></label>' +
        (otp
          ? '<label class="field">کد دومرحله‌ای<input name="otp" required inputmode="numeric" autocomplete="one-time-code"></label>'
          : ""),
      "تأیید",
    );
  dialog.querySelector("form").removeAttribute("id");
  document.body.append(dialog);
  dialog.showModal();
  try {
    await new Promise((resolve, reject) => {
      dialog.addEventListener("cancel", () => reject(Error("عملیات لغو شد.")), {
        once: true,
      });
      bind(dialog.querySelector("form"), async (fields) => {
        await api("admin/reauth", Object.fromEntries(fields));
        resolve();
      });
    });
  } finally {
    dialog.close();
    dialog.remove();
  }
}
