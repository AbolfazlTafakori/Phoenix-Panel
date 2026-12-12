// UI primitives. Dynamic strings are encoded at the HTML boundary.
// This is an offline sandbox. Demo identities, rates and decisions are local.
// For production, move authorization, credentials, the ledger and provisioning
// to trusted server endpoints. The views call ApiAdapter and PaymentAdapter.
const $ = (s, root = document) => root.querySelector(s),
  $$ = (s, root = document) => [...root.querySelectorAll(s)];
const app = $('#app'),
  modal = $('#dialog'),
  badge = $('link[rel="icon"]').href;
const esc = (v) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const digits = (s) => String(s ?? '').replace(/[\u06F0-\u06F9\u0660-\u0669]/g, (x) => x.charCodeAt(0) & 15);
const n = (v) => Number(v).toLocaleString('en-US'),
  money = (v) => n(v) + ' تومان',
  date = (t) =>
    new Date(t).toLocaleString('fa-IR-u-nu-latn', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
const DAY = 86400000,
  id = (prefix = 'PV') =>
    prefix +
    '-' +
    Array.from(crypto.getRandomValues(new Uint8Array(5)), (x) => x.toString(16).padStart(2, '0'))
      .join('')
      .toUpperCase();
const icon = (name, size = 19) =>
  name
    ? `<svg class="ico" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || ''}</svg>`
    : '';
const btnTheme = (cl) => {
  const keys = cl.split(' ');
  if (keys.some((k) => k.startsWith('btn-') || k === 'bare')) return cl;
  return (
    cl +
    ' ' +
    (keys.includes('primary')
      ? 'btn-primary'
      : keys.includes('danger')
        ? 'btn-danger'
        : keys.includes('good')
          ? 'btn-emerald'
          : keys.includes('accent')
            ? 'btn-cyan'
            : 'btn-glass')
  );
};
const btn = (a, label, i = '', cl = '', key = '', extra = '') =>
  `<button type="button" class="btn ${btnTheme(cl)}" data-a="${a}" data-id="${esc(key)}" ${extra}>${icon(i)}${esc(label)}</button>`;
const mini = (a, label, i, key = '', cl = '', extra = '') =>
  btn(a, '', i, 'mini ' + cl, key, `title="${esc(label)}" aria-label="${esc(label)}" ${extra}`);
const submit = (label, i = 'check', cl = 'primary') =>
  `<button type="submit" class="btn ${btnTheme(cl)}">${icon(i)}${esc(label)}</button>`;
const pill = (v, c = 'cyan', i = '') => `<span class="pill pill-${c} ${c}">${icon(i, 15)}${esc(v)}</span>`;
const row = (a, b) => `<div class="row"><span class="dim">${esc(a)}</span><strong>${b}</strong></div>`;
const mono = (x) => `<bdi class="mono" dir="ltr">${esc(x)}</bdi>`;
const copyBox = (x, display = x) =>
  `<div class="copybox">${mono(display)}${mini('copy', 'کپی', 'copy', x)}</div>`;
const check = (k, l, v = false, attr = '') =>
  `<label class="check"><input type="checkbox" name="${k}" ${v ? 'checked' : ''} ${attr}><span>${esc(l)}</span></label>`;
const visualValue = (key, v) =>
  [
    'fullName',
    'contact',
    'title',
    'name',
    'number',
    'label',
    'note',
    'description',
    'message',
    'notice',
    'capacity',
    'tag',
    'location',
    'q',
    'a',
    'rules',
    'features',
    'techNotes',
  ].includes(key)
    ? digits(v)
    : v;
const field = (key, label, v = '', attr = '', i = '', ph = '') =>
  `<label class="field"><span>${esc(label)}</span><span class="input ${i ? 'withIcon' : ''}">${icon(i)}<input name="${key}" value="${esc(visualValue(key, v))}" placeholder="${esc(digits(ph))}" ${attr.includes('maxlength=') ? '' : 'maxlength="240"'} ${attr}>${attr.includes('password') ? mini('eye', 'نمایش رمز عبور', 'eye', '', 'bare') : ''}</span></label>`;
const numField = (k, l, v, min = 0, max = 999999999) =>
  field(k, l, v, `required type="number" dir="ltr" min="${min}" max="${max}" step="1"`);
const area = (key, l, v = '', r = 3, attr = '') =>
  `<label class="field"><span>${esc(l)}</span><textarea rows="${r}" name="${key}" maxlength="4200" ${attr}>${esc(visualValue(key, v))}</textarea></label>`;
const select = (key, l, opts, v = '', attr = '') =>
  `<label class="field">${l ? '<span>' + esc(l) + '</span>' : ''}<select name="${key}" aria-label="${esc(l || key)}" ${attr}>${opts.map(([a, b]) => `<option value="${esc(a)}" ${v === a ? 'selected' : ''}>${esc(b)}</option>`).join('')}</select></label>`;
const msg = (s, c = 'amber', i = 'info') => `<div class="notice ${c}">${icon(i)}<div>${esc(s)}</div></div>`;
const empty = (title, html = '', i = 'inbox') =>
  `<div class="empty">${icon(i, 35)}<h3>${esc(title)}</h3>${html}</div>`;
const faq = (arr) =>
  arr
    .map((x) => `<details><summary>${esc(x.q)}${icon('chevron-down')}</summary><p>${esc(x.a)}</p></details>`)
    .join('');
const assert = (ok, text) => {
  if (!ok) throw new Error(text);
};
const actions = {},
  forms = {},
  Views = {};
function toast(t, kind = 'emerald') {
  $$('.toast').forEach((t) => t.remove());
  const div = document.createElement('div');
  div.className = 'toast toast-item ' + kind;
  div.innerHTML = '<span>' + esc(t) + '</span><span class="toast-bar"></span>';
  (modal.open ? modal : document.body).append(div);
  div.setAttribute('role', 'status');
  setTimeout(() => div.remove(), 3200);
}
function fail(err) {
  toast(err.message || 'عملیات انجام نشد. اطلاعات را بررسی کنید.', 'crimson');
}
function show(title, html, large = false) {
  if (!modal.open) holdNav(title);
  modal.className = large ? 'wide' : '';
  modal.innerHTML = `<div class="dlgHead"><h2 id="modalName">${esc(title)}</h2>${mini('close', 'بستن', 'x', '', 'bare')}</div><div class="dlgBody stack">${html}</div>`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
function closeDlg() {
  modal.close();
  modal.innerHTML = '';
  onConfirm = null;
  pairTicket = null;
  releaseNav();
}
modal.addEventListener('cancel', (e) => {
  e.preventDefault();
  closeDlg();
});
let onConfirm;
function ask(l, t, fn, ok = 'تأیید', warn = true) {
  onConfirm = fn;
  show(
    l,
    `<p>${esc(t)}</p><div class="actions">${btn('accept', ok, 'check', warn ? 'danger' : 'primary')}${btn('close', 'انصراف')}</div>`,
  );
}
Object.assign(actions, {
  close: closeDlg,
  accept: () => onConfirm(),
  eye: (_, el) => {
    const f = el.previousElementSibling;
    f.type = f.type === 'password' ? 'text' : 'password';
    el.innerHTML = icon(f.type === 'password' ? 'eye' : 'eye-off');
    el.setAttribute('aria-label', f.type === 'password' ? 'نمایش رمز عبور' : 'پنهان کردن رمز عبور');
    el.title = el.getAttribute('aria-label');
  },
  async copy(v) {
    try {
      await navigator.clipboard.writeText(v);
    } catch {
      const t = document.createElement('textarea');
      t.value = v;
      (modal.open ? modal : app).append(t);
      t.select();
      const ok = document.execCommand('copy');
      t.remove();
      assert(ok, 'متن را انتخاب و کپی کنید.');
    }
    toast('کپی شد');
  },
});
function qr(v) {
  const code = qrcode(0, 'M');
  qrcode.stringToBytes = qrcode.stringToBytesFuncs['UTF-8'];
  code.addData(v);
  code.make();
  return `<div class="qr" dir="ltr">${code.createSvgTag({ cellSize: 6, margin: 24, scalable: true })}</div>`;
}
const trimForm = (f) =>
  Object.fromEntries(
    Array.from(new FormData(f), ([k, v]) => [
      k,
      typeof v === 'string' && !['password', 'phrase', 'repeatPhrase'].includes(k) ? v.trim() : v,
    ]),
  );
function mayUse(key, form = false) {
  const u = me();
  if (isAdmin() && !impersonated) return true;
  if (u?.role === 'user' && u.status === 'approved' && !db.settings.maintenance)
    return !form || !['login', 'register'].includes(key);
  if (form) return !u && ['login', 'register'].includes(key);
  return (
    ['close', 'help', 'terms', 'logout', 'home'].includes(key) ||
    (!u && ['authTab', 'eye'].includes(key)) ||
    (view === 'pending' && u?.status === 'pending' && key === 'copy')
  );
}
document.addEventListener('click', async (e) => {
  const el = e.target.closest('button[data-a]');
  if (!el || el.disabled) return;
  e.preventDefault();
  if (!mayUse(el.dataset.a)) return;
  try {
    await actions[el.dataset.a](el.dataset.id, el);
  } catch (err) {
    fail(err);
  }
});
document.addEventListener('submit', async (e) => {
  e.preventDefault();
  const f = e.target;
  if (f.dataset.busy || !mayUse(f.id, true)) return;
  const data = trimForm(f);
  for (const x of f.querySelectorAll('[required]'))
    if (typeof x.value === 'string' && !x.value.trim()) {
      x.focus();
      toast('فیلدهای ضروری را کامل کنید.', 'crimson');
      return;
    }
  f.dataset.busy = '1';
  try {
    await forms[f.id](data, f);
  } catch (err) {
    fail(err);
  } finally {
    delete f.dataset.busy;
  }
});
modal.addEventListener('click', (e) => {
  if (e.target === modal) {
    const r = modal.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) closeDlg();
  }
});

