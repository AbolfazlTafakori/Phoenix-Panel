import { renderBots } from "./bots.js";
import { renderReport } from "./reports.js";
import { api, money, date, bindModal, fields, form, ownerCheck } from "./api.js";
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
const labels = {observe:"بررسی با ناظر رمزارز",asset:"شناسه دارایی یا قرارداد",confirmations:"تعداد تأیید",webhook:"ارسال رویداد به مقصد مجاز",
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
  days: "مدت (روز؛ 0 برای پنل نامحدود)",
  user_limit: "سقف کاربر پنل (0 نامحدود)",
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
  delta: "تغییر موجودی",
  credential: "اطلاعات تحویل",
  used: "مصرف بایت",
  enabled: "فعال",
  username_template: "قالب نام کاربری (اختیاری؛ {buyer} و {order})",
  video: "ویدیو (لینک آپارات/یوتیوب یا mp4)",
  reseller_meter: "متر پنل نمایندگی",
  user_mode: "شیوهٔ شمارش کاربر",
  sale_max_days: "سقف مدت هر کاربر نماینده (روز، ۰=بدون سقف)",
  unlimited_traffic: "حجم نامحدود (کانفیگ)",
  device_limit: "تعداد دستگاه هم‌زمان (کانفیگ)",
  features: "ویژگی‌ها (هر خط یک مورد)",
  important_notice: "نکتهٔ مهم (هشدار برجسته)",
  registration: "ثبت نام",
  sales: "فروش",
  maintenance: "تعمیرات",
  paused: "تعلیق",
  refund: "استرداد به کیف پول",
};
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
  },
  lesson: { steps: "", target: "", section: "", position: 0, body: "", video: "" },
  coupon: { percent: 20, limit: 1 },
  card: { destination: "" },
  crypto: {asset:"",confirmations:12,destination: "", network: "", price: 1, precision: 6 },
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
  function edit(title, defaults, path, extra = {}, category = "") {
    const html = Object.entries(defaults)
      .map(([k, v]) =>
        typeof v === "boolean"
          ? '<label><input type="checkbox" name="' +
            k +
            '" ' +
            (v ? "checked" : "") +
            ">" +
            labels[k] +
            "</label>"
          : k === "steps" || k === "body" || k === "faq" || k === "features" || k === "important_notice"
            ? '<label class="field">' +
              labels[k] +
              '<textarea name="' +
              k +
              '">' +
              esc(Array.isArray(v) ? v.join("\n") : v) +
              "</textarea></label>"
            : k === "reseller_meter"
              ? '<label class="field">' +
                labels[k] +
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
                labels[k] +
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
            : k === "target"
              ? '<label class="field">مقصد<select name="target">' +
                [
                  "",
                  "home",
                  "hub",
                  "orders",
                  "config",
                  "panel",
                  "renew-config",
                  "renew-panel",
                ]
                  .map(
                    (t) =>
                      '<option value="' +
                      t +
                      '" ' +
                      (t === v ? "selected" : "") +
                      ">" +
                      (t || "بدون مقصد") +
                      "</option>",
                  )
                  .join("") +
                "</select></label>"
              : fields(
                  [
                    [
                      k,
                      labels[k],
                      typeof v === "number" ? "number" : "text",
                      v,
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
      ),
    );
    if (category) arrangeCatalogEditor(extra.kind, defaults, category);
    enhanceVideoField();
    bindModal(async (f) => {
      const body = { ...extra };
      for (const [k, v] of Object.entries(defaults))
        body[k] =
          typeof v === "boolean"
            ? f.has(k)
            : typeof v === "number"
              ? Number(f.get(k))
              : Array.isArray(v)
                ? (f.get(k) || "").split("\n").map((x) => x.trim()).filter(Boolean)
                : f.get(k);
      if (category) body.category = f.get("category");
      await api("admin/" + path, body);
      location.reload();
    });
  }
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
      '<input type="file" accept="video/mp4,video/webm,video/ogg" class="pvVideoFile">' +
      '<button type="button" class="btn btn-sm">آپلود فایل ویدیو (حداکثر ۳۰MB)</button>' +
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
  function arrangeCatalogEditor(kind, defaults, category) {
    const grid = document.querySelector("#pvOnline .catalogFields");
    const control = name => grid.querySelector(`[name="${name}"]`);
    const id = control("id");
    if (!id.value) id.value = crypto.randomUUID();
    id.readOnly = true;
    const groups = kind === "plan" ? [
      ["مشخصات پلن", ["title", "category", "type_id", "days", "gb", "unlimited_traffic", "device_limit", "user_limit", "reseller_meter", "user_mode", "sale_max_days", "price", "enabled"]],
      ["نمایش و قوانین", ["old_price", "position", "tag", "section", "body", "faq", "rules", "username_template", "id"]],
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
      const byCategory = (cat) => {
        limitField.hidden = cat !== "panel";
        deviceField.hidden = cat !== "config";
        unlimitedField.hidden = cat !== "config";
      };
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
    activate(panels[0]);
  }
  actions.resource = (key) => {
    const [kind, id] = key.split("/");
    const old = data.products.find((p) => p.kind === kind && p.id === id);
    const item = {
      id: kind === "settings" ? "main" : "",
      title: types[kind],
      enabled: true,
      ...defs[kind],
    };
    if (kind === "plan" && catalogTab === "panel") item.days = 0;
    if (old) for (const k in item) item[k] = old[k] ?? item[k];
    edit(
      types[kind],
      item,
      "resources",
      { kind, version: old?.version || 0 },
      ["type", "plan"].includes(kind) ? old?.category || catalogTab : "",
    );
  };
  actions.credit = () =>
    edit("دفتر کیف پول", { uid: "", delta: 0, reason: "" }, "credit", {
      idem: crypto.randomUUID(),
    });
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
        form(esc(f.get("reason"))),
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
      "پس از قطع اتصال قبلی و تعلیق، مشخصات تازه را ثبت کنید",
      { uid: "", credential: "" },
      "transfer/" + id,
      { previous: s.uid },
    );
  };
  actions.person = async (id) => {
    const p = await api("admin/person/" + id);
    const services = data.services.filter((s) => s.uid === id);
    const orders = data.orders.filter((o) => o.uid === id);
    show(
      "نمای فقط خواندنی · " + p.fullName,
      card(
        p.username,
        [p.id, p.phone, p.handle, p.peer, p.internal_note]
          .map((x) => esc(x || ""))
          .join(" · ") +
          "<p>" +
          money(p.balance) +
          "</p>",
      ) +
        list(orders, (o) =>
          card(o.invoice.plan.title, money(o.amount) + " · " + date(o.created)),
        ) +
        list(services, (s) => card(s.title, (s.ends ? date(s.ends) : "نامحدود"))) +
        list(p.ledger, (l) => card(l.reason, money(l.delta))) +
        button("editMember", "ویرایش حساب", id) +
        button("grant", "ساخت سرویس برای کاربر", id),
    );
  };
  actions.grant = (id) => {
    const plans = data.products.filter((p) => p.kind === "plan" && p.enabled);
    if (!plans.length)
      return show("ساخت سرویس", "ابتدا یک پلن فعال در کاتالوگ بسازید.");
    const typeOf = (p) =>
      data.products.find((t) => t.kind === "type" && t.id === p.type_id)?.title || "";
    show(
      "ساخت دستی سرویس برای کاربر",
      form(
        '<label class="field">پلن<select name="plan">' +
          plans
            .map(
              (p) =>
                `<option value="${esc(p.id)}">${esc((typeOf(p) ? typeOf(p) + " · " : "") + p.title)}${p.category === "panel" ? " (پنل)" : ""}</option>`,
            )
            .join("") +
          "</select></label>" +
          fields([["service", "شناسه سرویس برای شارژ/تمدید (اختیاری)"]], esc),
      ),
    );
    bindModal(async (f) => {
      const body = { uid: id, plan: f.get("plan"), idem: crypto.randomUUID() };
      const service = (f.get("service") || "").trim();
      if (service) body.service = service;
      await api("admin/provision", body);
      location.reload();
    });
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
    edit("افزودن اطلاعات اتصال آماده", { plan: "", credential: "" }, "stock");
  actions.archiveService = (id) => {
    show("بایگانی سرویس تعلیق‌شده", form(esc(id)));
    bindModal(async () => {
      await api("admin/archive/" + id, {});
      location.reload();
    });
  };
  actions.manage = (id) => {
    const s = data.services.find((x) => x.id === id);
    const unit = s.bytes_per_gb || 1e9;
    const cap = s.capacity === 0 ? "نامحدود" : Number(s.capacity) / unit + " GB";
    const used = Number(s.used) / unit;
    const ends = s.ends ? date(s.ends) : "نامحدود";
    show(
      "مدیریت سرویس · " + esc(s.label || s.title),
      form(
        `<p style="color:var(--text-secondary);font-size:12.5px;line-height:1.9">ظرفیت فعلی: ${esc(String(cap))} · مصرف: ${used} · انقضا: ${esc(ends)}<br>عدد مثبت افزایش و منفی کاهش می‌دهد و روی پنل W-UI هم اعمال می‌شود.</p>` +
          fields(
            [
              ["days", "تغییر مدت (روز)", "number", "0"],
              ["gb", "تغییر ترافیک (گیگابایت)", "number", "0"],
              ["users", "تغییر تعداد کاربر پنل", "number", "0"],
            ],
            esc,
          ) +
          `<label><input type="checkbox" name="paused" ${s.paused ? "checked" : ""}>تعلیق سرویس</label>`,
      ),
    );
    bindModal(async (f) => {
      await api("admin/services/" + id, {
        paused: f.has("paused"),
        days: Number(f.get("days")),
        gb: Number(f.get("gb")),
        users: Number(f.get("users")),
      });
      location.reload();
    });
  };
  actions.financeAction = (key) => {
    const [action, id] = key.split("/");
    const o = data.orders.find((x) => x.id === id);
    edit(
      o.invoice.plan.title + " · " + money(o.amount),
      action === "deliver" && !o.requested
        ? { credential: "" }
        : action === "revoke"
          ? { reason: "", refund: false, reconciled: false }
          : {
              reason: "",
              private_note: o.private_note || "",
              reconciled: false,
            },
      "orders/" + id,
      { action },
    );
  };
  const resources = (kinds) =>
    '<div class="actions">' +
    kinds
      .map((k) =>
        button(
          "resource",
          "ثبت " + types[k],
          k + (k === "settings" ? "/main" : ""),
        ),
      )
      .join("") +
    "</div>" +
    list(
      data.products.filter((p) => kinds.includes(p.kind)),
      (p) =>
        card(
          p.title,
          esc(p.id) + " " + button("resource", "ویرایش", p.kind + "/" + p.id),
        ),
    );
  let catalogTab = "config", financeTab = "tx";
  const tabs = (action, items, selected) => `<div class="types">${items.map(([id,label,glyph]) =>
    btn(action,label,glyph,id===selected?"selected":"",id,`aria-pressed="${id===selected}"`)).join("")}</div>`;
  function catalog() {
    const all = data.products.filter(p=>p.category===catalogTab);
    const types = all.filter(p=>p.kind==="type"), plans = all.filter(p=>p.kind==="plan");
    const planRow = p => `<div><div><b>${esc(p.title)}</b><small>${p.days ? Number(p.days)+" روز" : "زمان نامحدود"}${p.category==="panel" ? " · "+(p.user_limit || "نامحدود")+" کاربر" : ""} · ${Number(p.gb)} GB · ${p.enabled ? "فعال" : "غیرفعال"}</small></div>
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
  function orderTable() {
    const rows=data.orders.filter(o=>(!orderStatus || (orderStatus==="due"?o.state==="approved" && o.delivery==="pending":o.state===orderStatus)) &&
      [o.id,o.uid,o.invoice.plan.title,o.tracking].some(v=>String(v||"").toLowerCase().includes(orderSearch.toLowerCase())));
    return table(["سفارش","کاربر","زمان ثبت","مبلغ (تومان)","روش","وضعیت","عملیات"],rows.map(o=>[
      `<strong>${esc(o.invoice.plan.title)}</strong><small>${esc(o.id)}</small>`,button("person",o.uid,o.uid),
      date(o.created),Number(o.amount).toLocaleString("en-US"),({card:"کارت‌به‌کارت",crypto:"رمزارز",wallet:"کیف پول"})[o.method] || esc(o.method),
      (orderStates[o.state] || esc(o.state))+(o.state==="approved" && o.delivery==="pending"?"<small>تحویل نشده</small>":""),
      btn("orderDetails",o.state==="pending_review"?"بررسی رسید":o.state==="approved"&&o.delivery==="pending"?"تحویل":"جزئیات","scan-line","sm",o.id)
    ]));
  }
  function financePage() {
    return tabs("finTab",[["tx","تراکنش‌ها","receipt-text"],["card","کارت‌ها","credit-card"],["crypto","کیف پول ارزی","bitcoin"],["coupon","کد تخفیف","ticket-percent"]],financeTab)+
      (financeTab==="tx"?`<section class="sheet adminList"><div class="filterBar"><label class="field">جستجو<input id="orderSearch" type="search" value="${esc(orderSearch)}" placeholder="نام کاربر، شناسه سفارش یا پیگیری"></label>
      <label class="field">فیلتر وضعیت<select id="orderStatus"><option value="">همه وضعیت‌ها</option>${Object.entries(orderStates).map(([id,title])=>`<option value="${id}" ${orderStatus===id?"selected":""}>${title}</option>`).join("")}</select></label></div>
      <div id="orderRows" aria-live="polite">${orderTable()}</div></section>`:resources([financeTab]));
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
    return card(
      o.invoice.plan.title + " · " + money(o.amount),
      esc(o.uid) +
        " · " +
        esc(o.id) +
        "<p>" +
        date(o.created) +
        " · " +
        esc(o.tracking || "") +
        " " +
        esc(o.last4 || "") +
        "</p>" +
        esc(o.invoice.destination?.destination || "") +
        " " +
        esc(o.invoice.units || "") +
        " " +
        esc(o.reason || "") +
        esc(o.private_note || "") +
        (o.review_required ? " · تطبیق دستی لازم است" : "") +
        (o.receipt
          ? '<a target="_blank" rel="noopener" href="/api/v1/proof/' +
            o.id +
            '">بازرسی رسید</a>'
          : "") +
        (o.state === "pending_review"
          ? act("approve", "تأیید پرداخت") + act("reject", "رد")
          : o.state === "approved"
            ? o.delivery === "pending"
              ? act("deliver", "تحویل دستی") + act("revoke", "لغو تأیید")
              : "تحویل شد" + act("revoke", "لغو پس از تطبیق")
            : "رد یا لغو شد"),
    );
  }
  actions.schedule = () => {
    const s = op.schedule;
    const select = (name, options) =>
      '<select name="' +
      name +
      '">' +
      options
        .map(
          ([v, t]) =>
            '<option value="' +
            v +
            '" ' +
            (v === s[name] ? "selected" : "") +
            ">" +
            t +
            "</option>",
        )
        .join("") +
      "</select>";
    show(
      "زمان‌بندی پشتیبان",
      form(
        select("mode", [
          ["", "خاموش"],
          ["1", "ساعتی"],
          ["3", "هر 3 ساعت"],
          ["6", "هر 6 ساعت"],
          ["12", "هر 12 ساعت"],
          ["daily", "روزانه"],
          ["weekly", "هفتگی"],
        ]) +
          select("zone", [
            ["Asia/Tehran", "تهران"],
            ["UTC", "UTC"],
          ]) +
          fields(
            [
              ["hour", "ساعت", "number", s.hour],
              ["minute", "دقیقه", "number", s.minute],
              ["weekday", "روز هفته، شنبه 6 و یکشنبه 0", "number", s.weekday],
            ],
            esc,
          ),
      ),
    );
    bindModal(async (f) => {
      const body = { ...Object.fromEntries(f), version: s.version };
      const next = await api("admin/schedule", body);
      show(
        "تأیید نوبت‌های بعدی به وقت تهران",
        form(next.slots.map(date).join(" · ") || "خاموش"),
      );
      bindModal(async () => {
        await api("admin/schedule?commit=true", body);
        location.reload();
      });
    });
  };
  actions.receiptCleanup = () => {
    show(
      "تصاویر رسید سفارش‌های قطعی",
      form(fields([["days", "حداقل عمر سفارش به روز", "number", 365]], esc)),
    );
    bindModal(async (f) => {
      const days = Number(f.get("days"));
      const preview = await api("admin/receipts/preview", { days });
      if (!preview.count)
        return show("پاک‌سازی رسید", "رسیدی با این شرایط وجود ندارد.");
      show(
        "حذف تصویر " + preview.count + " رسید",
        form(fields([["password", "رمز مالک", "password"]], esc)),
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
  actions.runBackup = async () => {
    await api("admin/backup", {});
    await render();
  };
  actions.restoreUpload = () => {
    show("بازگردانی از فایل", form(
      '<div class="notice crimson">'+icon("triangle-alert")+'<div>هشدار: همهٔ داده‌های فعلیِ این سرور پاک و با محتوای فایل جایگزین می‌شود. این کار بازگشت‌ناپذیر است و پس از آن باید دوباره وارد شوی.</div></div>'
      +'<label class="field"><span>فایلِ بکاپ (.pv) یا بستهٔ مهاجرت (.tgz)</span><input type="file" name="file" accept=".pv,.tgz,.gz" required></label>'
      +'<label class="field"><span>رمز مالک</span><input type="password" name="password" required autocomplete="current-password" minlength="12"></label>'));
    bindModal(async f => {
      const file = f.get("file");
      if (!file || !file.size) throw new Error("یک فایل انتخاب کنید.");
      const r = await fetch("/api/v1/admin/backup/restore", {
        method: "POST", headers: { "X-PV": "1" }, body: f, cache: "no-store" });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "بازگردانی ناموفق بود.");
      const out = document.querySelector("#pvOnline output");
      if (out) out.textContent = "بازگردانی کامل شد؛ در حال انتقال به صفحهٔ ورود…";
      setTimeout(() => { location.href = "/"; }, 1300);
    });
  };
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
      : widget("پرداخت و تحویل",toggle("auto","تحویل خودکار","با خاموش شدن، مدیر سرویس را از بخش مالی تحویل می‌دهد.")+toggle("unique_price","مبلغ یکتای واریز","مبلغ یکتا برای پرداخت کارت‌به‌کارت.")+toggle("observe","بررسی پرداخت رمزارز","تأیید پرداخت از طریق ناظر پیکربندی‌شده انجام می‌شود."))+
        widget("عضویت و اتصال",toggle("webhook","ارسال وب‌هوک","ارسال رویداد به مقصد مجاز سرور.")+`<label>آستانه هشدار انقضا (روز)<input name="warn" type="number" min="1" max="90" value="${Number(settings.warn)}"></label>`);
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
    show("جستجوی سراسری", '<input id="opsSearch" type="search" aria-label="جستجوی سراسری"><div class="selectionList" id="opsMatches"></div>');
    const input=document.querySelector("#opsSearch"), results=document.querySelector("#opsMatches");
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
        .map(([action,id,title])=>btn(action,title,"chevron-left","bare",id)).join("");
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
    show("افزودن پنل ادمین W-UI",form(fields([["title","نام پنل"],["url","آدرس HTTPS پنل ادمین با مسیر اختصاصی","url"],["token","توکن اپراتور (wuo_)","password"]],esc)));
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
    const descriptions={users:"عضویت، دسترسی و اعتبار حساب‌های کاربری",services:"مصرف، انقضا و وضعیت سرویس‌های کاربران",catalog:"تعرفه‌ها، ظرفیت، قوانین و پرسش‌های متداول",finance:"بررسی سفارش‌ها، پرداخت‌ها و روش‌های تسویه",lessons:"ویرایش، ترتیب و وضعیت انتشار راهنماهای سایت",automation:"سیاست عضویت، پرداخت و تحویل سرویس",crisis:"کنترل دسترسی، اطلاع‌رسانی و جبران اختلال",backup:"خروجی داده‌ها و بازگردانی تغییرات",telegram:"تنظیمات اتصال و دسترسی ربات‌ها"};
    const intro=heading.querySelector("p");
    intro.className=page==="admin"?"phoneDate":"";
    intro.textContent=descriptions[page] || new Date().toLocaleDateString("fa-IR-u-nu-latn");
    heading.querySelector(".actions").innerHTML=page==="admin"?
      btn("runBackup","ثبت نقطه بازیابی","database-backup","sm")+'<a class="btn primary sm" href="/api/v1/admin/report?download=true&days=7">'+icon("download",17)+'دریافت گزارش</a>':"";
    if (page==="admin") {
      const policy=data.products.find(p=>p.kind==="settings") || defs.settings;
      const limited=policy.maintenance || !policy.sales || !policy.registration;
      heading.querySelector("h1").insertAdjacentHTML("beforeend",`<button class="systemDot" data-a="ownerPage" data-id="${limited?"crisis":"automation"}"><i class="dot ${limited?"ruby":"mint"}"></i>${limited?"محدودیت فعال":policy.auto?"تحویل خودکار فعال":"تحویل دستی"}</button>`);
    }
    if (page === "telegram")
      return renderBots(main, actions, button, icon, esc, show);
    if (page === "admin") return renderReport(main, actions, icon, esc, show, data);
    const operations = await api("admin/operations");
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
        `<p class="dim">پنل‌های تأمین‌کنندهٔ W-UI و اتصال اینترفیس‌های هر پنل به پلن‌های فروش.</p>`+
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
          `<div class="actions">${btn("resellerAccess","دسترسی نمایندگان","key","sm",panel.id)}`+
          `${btn("bindWui","اتصال اینترفیس به پلن‌ها","server","sm primary",panel.id)}</div></div>${body}</section>`;
      };
      main.innerHTML=bar+connections.panels.map(card).join("");
      return;
    }
    main.innerHTML = {
      users: () =>
        button("credit", "تغییر موجودی", "") +
        button("pendingBatch", "بررسی گروهی 25 درخواست بعدی", "") +
        '<a href="/api/v1/admin/people?download=true">خروجی اعضا</a>',
      services: () => table(["سرویس","مالک","مصرف / ظرفیت (GB)","اعتبار","وضعیت","عملیات"],data.services.map(s=>[
        `<strong>${esc(s.title)}</strong><small>${esc(s.id)}</small>`,button("person",s.uid,s.uid),
        `<div class="traffic"><bdi>${Number(s.used)/(s.bytes_per_gb || 1e9)} / ${Number(s.capacity)/(s.bytes_per_gb || 1e9)}</bdi><progress max="${Number(s.capacity)}" value="${Number(s.used)}"></progress></div>`,
        (s.ends ? date(s.ends) : "نامحدود"),s.paused?"تعلیق‌شده":s.ends>0 && s.ends<=Date.now()/1000?"منقضی":s.used>=s.capacity?"اتمام حجم":"فعال",
        '<div class="actions tools">'+button("manage","مدیریت",s.id)+button("transfer","واگذاری",s.id)+button("archiveService","بایگانی",s.id)+"</div>"
      ])),
      catalog,
      finance: financePage,
      lessons: lessonManager,
      crisis: () =>
        settingsPage(true) + widget("جبران خسارت همگانی",button("compensate", "جبران گروهی", "")),
      automation: () =>
        settingsPage(false) +
        card(
          "تحویل از موجودی",
          button("addStock", "افزودن سرویس آماده", "") +
            list(data.stock, (s) => card(s.plan, String(s.available))),
        ) +
        card(
          "اتصال بیرونی",
          btn("ownerPage","مدیریت پنل‌های تأمین‌کننده","server","sm","panels"),
        ),
      backup: () =>
        '<div class="two">'+widget("نسخهٔ رمزدار سرور",op.backup
          ? '<p class="dim" style="margin:0 0 11px">کلید پشتیبان تنظیم شده است. همین‌جا دانلود کن؛ نیازی به ترمینال نیست.</p>'
            +'<div class="actions"><a class="btn primary sm" href="/api/v1/admin/backup/download">'+icon("download",17)+'دانلود بکاپ کامل</a>'
            +'<a class="btn sm" href="/api/v1/admin/backup/migration">'+icon("download",17)+'بستهٔ مهاجرت</a></div>'
            +'<p class="dim" style="margin:11px 0 0">«بستهٔ مهاجرت» شاملِ کلیدهای رمز است؛ محرمانه نگه‌دار. بازگردانی روی سرور جدید با دستور <bdi dir="ltr" class="mono">phoenix-verify import</bdi>.</p>'
          : "کلید پشتیبان تنظیم نشده است.")+
        widget("انتقال داده‌ها",'<div class="actions"><a href="/api/v1/admin/people?download=true">کاربران CSV</a><a href="/api/v1/admin/report?download=true&days=30">گزارش فروش CSV</a></div>')+"</div>"+
        widget("نقاط بازیابی",list(op.jobs.filter(j=>j.kind==="backup"),j=>card(j.state,date(j.due)+" · "+esc(j.result || ""))),op.backup?btn("runBackup","ساخت نقطه بازیابی","plus","sm accent"):"")+
        widget("بازگردانی از فایل",'<p class="dim" style="margin:0">فایلِ بکاپ یا بستهٔ مهاجرت را آپلود کن تا داده‌ها بازگردانده شوند — بدون ترمینال. همهٔ داده‌های فعلی جایگزین می‌شود، پس روی سروری بزن که می‌خواهی داده‌اش را جایگزین کنی.</p>',op.backup?btn("restoreUpload","بازگردانی از فایل","database-backup","sm accent"):"")+
        widget("زمان‌بندی",op.slots.map(date).join(" · ") || "خاموش",btn("schedule","زمان‌بندی","calendar-clock","sm"))+
        widget("نگهداری و پاک‌سازی",btn("receiptCleanup","پاک‌سازی رسیدهای قدیمی","trash-2","accent")),

    }[page]();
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
