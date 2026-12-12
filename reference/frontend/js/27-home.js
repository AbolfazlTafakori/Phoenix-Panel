function routeArt(which) {
  const tracks = [
    [
      'M 8 37 H 48 Q 56 37 63 30 L 72 21 Q 78 15 86 15 H 112 Q 120 15 128 23 L 136 31 Q 142 37 151 37 H 198',
      'M 46 37 H 85 L 100 52 H 155 L 170 37',
      'M 56 37 H 124 L 140 21 H 164 L 180 37',
    ],
    ['M 8 36 H 198', 'M 40 36 L 56 20 H 114 L 131 36 H 198', 'M 74 36 L 90 52 H 148 L 164 36 H 198'],
    [
      'M 6 36 H 56 C 84 36 83 11 109 11 C 142 11 140 36 171 36 H 198',
      'M 6 36 H 56 C 84 36 83 61 109 61 C 142 61 140 36 171 36 H 198',
      'M 24 36 H 198',
    ],
    [
      'M 6 36 H 50 L 75 11 H 142 L 167 36 H 198',
      'M 6 36 H 50 L 75 61 H 142 L 167 36 H 198',
      'M 34 36 H 80 L 100 22 H 123 L 143 36 H 198',
    ],
  ][which];
  return `<svg class="stream" viewBox="0 0 204 72" fill="none" stroke="currentColor" aria-hidden="true">${tracks.map((d, i) => `<path opacity="${i === 0 ? '.3' : '.16'}" stroke-width="1" d="${d}"/><path class="beam beam${i}" pathLength="100" stroke-width="1.8" stroke-linecap="round" d="${d}"/>`).join('')}</svg>`;
}
const homeGlyphs = [
  `<svg aria-hidden="true" width="28" height="28" viewBox="0 0 32 32" fill="none">
                      <polygon points="16,3 27,9.5 27,22.5 16,29 5,22.5 5,9.5" stroke="currentColor" stroke-width="1.8" fill="rgba(255,0,0,0.12)"/>
                      <path d="M17.5 9L11.5 17H16.5L14.5 23L20.5 15H15.5L17.5 9Z" fill="currentColor"/>
                    </svg>`,
  `<svg aria-hidden="true" width="28" height="28" viewBox="0 0 32 32" fill="none">
                      <rect x="4" y="5" width="24" height="9" rx="2.5" stroke="currentColor" stroke-width="1.8" fill="rgba(0,229,255,0.1)"/>
                      <rect x="4" y="18" width="24" height="9" rx="2.5" stroke="currentColor" stroke-width="1.8" fill="rgba(0,229,255,0.1)"/>
                      <circle cx="9" cy="9.5" r="1.5" fill="currentColor"/>
                      <circle cx="9" cy="22.5" r="1.5" fill="currentColor"/>
                      <path d="M14 9.5H23M14 22.5H23" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
                    </svg>`,
  `<svg aria-hidden="true" width="28" height="28" viewBox="0 0 32 32" fill="none">
                      <path d="M25 16A9 9 0 1 1 22.4 9.6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                      <polyline points="23 5 23.5 10.5 18 10.5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                      <polygon points="16,12 19.5,14 19.5,18 16,20 12.5,18 12.5,14" fill="currentColor" opacity="0.85"/>
                    </svg>`,
  `<svg aria-hidden="true" width="28" height="28" viewBox="0 0 32 32" fill="none">
                      <polygon points="16,4 27,10 16,16 5,10" stroke="currentColor" stroke-width="1.8" fill="rgba(16,185,129,0.14)"/>
                      <polyline points="5,16 16,22 27,16" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
                      <polyline points="5,22 16,28 27,22" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
                    </svg>`,
];
Views.landing = () => {
  const available = (k) => db.types.filter((t) => t.active && t.kind === k && t.plans.length).length;
  const own = mine(),
    mineCount = (k) => own.filter((x) => x.kind === k).length;
  const choices = [
    [
      'config',
      'خرید کانفیگ',
      'انتخاب حجم، مدت اعتبار و نوع اتصال',
      available('config'),
      'دسته فعال',
      '#ff0000',
    ],
    [
      'panel',
      'خرید پنل',
      'بررسی پلن‌های نمایندگی و پنل‌های اختصاصی',
      available('panel'),
      'نوع پنل',
      '#41d9ff',
    ],
    [
      'renew-config',
      'تمدید کانفیگ',
      'بررسی مصرف، دریافت کد QR و تمدید اعتبار',
      mineCount('config'),
      'کانفیگ من',
      '#b290ff',
    ],
    [
      'renew-panel',
      'تمدید پنل',
      'مدیریت ترافیک و افزایش اعتبار پنل‌های فعلی',
      mineCount('panel'),
      'پنل من',
      '#3be3af',
    ],
  ];
  return `<div class="hub-stage launch">
  <div class="hub-title"><p><i></i><span>${esc(me().fullName)}، خوش آمدید</span><i></i></p><h1>خرید و تمدید سرویس</h1></div>
  <div class="hero-grid-4">${choices
    .map(
      ([dest, label, desc, count, unit, tone], idx) =>
        `<button type="button" class="glass neon-border-spin spotlight hero-card" data-a="go" data-id="${dest}" style="--card-accent:${tone};--idx:${idx}" aria-label="${label}">
    <div class="hero-card-head"><span class="hero-icon">${homeGlyphs[idx]}</span>${routeArt(idx)}<span class="homeCount"><bdi>${n(count)}</bdi> ${unit}</span></div>
    <div class="hero-body"><div class="hero-card-title"><span>${label}</span>${icon('arrow-left', 23)}</div><div class="hero-card-desc">${desc}</div></div>
  </button>`,
    )
    .join('')}</div>
 </div>`;
};

