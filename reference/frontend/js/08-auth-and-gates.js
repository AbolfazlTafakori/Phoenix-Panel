// Branding, entry and account states
const pvMark = () =>
  `<img data-badge width="42" height="42" alt=""><span class="pvWord"><strong>فونیکس وریفای</strong><small dir="ltr">PHOENIX <b>VERIFY</b></small></span>`;
const entryHeader = () => siteBar(true);
const footer = () =>
  `<footer><div class="wrap row"><nav>${btn('terms', 'قوانین و مقررات', '', 'bare')}<i></i>${btn('help', 'سؤالات متداول', '', 'bare')}</nav><span dir="ltr">© ${new Date().getFullYear()} · www.phoenixverify.com</span></div></footer>`;
const authTab = (tab, title, i) =>
  btn('authTab', title, i, 'bare ' + (isReg === (tab === 'register') ? 'selected' : ''), tab);
let isReg = false;
const showcase = () => `<section class="showcase" aria-label="فونیکس وریفای">
<div class="orbit"><div class="ember"></div>
<svg viewBox="-250 -250 500 500" fill="none" stroke="#ff0000" aria-hidden="true">
 <circle r="176" stroke-opacity=".44" stroke-width=".7"/><circle r="188" stroke-opacity=".28" stroke-width="2.8" stroke-dasharray="1 6"/>
 <circle r="203" stroke-opacity=".26" stroke-width=".9"/><circle r="220" stroke-opacity=".4" stroke-dasharray="2 7" stroke-width=".75"/>
 <circle r="234" stroke-opacity=".13" stroke-width=".9"/>
 <g class="spin"><circle r="203" stroke-width="1.5" stroke-dasharray="60 190 6 380" stroke-opacity=".94"/><circle r="194" stroke-dasharray="2 4 2 4 145 456" stroke-opacity=".5"/>
 <circle r="3" cx="203" class="sun"/><circle r="3" cx="-203" class="sun"/></g>
 <g class="spin back"><circle r="234" stroke-dasharray="75 155 2 9 2 480" stroke-opacity=".62"/><circle cx="0" cy="-234" r="3" class="sun"/><circle cx="0" cy="234" r="3" class="sun"/></g>
 ${[0, 90, 180, 270].map((x) => `<path d="M0 -216v-20m-3 10h6" stroke-opacity=".78" transform="rotate(${x})"/>`).join('')}
</svg><img data-badge alt="PHOENIX VERIFY • Digital Services Platform" fetchpriority="high"></div>
<h1>فونیکس <span>وریفای</span></h1>
<p>سامانه خصوصی اعضا</p>
</section>`;
Views.auth = () => {
  const locked = db.settings.lock;
  if (locked) isReg = false;
  const login = field(
    'username',
    'نام کاربری',
    '',
    'required autocomplete="username" minlength="3"',
    'user-round',
    'نام کاربری خود را وارد کنید',
  );
  const pass = field(
    'password',
    'رمز عبور',
    '',
    `required type="password" ${isReg ? 'minlength="6" autocomplete="new-password"' : 'autocomplete="current-password"'}`,
    'lock-keyhole',
    isReg ? 'حداقل 6 کاراکتر' : 'رمز عبور خود را وارد کنید',
  );
  return `${entryHeader(true)}<main class="authWrap wrap">
 <section class="panel authCard ${isReg ? 'reg' : ''}"><div class="authHeading"><h2>${isReg ? 'ایجاد حساب کاربری' : 'خوش آمدید'}</h2><p>${isReg ? 'برای بررسی درخواست، مشخصات خود را ثبت کنید.' : 'با نام کاربری و رمز عبور وارد شوید.'}</p></div>
 <div class="segment">${authTab('login', 'ورود به حساب', 'log-in')}${authTab('register', 'ثبت‌نام', 'user-round-plus')}</div>
 ${locked ? msg('ثبت‌نام موقتاً بسته است.') : ''}
 <form class="stack" id="${isReg ? 'register' : 'login'}">
 ${isReg ? field('fullName', 'نام و نام خانوادگی', '', 'required minlength="3" autocomplete="name"', 'user-round', 'نام کامل') + login + contactFields({}, true) + pass : login + pass}
 <button class="btn primary submitAuth" type="submit">${isReg ? 'ثبت درخواست عضویت' : 'ورود به حساب'}${icon('arrow-left', 21)}</button>
 </form>
 <div class="pvPrivateNote">${icon('lock-keyhole', 15)}<span>${isReg ? 'درخواست عضویت پس از بررسی مدیر فعال می‌شود.' : 'دسترسی فقط برای اعضای تأییدشده است.'}</span></div>
 </section>${showcase()}</main>${footer()}`;
};
const header = (guest = false) => siteBar(guest);
actions.customerMode = () => {
  const users = db.users.filter((x) => x.role === 'user' && x.status === 'approved');
  if (!users.length) return toast('هنوز کاربر تأییدشده‌ای وجود ندارد.', 'amber');
  edit(
    'ورود با نمای کاربر',
    select(
      'uid',
      'حساب کاربر',
      users.map((x) => [x.id, x.fullName + ' • ' + x.username]),
    ),
    (d) => actions.impersonate(d.uid),
    false,
    'مشاهده صفحه اصلی',
  );
};

Views.gate = (key) => {
  const u = me(),
    pending = key === 'pending',
    blocked = key === 'blocked';
  if (pending)
    return (
      header(true) +
      `<main class="main-wrap"><section class="view active" id="view-pending"><div class="glass neon-border-spin always-glow pending-box" style="--card-accent: var(--neon-amber);">
            <span class="pill pill-amber" style="margin-bottom:14px;"><span class="pulse-dot amber"></span> در انتظار تأیید مدیریت</span>
            <h1 style="font-size:clamp(17px,5.55vw,22px);font-weight:900;text-wrap:balance">درخواست عضویت شما ثبت شد</h1>
            <p style="font-size:13.5px;color:var(--text-secondary);margin-top:8px;">
              <strong>${esc(u.fullName)}</strong> عزیز، درخواست شما در صف بررسی مدیر است. پس از تأیید، به خدمات دسترسی خواهید داشت.
            </p>
            <div class="stepper">
              <div class="step-item done"><div class="step-circle">${icon('check', 22)}</div><span style="font-size:12px;">ثبت مشخصات</span></div>
              <div class="step-item active"><div class="step-circle">2</div><span style="font-size:12px;color:var(--neon-amber);">بررسی مدیر</span></div>
              <div class="step-item"><div class="step-circle">3</div><span style="font-size:12px;color:var(--text-muted);">فعال‌سازی دسترسی</span></div>
            </div>
            <div class="trackingLine" style="background:var(--bg-input);border:1px dashed rgba(180,198,222,0.45);padding:12px;border-radius:12px;margin-bottom:20px;font-size:13px;">
              <span>کد پیگیری <strong class="mono" style="color:var(--neon-amber);margin-right:6px;">${esc(u.id)}</strong> ${mini('copy', 'کپی کد پیگیری', 'copy', u.id, 'bare')}</span>
              <span style="color:var(--text-muted);margin:0 8px;">|</span>
              <span>زمان ثبت <bdi dir="ltr">${esc(u.createdAt)}${u.registered ? ' · ' + new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit' }).format(u.registered) : ''}</bdi></span>
            </div>
<div class="pendingActions">${btn('home', 'بررسی مجدد وضعیت', '', 'primary grow')}${btn('logout', 'بازگشت به ورود')}</div>
 </div></section></main>` +
      footer()
    );
  return (
    header(true) +
    `<main class="center wrap"><section class="panel gate stack"><div class="tile ${'crimson'}">${icon(blocked ? 'shield-ban' : 'wrench', 30)}</div>
 <h1>${blocked ? 'حساب مسدود شده است' : 'تعمیرات سامانه'}</h1>
 <p>${blocked ? 'دسترسی شما به سامانه غیرفعال است.' : esc(db.settings.notice)}</p>
 <div class="actions">${btn('home', 'بررسی وضعیت', 'refresh-cw', 'primary')}${btn('logout', 'بازگشت به ورود', 'log-out')}</div></section></main>` +
    footer()
  );
};
Object.assign(actions, {
  authTab(tab) {
    if (tab === 'register' && db.settings.lock) return toast('ثبت‌نام موقتاً متوقف است.', 'amber');
    isReg = tab === 'register';
    Router.render();
  },
  help() {
    show(
      'راهنمای ورود',
      `<div class="pvAccessHelp">${faq([
        {
          q: 'چطور درخواست عضویت بدهم؟',
          a: 'ثبت‌نام را انتخاب کنید و مشخصات خود را وارد کنید. سپس کد پیگیری را نگه دارید.',
        },
        {
          q: 'درخواست من در چه مرحله‌ای است؟',
          a: 'با همان نام کاربری و رمز عبور وارد شوید. تا زمان تأیید مدیر فقط وضعیت درخواست خود را می‌بینید.',
        },
        {
          q: 'اگر نتوانستم وارد شوم چه کار کنم؟',
          a: 'زبان صفحه‌کلید و حروف بزرگ و کوچک را بررسی کنید. اگر مشکل ادامه داشت، از راه ارتباطی قبلی با مدیر تماس بگیرید. رمزتان را در اختیار دیگران نگذارید.',
        },
      ])}</div>` + msg('این فایل برای آزمایش است. اطلاعات واقعی وارد نکنید.', 'cyan'),
    );
  },
  terms() {
    show(
      'قوانین و مقررات',
      `<p>عضویت شخصی است و به تأیید مدیر نیاز دارد. نام کاربری، رمز عبور یا دسترسی خود را به دیگران ندهید. برای پیگیری درخواست فقط از روش ارتباطی مورد اعتماد خود استفاده کنید.</p>`,
    );
  },
});
forms.login = async (d) => {
  await ApiAdapter.login(d.username, d.password);
  if (view === 'home' || view === 'admin') toast('خوش آمدید، ' + me().fullName);
};
forms.register = async (d) => {
  await ApiAdapter.register(d);
  if (view === 'pending') toast('مشخصات ثبت شد و در صف تأیید مدیر قرار گرفت.', 'cyan');
};

// Animated node field and strands of light around the supplied badge.
const EntryCanvas = {
  init() {
    const c = $('#sky'),
      g = c.getContext('2d'),
      reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let w,
      h,
      pts,
      embers,
      mouse = { x: -500, y: -500 },
      t0 = 0,
      layer,
      box = null;
    function resize() {
      w = innerWidth;
      h = innerHeight;
      const d = Math.min(devicePixelRatio, 1.6);
      c.width = w * d;
      c.height = h * d;
      g.setTransform(d, 0, 0, d, 0, 0);
      pts = Array.from({ length: Math.min(83, ((w * h) / 14000) | 0) }, () => ({
        x: Math.random() * w,
        y: Math.random() * h,
        a: Math.random() * 7,
        v: Math.random() * 0.15 + 0.04,
      }));
      embers = Array.from({ length: 125 }, () => [
        Math.random(),
        Math.random(),
        Math.random(),
        Math.random(),
      ]);
      layer = null;
      if (reduced) draw(1);
    }
    function wave(r) {
      const k = r.width;
      layer = document.createElement('canvas');
      layer.width = k * 2.7;
      layer.height = k * 0.95;
      const ctx = layer.getContext('2d');
      ctx.scale(k / 500, k / 500);
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 38; i++) {
        ctx.beginPath();
        for (let x = 0; x < 1350; x += 3) {
          const y =
            207 + 65 * Math.sin(x * 0.009 + i * 0.044) + 44 * Math.sin(x * 0.006 + i * 0.071) + 0.74 * i;
          ctx.lineTo(x, y);
        }
        const grad = ctx.createLinearGradient(0, 0, 1350, 0);
        grad.addColorStop(0, '#ff000000');
        grad.addColorStop(0.26, '#ff0000');
        grad.addColorStop(0.6, '#ff0000');
        grad.addColorStop(0.93, '#ed000000');
        ctx.strokeStyle = grad;
        ctx.globalAlpha = i % 9 === 0 ? 0.72 : 0.29;
        ctx.lineWidth = i % 9 === 0 ? 1 : 0.7;
        ctx.setLineDash(i % 9 === 0 ? [] : [1, 4]);
        ctx.stroke();
      }
    }
    function draw(time) {
      if (!reduced) requestAnimationFrame(draw);
      if (c.hidden || document.hidden || (time - t0 < 15 && !reduced)) return;
      t0 = time;
      g.clearRect(0, 0, w, h);
      g.lineWidth = 0.8;
      pts.forEach((p, i) => {
        p.x = (p.x + Math.sin(p.a) * p.v + w) % w;
        p.y = (p.y + Math.cos(p.a) * p.v + h) % h;
        for (let j = i + 1; j <= pts.length; j++) {
          let q = pts[j] || mouse,
            dx = q.x - p.x,
            dy = q.y - p.y,
            dist = dx * dx + dy * dy;
          if (dist > 28000) continue;
          g.beginPath();
          g.moveTo(p.x, p.y);
          g.lineTo(q.x, q.y);
          g.strokeStyle = q === mouse ? '#ff0000' : '#537abb';
          g.globalAlpha = (1 - dist / 28000) * (q === mouse ? 0.42 : 0.23);
          g.stroke();
        }
        g.globalAlpha = 0.5;
        g.fillStyle = i % 4 ? '#789ace' : '#ff0000';
        g.beginPath();
        g.arc(p.x, p.y, i % 3 ? 1 : 1.75, 0, 7);
        g.fill();
      });
      const el = $('.orbit');
      if (!el) return;
      const r = el.getBoundingClientRect();
      if (!r.width) return;
      if (!layer || box !== r.width) {
        wave(r);
        box = r.width;
      }
      const x = r.left + box / 2,
        y = r.top + box / 2;
      g.globalAlpha = 0.88;
      g.drawImage(layer, x - box * 1.35, y - box * 0.34 + Math.sin(time / 2400) * 9, box * 2.7, box * 0.95);
      for (const [a, b, v, l] of embers) {
        const f = (b + (time / 42000) * (1 + v)) % 1;
        g.globalAlpha = Math.sin(f * Math.PI) * (0.28 + 0.7 * l);
        g.fillStyle = v > 0.5 ? '#ff0000' : '#ff0000';
        g.beginPath();
        g.arc(
          x + (a - 0.5) * box * 1.54 + Math.sin(f * 9 + v) * 18,
          y + (0.5 - f) * box,
          1.6 * v + 0.35,
          0,
          7,
        );
        g.fill();
      }
    }
    this.still = () => {
      if (reduced) draw(1);
    };
    window.addEventListener('resize', resize);
    window.addEventListener('pointermove', (e) => (mouse = { x: e.clientX, y: e.clientY }));
    resize();
    if (!reduced) requestAnimationFrame(draw);
  },
};

