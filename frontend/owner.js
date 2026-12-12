import { renderBots } from "./bots.js";
import { renderReport } from "./reports.js";
import { api, money, date, bindModal, fields, form } from "./api.js";
const pages = {
  admin: "گزارش",
  users: "اعضا",
  services: "سرویس‌ها",
  catalog: "کاتالوگ",
  finance: "مالی",
  lessons: "آموزش‌ها",
  telegram: "تلگرام",
  automation: "خودکارسازی",
  crisis: "بحران",
  backup: "پشتیبان",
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
  days: "مدت روز",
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
  registration: "ثبت نام",
  sales: "فروش",
  maintenance: "تعمیرات",
  paused: "تعلیق",
  refund: "استرداد به کیف پول",
};
const defs = {
  type: { tag: "", body: "", color: "#FF0000", position: 0 },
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
    body: "",
    rules: "1",
  },
  lesson: { steps: "", target: "", section: "", position: 0, body: "" },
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
export async function start({ actions, show, esc, btn, app }) {
  const nav = document.createElement("nav"),
    main = document.createElement("section");
  nav.className = "actions";
  nav.style.cssText = "justify-content:center;flex-wrap:wrap;padding:16px";
  main.className = "pvHome stack";
  app.before(nav);
  app.after(main);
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
          : k === "steps" || k === "body" || k === "faq"
            ? '<label class="field">' +
              labels[k] +
              '<textarea name="' +
              k +
              '">' +
              esc(v) +
              "</textarea></label>"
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
        html +
          (category
            ? '<select name="category"><option value="config">کانفیگ</option><option value="panel" ' +
              (category === "panel" ? "selected" : "") +
              ">پنل</option></select>"
            : ""),
      ),
    );
    bindModal(async (f) => {
      const body = { ...extra };
      for (const [k, v] of Object.entries(defaults))
        body[k] =
          typeof v === "boolean"
            ? f.has(k)
            : typeof v === "number"
              ? Number(f.get(k))
              : f.get(k);
      if (category) body.category = f.get("category");
      await api("admin/" + path, body);
      location.reload();
    });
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
    if (old) for (const k in item) item[k] = old[k] ?? item[k];
    edit(
      types[kind],
      item,
      "resources",
      { kind, version: old?.version || 0 },
      ["type", "plan"].includes(kind) ? old?.category || "config" : "",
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
        list(services, (s) => card(s.title, date(s.ends))) +
        list(p.ledger, (l) => card(l.reason, money(l.delta))) +
        button("editMember", "ویرایش حساب", id),
    );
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
    const s = data.services.find((s) => s.id === id);
    edit(
      s.title,
      { paused: !!s.paused, days: 0, gb: 0, used: s.used },
      "services/" + id,
    );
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
  async function render() {
    const page = Object.hasOwn(pages, location.hash.slice(1))
      ? location.hash.slice(1)
      : "users";
    nav.innerHTML = Object.entries(pages)
      .map(([id, title]) =>
        btn("ownerPage", title, "", page === id ? "primary sm" : "sm", id),
      )
      .join("");
    const members = app.querySelector("main");
    if (members) members.hidden = page !== "users";
    data = await api("data");
    if (page === "telegram")
      return renderBots(main, actions, button, card, esc, show);
    if (page === "admin") return renderReport(main, actions, button, card);
    op = await api("admin/operations");
    main.innerHTML = {
      users: () =>
        button("credit", "تغییر موجودی", "") +
        button("pendingBatch", "بررسی گروهی 25 درخواست بعدی", "") +
        '<a href="/api/v1/admin/people?download=true">خروجی اعضا</a>',
      services: () =>
        list(data.services, (s) =>
          card(
            s.title,
            esc(s.uid) +
              " · " +
              date(s.ends) +
              " · " +
              s.used / 1e9 +
              " / " +
              s.capacity / 1e9 +
              " GB" +
              button("manage", "مدیریت", s.id) +
              button("transfer", "واگذاری", s.id) +
              button("archiveService", "بایگانی", s.id),
          ),
        ),
      catalog: () => resources(["type", "plan"]),
      finance: () =>
        resources(["card", "crypto", "coupon"]) + list(data.orders, finance),
      lessons: () => resources(["lesson"]),
      crisis: () =>
        resources(["settings"]) + button("compensate", "جبران گروهی", ""),
      automation: () =>
        resources(["settings"]) +
        card(
          "تحویل از موجودی",
          button("addStock", "افزودن سرویس آماده", "") +
            list(data.stock, (s) => card(s.plan, String(s.available))),
        ) +
        card(
          "اتصال بیرونی",
          "تأمین‌کننده و ناظر پرداخت خودکار پیکربندی نشده‌اند.",
        ),
      backup: () =>
        button("receiptCleanup", "پاک‌سازی تصاویر", "") +
        button("schedule", "زمان‌بندی", "") +
        card(
          "نسخهٔ رمزدار",
          op.backup
            ? button("runBackup", "ثبت در صف پشتیبان", "")
            : "کلید تنظیم نشده است",
        ) +
        card("نوبت‌های آینده", op.slots.map(date).join(" · ")) +
        list(op.jobs, (j) =>
          card(
            j.kind,
            esc(j.state) + " · " + date(j.due) + " · " + esc(j.result || ""),
          ),
        ),
    }[page]();
  }
  actions.ownerPage = (id) => {
    location.hash = id;
  };
  addEventListener("hashchange", render);
  await render();
}
