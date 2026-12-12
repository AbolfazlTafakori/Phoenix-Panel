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
export const money = (x) => Number(x).toLocaleString("en-US") + " تومان";
export const date = (x) =>
  new Date(x * 1000).toLocaleString("fa-IR-u-ca-persian-nu-latn", {
    timeZone: "Asia/Tehran",
    hour12: false,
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
      ([name, label, type = "text", value = ""]) =>
        '<label class="field"><span>' +
        label +
        '</span><span class="input"><input name="' +
        name +
        '" type="' +
        type +
        '" value="' +
        esc(String(value)) +
        '"></span></label>',
    )
    .join("");
}
export const form = (html) =>
  '<form id="pvOnline" class="stack">' +
  html +
  '<output role="alert"></output><button type="submit" class="btn btn-primary">ثبت</button></form>';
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
