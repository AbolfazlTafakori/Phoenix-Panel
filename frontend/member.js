import { prepare, compress } from "./receipt.js";
import { api, money, date, bindModal, facts, fields, fileField, form, refresh } from "./api.js";
export async function start({
  db,
  subject,
  actions,
  Views,
  Router,
  esc,
  show,
  btn,
  channel, n, kinds, pill, empty, active, dayLeft, serviceStatus,
  statusTag, methods, mono, mini, icon, pvPict, closeToEnd, sizeText, timeText, clock,
}) {
  const data = await api("data");
  const plans = data.products.filter((p) => p.kind === "plan");
  subject.wallet = data.balance;
  Object.assign(db.settings, {
    warn: data.policy.warn || 5,
    auto: !!data.policy.auto,
    freeze: data.policy.sales === false,
    gateway: !!data.policy.gateway,
  });
  const botReady = !!(subject.bot || subject.telegram);
  const gb = (value) => n(Math.round(value * 100) / 100);
  // A bare number in "rules" is only a version stamp, not text for customers.
  const written = (text) => !/^[\d۰-۹.\s]*$/.test(text || "");
  const volume = (p) =>
    p.unlimited_traffic || (p.category === "panel" && ["users", "time"].includes(p.reseller_meter))
      ? "نامحدود"
      : p.category === "panel" && p.gb >= 1024
        ? gb(p.gb / 1024) + " ترابایت"
        : n(p.gb) + " گیگابایت";
  const liveLine = (s) =>
    s.gone
      ? '<span class="liveNote stale">این سرویس روی سرور پیدا نشد؛ به پشتیبانی پیام دهید.</span>'
      : s.at
        ? `<span class="liveNote ${s.fresh ? "" : "stale"}">${s.fresh ? "زنده · " : "سرور فعلاً پاسخ نمی‌دهد؛ آخرین به‌روزرسانی "}${clock(s.at)}</span>`
        : s.fresh === false
          ? '<span class="liveNote stale">سرور فعلاً پاسخ نمی‌دهد</span>'
          : "";
  const speed = (bytes) => `<bdi dir="ltr">${bytes >= 1e6 ? n(Math.round(bytes / 1e5) / 10) + " MB/s" : n(Math.round(bytes / 1e3)) + " KB/s"}</bdi>`;
  const renewal = (p) =>
    p.reseller_meter === "users"
      ? "افزایش تعداد کاربر"
      : p.reseller_meter === "time"
        ? "تمدید زمان (ماهانه)"
        : "افزایش سهمیه حجم";
  const copyable = (value, label, shown = value) =>
    mono(shown) + mini("copy", "کپی " + label, "copy", value, "bare");
  const base = Views.landing;
  Views.landing = () =>
    (data.policy.announcement
      ? '<div class="pvBox" style="padding:12px;overflow-wrap:anywhere">' +
        esc(data.policy.announcement) +
        "</div>"
      : "") + base();
  const groups = data.products.filter((p) => p.kind === "type");
  const catalog = groups.map(group => ({...group,items:plans.filter(p=>p.type_id===group.id)}));
  for (const kind of ["config","panel"]) {
    const items=plans.filter(p=>p.category===kind && !groups.some(g=>g.id===p.type_id));
    if (items.length) catalog.push({id:"unassigned:"+kind,title:kinds[kind],category:kind,items,enabled:true});
  }
  const named={"#ff0000":"crimson","#00e5ff":"cyan","#10b981":"emerald","#a855f7":"violet","#b4c6de":"amber"};
  db.types = catalog.map(g=>({
    id:g.id,kind:g.category,title:g.title,active:g.enabled,description:g.body || "",badge:g.tag,
    features:Array.isArray(g.features)?g.features:[],
    importantNotice:g.important_notice || "",
    color:named[(g.color||"").toLowerCase()] || "cyan",
    hex:/^#[0-9a-f]{6}$/i.test(g.color)?g.color:"#00e5ff",
    rules:[...new Set(g.items.map(p=>p.rules).filter(written))],
    faqs:g.items.filter(p=>p.faq).map(p=>({q:p.title,a:p.faq})),
    techNotes:[...new Set(g.items.map(p=>p.body).filter(Boolean))],
    plans:g.items.map(p=>({...p,name:p.title,oldPrice:p.old_price,
      capacity:volume(p)}))
  }));
  const reading = (s) => {
    const unit = s.bytes_per_gb || 1e9, counted = unit === 1;
    return {
      ...s,
      name: s.label || s.title,
      personal: s.label,
      status: s.paused || s.off ? "suspended" : "active",
      end: s.ends * 1000,
      unlimited: s.capacity === 0,
      counted,
      // How many users a panel has made is only known from W-UI itself.
      known: !counted || s.users !== undefined,
      totalGb: s.capacity / unit,
      usedGb: counted ? s.users || 0 : s.used / unit,
    };
  };
  db.services = data.services.map(reading);
  db.services.forEach((s) => { s.section = data.products.find((p) => p.kind === "type" && p.id === s.type)?.title || ""; });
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
  const page = (name, body) =>
    '<div class="pvHome stack"><div class="page-header"><h1>' +
    name +
    "</h1>" +
    btn("home", "بازگشت", "arrow-left") +
    "</div>" +
    body +
    "</div>";
  const picked = {};
  let selection;
  actions.pick = id => {
    picked[selection.kind] = id;
    document.querySelector("main section").innerHTML=Views.plans(selection.kind,selection.sid);
  };
Views.plans = (kind, sid='') => {
  selection = {kind,sid};
  const isCfg = kind === 'config',
    renewed = sid && db.services.find((s) => s.id === sid),
    // A renewal offers only what the server accepts for this very service.
    types = db.types.filter((t) => t.kind === kind && t.active)
      .map((t) => renewed ? {...t, plans: t.plans.filter((p) => renewed.renewals.includes(p.id))} : {...t, plans: t.plans.filter((p) => !p.closed)})
      .filter((t) => t.plans.length),
    activeType = types.find(t=>t.id===picked[kind]) || types[0];
  if (!activeType)
    return (
      `<div class="page-header"><h2>خرید ${kinds[kind]}</h2>${btn('home', 'بازگشت به صفحه اصلی')}</div>` +
      empty(renewed ? 'فعلاً پلنی برای تمدید این سرویس فعال نیست. به پشتیبانی پیام دهید.' : 'در حال حاضر نوع فعالی برای فروش وجود ندارد.')
    );
  const accentHex = activeType.hex,
    selId = activeType.id;
  return `          <div class="page-header">
            <div>
              <h2 style="font-size:22px;font-weight:900;">${renewed ? 'تمدید «' + esc(renewed.name) + '»' : isCfg ? 'خرید کانفیگ اختصاصی' : 'خرید پنل نمایندگی و سازمانی'}</h2>
              <p style="font-size:13px;color:var(--text-secondary);">${renewed ? 'این سرویس با پلن‌های زیر تمدید می‌شود؛ یکی را انتخاب کنید' : 'ابتدا نوع سرویس مورد نظر را انتخاب کنید و توضیحات و پلن‌های آن را ببینید'}</p>
            </div>
            ${renewed ? btn('go', 'بازگشت به سرویس‌ها', '', 'btn-glass', 'renew-' + kind) : '<button class="btn btn-glass" data-a="home">بازگشت به صفحه اصلی</button>'}
          </div>

          <!-- Step 1: Multi-Type Selector -->
          <div class="type-selector-grid" ${renewed && types.length === 1 ? 'hidden' : ''}>
            ${types
              .map((t) => {
                const hex = t.hex;
                return `
                <button type="button" class="glass type-tab-card ${t.id === selId ? 'active' : ''}" style="--type-color:${hex};" data-a="pick" data-id="${t.id}" aria-pressed="${t.id === selId}">
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                    ${t.badge ? pill(t.badge, t.color) : '<span></span>'}
                    <span style="font-size:12px;color:var(--text-muted);" class="tabular">${n(t.plans.length)} پلن</span>
                  </div>
                  <div style="font-size:15.5px;font-weight:800;">${esc(t.title)}</div>
                </button>
              `;
              })
              .join('')}
          </div>

          <!-- Dedicated Category Showcase Banner (Full Description + Features) -->
          ${activeType.description || activeType.features.length ? `<div class="glass category-banner" style="--type-color:${accentHex};">
            <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;margin-bottom:8px;">
              <h3 style="font-size:18px;font-weight:900;color:#fff;">${esc(activeType.title)}</h3>
              ${activeType.badge ? pill(activeType.badge, activeType.color) : ''}
            </div>
            <p style="font-size:13.5px;color:var(--text-secondary);line-height:1.8;">${esc(activeType.description)}</p>
            <div class="feature-pills">
              ${(activeType.features || []).map((f) => `<span class="feature-pill"><span style="color:${accentHex};">✦</span> ${esc(f)}</span>`).join('')}
            </div>
          </div>` : ""}

          <!-- Step 2: Sub-Plans Grid -->
          ${
            !activeType.plans.length
              ? empty('فعلاً پلنی برای این نوع نداریم.')
              : `<div class="plans-grid stagger">
            ${activeType.plans
              .map(
                (p) => `
              <div class="glass neon-border-spin ${p.tag ? 'always-glow' : ''} spotlight plan-card" style="--card-accent:${accentHex};">
                <div>
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
                    <strong style="font-size:17px;">${esc(p.name)}</strong>
                    ${p.tag ? `<span class="pill pill-${activeType.color}">${esc(p.tag)}</span>` : ''}
                  </div>
                  <div class="price-wrap">
                    <span class="price-now tabular">${n(p.price)}</span>
                    <span class="price-unit">تومان</span>
                    ${p.oldPrice ? `<span class="price-old tabular">${n(p.oldPrice)}</span>` : ''}
                  </div>
                  <ul class="spec-list">
                    ${p.category === "panel" && sid
                      ? `<li><span>نوع تمدید</span><strong>${renewal(p)}</strong></li>`
                      : `<li><span>مدت اعتبار</span><strong class="tabular">${p.days ? n(p.days)+" روز" : "نامحدود"}</strong></li>`}
                    ${p.category === "panel" && !sid ? `<li><span>سقف کاربر</span><strong>${p.user_limit ? n(p.user_limit) : "نامحدود"}</strong></li>` : ""}
                    ${p.category === "config" && p.device_limit > 1 ? `<li><span>کاربر هم‌زمان</span><strong class="tabular">${n(p.device_limit)}</strong></li>` : ""}
                    <li><span>ظرفیت / حجم</span><strong class="tabular">${esc(p.capacity)}</strong></li>
                    <li><span>تحویل سرویس</span><strong style="color:var(--neon-emerald);">${db.settings.auto ? 'پس از تأیید مالی' : 'توسط مدیر'}</strong></li>
                  </ul>
                </div>
                <button class="btn ${p.tag ? 'btn-primary' : 'btn-glass'} btn-full" data-a="checkout" data-id="${esc(p.id)}/${esc(sid)}" ${db.settings.freeze ? 'disabled' : ''}>انتخاب و پرداخت</button>
              </div>
            `,
              )
              .join('')}
          </div>`
          }

          <!-- Step 3: Dedicated Usage Rules, Technical Specs, Important Notice & FAQ -->
          ${activeType.rules.length || activeType.techNotes.length || activeType.importantNotice || activeType.faqs.length ? `<div class="policy-section">
            <div class="policy-header">
              <div>
                <h3 style="font-size:18.5px;font-weight:900;">توضیحات تکمیلی، قوانین استفاده و شرایط سرویس</h3>
                <p style="font-size:12.5px;color:var(--text-secondary);margin-top:2px;">لطفاً پیش از نهایی کردن خرید، قوانین و نکات فنی مربوط به این دسته‌بندی را مطالعه فرمایید</p>
              </div>
              <span class="pill pill-${activeType.color}">${esc(activeType.title)}</span>
            </div>

            <div class="policy-grid">
              <!-- Usage Rules & Policy -->
              ${activeType.rules.length ? `<div class="glass policy-card">
                <div class="policy-card-title">
                  <div class="policy-icon" style="background:var(--neon-crimson-soft);color:var(--neon-crimson);border:1px solid rgba(255,0,0,0.35);">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
                  </div>
                  <span>قوانین و شرایط استفاده</span>
                </div>
                <ul class="policy-list">
                  ${(activeType.rules || [])
                    .map(
                      (r, i) => `
                    <li>
                      <span class="policy-bullet" style="background:var(--neon-crimson-soft);color:var(--neon-crimson);">${n(i + 1)}</span>
                      <span>${esc(r)}</span>
                    </li>
                  `,
                    )
                    .join('')}
                </ul>
              </div>` : ""}

              <!-- Technical Specs, Delivery & Support -->
              ${activeType.techNotes.length ? `<div class="glass policy-card">
                <div class="policy-card-title">
                  <div class="policy-icon" style="background:var(--neon-cyan-soft);color:var(--neon-cyan);border:1px solid rgba(0,229,255,0.35);">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
                  </div>
                  <span>توضیحات فنی، تحویل و پشتیبانی</span>
                </div>
                <ul class="policy-list">
                  ${(activeType.techNotes || [])
                    .map(
                      (n) => `
                    <li>
                      <span class="policy-bullet" style="background:var(--neon-cyan-soft);color:var(--neon-cyan);">✓</span>
                      <span>${esc(n)}</span>
                    </li>
                  `,
                    )
                    .join('')}
                </ul>
              </div>` : ""}
            </div>

            ${
              activeType.importantNotice
                ? `
              <div class="notice-callout">
                <div style="color:var(--neon-amber);flex-shrink:0;margin-top:2px;">
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
                </div>
                <div style="font-size:13px;color:var(--text-primary);line-height:1.8;">${esc(activeType.importantNotice)}</div>
              </div>
            `
                : ''
            }

            ${
              activeType.faqs && activeType.faqs.length
                ? `
              <div class="glass faq-box">
                <div style="font-size:14.5px;font-weight:800;margin-bottom:8px;color:var(--text-primary);">پاسخ به سوالات متداول این سرویس</div>
                ${activeType.faqs
                  .map(
                    (f, idx) => `
                  <div class="faq-item ${idx === 0 ? 'open' : ''}">
                    <button class="faq-q" data-a="faqToggle" aria-expanded="${idx === 0}">
                      <span>${esc(f.q)}</span>
                      <span class="faq-arrow">▼</span>
                    </button>
                    <div class="faq-a">${esc(f.a)}</div>
                  </div>
                `,
                  )
                  .join('')}
              </div>
            `
                : ''
            }
          </div>` : ""}`;
};
actions.faqToggle = (_, el) => el.setAttribute('aria-expanded', el.parentElement.classList.toggle('open'));
const meter = (tone, i, label, value, note, percent) =>
  `<div class="renewMeter ${tone}"><small>${icon(i, 16)}${label}</small><b>${value}</b><i><em style="width:${percent}%"></em></i><span>${note}</span></div>`;
const renewCard = (s) => {
  const onSale = s.renewals.length > 0,
    days = data.orders.find((o) => o.service_id === s.id && o.state === "approved")?.invoice.plan.days || 30;
  const live = active(s), left = dayLeft(s), what = s.counted ? "کاربر" : "حجم", rest = Math.max(0, s.totalGb - s.usedGb),
    share = s.unlimited || !s.known ? 100 : Math.min(100, Math.round((rest * 100) / s.totalGb)),
    ended = s.ends && !left;
  return `<article class="renewCard glass" data-sid="${esc(s.id)}">
    <header>${pvPict(s.kind === "config" ? "network" : "server", s.kind === "config" ? "sky" : "lilac")}
      <div><h3>${esc(s.name)}</h3><small>${esc(s.section || kinds[s.kind])}${s.label ? " · " + esc(s.title) : ""}</small></div>
      ${live && closeToEnd(s) ? pill("نزدیک انقضا", "amber") : serviceStatus(s)}</header>
    <div class="renewMeters">
      ${meter(share ? (share <= 20 ? "gold" : "sky") : "spent", "gauge", what + " باقی‌مانده",
        s.unlimited ? "نامحدود" : s.known ? sizeText(s, rest) : "—",
        (s.known ? sizeText(s, s.usedGb) + (s.counted ? " ساخته شده" : " مصرف شده") : "") +
          (s.unlimited ? "" : (s.known ? " · از " : "تا ") + sizeText(s, s.totalGb)), share)}
      ${meter(ended ? "spent" : closeToEnd(s) ? "gold" : "mint", "calendar-clock", "زمان باقی‌مانده",
        timeText(s),
        s.ends ? (ended ? "پایان: " : "تا ") + date(s.ends).split(" · ")[0] : s.waiting ? "هنوز وصل نشده است" : "بدون تاریخ پایان",
        s.ends ? Math.min(100, Math.round((left * 100) / days)) : 100)}
    </div>
    <div class="renewId"><small>شناسه</small>${mono(s.id)}${mini("copy", "کپی شناسه", "copy", s.id, "bare")}${btn("pvService", "نام دلخواه", "pencil", "sm bare", s.id)}</div>
    <div class="liveRow">${liveLine(s)}</div>
    <footer><button class="btn btn-primary" data-a="renewOnline" data-id="${esc(s.id)}" ${db.settings.freeze || s.status === "suspended" || !onSale ? "disabled" : ""}>${icon("refresh-cw", 17)}${onSale ? "تمدید سرویس" : "پلن غیرفعال"}</button>
      ${live ? btn("reveal", "اطلاعات / QR", "qr-code", "btn-glass", s.id) : ""}</footer>
  </article>`;
};
Views.renew = (kind) => {
  const isCfg = kind === 'config',
    list = db.services.filter((s) => s.kind === kind);
  return `          <div class="page-header">
            <div>
              <h2 style="font-size:22px;font-weight:900;">${isCfg ? 'تمدید کانفیگ‌های من' : 'تمدید پنل‌های من'}</h2>
              <p style="font-size:13px;color:var(--text-secondary);">فقط سرویس‌هایی که قبلاً در حساب شما خریداری شده‌اند نمایش داده می‌شوند</p>
            </div>
            <button class="btn btn-glass" data-a="home">بازگشت به صفحه اصلی</button>
          </div>

          ${
            !list.length
              ? `
            <div class="glass" style="padding:48px 24px;text-align:center;max-width:480px;margin:24px auto;">
              <h3 style="margin-bottom:8px;">هنوز ${isCfg ? 'کانفیگی' : 'پنلی'} خریداری نکرده‌اید</h3>
              <p style="font-size:13px;color:var(--text-secondary);margin-bottom:20px;">برای شروع، اولین سرویس خود را از بخش خرید انتخاب کنید.</p>
              <button class="btn btn-primary" data-a="go" data-id="${kind}">رفتن به بخش خرید</button>
            </div>
          `
              : `
            <div class="owned-grid stagger">
              ${list
                .map(renewCard)
                .join('')}
            </div>
          `
          }`;
};

  actions.renewOnline = (id) => {
    document.querySelector("main section").innerHTML = Views.plans(
      db.services.find((s) => s.id === id).kind,
      id,
    );
  };
  // Turn an operator-set video field into a safe player: a direct file plays
  // inline, a YouTube/Aparat link becomes a sandboxed embed from a fixed host
  // allowlist (matching the page CSP), anything else stays a plain link.
  const videoEmbed = (raw) => {
    const value = (raw || "").trim();
    if (!value) return "";
    let src = "",
      direct = false;
    if (/^\/api\/v1\/media\/[A-Za-z0-9_-]+$/.test(value)) {
      return (
        '<video class="lessonVideo" controls preload="metadata" playsinline style="width:100%;margin:12px 0;border-radius:12px;background:#000" src="' +
        esc(value) +
        '"></video>'
      );
    }
    try {
      const u = new URL(value);
      if (u.protocol !== "https:") return "";
      const host = u.hostname.replace(/^www\./, "");
      if (/\.(mp4|webm|ogg)$/i.test(u.pathname)) {
        src = u.href;
        direct = true;
      } else if (host === "youtube.com" || host === "m.youtube.com") {
        const id = u.searchParams.get("v");
        if (id) src = "https://www.youtube.com/embed/" + encodeURIComponent(id);
      } else if (host === "youtu.be") {
        const id = u.pathname.slice(1).split("/")[0];
        if (id) src = "https://www.youtube.com/embed/" + encodeURIComponent(id);
      } else if (host === "youtube-nocookie.com") {
        src = u.href;
      } else if (host === "aparat.com") {
        const m = u.pathname.match(/\/v\/([A-Za-z0-9]+)/);
        if (m) src = "https://www.aparat.com/video/video/embed/videohash/" + m[1] + "/vt/frame";
        else if (u.pathname.includes("/embed/")) src = u.href;
      }
    } catch {
      return "";
    }
    if (!src)
      return (
        '<a class="btn btn-glass btn-sm" style="margin:10px 0" target="_blank" rel="noopener noreferrer" href="' +
        esc(value) +
        '">مشاهدهٔ ویدیو</a>'
      );
    if (direct)
      return (
        '<video class="lessonVideo" controls preload="metadata" playsinline style="width:100%;margin:12px 0;border-radius:12px;background:#000" src="' +
        esc(src) +
        '"></video>'
      );
    return (
      '<div class="lessonVideo" style="position:relative;aspect-ratio:16/9;margin:12px 0;border-radius:12px;overflow:hidden;background:#000">' +
      '<iframe src="' +
      esc(src) +
      '" loading="lazy" allowfullscreen referrerpolicy="no-referrer" ' +
      'sandbox="allow-scripts allow-same-origin allow-presentation" ' +
      'allow="fullscreen; encrypted-media; picture-in-picture" ' +
      'title="ویدیوی آموزشی" style="position:absolute;inset:0;width:100%;height:100%;border:0"></iframe></div>'
    );
  };
  const lessonTargets = {
    home: "رفتن به صفحه اصلی", hub: "رفتن به میز کار", orders: "رفتن به سفارش‌های من",
    config: "رفتن به خرید کانفیگ", panel: "رفتن به خرید پنل",
    "renew-config": "رفتن به تمدید کانفیگ", "renew-panel": "رفتن به تمدید پنل",
  };
  const lessonCard = (p) => {
    const steps = (p.steps || "").split("\n").map((step) => step.trim()).filter(Boolean);
    const about = [p.section && `<bdi>${esc(p.section)}</bdi>`, steps.length && `<bdi>${n(steps.length)} مرحله</bdi>`].filter(Boolean).join(" · ");
    return `<article class="lessonItem pvBox">
      <header>${pvPict("book-open", "ruby")}<div><h3>${esc(p.title)}</h3>${about ? `<small>${about}</small>` : ""}</div></header>
      ${videoEmbed(p.video)}
      ${p.body ? `<p>${esc(p.body)}</p>` : ""}
      ${steps.length ? `<ol>${steps.map((step) => `<li><span>${esc(step)}</span></li>`).join("")}</ol>` : ""}
      ${p.target ? btn("lessonTarget", lessonTargets[p.target], "arrow-left", "sm", p.target) : ""}
    </article>`;
  };
  Views.lessons = () => {
    const lessons = data.products.filter((p) => p.kind === "lesson");
    return (
      '<div class="pvGuidePage">' +
      '<div class="pvBoxHead"><h2>آموزش‌ها</h2></div>' +
      '<input type="search" id="findGuideOnline" class="input" style="width:100%;margin:10px 0" placeholder="جستجو در آموزش‌ها">' +
      '<p class="dim" id="noGuide" role="status" hidden>آموزشی با این عبارت پیدا نشد.</p>' +
      '<div class="lessonList">' +
      (lessons.length
        ? lessons.map(lessonCard).join("")
        : empty("هنوز آموزشی منتشر نشده است.")) +
      "</div></div>"
    );
  };
  actions.lessons = () => Router.go("lessons");
  actions.lessonTarget = (id) => Router.go(id);
  document.addEventListener("input", (e) => {
    if (e.target.id === "findGuideOnline") {
      const q = e.target.value.trim();
      const items = [...document.querySelectorAll(".lessonList .lessonItem")];
      items.forEach((a) => (a.hidden = !a.textContent.includes(q)));
      document.querySelector("#noGuide").hidden =
        !items.length || items.some((a) => !a.hidden);
    }
  });
  const originalProfile = actions.myProfile;
  actions.myProfile = () => {
    originalProfile();
    document
      .querySelector("dialog .pvProfile > .actions")
      .insertAdjacentHTML(
        "afterbegin",
        btn("editContact", "ویرایش اطلاعات تماس", "pencil") +
          btn("changePassword", "تغییر رمز", "key-round"),
      );
  };
  actions.changePassword = () => {
    show(
      "تغییر رمز",
      form(
        "<p>پس از تغییر رمز، از همهٔ دستگاه‌ها خارج می‌شوید و باید دوباره وارد شوید.</p>" +
        fields(
          [
            ["old", "رمز فعلی", "password", "", 'required autocomplete="current-password"'],
            ["new", "رمز تازه (حداقل 12 نویسه)", "password", "", 'required minlength="12" maxlength="128" autocomplete="new-password"'],
          ],
          esc,
        ),
        "تغییر رمز",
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
            ["phone", "شماره تماس", "tel", subject.phone || "", 'dir="ltr" autocomplete="tel" maxlength="24"'],
            ["handle", "نام کاربری تلگرام", "text", subject.handle || "", 'dir="ltr" autocomplete="off" maxlength="33"'],
          ],
          esc,
        ) +
          (botReady
            ? '<label><input type="checkbox" name="alerts" ' +
              (data.alerts ? "checked" : "") +
              "> دریافت هشدارها در تلگرام</label>"
            : ""),
        "ذخیره",
      ),
    );
    bindModal(async (f) => {
      await api("profile", {
        phone: f.get("phone"),
        handle: f.get("handle"),
        alerts: botReady ? f.has("alerts") : !!data.alerts,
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
      (botReady
        ? btn("tgMe", subject.telegram ? "تنظیمات تلگرام" : "اتصال تلگرام", "send")
        : "") +
        (data.notices.length
          ? '<div class="noticeList">' +
            data.notices
              .map((x) => "<div><p>" + esc(x.body) + "</p><small>" + date(x.created) + "</small></div>")
              .join("") +
            "</div>"
          : empty("هنوز اعلانی ندارید.", "", "bell")),
    );
  };
  actions.invoice = (id) => {
    const o = data.orders.find((o) => o.id === id),
      i = o.invoice;
    const extra = Number.isFinite(i.base) ? o.amount - i.base : 0;
    show(
      "فاکتور " + i.plan.title,
      facts([
        ["شماره سفارش", copyable(id, "شماره سفارش")],
        ["زمان ثبت", date(o.created)],
        ["وضعیت پرداخت", statusTag(o.state)],
        [
          "تحویل",
          o.state !== "approved"
            ? ""
            : o.service_id || o.delivery === "delivered"
              ? "تحویل‌شده"
              : "در انتظار تحویل",
        ],
        ["روش پرداخت", esc(methods[o.method] || o.method)],
        ["مقصد پرداخت", i.destination ? mono(i.destination.destination) : ""],
        ["قیمت پلن", money(i.plan.price)],
        ["تخفیف", i.discount > 0 ? money(i.discount) : ""],
        ["رقم یکتای واریز", extra > 0 ? money(extra) : ""],
        ["مبلغ نهایی", "<strong>" + money(o.amount) + "</strong>"],
        ["توضیح", esc(o.reason || "")],
      ]) +
        (o.receipt
          ? '<a class="btn btn-glass" target="_blank" rel="noopener" href="/api/v1/proof/' +
            id +
            '">مشاهدهٔ رسید</a>'
          : "") +
        (db.services.some((s) => s.id === o.service_id)
          ? btn("pvService", "مشاهدهٔ سرویس", "server", "primary", o.service_id)
          : ""),
    );
  };
  const usage = (s) => `<div class="stack" data-live="${esc(s.id)}">${facts([
    ["نوع سرویس", kinds[s.kind] + (s.label ? " · " + esc(s.title) : "")],
    ["دسته‌بندی", esc(s.section)],
    ["شناسه", copyable(s.id, "شناسه")],
    ["وضعیت", serviceStatus(s)],
    [s.counted ? "سقف کاربر" : "حجم کل", s.unlimited ? "نامحدود" : sizeText(s, s.totalGb)],
    [s.counted ? "کاربر ساخته‌شده" : "مصرف‌شده", s.known ? sizeText(s, s.usedGb) : ""],
    ["باقی‌مانده", !s.unlimited && s.known ? sizeText(s, Math.max(0, s.totalGb - s.usedGb)) : ""],
    ["ترافیک مصرف‌شده", s.counted && s.traffic !== undefined ? gb(s.traffic / 1024 ** 3) + " گیگابایت" : ""],
    ["کاربر ساخته‌شده", !s.counted && s.users !== undefined ? n(s.users) + (s.users_limit ? " از " + n(s.users_limit) : "") : ""],
    ["زمان باقی‌مانده", timeText(s)],
    ["پایان اعتبار", s.ends ? date(s.ends) : ""],
    ["اتصال", s.online === undefined || !s.fresh ? "" : s.online ? n(s.online) + " دستگاه وصل است" : "الان وصل نیست"],
    ["سرعت لحظه‌ای", s.fresh && (s.down || s.up) ? "دانلود " + speed(s.down) + " · آپلود " + speed(s.up) : ""],
  ])}<div class="liveRow">${liveLine(s)}</div>${
    btn("reveal", "نمایش اطلاعات اتصال", "eye", "primary", s.id, active(s) ? "" : "disabled")}</div>`;
  actions.pvService = (id) => {
    const s = db.services.find((s) => s.id === id);
    show(
      s.name,
      usage(s) +
        form(
          fields([["label", "نام دلخواه", "text", s.label || "", 'maxlength="80"']], esc) +
            (botReady
              ? '<label><input type="checkbox" name="mute" ' +
                (s.mute ? "checked" : "") +
                "> قطع هشدار تلگرام برای این سرویس</label>"
              : ""),
          "ذخیره",
        ),
    );
    bindModal(async (f) => {
      await api("services/" + id, {
        label: f.get("label"),
        mute: botReady ? f.has("mute") : !!s.mute,
      });
      location.reload();
    });
  };
  // A delivery is plain text, one item per line: an https line is a subscription
  // link, any other scheme is a direct config, the rest is free text. Reseller
  // panels are delivered as address, username and password.
  const linkName = (link, i) => {
    try {
      const name = decodeURIComponent(link.split("#").slice(1).join("#")).trim();
      if (name) return name;
    } catch {}
    return "کانفیگ " + n(i + 1);
  };
  let links = null;
  const linkBox = (value, label) =>
    `<div class="linkBox"><bdi class="mono" dir="ltr">${esc(value)}</bdi>${mini("copy", "کپی " + label, "copy", value, "bare")}</div>`;
  const linkPane = () => {
    const { id, subs, configs, tab, at } = links, direct = tab === "configs",
      list = direct ? configs : subs, item = list[at];
    return `${subs.length && configs.length
      ? `<div class="types linkTabs">${[["subs", "سابسکریپشن", "refresh-cw"], ["configs", "کانفیگ مستقیم", "network"]]
          .map(([key, label, glyph]) => btn("linkTab", label, glyph, tab === key ? "selected" : "", key, `aria-pressed="${tab === key}"`)).join("")}</div>`
      : ""}
      <p class="linkHint">${direct
        ? "این کانفیگ را مستقیم در برنامه وارد کنید. اگر تنظیمات سرور عوض شود، باید کانفیگ تازه بگیرید."
        : "این لینک را در بخش سابسکریپشن برنامه اضافه کنید. با به‌روزرسانی آن، کانفیگ‌ها همیشه تازه می‌مانند."}</p>
      ${list.length > 1
        ? `<div class="linkPicks">${list.map((x, i) =>
            `<button type="button" data-a="linkPick" data-id="${i}" aria-pressed="${i === at}">${esc(direct ? linkName(x.value, i) : "لینک " + n(i + 1))}</button>`).join("")}</div>`
        : ""}
      <figure class="linkQr"><img alt="کد QR ${direct ? "کانفیگ" : "سابسکریپشن"}" src="/api/v1/services/${esc(id)}/secret?qr=true&part=${item.part}"><figcaption>با دوربین برنامه اسکن کنید</figcaption></figure>
      ${linkBox(item.value, direct ? "کانفیگ" : "لینک")}
      <div class="linkActions">${btn("copy", direct ? "کپی کانفیگ" : "کپی لینک سابسکریپشن", "copy", "primary", item.value)}
      ${direct && list.length > 1 ? btn("copy", "کپی همه", "copy", "", list.map((x) => x.value).join("\n")) : ""}</div>`;
  };
  const drawLinks = () => {
    const host = document.querySelector("#linkPane");
    host.innerHTML = linkPane();
    const image = host.querySelector("img");
    image.onerror = () => image.closest("figure").remove();
  };
  actions.linkTab = (tab) => { Object.assign(links, { tab, at: 0 }); drawLinks(); };
  actions.linkPick = (at) => { links.at = Number(at); drawLinks(); };
  actions.reveal = async (id) => {
    const s = db.services.find((x) => x.id === id);
    const { value } = await api("services/" + id + "/secret");
    const items = value.split("\n").map((x) => x.trim()).filter(Boolean).map((value, part) => ({ value, part }));
    const web = (x) => /^https?:\/\//i.test(x.value), scheme = (x) => /^[a-z][a-z0-9+.-]*:\/\//i.test(x.value);
    const head = `<div class="linkHead">${pvPict(s.kind === "config" ? "network" : "server", s.kind === "config" ? "sky" : "lilac")}<div><b>${esc(s.name)}</b><small>${
      s.end ? "اعتبار تا " + date(s.ends).split(" · ")[0] : "بدون تاریخ پایان"}</small></div></div>`;
    if (s.kind === "panel" && items.length && web(items[0]) && !items.slice(1, 3).some(scheme)) {
      const [address, user, pass, ...rest] = items.map((x) => x.value);
      show("اطلاعات ورود به پنل", `<div class="linkView">${head}${facts([
        ["آدرس پنل", copyable(address, "آدرس پنل")],
        user && ["نام کاربری", copyable(user, "نام کاربری")],
        pass && ["رمز عبور", copyable(pass, "رمز عبور")],
        ...rest.map((x) => ["توضیح", esc(x)]),
      ])}<div class="linkActions"><a class="btn btn-primary" href="${esc(address)}" target="_blank" rel="noopener noreferrer">${icon("arrow-left", 17)}ورود به پنل</a>${
        btn("copy", "کپی همه", "copy", "", items.map((x) => x.value).join("\n"))}</div></div>`);
      return;
    }
    const subs = items.filter(web), configs = items.filter((x) => !web(x) && scheme(x)), notes = items.filter((x) => !scheme(x));
    links = { id, subs, configs, tab: subs.length ? "subs" : "configs", at: 0 };
    show("اطلاعات اتصال", `<div class="linkView">${head}${subs.length || configs.length ? '<div id="linkPane"></div>' : ""}${
      notes.length ? linkBox(notes.map((x) => x.value).join("\n"), "توضیحات") : ""}</div>`);
    if (subs.length || configs.length) drawLinks();
  };
  actions.checkout = (key) => {
    const [plan, service] = key.split("/");
    const p = plans.find((x) => x.id === plan);
    const idem = crypto.randomUUID();
    const only = p.cards || [];
    const destinations = data.products.filter(x=>x.kind==="card" && (!only.length || only.includes(x.id)) || x.kind==="crypto");
    const gates = data.policy.gateways || [];
    // Only offer what the owner has actually set up; the wallet needs a balance.
    const avail = {
      gateway: !!db.settings.gateway,
      card: destinations.some(x=>x.kind==="card"),
      crypto: destinations.some(x=>x.kind==="crypto"),
      wallet: subject.wallet > 0,
    };
    const choices = [["gateway","shopping-bag"],["card","credit-card"],["crypto","bitcoin"],["wallet","wallet"]];
    const offered = choices.filter(([id])=>avail[id]);
    if (!offered.length) offered.push(choices[3]);
    let method=offered[0][0];
    show(service?"تمدید سرویس":"تکمیل سفارش",form(
      `<h3>${esc(p.title)}</h3>
      ${facts([
        service && p.category==="panel" ? ["نوع تمدید",renewal(p)] : ["مدت اعتبار",p.days ? n(p.days)+" روز" : "نامحدود"],
        ["حجم",volume(p)],
        ["کاربر هم‌زمان",p.category==="config" && p.device_limit>1 ? n(p.device_limit) : ""],
        ["سقف کاربر",p.category==="panel" && p.user_limit ? n(p.user_limit) : ""],
        ["قیمت پلن","<strong>"+money(p.price)+"</strong>"],
      ])}
      ${service && p.category==="config" && data.policy.afresh ? "<p>حجم و زمان باقی‌مانده به دورهٔ تازه اضافه نمی‌شود.</p>" : ""}
      ${fields([["coupon","کد تخفیف (اختیاری)","text","",'dir="ltr" autocomplete="off"']],esc)}
      <div class="field"><span>روش پرداخت</span><div class="types payTabs">${offered.map(([id,glyph])=>btn("paymentMethod",methods[id],glyph,"",id)).join("")}</div></div>
      <div class="method stack"></div>
      ${written(p.rules)?`<details class="rulesBox"><summary>قوانین این سرویس</summary><p style="white-space:pre-wrap">${esc(p.rules)}</p></details>`:""}
      <label><input type="checkbox" required> قوانین و شرایط استفاده را مطالعه کرده و می‌پذیرم.</label>`,"ادامه و پرداخت"),true);
    actions.paymentMethod = id => {
      method=id;
      const host=document.querySelector("#pvOnline");
      host.querySelectorAll(".payTabs button").forEach(el=>{
        const on=el.dataset.id===id;
        el.classList.toggle("selected",on);el.setAttribute("aria-pressed",on);
      });
      host.querySelector(".method").innerHTML=
        id==="gateway"?(gates.length>1?'<label class="field">درگاه<select name="destination">'+gates.map(x=>`<option value="${esc(x.id)}">${esc(x.title)}</option>`).join("")+"</select></label>"
          :`<input type="hidden" name="destination" value="${esc(gates.length?gates[0].id:"")}">`)+'<p class="dim">به صفحهٔ پرداخت امن منتقل می‌شوید و پس از پرداخت، سفارش خودکار تأیید می‌شود.</p>':
        id==="crypto"?coins():
        id==="wallet"?'<p class="dim">موجودی کیف پول: '+money(subject.wallet)+(subject.wallet<p.price?" · برای این پلن کافی نیست.":"")+'</p>':
        '<label class="field">کارت مقصد<select name="destination">'+destinations.filter(x=>x.kind===id)
          .map(x=>`<option value="${esc(x.id)}">${esc(x.title)}</option>`).join("")+"</select></label>";
    };
    // Coin first, then only the networks the shop takes that coin on.
    const wallets = destinations.filter(x=>x.kind==="crypto"), coinOf = x => x.symbol || x.title;
    const order = ["USDT","TRX","BNB","GRAM"], place = x => (order.indexOf(coinOf(x)) + 1) || 9;
    wallets.sort((a,b)=>place(a)-place(b));
    let coin = wallets.length ? coinOf(wallets[0]) : "";
    const coins = () => {
      const nets = wallets.filter(x=>coinOf(x)===coin);
      return `<div class="field"><span>رمزارز</span><div class="types coinTabs">${[...new Map(wallets.map(x=>[coinOf(x),x])).values()].map(x=>
        `<button type="button" class="btn btn-glass ${coinOf(x)===coin?"selected":""}" data-a="payCoin" data-id="${esc(coinOf(x))}" aria-pressed="${coinOf(x)===coin}">${esc(x.title)}${x.symbol?` <bdi dir="ltr">${esc(x.symbol)}</bdi>`:""}</button>`).join("")}</div></div>
        <label class="field">شبکهٔ انتقال<select name="destination">${nets.map(x=>`<option value="${esc(x.id)}">${esc(x.network)}</option>`).join("")}</select></label>
        <p class="dim">نرخ هر ${esc(nets[0].title)}: ${money(nets[0].rate)}؛ این نرخ تا پایان مهلت پرداخت برای شما ثابت می‌ماند.</p>`;
    };
    actions.payCoin = id => { coin = id; document.querySelector("#pvOnline .method").innerHTML = coins(); };
    actions.paymentMethod(method);
    bindModal(async f => {
      const destination=f.get("destination") || "";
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
      if (o.invoice && o.invoice.gateway && o.invoice.gateway.url) {
        (window.pvOpen || ((u) => { location.href = u; }))(o.invoice.gateway.url);
        return;
      }
      payment(o);
    });
  };
  const orders = Views.orders;
  Views.orders = () => orders(data.open_quotes);
  actions.resumeProof = (id) =>
    payment(data.open_quotes.find((o) => o.id === id));
  actions.resumeGateway = (id) => {
    const o = data.open_quotes.find((x) => x.id === id);
    if (o && o.invoice.gateway && o.invoice.gateway.url) (window.pvOpen || ((u) => { location.href = u; }))(o.invoice.gateway.url);
  };
  function payment(o) {
    const method = o.method;
    const i = o.invoice,
      d = i.destination;
    show(
      "ثبت واریز",
      form(
        (o.expires * 1000 <= Date.now()
          ? '<div class="notice amber"><div>مهلت پرداخت گذشته است. فقط اگر قبلاً واریز کرده‌اید آن را ثبت کنید و دوباره پرداخت نکنید.</div></div>'
          : method === "crypto"
            ? '<img alt="QR" class="qrShot" src="/api/v1/quotes/' + o.id + '/qr">'
            : "") +
          facts([
            [method === "card" ? "کارت مقصد" : "رمزارز", esc(d.title)],
            ["شبکه", esc(d.network || "")],
            ["نرخ هر واحد", d.coin && i.rate ? money(i.rate) : ""],
            [
              method === "card" ? "شماره کارت" : "آدرس کیف پول",
              copyable(
                d.destination,
                method === "card" ? "شماره کارت" : "آدرس",
                /^\d{16}$/.test(d.destination)
                  ? d.destination.replace(/(\d{4})(?=\d)/g, "$1 ")
                  : d.destination,
              ),
            ],
            ["مقدار ارز", i.units ? copyable(i.units, "مقدار") : ""],
            [
              method === "card" ? "مبلغ دقیق واریز" : "معادل تومانی",
              method === "card"
                ? "<strong>" + money(o.amount) + "</strong>" + mini("copy", "کپی مبلغ", "copy", String(o.amount), "bare")
                : money(o.amount),
            ],
            ["مهلت پرداخت", date(o.expires)],
          ]) +
          (d.coin
            ? `<div class="notice amber"><div>فقط روی شبکهٔ ${esc(d.network)} بفرستید و مقداری که به مقصد می‌رسد دقیقاً <b dir="ltr">${esc(i.units)}</b> باشد؛ کارمزد برداشت کیف پول یا صرافی را جدا حساب کنید.${d.verify ? " پس از ثبت شناسهٔ تراکنش، پرداخت خودکار تأیید می‌شود." : ""}</div></div>`
            : "") +
          fields(
            [
              ["tracking", method === "card" ? "شماره پیگیری" : "شناسه تراکنش (TXID)", "text", "", 'required dir="ltr" autocomplete="off"'],
              ...(method === "card"
                ? [["last4", "4 رقم آخر کارت مبدأ", "text", "", 'required dir="ltr" inputmode="numeric" maxlength="4" pattern="[0-9۰-۹]{4}" title="چهار رقم"']]
                : []),
            ],
            esc,
          ) +
          (d.verify ? "" : fileField(
            method === "card" ? "تصویر رسید" : "تصویر رسید (اختیاری)",
            'accept="image/png,image/jpeg,image/webp" ' + (method === "card" ? "required" : ""),
          )) +
          '<img hidden style="max-width:100%" alt="پیش‌نمایش رسید">',
        "ثبت واریز",
      ),
    );
    const input = document.querySelector("#pvOnline input[type=file]");
    if (input) prepare(input);
    bindModal(async (proof) => {
      proof.set("id", o.id);
      if (proof.has("last4"))
        proof.set("last4", proof.get("last4").replace(/[۰-۹]/g, (x) => x.charCodeAt(0) & 15));
      await compress(proof);
      await api("proof", proof);
      location.hash = "orders";
      location.reload();
    });
  }
  // Live figures: asked for every few seconds while a page that shows them is open.
  let asking = false;
  const pulse = async () => {
    const shown = "#pvServiceList, .renewCard, [data-live]";
    if (asking || document.hidden || !db.services.length || !document.querySelector(shown)) return;
    asking = true;
    try {
      const { services } = await api("live");
      for (const next of services) {
        const at = db.services.findIndex((s) => s.id === next.id);
        if (at >= 0) db.services[at] = reading({ ...db.services[at], ...next });
      }
    } catch {
      // The page keeps its last figures and says how old they are.
      db.services.forEach((s) => { s.fresh = false; });
    } finally {
      asking = false;
    }
    const heard = db.services.filter((s) => s.at);
    if (heard.length) db.live = { at: Math.min(...heard.map((s) => s.at)), fresh: heard.every((s) => s.fresh) };
    const list = document.querySelector("#pvServiceList");
    if (list) {
      const page = document.createElement("template");
      page.innerHTML = Views.hub();
      for (const part of [".pvTiles", "#pvServiceList"])
        refresh(document.querySelector(part), page.content.querySelector(part).outerHTML);
    }
    const of = (id) => db.services.find((s) => s.id === id);
    document.querySelectorAll(".renewCard").forEach((el) => refresh(el, renewCard(of(el.dataset.sid))));
    document.querySelectorAll("[data-live]").forEach((el) => refresh(el, usage(of(el.dataset.live))));
  };
  const render = Router.render;
  Router.render = function (...args) {
    render.apply(this, args);
    pulse();
  };
  setInterval(pulse, 5000);
  document.addEventListener("visibilitychange", pulse);
  Router.render();
  const token = new URLSearchParams(location.search).get("selection");
  if (token) {
    history.replaceState(null, "", location.pathname + location.hash);
    const choice = await api("bot-selection", { token });
    actions.checkout(choice.plan + "/" + (choice.service || ""));
  } else if (window.pvTelegram && subject.bot && !subject.telegram && !sessionStorage.getItem("pvAsked")) {
    // Signed in with the password inside the mini app: one tap links this Telegram.
    sessionStorage.setItem("pvAsked", "1");
    show(
      "اتصال تلگرام",
      `<p>حساب شما به این تلگرام وصل شود؟ از دفعهٔ بعد بدون رمز وارد می‌شوید و هشدارها در ربات می‌رسد.</p>
      <p><strong>${esc(window.pvTelegram.name)}</strong> · <bdi class="mono">${esc(window.pvTelegram.id)}</bdi></p>
      <p class="dim">فقط اگر این تلگرام مال خودتان است تأیید کنید.</p>
      <div class="actions">${btn("linkHere", "تأیید اتصال", "check", "primary")}${btn("close", "فعلاً نه", "x", "bare")}</div>`,
    );
  }
}
