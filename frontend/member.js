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
  channel, n, kinds, pill, empty, active, dayLeft, serviceStatus,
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
    rules:[...new Set(g.items.map(p=>p.rules).filter(Boolean))],
    faqs:g.items.filter(p=>p.faq).map(p=>({q:p.title,a:p.faq})),
    techNotes:g.items.filter(p=>p.body).map(p=>p.body),
    plans:g.items.map(p=>({...p,name:p.title,oldPrice:p.old_price,
      capacity:(p.category==="panel"&&(p.reseller_meter==="users"||p.reseller_meter==="time"))?"نامحدود"
        :(p.category==="panel"&&p.reseller_meter==="traffic")?n(p.gb/1024)+" ترابایت"
        :p.unlimited_traffic?"نامحدود"
        :p.gb+" GB"+(p.device_limit>1?" | "+n(p.device_limit)+" کاربر":"")}))
  }));
  db.services = data.services.map((s) => ({
    ...s,
    name: s.label || s.title,
    personal: s.label,
    status: s.paused ? "suspended" : "active",
    end: s.ends * 1000,
    unlimited: s.capacity === 0,
    totalGb: s.capacity / (s.bytes_per_gb || 1e9),
    usedGb: s.used / (s.bytes_per_gb || 1e9),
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
  const picked = {};
  let selection;
  actions.pick = id => {
    picked[selection.kind] = id;
    document.querySelector("main section").innerHTML=Views.plans(selection.kind,selection.sid);
  };
Views.plans = (kind, sid='') => {
  selection = {kind,sid};
  const isCfg = kind === 'config',
    types = db.types.filter((t) => t.kind === kind && t.active),
    activeType = types.find(t=>t.id===picked[kind]) || types[0];
  if (!activeType)
    return (
      `<div class="page-header"><h2>خرید ${kinds[kind]}</h2>${btn('home', 'بازگشت به صفحه اصلی')}</div>` +
      empty('در حال حاضر نوع فعالی برای فروش وجود ندارد.')
    );
  const accentHex = activeType.hex,
    selId = activeType.id;
  return `          <div class="page-header">
            <div>
              <h2 style="font-size:22px;font-weight:900;">${isCfg ? 'خرید کانفیگ اختصاصی' : 'خرید پنل نمایندگی و سازمانی'}</h2>
              <p style="font-size:13px;color:var(--text-secondary);">ابتدا نوع سرویس مورد نظر را انتخاب کنید و توضیحات و پلن‌های آن را ببینید</p>
            </div>
            <button class="btn btn-glass" data-a="home">بازگشت به صفحه اصلی</button>
          </div>

          <!-- Step 1: Multi-Type Selector -->
          <div class="type-selector-grid">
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
          <div class="glass category-banner" style="--type-color:${accentHex};">
            <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;margin-bottom:8px;">
              <h3 style="font-size:18px;font-weight:900;color:#fff;">${esc(activeType.title)}</h3>
              ${activeType.badge ? pill(activeType.badge, activeType.color) : ''}
            </div>
            <p style="font-size:13.5px;color:var(--text-secondary);line-height:1.8;">${esc(activeType.description)}</p>
            <div class="feature-pills">
              ${(activeType.features || []).map((f) => `<span class="feature-pill"><span style="color:${accentHex};">✦</span> ${esc(f)}</span>`).join('')}
            </div>
          </div>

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
                      ? `<li><span>نوع تمدید</span><strong>${p.reseller_meter==="users"?"افزایش تعداد کاربر":p.reseller_meter==="time"?"تمدید زمان (ماهانه)":"افزایش سهمیه حجم"}</strong></li>`
                      : `<li><span>مدت اعتبار</span><strong class="tabular">${p.days ? n(p.days)+" روز" : "نامحدود"}</strong></li>`}
                    ${p.category === "panel" && !sid ? `<li><span>سقف کاربر</span><strong>${p.user_limit ? n(p.user_limit) : "نامحدود"}</strong></li>` : ""}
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
          <div class="policy-section">
            <div class="policy-header">
              <div>
                <h3 style="font-size:18.5px;font-weight:900;">توضیحات تکمیلی، قوانین استفاده و شرایط سرویس</h3>
                <p style="font-size:12.5px;color:var(--text-secondary);margin-top:2px;">لطفاً پیش از نهایی کردن خرید، قوانین و نکات فنی مربوط به این دسته‌بندی را مطالعه فرمایید</p>
              </div>
              <span class="pill pill-${activeType.color}">${esc(activeType.title)}</span>
            </div>

            <div class="policy-grid">
              <!-- Usage Rules & Policy -->
              <div class="glass policy-card">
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
              </div>

              <!-- Technical Specs, Delivery & Support -->
              <div class="glass policy-card">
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
              </div>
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
          </div>`;
};
actions.faqToggle = (_, el) => el.setAttribute('aria-expanded', el.parentElement.classList.toggle('open'));
Views.renew = (kind) => {
  const isCfg = kind === 'config',
    list = db.services.filter((s) => s.kind === kind),
    alertDays = db.settings.warn;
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
                .map((s) => {
                  const daysLeft = dayLeft(s),
                    isExp = daysLeft <= alertDays,
                    type = db.types.find(t=>t.kind===s.kind && t.plans.length), plan = type?.plans.find(p=>p.id===s.planId);
                  const usedPct = Math.min(100, Math.round((s.usedGb / s.totalGb) * 100));
                  const remGb = Math.max(0, s.totalGb - s.usedGb);
                  return `
                  <div class="glass spotlight" style="padding:22px;display:flex;flex-direction:column;justify-content:space-between;">
                    <div>
                      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                        <strong style="font-size:16.5px;overflow-wrap:anywhere">${esc(s.label || s.title)}</strong>
                        ${active(s) && isExp ? pill('نزدیک انقضا', 'amber') : serviceStatus(s)}
                      </div>
                      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;font-size:11.5px;color:var(--text-secondary);">
                        ${s.label ? `<span>${esc(s.name)}</span>` : ''}<span class="pill pill-cyan">${esc(kinds[s.kind])}</span>
                        <span class="mono" style="padding:4px 8px;background:var(--bg-input);border-radius:6px;">${esc(s.id)}</span><span class="service-location">${esc(s.location || "")}</span>
                        ${btn('pvService', 'نام دلخواه', 'pencil', 'sm', s.id)}
                      </div>
                      <div style="margin-bottom:12px;font-size:12.5px;">
                        ${s.unlimited
                          ? `<div style="display:flex;justify-content:space-between;"><span>ترافیک</span><strong>نامحدود</strong></div>`
                          : `<div style="display:flex;justify-content:space-between;"><span>ترافیک باقی‌مانده</span><strong class="tabular">${n(remGb)} از ${n(s.totalGb)} GB</strong></div>
                        <div class="prog-track"><div class="prog-fill" style="width:${100 - usedPct}%;background:${usedPct > 80 ? 'var(--neon-amber)' : 'var(--neon-cyan)'};"></div></div>`}
                      </div>
                      <div style="margin-bottom:18px;font-size:12.5px;">
                        <div style="display:flex;justify-content:space-between;"><span>زمان باقی‌مانده</span><strong class="tabular" style="color:${isExp ? 'var(--neon-amber)' : '#fff'};">${s.ends ? n(daysLeft)+" روز" : "نامحدود"}</strong></div>
                        <div class="prog-track"><div class="prog-fill" style="width:${Math.min(100, (daysLeft * 100) / (plan?.days || 30))}%;background:${isExp ? 'var(--neon-amber)' : 'var(--neon-emerald)'};"></div></div>
                      </div>
                    </div>
                    <div style="display:flex;gap:8px;">
                      <button class="btn btn-primary btn-sm" style="flex:1;" data-a="renewOnline" data-id="${s.id}" ${db.settings.freeze || s.status === 'suspended' || !type?.active ? 'disabled' : ''}>${type?.active ? 'تمدید سرویس' : 'پلن غیرفعال'}</button>
                      <button class="btn btn-glass btn-sm" data-a="reveal" data-id="${s.id}" ${active(s) ? '' : 'disabled'}>اطلاعات / QR</button>
                    </div>
                  </div>
                `;
                })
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
  const lessonCard = (p) =>
    '<article class="lessonItem card" style="margin-bottom:14px">' +
    "<h3>" +
    esc(p.title) +
    "</h3>" +
    videoEmbed(p.video) +
    (p.body ? '<p style="white-space:pre-wrap">' + esc(p.body) + "</p>" : "") +
    (p.steps
      ? "<ol>" +
        p.steps
          .split("\n")
          .filter(Boolean)
          .map((step) => "<li>" + esc(step) + "</li>")
          .join("") +
        "</ol>"
      : "") +
    (p.target ? btn("lessonTarget", "رفتن به صفحه", "arrow-left", "sm", p.target) : "") +
    "</article>";
  Views.lessons = () => {
    const lessons = data.products.filter((p) => p.kind === "lesson");
    return (
      '<div class="pvGuidePage">' +
      '<div class="pvBoxHead"><h2>آموزش‌ها</h2></div>' +
      '<input type="search" id="findGuideOnline" class="input" style="width:100%;margin:10px 0" placeholder="جستجو در آموزش‌ها">' +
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
      const q = e.target.value;
      document
        .querySelectorAll(".lessonList .lessonItem")
        .forEach((a) => (a.hidden = !a.textContent.includes(q)));
    }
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
      (s.ends ? date(s.ends) : "زمان نامحدود") +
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
    const destinations = data.products.filter(x=>x.kind==="card" || x.kind==="crypto");
    const methods = [["gateway","درگاه پرداخت","shopping-bag"],["card","کارت‌به‌کارت","credit-card"],["crypto","رمزارز","bitcoin"],["wallet","کیف پول","wallet"]];
    const avail=id=>id==="wallet"?true:id==="gateway"?!!db.settings.gateway:destinations.some(x=>x.kind===id);
    let method=avail("gateway")?"gateway":avail("card")?"card":avail("crypto")?"crypto":"wallet";
    show(service?"تمدید سرویس":"تکمیل سفارش",form(
      `<div class="row"><h3>${esc(p.title)}</h3>${pill((service && p.category==="panel" ? "شارژ حجم" : p.days ? n(p.days)+" روز" : "زمان نامحدود")+" · "+n(p.gb)+" گیگ","cyan")}</div>
      <div class="row"><span>قیمت پلن</span><strong>${money(p.price)}</strong></div>
      <div class="actions coupon">${fields([["coupon","کد تخفیف"]],esc)}</div>
      <div class="types payTabs">${methods.map(([id,label,glyph])=>btn("paymentMethod",label,glyph,"",id,avail(id)?"":"disabled")).join("")}</div>
      <div class="bill stack"></div><div class="method stack"></div>
      <details><summary>قوانین این سرویس</summary><p>${esc(p.rules)}</p></details>
      <label><input type="checkbox" required> قوانین و شرایط استفاده را مطالعه کرده و می‌پذیرم.</label>`),true);
    actions.paymentMethod = id => {
      method=id;
      const host=document.querySelector("#pvOnline");
      host.querySelectorAll(".payTabs button").forEach(el=>{
        const on=el.dataset.id===id;
        el.classList.toggle("selected",on);el.setAttribute("aria-pressed",on);
      });
      host.querySelector(".method").innerHTML=
        id==="gateway"?'<p class="dim">به صفحهٔ پرداختِ امنِ «رسید» منتقل می‌شوید و پس از پرداخت خودکار بازمی‌گردید.</p>':
        id==="wallet"?'<p>موجودی کیف پول · '+money(subject.wallet)+'</p>':
        '<label class="field">مقصد پرداخت<select name="destination">'+destinations.filter(x=>x.kind===id)
          .map(x=>`<option value="${esc(x.id)}">${esc(x.title)}</option>`).join("")+"</select></label>";
    };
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
        location.href = o.invoice.gateway.url;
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
            (o.method === "gateway" && o.invoice.gateway
              ? btn("resumeGateway", "ادامهٔ پرداخت", "shopping-bag", "sm", o.id)
              : btn("resumeProof", "ثبت واریز قبلی", "receipt-text", "sm", o.id)),
        ),
      )
      .join("");
  actions.resumeProof = (id) =>
    payment(data.open_quotes.find((o) => o.id === id));
  actions.resumeGateway = (id) => {
    const o = data.open_quotes.find((x) => x.id === id);
    if (o && o.invoice.gateway && o.invoice.gateway.url) location.href = o.invoice.gateway.url;
  };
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
