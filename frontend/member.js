import { prepare, compress } from "./receipt.js";
import { api, money, date, bindModal, fields, form } from "./api.js";
export async function start({
  db,
  subject,
  actions,
  Views,
  Router,
  esc,
  show,
  btn,
  channel,
}) {
  const data = await api("data");
  const plans = data.products.filter((p) => p.kind === "plan");
  subject.wallet = data.balance;
  Object.assign(db.settings, {
    warn: data.policy.warn || 5,
    auto: !!data.policy.auto,
    freeze: data.policy.sales === false,
  });
  const base = Views.landing;
  Views.landing = () =>
    (data.policy.announcement
      ? '<div class="pvBox" style="padding:12px;overflow-wrap:anywhere">' +
        esc(data.policy.announcement) +
        "</div>"
      : "") + base();
  const groups = data.products.filter((p) => p.kind === "type");
  db.types = Array.from(new Set(plans.map((p) => p.type_id || p.category))).map(
    (id) => {
      const members = plans.filter((p) => (p.type_id || p.category) === id);
      return { kind: members[0].category, active: true, plans: members };
    },
  );
  db.services = data.services.map((s) => ({
    ...s,
    name: s.label || s.title,
    personal: s.label,
    status: s.paused ? "suspended" : "active",
    end: s.ends * 1000,
    totalGb: s.capacity / 1e9,
    usedGb: s.used / 1e9,
  }));
  db.tx = data.orders.map((o) => ({
    ...o,
    at: o.created * 1000,
    status: o.state,
    m: {
      name: o.invoice.plan.title,
      kind: o.invoice.plan.category,
      renew: o.requested,
    },
  }));
  const card = (title, body) =>
    '<article class="pvBox stack" style="padding:20px;overflow-wrap:anywhere"><h3>' +
    esc(title) +
    "</h3>" +
    body +
    "</article>";
  const list = (items, render) =>
    items.map(render).join("") || "موردی برای نمایش وجود ندارد.";
  const page = (name, body) =>
    '<div class="pvHome stack"><div class="page-header"><h1>' +
    name +
    "</h1>" +
    btn("home", "بازگشت", "arrow-left") +
    "</div>" +
    body +
    "</div>";
  Views.plans = (kind, sid = "") =>
    page(
      sid ? "تمدید سرویس" : "انتخاب پلن",
      (groups.some((g) => g.category === kind)
        ? '<label class="field">نوع سرویس<select id="typeFilter"><option value="">همه</option>' +
          groups
            .filter((g) => g.category === kind)
            .map(
              (g) =>
                '<option value="' +
                esc(g.id) +
                '">' +
                esc(g.title) +
                "</option>",
            )
            .join("") +
          "</select></label>"
        : "") +
        list(
          plans.filter((p) => p.category === kind),
          (p) =>
            card(
              p.title,
              esc(p.section || "") +
                " · " +
                esc(p.tag || "") +
                "<p>" +
                esc(p.body) +
                "</p>" +
                (p.faq
                  ? "<details><summary>پرسش‌ها</summary>" +
                    esc(p.faq) +
                    "</details>"
                  : "") +
                (p.old_price ? "<del>" + money(p.old_price) + "</del>" : "") +
                "<p>" +
                p.gb +
                " GB · " +
                p.days +
                " روز · " +
                money(p.price) +
                "</p>" +
                btn(
                  "checkout",
                  "انتخاب پلن",
                  "shopping-cart",
                  "primary",
                  p.id + "/" + sid,
                ),
            ),
        ),
    );
  Views.renew = (kind) =>
    page(
      "انتخاب سرویس",
      list(
        db.services.filter((s) => s.kind === kind && !s.paused),
        (s) =>
          card(
            s.name,
            date(s.ends) +
              btn("renewOnline", "تمدید", "repeat-2", "primary", s.id),
          ),
      ),
    );
  actions.renewOnline = (id) => {
    document.querySelector("main section").innerHTML = Views.plans(
      db.services.find((s) => s.id === id).kind,
      id,
    );
  };
  actions.lessons = () =>
    show(
      "آموزش‌ها",
      '<input type="search" id="findGuideOnline" placeholder="جستجو">' +
        list(
          data.products.filter((p) => p.kind === "lesson"),
          (p) =>
            card(
              p.title,
              '<p style="white-space:pre-wrap">' +
                esc(p.body) +
                "</p><ol>" +
                (p.steps || "")
                  .split("\n")
                  .filter(Boolean)
                  .map((step) => "<li>" + esc(step) + "</li>")
                  .join("") +
                "</ol>" +
                (p.target
                  ? btn(
                      "lessonTarget",
                      "رفتن به صفحه",
                      "arrow-left",
                      "sm",
                      p.target,
                    )
                  : ""),
            ),
        ),
    );
  actions.lessonTarget = (id) => {
    document.querySelector("dialog").close();
    Router.go(id);
  };
  document.addEventListener("input", (e) => {
    if (e.target.id === "typeFilter") {
      for (const button of document.querySelectorAll(
        "article [data-a=checkout]",
      )) {
        const plan = plans.find(
          (p) => p.id === button.dataset.id.split("/")[0],
        );
        button.closest("article").hidden =
          !!e.target.value && plan.type_id !== e.target.value;
      }
    }
    if (e.target.id === "findGuideOnline")
      document
        .querySelectorAll("dialog article")
        .forEach((a) => (a.hidden = !a.textContent.includes(e.target.value)));
  });
  const originalProfile = actions.myProfile;
  actions.myProfile = () => {
    originalProfile();
    document
      .querySelector("dialog .pvProfile")
      .insertAdjacentHTML(
        "beforeend",
        btn("editContact", "ویرایش اطلاعات تماس", "user", "sm") +
          btn("changePassword", "تغییر رمز", "lock", "sm"),
      );
  };
  actions.changePassword = () => {
    show(
      "تغییر رمز و خروج از همه نشست‌ها",
      form(
        fields(
          [
            ["old", "رمز فعلی", "password"],
            ["new", "رمز تازه با حداقل 12 نویسه", "password"],
          ],
          esc,
        ),
      ),
    );
    bindModal(async (f) => {
      await api("password", Object.fromEntries(f));
      location.replace("/");
    });
  };
  actions.editContact = () => {
    show(
      "اطلاعات تماس",
      form(
        fields(
          [
            ["phone", "شماره تماس", "tel", subject.phone],
            ["handle", "نام تلگرام", "text", subject.handle],
          ],
          esc,
        ) +
          '<label><input type="checkbox" name="alerts" ' +
          (data.alerts ? "checked" : "") +
          "> هشدار تلگرام</label>",
      ),
    );
    bindModal(async (f) => {
      await api("profile", {
        phone: f.get("phone"),
        handle: f.get("handle"),
        alerts: f.has("alerts"),
      });
      location.reload();
    });
  };
  db.notices = data.notices;
  actions.tgInbox = async () => {
    await api("read", {});
    db.notices.forEach((n) => (n.seen = 1));
    document.querySelector(".pvBell em")?.remove();
    show(
      "اعلان‌ها",
      btn("tgMe", "اتصال تلگرام", "bell") +
        list(data.notices, (n) => card(date(n.created), esc(n.body))),
    );
  };
  actions.invoice = (id) => {
    const o = data.orders.find((o) => o.id === id),
      i = o.invoice;
    show(
      "فاکتور " + i.plan.title,
      card(
        id,
        date(o.created) +
          "<p>قیمت " +
          money(i.plan.price) +
          " · تخفیف " +
          money(i.discount) +
          " · مبلغ اضافه " +
          money(o.amount - i.base) +
          "</p><b>" +
          money(o.amount) +
          "</b><p>" +
          esc(i.destination?.destination || "کیف پول یا خرید رایگان") +
          "</p>" +
          esc(o.reason || "") +
          (o.receipt
            ? '<a target="_blank" rel="noopener" href="/api/v1/proof/' +
              id +
              '">رسید</a>'
            : "") +
          (o.service_id
            ? btn("pvService", "سرویس", "server", "primary", o.service_id)
            : "در انتظار تحویل"),
      ),
    );
  };
  actions.pvService = (id) => {
    const s = db.services.find((s) => s.id === id);
    show(
      s.name,
      date(s.ends) +
        " · " +
        s.usedGb +
        " / " +
        s.totalGb +
        " GB" +
        btn("reveal", "نمایش اطلاعات اتصال", "eye", "primary", id) +
        form(
          fields([["label", "نام شخصی", "text", s.label]], esc) +
            '<label><input type="checkbox" name="mute" ' +
            (s.mute ? "checked" : "") +
            "> قطع هشدار تلگرام</label>",
        ),
    );
    bindModal(async (f) => {
      await api("services/" + id, {
        label: f.get("label"),
        mute: f.has("mute"),
      });
      location.reload();
    });
  };
  actions.reveal = async (id) => {
    const url = "services/" + id + "/secret";
    const { value } = await api(url);
    show(
      "اطلاعات اتصال",
      '<pre dir="ltr" style="white-space:pre-wrap;overflow-wrap:anywhere">' +
        esc(value) +
        '</pre><img alt="QR" style="max-width:100%" src="/api/v1/' +
        url +
        '?qr=true">' +
        btn("copy", "کپی", "copy", "primary", value),
    );
  };
  actions.checkout = (key) => {
    const [plan, service] = key.split("/");
    const p = plans.find((x) => x.id === plan);
    const idem = crypto.randomUUID();
    const options = data.products
      .filter((x) => ["card", "crypto"].includes(x.kind))
      .map(
        (x) =>
          '<option value="' +
          x.kind +
          "/" +
          x.id +
          '">' +
          esc(x.title) +
          "</option>",
      )
      .join("");
    show(
      p.title,
      form(
        "<p>" +
          money(p.price) +
          '</p><select name="method"><option value="wallet/">کیف پول</option>' +
          options +
          "</select>" +
          fields([["coupon", "کد تخفیف"]], esc) +
          '<label><input type="checkbox" required> پذیرش قوانین ' +
          esc(p.rules) +
          "</label>",
      ),
    );
    bindModal(async (f) => {
      const [method, destination] = f.get("method").split("/");
      const o = await api("quotes", {
        plan,
        service: service || null,
        method,
        destination,
        coupon: f.get("coupon"),
        rules: p.rules,
        idem,
      });
      if (o.state === "approved") {
        location.hash = "orders";
        location.reload();
        return;
      }
      payment(o);
    });
  };
  const orders = Views.orders;
  Views.orders = () =>
    orders() +
    data.open_quotes
      .map((o) =>
        card(
          o.invoice.plan.title + " · " + money(o.amount),
          date(o.expires) +
            btn("resumeProof", "ثبت واریز قبلی", "receipt-text", "sm", o.id),
        ),
      )
      .join("");
  actions.resumeProof = (id) =>
    payment(data.open_quotes.find((o) => o.id === id));
  function payment(o) {
    const method = o.method;
    const i = o.invoice,
      d = i.destination;
    show(
      "ثبت واریز",
      form(
        (o.expires * 1000 <= Date.now()
          ? "مهلت گذشته است. فقط واریز قبلی را ثبت کنید. دوباره پرداخت نکنید."
          : method === "crypto"
            ? '<img alt="QR" style="max-width:180px" src="/api/v1/quotes/' +
              o.id +
              '/qr">'
            : "") +
          card(
            d.title,
            money(o.amount) +
              " · " +
              esc(i.units || "") +
              " " +
              esc(d.network) +
              "<p dir=ltr>" +
              esc(d.destination) +
              "</p>" +
              btn("copy", "کپی", "copy", "sm", d.destination) +
              "<p>مهلت " +
              date(o.expires) +
              "</p>",
          ) +
          fields(
            [
              ["tracking", method === "card" ? "شماره پیگیری" : "TXID"],
              ...(method === "card" ? [["last4", "4 رقم آخر کارت مبدأ"]] : []),
            ],
            esc,
          ) +
          '<input type="file" name="file" accept="image/png,image/jpeg,image/webp" ' +
          (method === "card" ? "required" : "") +
          '><img hidden style="max-width:100%" alt="پیش‌نمایش رسید">',
      ),
    );
    const input = document.querySelector("#pvOnline input[type=file]");
    prepare(input);
    bindModal(async (proof) => {
      proof.set("id", o.id);
      await compress(proof);
      await api("proof", proof);
      location.hash = "orders";
      location.reload();
    });
  }
  Router.render();
  const token = new URLSearchParams(location.search).get("selection");
  if (token) {
    history.replaceState(null, "", location.pathname + location.hash);
    const choice = await api("bot-selection", { token });
    actions.checkout(choice.plan + "/" + (choice.service || ""));
  }
}
