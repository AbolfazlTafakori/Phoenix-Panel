// Customer dashboard, catalogue, services and invoices
const mine = () => db.services.filter((x) => x.uid === me().id),
  myTx = () => db.tx.filter((x) => x.uid === me().id);
const picked = { config: '', panel: '' };
const colorHex = (c) =>
  ({ crimson: '#ff0000', cyan: '#00e5ff', violet: '#a855f7', emerald: '#10b981', amber: '#b4c6de' })[c] ||
  '#ff0000';
Views.customer = (v) => {
  const renew = v.startsWith('renew-'),
    kind = v.split('-').pop();
  return (
    header() +
    `<main class="main-wrap" id="mainWrap"><section class="view active" id="view-${['config', 'panel'].includes(v) ? 'buy-' : ''}${v}">
 ${db.settings.freeze ? msg('فروش و تمدید موقتاً متوقف شده است. اطلاعات سرویس‌های قبلی در دسترس است.', 'crimson', 'circle-pause') : ''}
 ${v === 'home' ? Views.landing() : v === 'hub' ? Views.hub() : v === 'orders' ? Views.orders() : renew ? Views.renew(kind) : Views.plans(kind)}</section></main>`
  );
};
Views.plans = (kind) => {
  const isCfg = kind === 'config',
    types = db.types.filter((t) => t.kind === kind && t.active),
    activeType = by(types, picked[kind]) || types[0];
  if (!activeType)
    return (
      `<div class="page-header"><h2>خرید ${kinds[kind]}</h2>${btn('home', 'بازگشت به صفحه اصلی')}</div>` +
      empty('در حال حاضر نوع فعالی برای فروش وجود ندارد.')
    );
  const accentHex = colorHex(activeType.color),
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
                const hex = colorHex(t.color);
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
                    <li><span>مدت اعتبار</span><strong class="tabular">${n(p.days)} روز</strong></li>
                    <li><span>ظرفیت / حجم</span><strong class="tabular">${esc(p.capacity)}</strong></li>
                    <li><span>تحویل سرویس</span><strong style="color:var(--neon-emerald);">${db.settings.auto ? 'پس از تأیید مالی' : 'توسط مدیر'}</strong></li>
                  </ul>
                </div>
                <button class="btn ${p.tag ? 'btn-primary' : 'btn-glass'} btn-full" data-a="buy" data-id="${p.id}" ${db.settings.freeze ? 'disabled' : ''}>انتخاب و پرداخت</button>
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
    list = mine().filter((s) => s.kind === kind),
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
                    [type, plan] = planFor(s.planId);
                  const usedPct = Math.min(100, Math.round((s.usedGb / s.totalGb) * 100));
                  const remGb = Math.max(0, s.totalGb - s.usedGb);
                  return `
                  <div class="glass spotlight" style="padding:22px;display:flex;flex-direction:column;justify-content:space-between;">
                    <div>
                      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                        <strong style="font-size:16.5px;overflow-wrap:anywhere">${esc(tgTitle(s))}</strong>
                        ${active(s) && isExp ? pill('نزدیک انقضا', 'amber') : serviceStatus(s)}
                      </div>
                      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;font-size:11.5px;color:var(--text-secondary);">
                        ${tgLabel(s) ? `<span>${esc(s.name)}</span>` : ''}<span class="pill pill-cyan">${esc(s.typeTitle)}</span>
                        <span class="mono" style="padding:4px 8px;background:var(--bg-input);border-radius:6px;">${esc(s.id)}</span><span class="service-location">${esc(s.location)}</span>
                        ${!impersonated ? btn('tgEditLabel', 'نام دلخواه', 'pencil', 'sm', s.id) : ''}
                      </div>
                      <div style="margin-bottom:12px;font-size:12.5px;">
                        <div style="display:flex;justify-content:space-between;"><span>ترافیک باقی‌مانده</span><strong class="tabular">${n(remGb)} از ${n(s.totalGb)} GB</strong></div>
                        <div class="prog-track"><div class="prog-fill" style="width:${100 - usedPct}%;background:${usedPct > 80 ? 'var(--neon-amber)' : 'var(--neon-cyan)'};"></div></div>
                      </div>
                      <div style="margin-bottom:18px;font-size:12.5px;">
                        <div style="display:flex;justify-content:space-between;"><span>زمان باقی‌مانده</span><strong class="tabular" style="color:${isExp ? 'var(--neon-amber)' : '#fff'};">${n(daysLeft)} روز</strong></div>
                        <div class="prog-track"><div class="prog-fill" style="width:${Math.min(100, (daysLeft * 100) / (plan?.days || 30))}%;background:${isExp ? 'var(--neon-amber)' : 'var(--neon-emerald)'};"></div></div>
                      </div>
                    </div>
                    <div style="display:flex;gap:8px;">
                      <button class="btn btn-primary btn-sm" style="flex:1;" data-a="renew" data-id="${s.id}" ${db.settings.freeze || s.status === 'suspended' || !type?.active ? 'disabled' : ''}>${type?.active ? 'تمدید سرویس' : 'پلن غیرفعال'}</button>
                      <button class="btn btn-glass btn-sm" data-a="creds" data-id="${s.id}" ${active(s) ? '' : 'disabled'}>اطلاعات / QR</button>
                    </div>
                  </div>
                `;
                })
                .join('')}
            </div>
          `
          }`;
};

const serviceStatus = (s) =>
  s.status === 'suspended'
    ? pill('تعلیق‌شده', 'crimson')
    : active(s)
      ? pill('فعال', 'emerald')
      : pill(dayLeft(s) ? 'اتمام حجم' : 'منقضی', 'amber');
