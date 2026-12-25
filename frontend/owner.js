import { renderBots } from "./bots.js";
import { renderReport } from "./reports.js";
import { api, money, date, bindModal, facts, fields, fileField, form, ownerCheck, refresh } from "./api.js";
const pages = {
  admin: "نمای کلی", users: "کاربران", services: "سرویس‌ها", catalog: "پلن‌ها و قوانین",
  panels:"پنل‌های تأمین‌کننده", finance: "امور مالی", lessons: "آموزش‌ها", telegram: "ربات تلگرام",
  automation: "اتوماسیون", crisis: "مدیریت بحران", backup: "پشتیبان‌گیری",
};
const types = {
  type: "نوع سرویس",
  plan: "پلن",
  card: "کارت",
  crypto: "رمزارز",
  coupon: "کوپن",
  lesson: "آموزش",
  settings: "تنظیمات",
};
const labels = {coin:"رمزارز و شبکه",live:"نرخ لحظه‌ای بازار",markup:"حاشیهٔ امن نرخ (درصد)",verify:"تأیید خودکار از روی شبکه",observe:"بررسی با ناظر رمزارز",asset:"شناسه دارایی یا قرارداد",confirmations:"تعداد تأیید",webhook:"ارسال رویداد به مقصد مجاز",
  type_id: "شناسه نوع سرویس",
  color: "رنگ",
  steps: "مراحل (هر خط یک مرحله)",
  target: "مقصد آموزش",
  unique_price: "مبلغ یکتای کارت",
  reconciled: "تطبیق دستی انجام شد",
  private_note: "یادداشت محرمانه مالی",
  warn: "روزهای هشدار",
  usage: "درصد مصرف هشدار",
  announcement: "اطلاعیه",
  priority: "سطح info / warning / critical",
  section: "دسته",
  faq: "پرسش و پاسخ",
  tag: "برچسب",
  old_price: "قیمت قبلی",
  position: "ترتیب",
  auto: "تحویل از موجودی",
  fullName: "نام کامل",
  internal_note: "یادداشت محرمانه",
  plan: "شناسه پلن",
  id: "شناسه",
  title: "عنوان",
  price: "قیمت یا نرخ تومان",
  days: "مدت (روز؛ 0 نامحدود)",
  user_limit: "سقف کاربر (0 نامحدود)",
  gb: "حجم GB",
  percent: "درصد",
  limit: "حد مصرف",
  body: "متن",
  destination: "مقصد",
  network: "شبکه",
  precision: "اعشار",
  rules: "نسخه و متن قوانین",
  uid: "شناسه عضو",
  reason: "دلیل",
  delta: "مبلغ (تومان؛ منفی برای کسر)",
  credential: "اطلاعات تحویل",
  used: "مصرف بایت",
  enabled: "فعال",
  username_template: "قالب نام کاربری (اختیاری؛ {buyer} و {order})",
  video: "ویدیو (لینک آپارات/یوتیوب یا mp4)",
  reseller_meter: "متر پنل نمایندگی",
  user_mode: "شیوهٔ شمارش کاربر",
  sale_max_days: "سقف مدت کاربر (0 آزاد)",
  unlimited_traffic: "حجم نامحدود",
  device_limit: "تعداد دستگاه هم‌زمان",
  features: "ویژگی‌ها (هر خط یک مورد)",
  important_notice: "نکتهٔ مهم (هشدار برجسته)",
  registration: "ثبت نام",
  sales: "فروش",
  maintenance: "تعمیرات",
  paused: "تعلیق",
  refund: "استرداد به کیف پول",
  cap: "ظرفیت فروش (0 = بدون سقف)",
  agents: "فقط برای همکاران فروش",
  after: "پیام بعد از خرید",
};
// Wording that only makes sense for one kind of record.
const kindLabels = {
  plan: { price: "قیمت (تومان)" },
  card: { title: "نام بانک و صاحب کارت", destination: "شماره کارت" },
  crypto: {
    title: "نام رمزارز", destination: "آدرس کیف پول", price: "نرخ هر واحد (تومان)", precision: "تعداد رقم اعشار",
    asset: "شناسه دارایی یا قرارداد (برای بررسی خودکار)", confirmations: "تعداد تأیید شبکه (برای بررسی خودکار)",
  },
  coupon: { id: "کد تخفیف (حروف لاتین، عدد، - و _)", title: "عنوان (فقط برای مدیر)", percent: "درصد تخفیف", limit: "حداکثر تعداد استفاده", each: "سقف استفادهٔ هر نفر (0 = بدون سقف)", agents: "فقط برای همکاران فروش" },
  lesson: { body: "توضیح" },
};
const targets = {
  "": "بدون مقصد", home: "صفحه اصلی", hub: "میز کار", orders: "سفارش‌های من", config: "خرید کانفیگ",
  panel: "خرید پنل", "renew-config": "تمدید کانفیگ", "renew-panel": "تمدید پنل",
};
const payMethods = { gateway: "درگاه پرداخت", card: "کارت‌به‌کارت", crypto: "رمزارز", wallet: "کیف پول" };
// The same names as chains.COINS; "" is a coin the owner prices and confirms by hand.
const coinChoices = {
  "usdt-tron": ["تتر USDT · ترون (TRC20)", "T…"], "usdt-bsc": ["تتر USDT · BSC (BEP20)", "0x…"], "usdt-ton": ["تتر USDT · TON", "UQ…"],
  trx: ["ترون TRX", "T…"], bnb: ["بی‌ان‌بی BNB · BSC (BEP20)", "0x…"], gram: ["گرام GRAM (تون‌کوین) · TON", "UQ…"],
  "": ["رمزارز دیگر (دستی)", ""],
};
const explorers = { tron: "https://tronscan.org/#/transaction/", trx: "https://tronscan.org/#/transaction/", bsc: "https://bscscan.com/tx/",
  bnb: "https://bscscan.com/tx/", ton: "https://tonviewer.com/transaction/", gram: "https://tonviewer.com/transaction/" };
const explorer = (coin, txid) => explorers[coin.split("-").pop()] + encodeURIComponent(txid);
const defs = {
  type: { tag: "", body: "", features: [], important_notice: "", color: "#FF0000", position: 0 },
  plan: {
    type_id: "",
    section: "",
    faq: "",
    tag: "",
    old_price: 0,
    position: 0,
    price: 0,
    days: 30,
    gb: 1,
    user_limit: 0,
    body: "",
    rules: "1",
    username_template: "",
    reseller_meter: "traffic",
    user_mode: "open",
    sale_max_days: 0,
    unlimited_traffic: false,
    device_limit: 1,
    cap: 0,
    agents: false,
    after: "",
  },
  lesson: { body: "", steps: "", video: "", section: "", target: "", position: 0 },
  coupon: { percent: 20, limit: 1, each: 0, agents: false },
  card: { destination: "" },
  crypto: { coin: "usdt-tron", destination: "", network: "", price: 1, precision: 6, asset: "", confirmations: 12, live: true, markup: 0, verify: true },
  settings: {observe:false,webhook:false,
    unique_price: true,
    warn: 5,
    usage: 80,
    announcement: "",
    priority: "info",
    auto: false,
    registration: true,
    sales: true,
    maintenance: false,
  },
};
const modules = {
  panels:["پنل‌های تأمین‌کننده","server"],
  admin: ['داشبورد مدیریت', 'layout-dashboard'],
  finance: ['مرکز مالی', 'wallet-cards'],
  users: ['مدیریت کاربران', 'users-round'],
  services: ['مدیریت سرویس‌ها', 'server'],
  catalog: ['پلن‌ها و قوانین', 'layers'],
  lessons: ['مدیریت آموزش‌ها', 'book-open'],
  telegram: ['ربات تلگرام', 'send'],
  automation: ['اتوماسیون', 'workflow'],
  crisis: ['مدیریت بحران', 'siren'],
  backup: ['پشتیبان‌گیری', 'database-backup'],
};
export async function start({ actions, show, esc, btn, app, icon, pvMark, badge, subject, table, ownerPanel, applyMemberFilter }) {
  app.innerHTML = `<div class="ops">
    <button class="navShade" data-a="drawer" aria-label="بستن فهرست" tabindex="-1"></button>
    <aside class="rail" id="adminNav" aria-label="مدیریت">
      <div class="railTop"><button class="brand" data-a="ownerPage" data-id="admin" aria-label="فونیکس وریفای">${pvMark()}</button>
      <button class="toolIcon closeRail" data-a="drawer" aria-label="بستن فهرست">${icon("x",19)}</button></div>
      <nav class="railNav" aria-label="بخش‌های مدیریت"></nav>
      <div class="railBottom"><div class="profile"><span class="avatar">${icon("shield-check",20)}</span><div><strong>${esc(subject.fullName)}</strong><small>مدیر کل</small></div>
      <button data-a="logout" class="toolIcon" aria-label="خروج از حساب">${icon("log-out",19)}</button></div></div>
    </aside><div class="opsBody"><header class="opsBar"><div class="bread">
      <button data-a="drawer" class="toolIcon" aria-label="فهرست مدیریت" aria-controls="adminNav">${icon("panel-right",19)}</button><i class="barSep"></i>
      <button class="omni" data-a="findAny">${icon("search",19)}<span>جستجوی کاربر، سرویس یا سفارش</span><kbd dir="ltr">Ctrl K</kbd></button>
      </div><div class="barTools"><time class="today">${icon("calendar-days",17)}${new Date().toLocaleDateString("fa-IR-u-nu-latn")}</time></div></header>
      <main class="opsMain"><div class="pageTop"><div><h1></h1><p></p></div><div class="actions"></div></div><div id="memberHost" hidden></div><section id="ownerContent" style="display:contents"></section></main>
    </div></div>`;
  app.querySelector("[data-badge]").src = badge;
  const nav = app.querySelector(".railNav"), main = app.querySelector("#ownerContent");
  const mobile = matchMedia("(max-width:1000px)");
  function closeDrawer() {
    document.body.classList.remove("drawer-on");
    app.querySelector(".opsBody").inert = false;
  }
  actions.drawer = () => {
    if (mobile.matches) {
      const open = document.body.classList.toggle("drawer-on");
      app.querySelector(".opsBody").inert = open;
      app.querySelector(open ? ".closeRail" : ".bread button").focus();
    } else app.querySelector(".ops").classList.toggle("compact");
  };
  mobile.addEventListener("change", closeDrawer);
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && document.body.classList.contains("drawer-on")) actions.drawer();
  });
  const button = (act, label, id) => btn(act, label, "", "sm", id);
  const card = (title, body) =>
    '<div class="pvBox stack" style="padding:18px;overflow-wrap:anywhere"><h3>' +
    esc(title) +
    "</h3>" +
    body +
    "</div>";
  const list = (items, render) =>
    items.map(render).join("") || "موردی ثبت نشده است.";
  let data, op;
  const round = (value) => Number((Math.round(value * 100) / 100).toFixed(2)).toLocaleString("en-US");
  const planName = (id) => {
    const p = data.products.find((x) => x.kind === "plan" && x.id === id);
    if (!p) return id;
    const t = data.products.find((x) => x.kind === "type" && x.id === p.type_id);
    return (t ? t.title + " · " : "") + p.title;
  };
  const chip = (text, tone) => `<span class="pill pill-${tone} ${tone}">${text}</span>`;
  function edit(title, defaults, path, extra = {}, category = "", label = "ذخیره") {
    const names = { ...labels, ...kindLabels[extra.kind], ...(extra.action === "deliver" ? { reconciled: "مطمئنم این سرویس روی W-UI ساخته نشده است" } : {}) };
    const html = Object.entries(defaults)
      .sort((a, b) => (a[0] === "enabled") - (b[0] === "enabled"))
      .map(([k, v]) =>
        typeof v === "boolean"
          ? '<label><input type="checkbox" name="' +
            k +
            '" ' +
            (v ? "checked" : "") +
            ">" +
            names[k] +
            "</label>"
          : k === "id" && ["card", "crypto", "lesson"].includes(extra.kind)
            ? '<input type="hidden" name="id" value="' + esc(v || crypto.randomUUID()) + '">'
          : k === "plan"
            ? '<label class="field">پلن<select name="plan" required>' +
              data.products
                .filter((p) => p.kind === "plan")
                .map((p) => '<option value="' + esc(p.id) + '">' + esc(planName(p.id)) + "</option>")
                .join("") +
              "</select></label>"
          : k === "steps" || k === "body" || k === "faq" || k === "features" || k === "important_notice"
            ? '<label class="field">' +
              names[k] +
              '<textarea name="' +
              k +
              '">' +
              esc(Array.isArray(v) ? v.join("\n") : v) +
              "</textarea></label>"
            : k === "reseller_meter"
              ? '<label class="field">' +
                names[k] +
                '<select name="reseller_meter">' +
                [
                  ["traffic", "حجمی (ترافیک/TB)"],
                  ["users", "تعداد کاربر (مصرفی/unit spent)"],
                  ["time", "تعداد کاربر ماهانه (صندلی/seats)"],
                ]
                  .map(
                    ([val, txt]) =>
                      '<option value="' +
                      val +
                      '"' +
                      (val === v ? " selected" : "") +
                      ">" +
                      txt +
                      "</option>",
                  )
                  .join("") +
                "</select></label>"
            : k === "user_mode"
              ? '<label class="field">' +
                names[k] +
                '<select name="user_mode">' +
                [
                  ["open", "صندلی هم‌زمان (seats at once)"],
                  ["consumable", "واحد مصرفی (units spent)"],
                ]
                  .map(
                    ([val, txt]) =>
                      '<option value="' +
                      val +
                      '"' +
                      (val === v ? " selected" : "") +
                      ">" +
                      txt +
                      "</option>",
                  )
                  .join("") +
                "</select></label>"
            : k === "coin"
              ? '<label class="field">' + names[k] + '<select name="coin">' + Object.entries(coinChoices)
                  .map(([id, [text]]) => `<option value="${id}" ${id === v ? "selected" : ""}>${text}</option>`).join("") + "</select></label>"
            : k === "credential"
              ? deliveryFields(extra.kindOf || "config")
            : k === "target"
              ? '<label class="field">دکمهٔ پایان آموزش به کجا برود؟<select name="target">' +
                Object.entries(targets)
                  .map(
                    ([t, text]) =>
                      '<option value="' + t + '" ' + (t === v ? "selected" : "") + ">" + text + "</option>",
                  )
                  .join("") +
                "</select></label>"
              : fields(
                  [
                    [
                      k,
                      names[k],
                      typeof v === "number" ? "number" : "text",
                      v,
                      ["id", "title", "destination", "uid", "credential", "fullName"].includes(k)
                        ? "required" +
                          (k === "id" && extra.kind === "coupon"
                            ? ' dir="ltr" pattern="[a-zA-Z0-9_\\-]{1,60}"' + (v ? " readonly" : "")
                            : "")
                        : "",
                    ],
                  ],
                  esc,
                ),
      )
      .join("");
    show(
      title,
      form(
        (category ? '<div class="catalogFields">' : "") + html +
          (category
            ? '<label class="field">دسته سرویس<select name="category"><option value="config">کانفیگ</option><option value="panel" ' +
              (category === "panel" ? "selected" : "") +
              ">پنل</option></select></label></div>"
            : ""),
        label,
      ),
    );
    const planPick = document.querySelector('#pvOnline [name="plan"]');
    if (planPick && "credential" in defaults) {
      const sync = () => switchDelivery(data.products.find((p) => p.kind === "plan" && p.id === planPick.value)?.category);
      planPick.onchange = sync;
      sync();
    }
    if (category) arrangeCatalogEditor(extra.kind, defaults, category);
    if (extra.kind === "crypto") arrangeWallet();
    enhanceVideoField();
    bindModal(async (f) => {
      const body = { ...extra };
      delete body.kindOf;
      for (const [k, v] of Object.entries(defaults))
        body[k] =
          typeof v === "boolean"
            ? f.has(k)
            : typeof v === "number"
              ? Number(f.get(k))
              : Array.isArray(v)
                ? (f.get(k) || "").split("\n").map((x) => x.trim()).filter(Boolean)
                : k === "credential" ? readDelivery(f, path) : f.get(k);
      if (category) body.category = f.get("category");
      await api("admin/" + path, body);
      location.reload();
    });
  }
  // Connection details are stored as text, one item per line; the member page
  // shows https lines as subscriptions and the others as direct configs.
  const deliveryFields = (kind) => {
    const group = (name, html) => `<fieldset class="delivery" data-kind="${name}" ${name === kind ? "" : "hidden disabled"}>${html}</fieldset>`;
    return group("config",
        fields([["subscription", "لینک سابسکریپشن", "url", "", 'dir="ltr" placeholder="https://" pattern="https?://.+"']], esc) +
        '<label class="field"><span>کانفیگ مستقیم (هر خط یک کانفیگ)</span><textarea name="direct" rows="4" dir="ltr" placeholder="vless://"></textarea></label>' +
        '<p class="dim">هرکدام را لازم دارید پر کنید؛ اگر هر دو باشد، کاربر هر دو را می‌بیند.</p>') +
      group("panel",
        fields([
          ["address", "آدرس ورود پنل", "url", "", 'dir="ltr" placeholder="https://" pattern="https?://.+" required'],
          ["login", "نام کاربری", "text", "", 'dir="ltr" autocomplete="off"'],
          ["secret", "رمز عبور", "text", "", 'dir="ltr" autocomplete="off"'],
        ], esc) + '<label class="field"><span>اطلاعات تکمیلی (اختیاری)</span><textarea name="note" rows="3" placeholder="مثلاً سقف کاربر، سرورها یا راه پشتیبانی"></textarea></label>' +
        '<p class="dim">کاربر همهٔ این‌ها را با دکمهٔ کپی در «سرویس‌های من» می‌بیند.</p>');
  };
  const switchDelivery = (kind = "config") =>
    document.querySelectorAll("#pvOnline .delivery[data-kind]").forEach((el) => {
      el.hidden = el.disabled = el.dataset.kind !== kind;
    });
  const readDelivery = (f, path) => {
    const value = ["subscription", "direct", "address", "login", "secret", "note"]
      .flatMap((k) => (f.get(k) || "").split("\n")).map((x) => x.trim()).filter(Boolean).join("\n");
    if (!value) throw Error("لینک سابسکریپشن یا کانفیگ مستقیم را وارد کنید.");
    // They are kept line by line, so what comes later needs what is before it.
    if ((f.get("secret") || f.get("note")?.trim()) && !f.get("login")?.trim()) throw Error("نام کاربری پنل را هم وارد کنید.");
    if (f.get("note")?.trim() && !f.get("secret").trim()) throw Error("رمز عبور پنل را هم وارد کنید.");
    const max = path.startsWith("transfer/") ? 1200 : path === "stock" ? 1600 : 1800;
    if (new TextEncoder().encode(value).length > max) throw Error("اطلاعات اتصال طولانی است؛ تعداد کانفیگ‌ها را کمتر کنید یا لینک سابسکریپشن بدهید.");
    return value;
  };
  async function uploadMedia(file) {
    const body = new FormData();
    body.append("file", file);
    const send = () =>
      fetch("/api/v1/admin/media", {
        method: "POST",
        headers: { "X-PV": "1" },
        body,
        cache: "no-store",
      });
    let r = await send();
    if (r.status === 428) {
      await ownerCheck((await r.json().catch(() => ({}))).otp);
      r = await send();
    }
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(j.detail || "آپلود ناموفق بود");
    return j.url;
  }
  function enhanceVideoField() {
    const field = document.querySelector('#pvOnline [name="video"]');
    if (!field) return;
    const wrap = document.createElement("div");
    wrap.className = "stack";
    wrap.style.marginTop = "6px";
    wrap.innerHTML =
      fileField("فایل ویدیو", 'accept="video/mp4,video/webm,video/ogg"', "") +
      '<button type="button" class="btn btn-glass btn-sm">آپلود فایل ویدیو (حداکثر ۳۰MB)</button>' +
      '<output role="status"></output>';
    field.closest("label").after(wrap);
    const [picker, button, out] = ["input", "button", "output"].map((s) =>
      wrap.querySelector(s),
    );
    button.onclick = async () => {
      const file = picker.files[0];
      if (!file) return void (out.textContent = "یک فایل انتخاب کنید.");
      button.disabled = true;
      out.textContent = "در حال آپلود…";
      try {
        field.value = await uploadMedia(file);
        out.textContent = "آپلود شد. برای ثبت، فرم را ذخیره کنید.";
      } catch (e) {
        out.textContent = e.message;
      } finally {
        button.disabled = false;
      }
    };
  }
  // A known coin needs only its address; the rest is for a coin entered by hand.
  function arrangeWallet() {
    const control = name => document.querySelector(`#pvOnline [name="${name}"]`);
    const row = name => control(name).closest("label");
    const only = (name, shown) => { row(name).hidden = !shown; };
    const note = document.createElement("p");
    note.className = "dim";
    row("destination").after(note);
    row("title").before(row("coin"));
    control("destination").dir = "ltr";
    for (const [name, least, most] of [["markup", 0, 30], ["price", 1, 1000000000000], ["precision", 0, 18]])
      Object.assign(control(name), { min: least, max: most, step: 1 });
    const sync = () => {
      const coin = control("coin").value, live = control("live").checked;
      for (const name of ["title", "network", "precision", "asset", "confirmations"]) only(name, !coin);
      for (const name of ["live", "verify"]) only(name, !!coin);
      only("markup", !!coin && live);
      only("price", !coin || !live);
      // 1 is only the empty form's number, never a real rate.
      if (coin) control("price").value = live ? control("price").value || 1 : control("price").value === "1" ? "" : control("price").value;
      control("price").required = !coin || !live;
      if (coin) control("title").value = coinChoices[coin][0];
      else if (Object.values(coinChoices).some(x => x[0] === control("title").value)) control("title").value = "";
      control("destination").placeholder = coinChoices[coin][1];
      note.textContent = coin
        ? "فقط آدرس دریافت را وارد کنید؛ کلید خصوصی یا عبارت بازیابی هیچ‌وقت لازم نیست. آدرسی بگذارید که مال خودتان است، نه آدرس واریز صرافی که ممکن است عوض شود."
        : "نرخ و تأیید پرداخت این رمزارز با خودتان است.";
    };
    control("coin").onchange = control("live").onchange = sync;
    sync();
  }
  function arrangeCatalogEditor(kind, defaults, category) {
    const grid = document.querySelector("#pvOnline .catalogFields");
    const control = name => grid.querySelector(`[name="${name}"]`);
    const id = control("id");
    if (!id.value) id.value = crypto.randomUUID();
    id.readOnly = true;
    const groups = kind === "plan" ? [
      ["مشخصات پلن", ["title", "category", "type_id", "days", "gb", "unlimited_traffic", "device_limit", "user_limit", "reseller_meter", "user_mode", "sale_max_days", "price", "enabled"]],
      ["نمایش و قوانین", ["position", "tag", "section", "id", "body", "faq", "rules", "username_template"]],
      ["شرایط فروش", ["old_price", "cap", "after", "agents"]],
    ] : [
      ["مشخصات سرویس", ["title", "category", "tag", "body", "features", "important_notice", "enabled"]],
      ["تنظیمات نمایش", ["color", "position", "id"]],
    ];
    if (kind === "plan") {
      const field = control("type_id").closest("label");
      const select = document.createElement("select");
      select.name = "type_id";
      field.replaceChildren("نوع سرویس", select);
      const populate = value => {
        select.replaceChildren(new Option("بدون نوع", ""));
        for (const t of data.products.filter(p => p.kind === "type" && p.category === value))
          select.add(new Option(t.title, t.id));
      };
      populate(category);
      select.value = defaults.type_id;
      const limitField = control("user_limit").closest("label");
      const deviceField = control("device_limit").closest("label");
      const unlimitedField = control("unlimited_traffic").closest("label");
      const only = (name, shown) => (control(name).closest("label").hidden = !shown);
      const byCategory = (cat) => {
        const panel = cat === "panel", metered = control("reseller_meter").value !== "traffic";
        limitField.hidden = !panel;
        deviceField.hidden = panel;
        unlimitedField.hidden = panel;
        only("reseller_meter", panel);
        only("sale_max_days", panel);
        only("user_mode", panel && metered);
        only("gb", panel ? !metered : !control("unlimited_traffic").checked);
      };
      for (const name of ["reseller_meter", "unlimited_traffic"])
        control(name).addEventListener("change", () => byCategory(control("category").value));
      byCategory(category);
      control("category").onchange = e => {
        populate(e.target.value);
        byCategory(e.target.value);
      };
    } else {
      control("color").type = "color";
    }
    const nav = document.createElement("div");
    nav.className = "catalogSteps";
    grid.before(nav);
    const panels = groups.map(([title, names]) => {
      const pane = document.createElement("div");
      pane.className = "catalogPane";
      for (const name of names) pane.append(control(name).closest("label"));
      grid.append(pane);
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = title;
      nav.append(button);
      return {pane, button};
    });
    function activate(active) {
      for (const item of panels) {
        item.pane.hidden = item !== active;
        item.button.setAttribute("aria-pressed", String(item === active));
      }
    }
    for (const item of panels) item.button.onclick = () => activate(item);
    // A required field on the other tab must be visible to show its message.
    grid.addEventListener("invalid", (e) => activate(panels.find((x) => x.pane.contains(e.target))), true);
    activate(panels[0]);
  }
  actions.resource = (key) => {
    const [kind, id] = key.split("/");
    const old = data.products.find((p) => p.kind === kind && p.id === id);
    const item = {
      id: kind === "settings" ? "main" : "",
      title: kind === "settings" ? types[kind] : "",
      enabled: true,
      ...defs[kind],
    };
    if (kind === "plan" && catalogTab === "panel") item.days = 0;
    if (old && kind === "crypto") Object.assign(item, { coin: "", live: false, verify: false });
    if (old) for (const k in item) item[k] = old[k] ?? item[k];
    edit(
      (old ? "ویرایش " : "ثبت ") + types[kind],
      item,
      "resources",
      { kind, version: old?.version || 0 },
      ["type", "plan"].includes(kind) ? old?.category || catalogTab : "",
    );
  };
  actions.credit = (uid) =>
    edit("تغییر موجودی کیف پول", { uid: uid || "", delta: 0, reason: "" }, "credit", {
      idem: crypto.randomUUID(),
    }, "", "ثبت تغییر");
  actions.compensate = () => {
    show(
      "جبران سرویس‌های فعال",
      form(
        fields(
          [
            ["days", "روز", "number", 0],
            ["gb", "حجم GB", "number", 0],
            ["reason", "دلیل"],
          ],
          esc,
        ),
        "پیش‌نمایش",
      ),
    );
    bindModal(async (f) => {
      const plan = await api("admin/preview", {
        days: Number(f.get("days")),
        gb: Number(f.get("gb")),
        reason: f.get("reason"),
      });
      show(
        "تأیید جبران برای " + plan.count + " سرویس",
        form("<p>دلیل: " + esc(f.get("reason") || "—") + "</p>", "اعمال جبران"),
      );
      bindModal(async () => {
        const result = await api("admin/compensate/" + plan.id, {});
        show(
          "نتیجه",
          Object.entries(result)
            .map(
              ([id, ok]) =>
                "<p>" +
                esc(id) +
                " · " +
                (ok ? "انجام شد" : "بدون تغییر") +
                "</p>",
            )
            .join(""),
        );
      });
    });
  };
  actions.transfer = (id) => {
    const s = data.services.find((s) => s.id === id);
    edit(
      "واگذاری " + s.title,
      { uid: "", credential: "" },
      "transfer/" + id,
      { previous: s.uid, kindOf: s.kind },
      "",
      "واگذاری سرویس",
    );
    document
      .querySelector("#pvOnline")
      .insertAdjacentHTML(
        "afterbegin",
        "<p>ابتدا اتصال قبلی را قطع و سرویس را تعلیق کنید، سپس شناسهٔ عضو جدید و مشخصات تازهٔ اتصال را وارد کنید.</p>",
      );
  };
  actions.person = async (id) => {
    const p = await api("admin/person/" + id);
    const services = data.services.filter((s) => s.uid === id);
    const orders = data.orders.filter((o) => o.uid === id);
    const section = (title, items, render) =>
      `<section><h3>${title} (${items.length})</h3>${items.length ? facts(items.map(render)) : '<p class="dim">موردی ثبت نشده است.</p>'}</section>`;
    show(
      "پروندهٔ " + p.fullName,
      facts([
        ["نام کاربری", esc(p.username)],
        ["شناسه عضو", '<bdi class="mono">' + esc(p.id) + "</bdi>"],
        ["شماره تماس", p.phone ? '<bdi dir="ltr">' + esc(p.phone) + "</bdi>" : ""],
        ["نام کاربری تلگرام", p.handle ? '<bdi dir="ltr">' + esc(p.handle) + "</bdi>" : ""],
        ["شناسه عددی تلگرام", esc(p.peer || "")],
        ["یادداشت محرمانه", esc(p.internal_note || "")],
        ["موجودی کیف پول", money(p.balance)],
      ]) +
        '<div class="actions">' +
        btn("editMember", "ویرایش حساب", "pencil", "sm", id) +
        btn("credit", "تغییر موجودی", "wallet", "sm", id) +
        (p.status === "approved" ? btn("grant", "اختصاص سرویس یا پنل", "plus", "sm primary", id) : "") +
        "</div>" +
        section("سفارش‌ها", orders, (o) => [
          esc(o.invoice.plan.title) + "<small>" + date(o.created) + "</small>",
          money(o.amount),
        ]) +
        section("سرویس‌ها", services, (s) => [
          esc(s.title),
          s.ends ? date(s.ends) : "زمان نامحدود",
        ]) +
        section("گردش کیف پول", p.ledger, (l) => [
          esc(l.reason),
          '<bdi dir="ltr">' + Number(l.delta).toLocaleString("en-US") + "</bdi> تومان",
        ]),
    );
  };
  // A volume, which need not be whole, in GB or TB. A panel's TB is 1024 GB, as in its plans.
  const volumeField = (label, factor) => `<label class="field"><span>${label}</span><span class="volume"><span class="input"><input name="gb" type="text" inputmode="decimal" dir="ltr" value="0" required autocomplete="off"></span>
    <select name="gbUnit" aria-label="واحد حجم"><option value="1">گیگابایت</option><option value="${factor}">ترابایت</option></select></span></label>`;
  const readVolume = (f) => {
    const text = String(f.get("gb")).trim().replace(/[۰-۹٠-٩]/g, (x) => x.charCodeAt(0) & 15).replace(/[٫/]/g, ".").replace(/[,٬\s]/g, "").replace("−", "-");
    if (!/^[+-]?(\d+\.?\d*|\.\d+)$/.test(text)) throw Error("حجم را به عدد بنویسید؛ مثلاً 2.45");
    return Math.round(Number(text) * Number(f.get("gbUnit")) * 1000) / 1000;
  };
  // The sections a service of this kind may be in, as one field of a form.
  const sections = (kind) => data.products.filter((p) => p.kind === "type" && p.category === kind);
  const sectionOf = (s) => {
    const order = data.orders.filter((o) => o.service_id === s.id && o.state === "approved").sort((a, b) => b.created - a.created)[0];
    return s.type || data.products.find((p) => p.kind === "plan" && p.id === order?.invoice.plan.id)?.type_id || "";
  };
  const sectionOptions = (kind, at) => (at === undefined ? '<option value="" selected disabled>یک دسته‌بندی انتخاب کنید</option>' : "") +
    sections(kind).map((t) => `<option value="${esc(t.id)}" ${t.id === at ? "selected" : ""}>${esc(t.title)}${t.enabled ? "" : " (غیرفعال)"}</option>`).join("") +
    `<option value="-" ${at === "" ? "selected" : ""}>بدون دسته‌بندی</option>`;
  // Hand a member a service or panel: built from a plan, moved from the accounts
  // W-UI already has, or typed in by hand.
  actions.grant = async (uid = "", from = "") => {
    const [{ bindings, panels }, person] = await Promise.all([api("admin/panels"), uid && api("admin/person/" + uid)]);
    const plans = data.products.filter((p) => p.kind === "plan" && p.enabled);
    const ready = (p) => data.stock.find((x) => x.plan === p.id)?.available || 0;
    const source = (p) =>
      bindings.some((b) => b.plan === p.id)
        ? [p.category === "panel" ? "پنل نماینده خودکار روی W-UI ساخته می‌شود." : "کاربر خودکار روی W-UI ساخته می‌شود و لینک سابسکریپشن می‌گیرد.", true]
        : p.category === "panel"
          ? ["این پلن به W-UI وصل نیست. آن را در «پنل‌های تأمین‌کننده» وصل کنید یا «ورود دستی» را انتخاب کنید.", false]
          : ready(p)
            ? [`از موجودی آماده تحویل می‌شود (${ready(p)} سرویس).`, true]
            : ["این پلن به W-UI یا موجودی آماده وصل نیست. آن را وصل کنید یا «ورود دستی» را انتخاب کنید.", false];
    let mode = from ? "move" : plans.some((p) => source(p)[1]) ? "auto" : "manual";
    const picker = person
      ? facts([["کاربر", esc(person.fullName) + ' <bdi class="mono">' + esc(person.username) + "</bdi>"]]) + `<input type="hidden" name="uid" value="${esc(uid)}">`
      : '<label class="field"><span>جستجوی کاربر</span><span class="input"><input id="grantFind" type="search" placeholder="نام، نام کاربری یا تماس"></span></label>' +
        '<label class="field">کاربر<select name="uid" required></select></label>';
    const option = (value, label) => `<option value="${esc(value)}">${esc(label)}</option>`;
    show(
      "اختصاص سرویس یا پنل",
      form(
        picker +
          `<div class="types grantModes">${[["auto", "ساخت خودکار", "server-cog"], ["move", "انتقال از W-UI", "arrow-left"], ["panel", "پنل ریسلر", "server"], ["manual", "ورود دستی", "pencil"]]
            .filter(([id]) => id !== "move" || panels.length).map(([id, label, glyph]) => btn("grantMode", label, glyph, "", id)).join("")}</div>` +
          `<fieldset class="delivery" data-mode="auto">${
            plans.length
              ? `<label class="field">پلن<select name="plan">${plans.map((p) => option(p.id, planName(p.id) + (p.category === "panel" ? " (پنل)" : ""))).join("")}</select></label>
                 <p class="dim" id="grantSource"></p>
                 <label class="field">برای<select name="service"></select></label>`
              : '<p class="dim">هنوز پلن فعالی ندارید؛ از «ورود دستی» استفاده کنید.</p>'
          }</fieldset>` +
          `<label class="field" id="grantSection">دسته‌بندی<select name="type" required></select></label>` +
          `<fieldset class="delivery" data-mode="move">
             <p class="dim">یوزر یا پنل ریسلری را که همین حالا روی W-UI دارد به حسابش وصل کنید. لینک، حجم و زمانش عوض نمی‌شود.</p>
             <div class="grantLimits"><label class="field">پنل W-UI<select name="panel">${panels.map((p) => option(p.id, p.title)).join("")}</select></label>
             <label class="field">نوع<select name="moveKind">${option("config", "یوزر (کانفیگ)")}${option("panel", "پنل ریسلر")}</select></label></div>
             <label class="field"><span>جستجو در W-UI</span><span class="input"><input id="moveFind" type="search" placeholder="نام یا یادداشت"></span></label>
             <div id="moveList" class="moveList" role="group" aria-label="حساب‌های W-UI"></div>
             <div class="delivery" id="moveSecret" hidden>${fields([["movePassword", "رمز ورود پنل ریسلر", "password", "", 'maxlength="200" autocomplete="new-password"']], esc)}
             <label><input type="checkbox" name="reset">این رمز روی W-UI هم به‌عنوان رمز تازه ثبت شود</label>
             <p class="dim">W-UI رمز فعلی را نشان نمی‌دهد. رمز فعلی را وارد کنید، یا با تیک بالا رمز تازه بگذارید. اگر خالی بماند، کاربر فقط آدرس و نام کاربری را می‌بیند.</p></div></fieldset>` +
          `<fieldset class="delivery" data-mode="manual">
             <label class="field">نوع<select name="kind">${option("config", "کانفیگ")}${option("panel", "پنل")}</select></label>
             ${fields([["title", "نام سرویس", "text", "", 'required maxlength="150"']], esc)}
             <div class="grantLimits">${fields([
               ["days", "مدت (روز؛ 0 نامحدود)", "number", 30, 'required min="0" max="3650"'],
             ], esc)}${volumeField("حجم (اعشاری هم می‌شود؛ 0 نامحدود)", 1000)}</div>${deliveryFields("config")}
             <p class="dim">سرویس همان لحظه به کاربر داده می‌شود. روی پنل چیزی ساخته نمی‌شود. مصرف پنل ریسلر فقط وقتی زنده است که در W-UI زیر ادمین سایت باشد.</p></fieldset>`,
        "اختصاص به کاربر",
      ),
    );
    const root = document.querySelector("#pvOnline"), get = (name) => root.querySelector(`[name="${name}"]`);
    const chosen = () => plans.find((p) => p.id === get("plan")?.value);
    const sync = () => {
      root.querySelectorAll("[data-mode]").forEach((el) => { el.hidden = el.disabled = el.dataset.mode !== mode; });
      root.querySelectorAll(".grantModes button").forEach((el) => {
        const on = el.dataset.id === (mode === "manual" && get("kind").value === "panel" ? "panel" : mode);
        el.classList.toggle("selected", on);
        el.setAttribute("aria-pressed", on);
      });
      switchDelivery(get("kind").value);
      // A plan brings its own section; anything else is asked for.
      const place = root.querySelector("#grantSection"), kind = get(mode === "move" ? "moveKind" : "kind").value;
      get("gbUnit").options[1].value = get("kind").value === "panel" ? 1024 : 1000;
      place.hidden = get("type").disabled = mode === "auto";
      if (place.dataset.kind !== kind) {
        place.dataset.kind = kind;
        get("type").innerHTML = sectionOptions(kind);
      }
      const plan = chosen();
      let blocked = mode === "auto" && !plan;
      if (plan) {
        const owned = data.services.filter((s) => s.uid === get("uid").value && s.kind === plan.category);
        const before = get("service").value;
        get("service").innerHTML = option("", plan.category === "panel" ? "پنل تازه" : "سرویس تازه") +
          owned.map((s) => option(s.id, "تمدید " + (s.label || s.title) + " · " + s.id.slice(0, 8))).join("");
        if (owned.some((s) => s.id === before)) get("service").value = before;
        const [text, works] = source(plan), renewing = !!get("service").value;
        root.querySelector("#grantSource").textContent = renewing ? "مدت و حجم این پلن به همان سرویس اضافه می‌شود." : text;
        blocked = mode === "auto" && !works && !renewing;
      }
      if (mode === "move") {
        const picked = root.querySelectorAll("[name=account]:checked").length;
        root.querySelector("#moveSecret").hidden = get("moveKind").value !== "panel" || !picked;
        blocked = !picked;
        submit.textContent = picked > 1 ? "انتقال " + picked + " سرویس به کاربر" : "انتقال به کاربر";
      } else submit.textContent = "اختصاص به کاربر";
      submit.disabled = blocked || !get("uid").value;
    };
    const submit = root.querySelector("button[type=submit]");
    let listed = "", search = 0;
    const loadAccounts = async () => {
      const host = root.querySelector("#moveList"), kind = get("moveKind").value, turn = ++search;
      const query = new URLSearchParams({ kind, q: root.querySelector("#moveFind").value.trim() });
      host.innerHTML = '<p class="dim">در حال دریافت از W-UI…</p>';
      sync();
      try {
        const { rows, total } = await api("admin/panels/" + encodeURIComponent(get("panel").value) + "/accounts?" + query);
        if (turn !== search) return;
        const size = (r, x) => (r.unit === 1 ? x : round(x / r.unit) + " GB");
        host.innerHTML = rows.map((r) => `<label class="${r.owner ? "taken" : ""}"><input type="${kind === "panel" ? "radio" : "checkbox"}" name="account" value="${esc(r.external)}" ${r.owner ? "disabled" : ""}>
          <span><b><bdi>${esc(r.title)}</bdi></b><small>${r.owner ? "وصل به " + esc(r.owner)
            : (r.unit === 1 ? "سقف " + r.capacity + " کاربر" : r.capacity ? size(r, r.used) + " از " + size(r, r.capacity) : "حجم نامحدود") +
              " · " + (r.ends ? "تا " + date(r.ends).split(" · ")[0] : "بدون پایان") + (r.paused ? " · متوقف" : "")}</small></span></label>`).join("") +
          (rows.length ? (total > rows.length ? `<p class="dim">${rows.length} مورد از ${total} مورد نمایش داده شد؛ برای بقیه جستجو کنید.</p>` : "")
            : '<p class="dim">چیزی پیدا نشد. ادمین W-UI فقط یوزرها و ریسلرهای زیر خودش را می‌بیند؛ اگر با حساب مالک ساخته شده‌اند، مالک باید یوزرها را در W-UI به این ادمین منتقل کند.</p>');
      } catch (e) {
        if (turn === search) host.innerHTML = '<p class="dim">' + esc(e.message) + "</p>";
      }
      sync();
    };
    const openMode = () => {
      if (mode !== "move" || !panels.length) return;
      const now = get("panel").value + get("moveKind").value;
      if (listed !== now) { listed = now; loadAccounts(); }
    };
    actions.grantMode = (id) => {
      mode = id === "panel" ? "manual" : id;
      if (mode === "manual") {
        get("kind").value = id === "panel" ? "panel" : "config";
        // The panel's own term is kept on W-UI; an end here would hide its sign-in from the reseller.
        get("days").value = id === "panel" ? 0 : 30;
      }
      sync();
      openMode();
    };
    let findTimer;
    root.querySelector("#moveFind").oninput = () => { clearTimeout(findTimer); findTimer = setTimeout(loadAccounts, 350); };
    if (from) get("panel").value = from;
    root.addEventListener("change", () => { sync(); openMode(); });
    const works = plans.find((p) => source(p)[1]);
    if (works) get("plan").value = works.id;
    sync();
    openMode();
    if (!person) {
      let timer;
      const load = async () => {
        const q = root.querySelector("#grantFind").value.trim();
        const { rows } = await api("admin/people?status=approved&q=" + encodeURIComponent(q));
        if (!root.isConnected || q !== root.querySelector("#grantFind").value.trim()) return;
        get("uid").innerHTML = rows.map((p) => option(p.id, p.fullName + " · " + p.username)).join("") ||
          '<option value="">کاربری پیدا نشد</option>';
        sync();
      };
      root.querySelector("#grantFind").oninput = () => { clearTimeout(timer); timer = setTimeout(load, 250); };
      await load();
    }
    const idem = crypto.randomUUID();
    bindModal(async (f) => {
      const who = f.get("uid");
      let done;
      if (mode === "auto") {
        const body = { uid: who, plan: f.get("plan"), idem };
        if (f.get("service")) body.service = f.get("service");
        done = await api("admin/provision", body);
      } else if (mode === "move") {
        const { linked } = await api("admin/panels/" + encodeURIComponent(f.get("panel")) + "/link", {
          uid: who, accounts: f.getAll("account"), type: f.get("type").replace(/^-$/, ""),
          ...(f.get("moveKind") === "panel" ? { password: f.get("movePassword"), reset: f.has("reset") } : {}),
        });
        show("انتقال از W-UI", `<p>${linked > 1 ? linked + " سرویس منتقل شد." : "منتقل شد."} کاربر همین حالا آن را در حساب خودش می‌بیند و می‌تواند تمدیدش کند.</p><div class="actions">${
          btn("moveWui", "انتقال بعدی", "arrow-left", "primary", f.get("panel"))}${btn("grantDone", "پایان", "check")}</div>`);
        return;
      } else {
        done = await api("admin/assign", {
          uid: who, kind: f.get("kind"), title: f.get("title").trim(), days: Number(f.get("days")), gb: readVolume(f),
          credential: readDelivery(f, "assign"), type: f.get("type").replace(/^-$/, ""), idem,
        });
      }
      // A panel that is on the W-UI the site knows is read from there at once.
      let live = "";
      if (mode === "manual" && f.get("kind") === "panel")
        live = await api("admin/services/" + done.service_id + "/join", {}).then(() => "مصرف این پنل مستقیم از W-UI خوانده می‌شود.", (e) => "مصرف زنده وصل نشد: " + e.message);
      const text = done.delivery === "delivered"
        ? "انجام شد. کاربر همین حالا سرویس را در حساب خودش می‌بیند."
        : done.queued
          ? "ثبت شد و پنل در حال ساخت آن است. معمولاً کمتر از یک دقیقه طول می‌کشد؛ نتیجه را در «امور مالی» ببینید."
          : "ثبت شد، ولی باید آن را از «امور مالی» دستی تحویل دهید.";
      show("اختصاص سرویس", `<p>${text}</p>${live ? `<p class="dim">${esc(live)}</p>` : ""}<div class="actions">${btn("grantDone", "باشه", "check", "primary")}</div>`);
      document.querySelector("dialog[open]").addEventListener("close", () => location.reload(), { once: true });
    });
  };
  actions.grantDone = () => location.reload();
  actions.moveWui = (panel) => actions.grant("", panel);
  actions.checkWui = async (panel) => {
    show("بررسی دسترسی W-UI", '<p class="dim">در حال پرسیدن از W-UI…</p>');
    const { checks } = await api("admin/panels/" + encodeURIComponent(panel) + "/access");
    const look = (ok) => (ok ? ["check", "ok"] : ok === false ? ["x", "bad"] : ["triangle-alert", "warn"]);
    show("بررسی دسترسی W-UI", `<ul class="accessList">${checks.map((c) => `<li class="${look(c.ok)[1]}">${icon(look(c.ok)[0], 18)}<span>${esc(c.text)}</span></li>`).join("")}</ul>`);
  };
  actions.credential = (id) => {
    const s = data.services.find((x) => x.id === id);
    show("اطلاعات اتصال · " + (s.label || s.title), form(
      "<p>اطلاعات تازه جای اطلاعات قبلی را می‌گیرد و به کاربر خبر داده می‌شود. اگر هم سابسکریپشن و هم کانفیگ مستقیم لازم است، هر دو را وارد کنید.</p>" + deliveryFields(s.kind), "ذخیره"));
    bindModal(async (f) => {
      await api("admin/services/" + id + "/credential", { credential: readDelivery(f, "credential") });
      location.reload();
    });
  };
  actions.retryOrder = async (id) => {
    await api("admin/orders/" + id + "/retry", {});
    location.reload();
  };
  actions.editMember = async (id) => {
    const p = await api("admin/person/" + id);
    edit(
      "ویرایش حساب",
      { fullName: p.fullName, internal_note: p.internal_note || "" },
      "person/" + id,
    );
  };
  actions.addStock = () =>
    edit("افزودن سرویس آماده", { plan: "", credential: "" }, "stock", {}, "", "افزودن");
  actions.archiveService = (id) => {
    const s = data.services.find((x) => x.id === id), panel = s.kind === "panel";
    show("حذف سرویس · " + (s.label || s.title), form(
      "<p>این سرویس از حساب کاربر برداشته می‌شود. سفارش‌ها و پرداخت‌هایش می‌مانند.</p>" +
        (s.linked && !s.gone
          ? `<label><input type="checkbox" name="off" ${panel ? "" : "checked"}>روی W-UI هم خاموش شود</label>` +
            (panel ? '<p class="dim">با این تیک، پنل ریسلر روی W-UI بسته می‌شود. اگر فقط می‌خواهید از سایت برداشته شود، تیک نزنید.</p>' : "")
          : `<p class="dim">${s.gone ? "در W-UI پیدا نشد، پس آنجا کاری انجام نمی‌شود." : "این سرویس به W-UI وصل نیست؛ آنجا چیزی خاموش نمی‌شود."}</p>`), "حذف"));
    bindModal(async (f) => {
      await api("admin/services/" + id + "/remove", { off: f.has("off") });
      location.reload();
    });
  };
  // Usage as W-UI has it now. A panel sold by users is measured in users.
  const usageText = (s) => {
    const unit = s.bytes_per_gb || 1e9, all = s.capacity ? round(s.capacity / unit) : "نامحدود";
    if (unit === 1024 ** 3 && s.capacity >= 1024 ** 4) return `<bdi dir="ltr">${round(s.used / 1024 ** 4)} / ${round(s.capacity / 1024 ** 4)} TB</bdi>`;
    return unit === 1 ? `<bdi dir="rtl">${s.users === undefined ? "تا " + all : s.users + " از " + all} کاربر</bdi>`
      : s.capacity ? `<bdi dir="ltr">${round(s.used / unit)} / ${all} GB</bdi>` : `<bdi dir="rtl">${round(s.used / unit)} گیگ · نامحدود</bdi>`;
  };
  const liveNote = (s) => s.gone ? '<span class="liveNote stale">در W-UI پیدا نشد</span>'
    : s.at ? `<span class="liveNote ${s.fresh ? "" : "stale"}">${s.fresh ? "زنده" : "W-UI پاسخ نمی‌دهد"} · <bdi dir="ltr">${
        new Date(s.at * 1000).toLocaleTimeString("en-GB", { timeZone: "Asia/Tehran" })}</bdi></span>`
    : s.fresh === false ? '<span class="liveNote stale">W-UI پاسخ نمی‌دهد</span>' : "";
  const usageCell = (s) => {
    const spent = s.bytes_per_gb === 1 ? s.users || 0 : s.used;
    return `<div class="traffic" data-live="usage/${esc(s.id)}"><span>${usageText(s)}</span>${
      s.capacity ? `<progress max="${Number(s.capacity)}" value="${Number(spent)}"></progress>` : ""}${liveNote(s)}</div>`;
  };
  const endCell = (s) => `<span data-live="end/${esc(s.id)}">${s.ends ? date(s.ends).split(" · ")[0] : s.waiting ? s.waiting + " روز از اولین اتصال" : "نامحدود"}</span>`;
  const stateCell = (s) => `<span class="liveState" data-live="state/${esc(s.id)}">${s.paused ? chip("تعلیق‌شده", "crimson")
    : s.off ? chip("متوقف در W-UI", "crimson") : s.ends > 0 && s.ends <= Date.now() / 1000 ? chip("منقضی", "amber")
    : s.capacity && s.bytes_per_gb !== 1 && s.used >= s.capacity ? chip("اتمام حجم", "amber") : chip("فعال", "emerald")}${
    s.fresh && s.online ? `<small>${s.online} دستگاه وصل</small>` : ""}</span>`;
  const usageFacts = (s) => `<div data-live="facts/${esc(s.id)}">${facts([
    ["مصرف / ظرفیت", usageText(s)],
    ["ترافیک مصرف‌شده", s.bytes_per_gb === 1 && s.traffic !== undefined ? round(s.traffic / 1024 ** 3) + " GB" : ""],
    ["کاربر ساخته‌شده", s.bytes_per_gb !== 1 && s.users !== undefined ? s.users + (s.users_limit ? " از " + s.users_limit : "") : ""],
    ["انقضا", s.ends ? date(s.ends) : s.waiting ? s.waiting + " روز از اولین اتصال" : "نامحدود"],
    ["وضعیت", stateCell(s)],
    ["گزارش", liveNote(s) || "این سرویس به W-UI وصل نیست و گزارش زنده ندارد."],
  ])}</div>`;
  const liveParts = { usage: usageCell, end: endCell, state: stateCell, facts: usageFacts };
  let asking = false;
  const pulse = async () => {
    const shown = document.querySelectorAll("[data-live]");
    if (asking || document.hidden || !shown.length) return;
    asking = true;
    try {
      for (const next of (await api("live")).services) {
        const at = data.services.findIndex((s) => s.id === next.id);
        if (at >= 0) data.services[at] = { ...data.services[at], ...next };
      }
    } catch {
      data.services.forEach((s) => { s.fresh = false; });
    } finally {
      asking = false;
    }
    document.querySelectorAll("[data-live]").forEach((el) => {
      const [part, id] = el.dataset.live.split("/"), s = data.services.find((x) => x.id === id);
      if (s) refresh(el, liveParts[part](s));
    });
  };
  setInterval(pulse, 5000);
  document.addEventListener("visibilitychange", pulse);
  actions.joinWui = async (id) => {
    await api("admin/services/" + id + "/join", {});
    show("اتصال به W-UI", `<p>وصل شد. حجم، مصرف و پایان این پنل از این به بعد مستقیم از W-UI خوانده می‌شود.</p><div class="actions">${btn("grantDone", "باشه", "check", "primary")}</div>`);
    document.querySelector("dialog[open]").addEventListener("close", () => location.reload(), { once: true });
  };
  actions.manage = (id) => {
    const s = data.services.find((x) => x.id === id), at = sectionOf(s);
    show(
      "مدیریت سرویس · " + (s.label || s.title),
      form(
        usageFacts(s) + `<p style="color:var(--text-secondary);font-size:12.5px;line-height:1.9">عدد مثبت افزایش و منفی کاهش می‌دهد و روی پنل W-UI هم اعمال می‌شود.</p>` +
          fields(
            [
              ["days", "تغییر مدت (روز)", "number", "0"],
              ...(s.kind === "panel" ? [["users", "تغییر تعداد کاربر پنل", "number", "0"]] : []),
            ],
            esc,
          ) + (s.bytes_per_gb === 1 ? '<input type="hidden" name="gb" value="0"><input type="hidden" name="gbUnit" value="1">'
            : volumeField("تغییر حجم (اعشاری هم می‌شود)", s.bytes_per_gb === 1024 ** 3 ? 1024 : 1000)) +
          `<label class="field">دسته‌بندی<select name="type">${sectionOptions(s.kind, at)}</select></label>` +
          `<label><input type="checkbox" name="paused" ${s.paused ? "checked" : ""}>تعلیق سرویس</label>` +
          btn("credential", "تغییر اطلاعات اتصال", "pencil", "sm", s.id) +
          (s.kind === "panel" && !s.linked ? btn("joinWui", "خواندن مصرف از W-UI", "refresh-cw", "sm primary", s.id) : ""),
        "اعمال تغییرات",
      ),
    );
    bindModal(async (f) => {
      const type = f.get("type").replace(/^-$/, "");
      const change = {
        paused: f.has("paused"),
        days: Number(f.get("days")),
        gb: readVolume(f),
        users: Number(f.get("users") || 0),
      };
      if (type !== at) await api("admin/services/" + id + "/type", { type });
      if (type === at || change.days || change.gb || change.users || change.paused !== !!s.paused) await api("admin/services/" + id, change);
      location.reload();
    });
    pulse();
  };
  const decisions = { approve: "تأیید پرداخت", reject: "رد پرداخت", revoke: "لغو تأیید", deliver: "تحویل سرویس" };
  actions.financeAction = (key) => {
    const [action, id] = key.split("/");
    const o = data.orders.find((x) => x.id === id);
    edit(
      decisions[action] + " · " + o.invoice.plan.title + " · " + money(o.amount),
      action === "deliver" && !o.requested
        ? { credential: "", ...(o.invoice.plan.wui_panel ? { reconciled: false } : {}) }
        : action === "revoke"
          ? { reason: "", refund: false, reconciled: false }
          : {
              reason: "",
              private_note: o.private_note || "",
              reconciled: false,
            },
      "orders/" + id,
      { action, kindOf: o.invoice.plan.category },
      "",
      decisions[action],
    );
  };
  const summary = {
    card: (p) => [["شماره کارت", '<bdi dir="ltr" class="mono">' + esc(p.destination.replace(/(\d{4})(?=\d)/g, "$1 ")) + "</bdi>"]],
    crypto: (p) => [
      ["شبکه", esc(p.network)],
      ["آدرس کیف پول", '<bdi dir="ltr" class="mono">' + esc(p.destination) + "</bdi>"],
      ["نرخ هر واحد", p.rate ? money(p.rate) + (p.live ? " · لحظه‌ای" : "") : '<span class="amber">نرخ بازار نرسیده؛ فعلاً به مشتری نشان داده نمی‌شود</span>'],
      ["تأیید پرداخت", p.verify ? "خودکار" : "دستی"],
    ],
    coupon: (p) => [
      ["کد", '<bdi dir="ltr" class="mono">' + esc(p.id) + "</bdi>"],
      ["تخفیف", Number(p.percent) + " درصد"],
      ["حداکثر استفاده", Number(p.limit).toLocaleString("en-US") + " بار"],
    ],
  };
  const resources = (kind) => {
    const items = data.products.filter((p) => p.kind === kind);
    return (
      '<div class="actions">' + btn("resource", "ثبت " + types[kind], "plus", "primary sm", kind) + "</div>" +
      (kind === "crypto" && !items.some((p) => p.enabled)
        ? '<p class="dim">تا وقتی کیف پول فعالی ثبت نشود، پرداخت با رمزارز به مشتری نشان داده نمی‌شود.</p>'
        : "") +
      (items.length
        ? '<div class="recordGrid">' +
          items
            .map(
              (p) => `<section class="glass panel stack"><div class="row"><h3>${esc(p.title)}</h3>${chip(p.enabled ? "فعال" : "غیرفعال", p.enabled ? "emerald" : "muted")}</div>
              ${facts(summary[kind](p))}<div class="actions">${btn("resource", "ویرایش", "pencil", "sm", kind + "/" + p.id)}</div></section>`,
            )
            .join("") +
          "</div>"
        : table([], [], "هنوز موردی ثبت نشده است."))
    );
  };
  let catalogTab = "config", financeTab = "tx";
  const tabs = (action, items, selected) => `<div class="types">${items.map(([id,label,glyph]) =>
    btn(action,label,glyph,id===selected?"selected":"",id,`aria-pressed="${id===selected}"`)).join("")}</div>`;
  function catalog() {
    const all = data.products.filter(p=>p.category===catalogTab);
    const types = all.filter(p=>p.kind==="type"), plans = all.filter(p=>p.kind==="plan");
    const planRow = p => `<div><div><b>${esc(p.title)}</b><small>${p.days ? Number(p.days)+" روز" : "زمان نامحدود"}${p.category==="panel" ? " · "+(p.user_limit || "نامحدود")+" کاربر" : ""} · ${p.unlimited_traffic || (p.category==="panel" && ["users","time"].includes(p.reseller_meter)) ? "حجم نامحدود" : Number(p.gb)+" GB"} · ${p.enabled ? "فعال" : "غیرفعال"}</small></div>
      <p class="planDescription">${esc(p.body || "")}</p><strong>${money(p.price)}</strong>${btn("resource","ویرایش","pencil","sm","plan/"+p.id)}</div>`;
    const orphan = plans.filter(p=>!types.some(t=>t.id===p.type_id));
    return tabs("catalogTab",[["config","انواع کانفیگ","network"],["panel","انواع پنل","server"]],catalogTab)+
      '<div class="actions">'+btn("resource","افزودن نوع","plus","primary sm","type")+btn("resource","پلن جدید","plus","sm","plan")+'</div>'+
      '<div class="productGrid catalogGrid">'+types.map(t=>{
        const rows=plans.filter(p=>p.type_id===t.id);
        return `<section class="sheet product"><div class="chartHead"><h2>${icon(catalogTab==="config"?"network":"server",19)}${esc(t.title)}</h2>
          <span class="pill">${t.enabled?"فعال":"مخفی"}</span></div><details class="planInfo"><summary>${rows.length} پلن · توضیحات سرویس ${icon("chevron-down",16)}</summary><p>${esc(t.body || "")}</p></details>
          <div class="productPlans">${rows.map(planRow).join("") || "هنوز پلنی تعریف نشده است."}</div><div class="actions">${btn("addPlan","پلن جدید","plus","sm",t.id)}${btn("resource","ویرایش و قوانین","pencil","sm","type/"+t.id)}</div></section>`;
      }).join("")+(orphan.length?'<section class="sheet product"><h2>پلن‌های بدون نوع</h2><div class="productPlans">'+orphan.map(planRow).join("")+'</div></section>':"")+(!plans.length&&!types.length?"هنوز نوعی ایجاد نشده است.":"")+"</div>";
  }
  actions.catalogTab = id => {catalogTab=id; main.innerHTML=catalog();};
  actions.addPlan = id => {actions.resource("plan"); document.querySelector('#pvOnline [name="type_id"]').value=id;};
  let orderStatus="", orderSearch="";
  const orderStates={pending_review:"در انتظار بررسی",approved:"تأییدشده",rejected:"ردشده",revoked:"لغو تأیید",due:"آماده تحویل"};
  const deliveryStates={pending:"تحویل نشده",processing:"در حال ساخت روی پنل",needs_review:"ساخت روی پنل ناموفق بود"};
  const undelivered=o=>o.state==="approved" && o.delivery!=="delivered";
  function orderTable() {
    const rows=data.orders.filter(o=>(!orderStatus || (orderStatus==="due"?undelivered(o):o.state===orderStatus)) &&
      [o.id,o.uid,o.invoice.plan.title,o.tracking].some(v=>String(v||"").toLowerCase().includes(orderSearch.toLowerCase())));
    return table(["سفارش","کاربر","زمان ثبت","مبلغ (تومان)","روش","وضعیت","عملیات"],rows.map(o=>[
      `<strong>${esc(o.invoice.plan.title)}</strong><small>${esc(o.id)}</small>`,button("person",o.uid,o.uid),
      date(o.created),Number(o.amount).toLocaleString("en-US"),payMethods[o.method] || esc(o.method),
      (orderStates[o.state] || esc(o.state))+(undelivered(o)?"<small>"+deliveryStates[o.delivery]+"</small>":""),
      btn("orderDetails",o.state==="pending_review"?"بررسی رسید":undelivered(o)?"تحویل":"جزئیات","scan-line","sm",o.id)
    ]));
  }
  function financePage() {
    return tabs("finTab",[["tx","تراکنش‌ها","receipt-text"],["card","کارت‌ها","credit-card"],["crypto","کیف پول ارزی","bitcoin"],["coupon","کد تخفیف","ticket-percent"]],financeTab)+
      (financeTab==="tx"?`<section class="sheet adminList"><div class="filterBar"><label class="field">جستجو<input id="orderSearch" type="search" value="${esc(orderSearch)}" placeholder="نام پلن، شناسه کاربر، سفارش یا پیگیری"></label>
      <label class="field">فیلتر وضعیت<select id="orderStatus"><option value="">همه وضعیت‌ها</option>${Object.entries(orderStates).map(([id,title])=>`<option value="${id}" ${orderStatus===id?"selected":""}>${title}</option>`).join("")}</select></label></div>
      <div id="orderRows" aria-live="polite">${orderTable()}</div></section>`:resources(financeTab));
  }
  main.addEventListener("input",e=>{
    if(e.target.id!=="orderSearch" && e.target.id!=="orderStatus") return;
    if(e.target.id==="orderSearch") orderSearch=e.target.value; else orderStatus=e.target.value;
    main.querySelector("#orderRows").innerHTML=orderTable();
  });
  actions.finTab = id => {financeTab=id; main.innerHTML=financePage();};
  function finance(o) {
    const act = (action, title) =>
      button("financeAction", title, action + "/" + o.id);
    const copy = (value) => '<bdi dir="ltr" class="mono">' + esc(value) + "</bdi>" + btn("copy", "", "copy", "mini bare", value, 'aria-label="کپی" title="کپی"');
    return (
      facts([
        ["پلن", esc(o.invoice.plan.title)],
        ["مبلغ", "<strong>" + money(o.amount) + "</strong>"],
        ["روش پرداخت", esc(payMethods[o.method] || o.method)],
        ["وضعیت", (orderStates[o.state] || esc(o.state)) + (o.state === "approved" ? " · " + (deliveryStates[o.delivery] || "تحویل شده") : "")],
        ["زمان ثبت", date(o.created)],
        ["شناسه کاربر", copy(o.uid)],
        ["شناسه سفارش", copy(o.id)],
        ["شماره پیگیری", o.tracking ? copy(o.tracking) : ""],
        ["4 رقم آخر کارت", esc(o.last4 || "")],
        ["مقصد پرداخت", o.invoice.destination ? '<bdi dir="ltr">' + esc(o.invoice.destination.destination) + "</bdi>" : ""],
        ["مقدار ارز", o.invoice.units ? '<bdi dir="ltr">' + esc(o.invoice.units) + "</bdi> " + esc(o.invoice.destination.title) + " · " + esc(o.invoice.destination.network) : ""],
        ["دلیل", esc(o.reason || "")],
        ["یادداشت محرمانه", esc(o.private_note || "")],
      ]) +
      (o.review_required ? '<div class="notice amber"><div>این سفارش به تطبیق دستی نیاز دارد.</div></div>' : "") +
      (o.state === "pending_review" && !o.review_required && o.invoice.destination?.verify
        ? '<div class="notice"><div>شبکه در حال بررسی خودکار است و نیازی به کار شما نیست.</div></div>' : "") +
      '<div class="actions">' +
      (o.tracking && o.invoice.destination?.coin ? `<a class="btn btn-glass sm" target="_blank" rel="noopener noreferrer" href="${esc(explorer(o.invoice.destination.coin, o.tracking))}">دیدن تراکنش در شبکه</a>` : "") +
      (o.receipt ? '<a class="btn btn-glass sm" target="_blank" rel="noopener" href="/api/v1/proof/' + o.id + '">مشاهدهٔ رسید</a>' : "") +
      (o.state === "pending_review"
        ? act("approve", "تأیید پرداخت") + act("reject", "رد پرداخت")
        : o.state === "approved"
          ? (undelivered(o) && (o.invoice.plan.wui_panel || o.delivery !== "pending") ? btn("retryOrder", "تلاش دوباره برای ساخت", "refresh-cw", "sm primary", o.id) : "") +
            (undelivered(o) && o.delivery !== "processing" ? act("deliver", "تحویل دستی") : "") +
            act("revoke", o.delivery === "pending" ? "لغو تأیید" : "لغو پس از تطبیق")
          : "") +
      "</div>"
    );
  }
  actions.schedule = () => {
    const s = op.schedule;
    const select = (name, label, options) =>
      '<label class="field">' + label + '<select name="' +
      name +
      '">' +
      options
        .map(
          ([v, t]) =>
            '<option value="' +
            v +
            '" ' +
            (v === String(s[name]) ? "selected" : "") +
            ">" +
            t +
            "</option>",
        )
        .join("") +
      "</select></label>";
    show(
      "زمان‌بندی پشتیبان",
      form(
        select("mode", "بازهٔ اجرا", [
          ["", "خاموش"],
          ["1", "ساعتی"],
          ["3", "هر 3 ساعت"],
          ["6", "هر 6 ساعت"],
          ["12", "هر 12 ساعت"],
          ["daily", "روزانه"],
          ["weekly", "هفتگی"],
        ]) +
          select("zone", "منطقهٔ زمانی", [
            ["Asia/Tehran", "تهران"],
            ["UTC", "UTC"],
          ]) +
          fields(
            [
              ["hour", "ساعت", "number", s.hour, 'required min="0" max="23"'],
              ["minute", "دقیقه", "number", s.minute, 'required min="0" max="59"'],
            ],
            esc,
          ) +
          select("weekday", "روز هفته", [
            ["6", "شنبه"], ["0", "یکشنبه"], ["1", "دوشنبه"], ["2", "سه‌شنبه"],
            ["3", "چهارشنبه"], ["4", "پنجشنبه"], ["5", "جمعه"],
          ]) +
          fields([["keep", "چند نسخهٔ خودکار آخر بماند؟", "number", s.keep, 'required min="1" max="500"']], esc),
        "بررسی نوبت‌ها",
      ),
    );
    const plan = document.querySelector("#pvOnline");
    const relevant = () => {
      const mode = plan.elements.mode.value;
      for (const [name, shown] of [["zone", mode], ["hour", mode], ["minute", mode], ["weekday", mode === "weekly"], ["keep", mode]])
        plan.elements[name].closest("label").hidden = !shown;
    };
    plan.elements.mode.onchange = relevant;
    relevant();
    bindModal(async (f) => {
      const body = { ...Object.fromEntries(f), version: s.version };
      const next = await api("admin/schedule", body);
      show(
        "تأیید نوبت‌های بعدی به وقت تهران",
        form(next.slots.map((x) => "<p>" + date(x) + "</p>").join("") || "<p>پشتیبان‌گیری خودکار خاموش می‌شود.</p>", "تأیید و ذخیره"),
      );
      bindModal(async () => {
        await api("admin/schedule?commit=true", body);
        document.querySelector("dialog[open]")?.close();
        await render();
      });
    });
  };
  actions.receiptCleanup = () => {
    show(
      "تصاویر رسید سفارش‌های قطعی",
      form(fields([["days", "حداقل عمر سفارش به روز", "number", 365]], esc), "بررسی"),
    );
    bindModal(async (f) => {
      const days = Number(f.get("days"));
      const preview = await api("admin/receipts/preview", { days });
      if (!preview.count)
        return show("پاک‌سازی رسید", "رسیدی با این شرایط وجود ندارد.");
      show(
        "حذف تصویر " + preview.count + " رسید",
        form(fields([["password", "رمز مالک", "password", "", "required"]], esc), "حذف تصاویر"),
      );
      bindModal(async (confirmation) => {
        await api("admin/receipts/cleanup", {
          days,
          ticket: preview.ticket,
          cutoff: preview.cutoff,
          password: confirmation.get("password"),
        });
        location.reload();
      });
    });
  };
  // A backup action that is not plain JSON: ask who the owner is when needed, then go on.
  const confirmed = async (path, body) => {
    const send = () =>
      fetch("/api/v1/admin/" + path, {
        method: "POST",
        headers: { "X-PV": "1", ...(body instanceof FormData ? {} : { "Content-Type": "application/json" }) },
        body: body instanceof FormData ? body : "{}",
        cache: "no-store",
      });
    let r = await send();
    if (r.status === 428) {
      await ownerCheck((await r.json().catch(() => ({}))).otp);
      r = await send();
    }
    if (!r.ok) throw Error((await r.json().catch(() => ({}))).detail || (r.status === 413 ? "فایل از 256 مگابایت بزرگ‌تر است." : "درخواست انجام نشد."));
    return r;
  };
  const size = (bytes) =>
    '<bdi dir="ltr">' + (bytes < 1048576 ? Math.max(1, Math.round(bytes / 1024)) + " KB" : (bytes / 1048576).toFixed(1) + " MB") + "</bdi>";
  const backupKinds = { auto: ["خودکار", "cyan"], manual: ["دستی", "emerald"], "before-restore": ["پیش از بازگردانی", "amber"], "": ["قدیمی", "muted"] };
  const backupTrouble = (last) =>
    ["failed", "ready"].includes(last?.state) ? "آخرین پشتیبان‌گیری ناموفق بود" + (last.result ? ": " + last.result : "") + (last.state === "ready" ? " — چند دقیقهٔ دیگر خودکار دوباره امتحان می‌شود." : "")
      : last?.state === "review" ? (last.result ? "آخرین نسخه ساخته شد ولی به گروه تلگرام نرسید." : "آخرین پشتیبان‌گیری نیمه‌کاره ماند.") : "";
  // The worker writes the file; look again until it is done.
  let watching = false;
  const watchBackup = async () => {
    if (watching) return;
    watching = true;
    try {
      for (let i = 0; i < 90; i++) {
        await new Promise((next) => setTimeout(next, 1500));
        const state = await api("admin/backups");
        if (!state.working) return state;
      }
    } finally {
      watching = false;
    }
  };
  const followBackup = async () => {
    const state = await watchBackup().catch(() => null);
    if (state && main.closest("[data-section]")?.dataset.section === "backup") await render();
    return state;
  };
  actions.runBackup = async (id, el) => {
    if (el) el.disabled = true;
    try {
      await confirmed("backup");
      if (main.closest("[data-section]")?.dataset.section === "backup") {
        await render();
        return;
      }
      show("نقطهٔ بازیابی", "نسخهٔ پشتیبان در حال ساخت است…");
      const state = await followBackup();
      if (!document.querySelector("dialog[open]")) return;
      show("نقطهٔ بازیابی", esc(!state ? "ساخت نسخه طول کشیده است؛ نتیجه را در صفحهٔ پشتیبان‌گیری ببینید."
        : backupTrouble(state.last) || "نسخهٔ پشتیبان ساخته شد و در صفحهٔ پشتیبان‌گیری آماده است."));
    } finally {
      if (el) el.disabled = false;
    }
  };
  actions.migrationBundle = () => {
    show("بستهٔ انتقال به سرور دیگر", form(
      '<p class="dim">همهٔ داده‌ها همراه کلیدهای رمز این سرور در یک فایل قرار می‌گیرد. هر کس این فایل را داشته باشد به اطلاعات سرویس مشتری‌ها دسترسی دارد؛ پس از انتقال پاکش کنید.</p>', "دریافت بسته"));
    bindModal(async () => {
      const r = await confirmed("backup/migration"), link = document.createElement("a");
      link.href = URL.createObjectURL(await r.blob());
      link.download = /filename="([^"]+)"/.exec(r.headers.get("content-disposition") || "")?.[1] || "phoenix-migration.tgz";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 60000);
      document.querySelector("dialog[open]")?.close();
    });
  };
  const confirmRestore = (about, source) => {
    show("تأیید بازگردانی", form(
      facts([["تاریخ نسخه", date(about.at)], ["کاربران", String(about.members)], ["سرویس‌ها", String(about.services)], ["سفارش‌ها", String(about.orders)]]) +
      '<div class="notice crimson">' + icon("triangle-alert") + "<div>همهٔ داده‌های فعلی سایت با این نسخه جایگزین می‌شود و باید دوباره وارد شوید. " +
      (about.shared ? "پیش از آن، یک نسخهٔ احتیاطی از دادهٔ فعلی روی سرور ذخیره می‌شود." : "این کار برگشت ندارد؛ اول از دادهٔ فعلی بکاپ بگیرید.") + "</div></div>" +
      fields([["password", "رمز مالک", "password", "", 'required minlength="12" autocomplete="current-password"']], esc), "بازگردانی"));
    bindModal(async (f) => {
      const body = source();
      body.append("password", f.get("password"));
      await confirmed("backup/restore", body);
      document.querySelector("#pvOnline output").textContent = "بازگردانی کامل شد. در حال رفتن به صفحهٔ ورود…";
      setTimeout(() => { location.href = "/"; }, 1300);
      await new Promise(() => {});
    });
  };
  const checkRestore = async (source) => {
    const body = source();
    body.append("commit", "false");
    confirmRestore(await (await confirmed("backup/restore", body)).json(), source);
  };
  actions.restorePoint = async (name, el) => {
    el.disabled = true;
    try {
      await checkRestore(() => {
        const body = new FormData();
        body.append("name", name);
        return body;
      });
    } finally {
      el.disabled = false;
    }
  };
  actions.restoreUpload = () => {
    show("بازگردانی از فایل", form(
      fileField("فایل بکاپ (.pv) یا بستهٔ انتقال (.tgz)", 'accept=".pv,.tgz,.gz" required') +
      '<p class="dim">اول فایل بررسی می‌شود؛ تا تأیید نهایی چیزی عوض نمی‌شود.</p>', "بررسی فایل"));
    bindModal(async (f) => {
      const file = f.get("file");
      if (!file?.size) throw Error("یک فایل انتخاب کنید.");
      await checkRestore(() => {
        const body = new FormData();
        body.append("file", file);
        return body;
      });
    });
  };
  actions.deleteBackup = (name) => {
    const point = op.points.find((x) => x.name === name);
    show("حذف نسخهٔ پشتیبان", form("<p>نسخهٔ " + date(point.at) + " برای همیشه از سرور پاک می‌شود.</p>", "حذف نسخه"));
    bindModal(async () => {
      await confirmed("backups/" + encodeURIComponent(name) + "/delete");
      document.querySelector("dialog[open]")?.close();
      await render();
    });
  };
  const planText = (s) => {
    if (!s.mode) return "";
    const at = '<bdi dir="ltr">' + String(s.hour).padStart(2, "0") + ":" + String(s.minute).padStart(2, "0") + "</bdi>";
    const days = ["یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه"];
    const zone = s.zone === "UTC" ? " به وقت UTC" : " به وقت تهران";
    return s.mode === "daily" ? "هر روز ساعت " + at + zone
      : s.mode === "weekly" ? "هر " + days[s.weekday] + " ساعت " + at + zone
      : s.mode === "1" ? "هر ساعت" : "هر " + s.mode + " ساعت";
  };
  function backupPage() {
    const alert = (text, tone = "crimson") => '<div class="notice ' + tone + '">' + icon("triangle-alert") + "<div>" + text + "</div></div>";
    if (!op.key) return widget("پشتیبان‌گیری", alert("کلید پشتیبان روی سرور تنظیم نشده است و بکاپ ساخته نمی‌شود."));
    const trouble = backupTrouble(op.last), last = op.points[0];
    const row = (p) => {
      const [name, tone] = backupKinds[p.kind] || backupKinds[""];
      return '<li><div class="backupWhen"><strong>' + date(p.at) + "</strong><small>" + size(p.size) + "</small></div>" + chip(name, tone) +
        '<div class="actions"><a class="btn btn-glass sm" href="/api/v1/admin/backups/' + encodeURIComponent(p.name) + '" download>' + icon("download", 16) + "دانلود</a>" +
        btn("restorePoint", "بازگردانی", "archive-restore", "sm", p.name) + btn("deleteBackup", "حذف", "trash-2", "sm", p.name) + "</div></li>";
    };
    return (trouble ? alert(esc(trouble)) : "") +
      widget("نسخه‌های روی سرور",
        (op.working ? '<p class="liveNote">نسخهٔ تازه در حال ساخت است…</p>' : "") +
        (!op.shared ? alert("این صفحه هنوز به پوشهٔ بکاپ سرور دسترسی ندارد؛ تا آن موقع از «دانلود بکاپ همین لحظه» استفاده کنید.", "amber")
          : last ? '<ul class="backupList">' + op.points.map(row).join("") + "</ul>"
          : op.working ? "" : '<p class="dim">هنوز نسخه‌ای ساخته نشده است.</p>'),
        btn("runBackup", op.working ? "در حال ساخت…" : "ساخت نسخهٔ تازه", "plus", "sm primary")) +
      '<div class="two">' +
      widget("پشتیبان‌گیری خودکار",
        op.schedule.mode
          ? facts([["برنامه", "<span>" + planText(op.schedule) + "</span>"], ["نوبت بعدی", op.slots.length ? date(op.slots[0]) : ""], ["نگهداری", op.schedule.keep + " نسخهٔ خودکار آخر"],
              ["ارسال به تلگرام", op.telegram ? '<bdi dir="ltr">@' + esc(op.telegram) + "</bdi>" : "وصل نیست"]])
          : '<p class="dim">خاموش است و نسخه‌ای خودکار ساخته نمی‌شود.</p>',
        btn("schedule", "تنظیم", "calendar-clock", "sm") + btn("ownerPage", "ربات بکاپ", "bot", "sm", "telegram")) +
      widget("دانلود و انتقال",
        '<p class="dim">بکاپ برای بازگردانی روی همین سرور است. برای رفتن به سرور دیگر «بستهٔ انتقال» را بگیرید و در صفحهٔ پشتیبان‌گیری همان سرور بازگردانی کنید.</p>' +
        '<div class="actions"><a class="btn btn-primary sm" href="/api/v1/admin/backup/download" download>' + icon("download", 16) + "دانلود بکاپ همین لحظه</a>" +
        btn("migrationBundle", "بستهٔ انتقال", "package", "sm") + btn("restoreUpload", "بازگردانی از فایل", "upload", "sm") + "</div>") +
      widget("خروجی اکسل (CSV)",
        '<div class="actions"><a class="btn btn-glass sm" href="/api/v1/admin/people?download=true">' + icon("users", 16) + 'کاربران</a><a class="btn btn-glass sm" href="/api/v1/admin/report?download=true&days=30">' + icon("file-spreadsheet", 16) + "فروش 30 روز</a></div>") +
      widget("سبک‌کردن بکاپ",
        '<p class="dim">تصویر رسید سفارش‌های قطعی قدیمی پاک می‌شود؛ خود سفارش‌ها می‌مانند.</p>',
        btn("receiptCleanup", "پاک‌سازی رسیدها", "trash-2", "sm")) +
      "</div>";
  }
  actions.pendingBatch = async () => {
    const query = document.querySelector("[name=lookup]").value;
    if (
      document.querySelector("#memberStatus").value &&
      document.querySelector("#memberStatus").value !== "pending"
    )
      return show("درخواست‌ها", "فیلتر وضعیت شامل درخواست در انتظار نیست.");
    const matches = await api(
      "admin/people?status=pending&q=" + encodeURIComponent(query),
    );
    const ids = matches.rows.map((r) => r.id);
    if (!ids.length) return show("درخواست‌ها", "درخواستی وجود ندارد.");
    show(
      "تأیید " + ids.length + " درخواست",
      form(
        matches.rows
          .map(
            (r) => "<p>" + esc(r.fullName) + " · " + esc(r.username) + "</p>",
          )
          .join(""),
        "تأیید همه",
      ),
    );
    bindModal(async () => {
      await api("admin/batch", { ids, status: "approved" });
      location.reload();
    });
  };
  const widget = (title, body, buttons="") => `<section class="glass panel stack"><div class="row"><h3>${esc(title)}</h3><div class="actions">${buttons}</div></div>${body}</section>`;
  function settingsPage(crisis) {
    const settings = { ...defs.settings, ...data.products.find(p=>p.kind==="settings" && p.id==="main") };
    const toggle = (id,title,sub,reverse=false) => `<label class="switchRow"><div><strong>${title}</strong><p>${sub}</p></div><input name="${id}" type="checkbox" role="switch" ${(reverse?!settings[id]:settings[id])?"checked":""}></label>`;
    const content = crisis
      ? widget("کنترل اضطراری",toggle("maintenance","تعمیرات سامانه","دسترسی کاربران تا پایان تعمیرات محدود می‌شود.")+
          toggle("sales","توقف فروش و تمدید","دسترسی به سرویس‌های قبلی باز می‌ماند.",true)+toggle("registration","توقف ثبت‌نام","ثبت درخواست عضویت جدید متوقف می‌شود.",true))+
        widget("اطلاعیه سراسری",`<label>سطح پیام<select name="priority">${["info","warning","critical"].map((k,i)=>`<option value="${k}" ${k===settings.priority?"selected":""}>${["اطلاع‌رسانی","هشدار","بحران فوری"][i]}</option>`).join("")}</select></label><label>متن اطلاعیه<textarea name="announcement" maxlength="500">${esc(settings.announcement)}</textarea></label>`)
      : widget("پرداخت و تحویل",toggle("auto","تحویل خودکار","با خاموش شدن، مدیر سرویس را از بخش مالی تحویل می‌دهد.")+toggle("unique_price","مبلغ یکتای واریز","مبلغ یکتا برای پرداخت کارت‌به‌کارت.")+toggle("observe","بررسی پرداخت رمزارز","فقط برای رمزارز دستی، وقتی ناظر جداگانه‌ای روی سرور نصب شده است. تتر، ترون، BNB و گرام به این گزینه نیاز ندارند."))+
        widget("عضویت و اتصال",toggle("webhook","ارسال وب‌هوک","ارسال رویداد به مقصد مجاز سرور.")+`<label class="field">آستانه هشدار انقضا (روز)<input name="warn" type="number" min="1" max="90" value="${Number(settings.warn)}"></label>`);
    return `<form id="policyForm" class="stack">${content}<div class="actions">${btn("savePolicy","ذخیره تنظیمات","check","primary",crisis?"crisis":"automation")}</div></form>`;
  }
  actions.savePolicy = async mode => {
    const form=document.querySelector("#policyForm");
    if (!form.reportValidity()) return;
    const record = data.products.find(p=>p.kind==="settings" && p.id==="main") || {kind:"settings",id:"main",title:"تنظیمات",version:0};
    const update={...record};
    for (const field of form.elements) {
      if (!field.name) continue;
      update[field.name] = field.type==="checkbox" ? (["sales","registration"].includes(field.name)?!field.checked:field.checked) :
        field.type==="number" ? Number(field.value) : field.value;
    }
    await api("admin/resources",update);
    await render();
  };
  function lessonManager() {
    const lessons=data.products.filter(p=>p.kind==="lesson");
    return `<section class="sheet pvManager"><div class="pvBoxHead"><h2>راهنماهای سایت</h2><small>${lessons.filter(x=>x.enabled).length} منتشرشده از ${lessons.length} آموزش</small>${btn("resource","آموزش جدید","plus","sm primary","lesson")}</div>${lessons.map(x=>
      `<div class="pvGuideRow">${icon("book-open",24)}<div><b>${esc(x.title)}</b><small>${esc(x.section)} · ${(x.steps||"").split("\n").filter(Boolean).length} مرحله</small></div>
      <button class="guideStatus ${x.enabled?"on":""}" data-a="lessonToggle" data-id="${esc(x.id)}">${icon(x.enabled?"eye":"eye-off",17)}${x.enabled?"منتشرشده":"پیش‌نویس"}</button>
      <div class="actions">${btn("lessonView","مشاهده","book-open","sm",x.id)}${btn("resource","ویرایش آموزش","pencil","sm","lesson/"+x.id)}</div></div>`).join("") || "هنوز آموزشی وجود ندارد."}</section>`;
  }
  actions.lessonToggle=async id=>{const x=data.products.find(p=>p.kind==="lesson" && p.id===id); await api("admin/resources",{...x,enabled:!x.enabled});await render();};
  actions.lessonView=id=>{const x=data.products.find(p=>p.kind==="lesson" && p.id===id);show(x.title,"<p>"+esc(x.body)+"</p><ol>"+(x.steps||"").split("\n").filter(Boolean).map(step=>"<li>"+esc(step)+"</li>").join("")+"</ol>");};
  actions.findAny = () => {
    show("جستجوی سراسری", '<input id="opsSearch" type="search" aria-label="جستجوی سراسری" placeholder="نام کاربر، سرویس یا شماره سفارش"><div class="selectionList" id="opsMatches"></div>');
    const input=document.querySelector("#opsSearch"), results=document.querySelector("#opsMatches");
    const found={person:"کاربر",ownerPage:"صفحه",manage:"سرویس",orderDetails:"سفارش"};
    async function search() {
      const q=input.value.trim();
      const people=await api("admin/people?q="+encodeURIComponent(q));
      if (!input.isConnected || input.value.trim()!==q) return;
      const matches=[
        ...Object.entries(pages).map(([id,title])=>["ownerPage",id,title]),
        ...data.services.map(s=>["manage",s.id,s.title]),
        ...data.orders.map(o=>["orderDetails",o.id,o.invoice.plan.title+" · "+o.id])
      ].filter(([,id,title])=>(id+" "+title).toLowerCase().includes(q.toLowerCase()));
      results.innerHTML=[...people.rows.map(p=>["person",p.id,p.fullName+" · "+p.username]),...matches].slice(0,40)
        .map(([action,id,title])=>`<button type="button" data-a="${action}" data-id="${esc(id)}"><span>${esc(title)}</span><small>${found[action]}</small></button>`).join("")
        || '<p class="dim">موردی پیدا نشد.</p>';
    }
    input.oninput=()=>search().catch(e=>{results.textContent=e.message;});
    input.focus(); return search();
  };
  actions.orderDetails = id => {
    const order=data.orders.find(o=>o.id===id);
    if (order) show("جزئیات سفارش",finance(order));
  };
  document.addEventListener("keydown", e=>{
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase()==="k" && !document.querySelector("dialog[open]")) {
      e.preventDefault(); app.querySelector("[data-a=findAny]").click();
    }
  });
  actions.addWui = () => {
    show("افزودن پنل ادمین W-UI",form(fields([["title","نام پنل"],["url","آدرس HTTPS پنل ادمین با مسیر اختصاصی","url"],["token","توکن اپراتور (wuo_)","password"]],esc),"افزودن پنل"));
    bindModal(async f=>{await api("admin/panels",Object.fromEntries(f));location.reload();});
  };
  actions.resellerAccess = panel => {
    show("دسترسی نمایندگان W-UI",form(fields([["username","نام کاربری ادمین W-UI"],["password","رمز ادمین W-UI","password"]],esc)));
    bindModal(async f=>{await api("admin/panels/"+encodeURIComponent(panel)+"/reseller-access",Object.fromEntries(f));location.reload();});
  };
  actions.bindWui = async panel => {
    const servers=await api("admin/panels/"+encodeURIComponent(panel)+"/servers");
    const plans=data.products.filter(p=>p.kind==="plan" && p.enabled);
    if (!servers.length || !plans.length) return show("اتصال اینترفیس به پلن‌ها","یک پلن فعال در کاتالوگ و یک سرور اختصاص‌یافته به اپراتور لازم است.");
    const {bindings}=await api("admin/panels");
    const current={};plans.forEach(p=>{const b=bindings.find(x=>x.plan===p.id && x.panel===panel);current[p.id]=new Set((b?(b.tunnels?JSON.parse(b.tunnels):[b.tunnel]):[]).map(Number));});
    const fa=x=>String(x).replace(/\d/g,d=>"۰۱۲۳۴۵۶۷۸۹"[d]);
    // Group plans under their service type so each interface lists tidy categories.
    const typeList=data.products.filter(t=>t.kind==="type");
    const groups=[];
    typeList.forEach(t=>{const ps=plans.filter(p=>p.type_id===t.id);if(ps.length)groups.push([t.title,t.id,ps]);});
    const orphan=plans.filter(p=>!typeList.some(t=>t.id===p.type_id));
    if(orphan.length)groups.push(["سایر","__other",orphan]);
    const section=s=>{
      const sid=esc(String(s.id));
      const sel=plans.filter(p=>current[p.id].has(Number(s.id))).length;
      const block=([title,tid,ps])=>{
        const rows=ps.map(p=>`<label class="switchRow"><div><strong>${esc(p.title)}</strong></div><input type="checkbox" data-plan="${esc(p.id)}" data-tunnel="${sid}" ${current[p.id].has(Number(s.id))?"checked":""}></label>`).join("");
        return `<div class="planGroup" data-type="${esc(tid)}"><div class="planGroupHead"><b>${esc(title)}</b>`+
          `<button type="button" class="groupAll" data-type="${esc(tid)}">انتخاب همه</button></div>${rows}</div>`;};
      return `<details class="bindIface"><summary><span class="bindIfaceName"><i class="statIcon mini">${icon("server",17)}</i><b dir="ltr">${esc(s.name)}</b><span class="ifaceState ${s.status==="up"?"ok":""}">${esc(s.status)}</span></span>`+
        `<span class="bindIfaceRight"><span class="selCount">${fa(sel)} پلن</span><span class="bindEdit">ویرایش ${icon("chevron-down",16)}</span></span></summary>`+
        `<div class="bindPlans"><div class="bindQuick"><button type="button" class="bindAll">انتخاب همه</button><button type="button" class="bindNone">پاک‌کردن همه</button></div>${groups.map(block).join("")}</div></details>`;};
    show("اتصال اینترفیس به پلن‌ها",form(`<p class="dim bindHint">هر اینترفیس را باز کنید و پلن‌هایی را که باید از آن سرویس بگیرند تیک بزنید؛ یک پلن می‌تواند روی چند اینترفیس باشد.</p><div class="bindSheet">`+servers.map(section).join("")+`</div>`));
    const sheet=document.querySelector("#pvOnline");
    const recount=()=>sheet.querySelectorAll(".bindIface").forEach(d=>{d.querySelector(".selCount").textContent=fa(d.querySelectorAll("input[data-plan]:checked").length)+" پلن";});
    sheet.addEventListener("change",e=>{if(e.target.matches("input[data-plan]"))recount();});
    const setAll=(boxes,on)=>{boxes.forEach(i=>{i.checked=on;});recount();};
    sheet.querySelectorAll(".bindAll,.bindNone").forEach(b=>b.addEventListener("click",()=>
      setAll(b.closest(".bindIface").querySelectorAll("input[data-plan]"),b.classList.contains("bindAll"))));
    sheet.querySelectorAll(".groupAll").forEach(b=>b.addEventListener("click",()=>{
      const boxes=[...b.closest(".planGroup").querySelectorAll("input[data-plan]")];
      setAll(boxes,!boxes.every(i=>i.checked));}));
    bindModal(async ()=>{
      const dlg=document.querySelector("#pvOnline");
      const desired={};plans.forEach(p=>desired[p.id]=new Set());
      dlg.querySelectorAll("input[type=checkbox][data-plan]").forEach(b=>{if(b.checked)desired[b.dataset.plan].add(Number(b.dataset.tunnel));});
      const payload={};
      for(const p of plans){
        const want=[...desired[p.id]].sort((a,b)=>a-b),have=[...current[p.id]].sort((a,b)=>a-b);
        if(JSON.stringify(want)!==JSON.stringify(have))payload[p.id]=want;
      }
      if(Object.keys(payload).length)await api("admin/panel-bindings",{panel,bindings:payload});
      location.reload();
    });
  };
  let renderVersion = 0;
  async function render() {
    const version = ++renderVersion;
    const page = Object.hasOwn(pages, location.hash.slice(1))
      ? location.hash.slice(1)
      : "admin";
    const item = id => `<button data-a="ownerPage" data-id="${id}" title="${modules[id][0]}" ${id===page?'aria-current="page"':''}>${icon(modules[id][1],19)}<span>${pages[id]}</span></button>`;
    nav.innerHTML = "<small>پیشخوان</small>"+item("admin")+"<small>مدیریت فروش</small>"+["users","services","finance","catalog","panels"].map(item).join("")+"<small>تنظیمات سامانه</small>"+["telegram","lessons","automation","crisis","backup"].map(item).join("");
    app.querySelector(".opsMain").dataset.section = page;
    app.querySelector(".pageTop h1").textContent = modules[page][0];
    const members = app.querySelector("#memberHost");
    members.hidden = page !== "users";
    if (page === "users") await ownerPanel();
    const snapshot = await api("data");
    if (version !== renderVersion) return;
    data = snapshot;
    const heading=app.querySelector(".pageTop");
    const descriptions={panels:"اتصال به W-UI و تعیین منبع تحویل پلن‌ها",users:"عضویت، دسترسی و اعتبار حساب‌های کاربری",services:"مصرف، انقضا و وضعیت سرویس‌های کاربران",catalog:"تعرفه‌ها، ظرفیت، قوانین و پرسش‌های متداول",finance:"بررسی سفارش‌ها، پرداخت‌ها و روش‌های تسویه",lessons:"ویرایش، ترتیب و وضعیت انتشار راهنماهای سایت",automation:"سیاست عضویت، پرداخت و تحویل سرویس",crisis:"کنترل دسترسی، اطلاع‌رسانی و جبران اختلال",backup:"ساخت، نگهداری و بازگردانی نسخه‌های پشتیبان",telegram:"تنظیمات اتصال و دسترسی ربات‌ها"};
    const intro=heading.querySelector("p");
    intro.className=page==="admin"?"phoneDate":"";
    intro.textContent=descriptions[page] || new Date().toLocaleDateString("fa-IR-u-nu-latn");
    heading.querySelector(".actions").innerHTML=page==="admin"?
      btn("runBackup","ثبت نقطه بازیابی","database-backup","sm")+'<a class="btn btn-primary sm" href="/api/v1/admin/report?download=true&days=7">'+icon("download",17)+'دریافت گزارش</a>':"";
    if (page==="admin") {
      const policy=data.products.find(p=>p.kind==="settings") || defs.settings;
      const limited=policy.maintenance || !policy.sales || !policy.registration;
      heading.querySelector("h1").insertAdjacentHTML("beforeend",`<button class="systemDot" data-a="ownerPage" data-id="${limited?"crisis":"automation"}"><i class="dot ${limited?"ruby":"mint"}"></i>${limited?"محدودیت فعال":policy.auto?"تحویل خودکار فعال":"تحویل دستی"}</button>`);
    }
    if (page === "telegram")
      return renderBots(main, actions, button, icon, esc, show);
    if (page === "admin") return renderReport(main, actions, icon, esc, show, data);
    const operations = page === "backup" ? await api("admin/backups") : {};
    if (version !== renderVersion) return;
    op = operations;
    if (page==="panels") {
      const connections=await api("admin/panels");
      if (version!==renderVersion) return;
      const serverLists=await Promise.all(connections.panels.map(p=>
        api("admin/panels/"+encodeURIComponent(p.id)+"/servers").catch(()=>[])));
      if (version!==renderVersion) return;
      const plans=data.products.filter(p=>p.kind==="plan");
      const fa=x=>String(x).replace(/\d/g,d=>"۰۱۲۳۴۵۶۷۸۹"[d]);
      const planLabel=p=>{const t=data.products.find(x=>x.kind==="type" && x.id===p.type_id);return (t?t.title+" · ":"")+p.title;};
      const serverMap={};connections.panels.forEach((p,i)=>{serverMap[p.id]={};(serverLists[i]||[]).forEach(s=>{serverMap[p.id][s.id]=s;});});
      const bar=`<div class="supplierBar">`+
        `<p class="dim">هر اینترفیس را به پلن‌هایی که باید از آن سرویس بگیرند وصل کنید.</p>`+
        btn("addWui","افزودن پنل","plus","primary")+`</div>`;
      if (!connections.panels.length) {
        main.innerHTML=bar+`<div class="empty">${icon("plug-zap",36)}<h3>هنوز پنلی متصل نیست</h3>`+
          `<p class="dim">یک پنل ادمین W-UI اضافه کن تا بتوانی اینترفیس‌هایش را به پلن‌های فروش وصل کنی.</p></div>`;
        return;
      }
      const card=panel=>{
        const bs=connections.bindings.filter(b=>b.panel===panel.id);
        const srv=serverMap[panel.id]||{};
        const byIface={};
        bs.forEach(b=>{const list=b.tunnels?JSON.parse(b.tunnels):[b.tunnel];const plan=plans.find(p=>p.id===b.plan);
          list.map(Number).forEach(t=>{(byIface[t]||(byIface[t]=[])).push(plan);});});
        const ifaceIds=Object.keys(byIface).map(Number).sort((a,b)=>a-b);
        const planCount=new Set(bs.map(b=>b.plan)).size;
        const stat=bs.length
          ? `<span class="supplierStat">${icon("plug-zap",15)} ${fa(ifaceIds.length)} اینترفیس · ${fa(planCount)} پلن متصل</span>`
          : `<span class="supplierStat off">${icon("plug-zap",15)} بدون اتصال</span>`;
        const groups=ifaceIds.map(t=>{
          const meta=srv[t]||{};const list=byIface[t];
          const chips=list.map(p=>`<span class="pill ${p?(p.enabled?"pill-cyan cyan":"pill-muted"):"pill-crimson crimson"}" title="${esc(p?planLabel(p)+(p.enabled?"":" (غیرفعال)"):"پلن حذف‌شده")}">${esc(p?p.title:"پلن حذف‌شده")}</span>`).join("");
          return `<details class="ifaceGroup" open><summary><span class="ifaceName"><i class="statIcon mini">${icon("server",17)}</i>`+
            `<b>اینترفیس ${fa(t)}</b>${meta.name?`<bdi class="mono" dir="ltr">${esc(meta.name)}</bdi>`:""}`+
            `${meta.status?`<span class="ifaceState ${meta.status==="up"?"ok":""}">${esc(meta.status)}</span>`:""}</span>`+
            `<span class="ifaceCount">${fa(list.length)} پلن ${icon("chevron-down",16)}</span></summary>`+
            `<div class="chipWrap">${chips}</div></details>`;
        }).join("");
        const body=bs.length?groups:`<div class="empty sm">${icon("server",28)}<h3>اتصالی تعریف نشده</h3>`+
          `<p class="dim">با «اتصال اینترفیس به پلن‌ها» مشخص کن از هر اینترفیس به کدام پلن‌ها سرویس داده شود.</p></div>`;
        return `<section class="glass panel stack supplierCard"><div class="supplierHead">`+
          `<div class="supplierId"><i class="statIcon">${icon("server-cog",22)}</i>`+
          `<div class="supplierMeta"><h3>${esc(panel.title)}</h3>${stat}</div></div>`+
          `<div class="actions">${btn("moveWui","انتقال سرویس‌های موجود","arrow-left","sm",panel.id)}${btn("checkWui","بررسی دسترسی","shield-check","sm",panel.id)}${btn("resellerAccess","دسترسی نمایندگان","key","sm",panel.id)}`+
          `${btn("bindWui","اتصال اینترفیس به پلن‌ها","server","sm primary",panel.id)}</div></div>${body}</section>`;
      };
      main.innerHTML=bar+connections.panels.map(card).join("");
      return;
    }
    main.innerHTML = {
      users: () =>
        '<div class="actions">' + btn("grant", "اختصاص سرویس یا پنل", "plus", "sm primary") + btn("credit", "تغییر موجودی", "wallet", "sm") +
        btn("pendingBatch", "بررسی گروهی 25 درخواست بعدی", "users-round", "sm") + "</div>",
      services: () => '<div class="actions">' + btn("grant", "اختصاص سرویس یا پنل", "plus", "sm primary") + "</div>" + table(["سرویس","مالک","مصرف / ظرفیت","اعتبار","وضعیت","عملیات"],data.services.map(s=>[
        `<strong>${esc(s.title)}</strong><small>${esc(data.products.find(t=>t.kind==="type"&&t.id===sectionOf(s))?.title||"بدون دسته‌بندی")}</small><small>${esc(s.id)}</small>`,button("person",s.uid,s.uid),
        usageCell(s),endCell(s),stateCell(s),
        '<div class="actions tools">'+button("manage","مدیریت",s.id)+button("transfer","واگذاری",s.id)+button("archiveService","حذف",s.id)+"</div>"
      ])),
      catalog,
      finance: financePage,
      lessons: lessonManager,
      crisis: () =>
        settingsPage(true) + widget("جبران خسارت همگانی",'<p class="dim">افزودن روز یا حجم به همهٔ سرویس‌های فعال.</p>',btn("compensate", "جبران گروهی", "", "sm")),
      automation: () =>
        settingsPage(false) +
        widget(
          "تحویل از موجودی",
          data.stock.length
            ? facts(data.stock.map((s) => [esc(planName(s.plan)), Number(s.available) + " سرویس آماده"]))
            : '<p class="dim">هنوز سرویس آماده‌ای ثبت نشده است.</p>',
          btn("addStock", "افزودن سرویس آماده", "plus", "sm"),
        ) +
        widget(
          "اتصال بیرونی",
          '<p class="dim">اتصال پلن‌ها به پنل‌های W-UI برای تحویل خودکار.</p>',
          btn("ownerPage","مدیریت پنل‌های تأمین‌کننده","server","sm","panels"),
        ),
      backup: backupPage,
    }[page]();
    if (page === "backup" && op.working) {
      main.querySelector('[data-a="runBackup"]').disabled = true;
      followBackup();
    }
    pulse();
  }
  actions.openList = async key => {
    const [page, filter] = key.split(":");
    if (page==="finance") { financeTab="tx";orderStatus=filter || "";orderSearch=""; }
    actions.ownerPage(page);
    if (page === "users" && ["","pending","approved","rejected","hasService","noService"].includes(filter))
      await applyMemberFilter(filter);
  };
  actions.ownerPage = (id) => {
    document.querySelector("dialog[open]")?.close();
    closeDrawer();
    location.hash = id;
  };
  addEventListener("hashchange", render);
  await render();
}
