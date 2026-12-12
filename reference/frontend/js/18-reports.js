// Event times use the calendar days of the browser (including DST changes).
let period = 7,
  metric = 'amount',
  queueTab = 'users';
function series(len = period) {
  const midnight = new Date();
  midnight.setHours(0, 0, 0, 0);
  const days = Array.from({ length: len * 2 }, (_, i) => {
    const d = new Date(midnight);
    d.setDate(d.getDate() + 1 - len * 2 + i);
    return { at: +d, count: 0, amount: 0 };
  });
  const dayKey = (d) => new Date(d).toDateString();
  const map = new Map(days.map((d) => [dayKey(d.at), d]));
  for (const t of approvedTx()) {
    const entry = map.get(dayKey(t.paidAt));
    if (entry && t.paidAt > 0 && t.paidAt <= now()) {
      entry.amount += t.amount;
      entry.count++;
    }
  }
  return days;
}
function tile(key, title, numb, i, color, description, unit = '') {
  const [action, k] = key === 'tasks' ? ['notifications', ''] : ['openList', key];
  return `<button type="button" class="summaryBox ${color}" data-a="${action}" data-id="${k}">
 <span class="summaryTitle">${title}</span><i class="statIcon">${icon(i, 23)}</i>
 <strong class="${n(numb).length > 10 ? 'bigStat' : ''}">${num(numb, unit)}</strong><span class="subStat">${description}</span></button>`;
}
function statsRow() {
  const users = members(),
    paid = approvedTx(),
    activeNum = db.services.filter(active).length;
  const approved = users.filter((u) => u.status === 'approved').length,
    pending = waiting().length,
    blocked = users.length - approved - pending;
  const part = (n1, l, c = '') => `<span>${c ? dot(c) : ''}<bdi>${n(n1)}</bdi> ${l}</span>`;

  return `<div class="summaryRow">
 ${tile('finance:approved', 'کل فروش تأییدشده', sumTx(paid), 'wallet', 'mint', part(paid.length, 'پرداخت موفق', 'mint') + '<em></em>' + part(new Set(paid.map((t) => t.uid)).size, 'خریدار'), 'تومان')}
 ${tile('users:', 'کل کاربران', users.length, 'users-round', 'sky', part(approved, 'تأیید', 'mint') + part(pending, 'منتظر', 'gold') + part(blocked, 'مسدود', 'ruby'))}
 ${tile('services:active', 'سرویس‌های فعال', activeNum, 'server', 'lilac', part(db.services.length, 'سرویس') + '<em></em>' + part(db.services.filter(closeToEnd).length, 'نزدیک انقضا', 'gold'))}
 ${tile('tasks', 'نیازمند بررسی', allTasks(), 'clipboard-list', 'ruby', part(pending, 'عضویت', 'ruby') + '<em></em>' + part(pendingTx().length, 'رسید') + '<em></em>' + part(due().length, 'تحویل'))}
 </div>`;
}
function segmentButtons(a, options, v) {
  return `<div class="switchTabs">${options.map(([k, l]) => `<button data-a="${a}" data-id="${k}" aria-pressed="${k === v}">${l}</button>`).join('')}</div>`;
}
function roundStep(max) {
  if (!max) return 1;
  const step = max / 4,
    scale = 10 ** Math.floor(Math.log10(step));
  return Math.max(
    1,
    Math.ceil(([1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((y) => y * scale >= step) || 10) * scale),
  );
}
function dateShort(at) {
  return dayFormat(at, { day: 'numeric', month: 'short' });
}
let plotStyle = 'curve';
function salesPlot(days) {
  const max = Math.max(...days.map((d) => d[metric])),
    step = roundStep(max);
  const pts = days.map((d, i) => [(1000 * i) / (days.length - 1), 200 - (200 * d[metric]) / (4 * step)]);
  const focus = days.findLastIndex((d) => d[metric] === max);
  let path = 'M' + pts[0].join(' ');
  // Monotone cubic interpolation, bounded by the two actual daily values.
  for (let i = 1; i < pts.length; i++) {
    const [x, y] = pts[i],
      [px, py] = pts[i - 1],
      m = (px + x) / 2;
    path += period === 7 ? ` C${m} ${py},${m} ${y},${x} ${y}` : ` L${x} ${y}`;
  }
  const ticks = Array.from(
    { length: 5 },
    (_, i) => `<div class="yTick" style="top:${i * 25}%"><bdi>${n((4 - i) * step)}</bdi></div>`,
  ).join('');
  const xtick = days
    .map((d, i) => {
      const x = i / (days.length - 1),
        index = Math.round(x * 6);
      if (i !== Math.round((index * (days.length - 1)) / 6)) return '';
      return `<span class="xTick ${index % 2 ? 'secondary' : ''}" style="left:${x * 100}%">${period === 7 ? dayFormat(d.at, { weekday: 'short' }) : dateShort(d.at)}</span>`;
    })
    .join('');
  const bars = plotStyle === 'bar';
  const barSize = Math.min(49, 720 / (period - 1));
  const marks = bars
    ? pts
        .map(
          ([x, y], j) =>
            `<rect class="salesBar" x="${x - barSize / 2}" y="${y}" width="${barSize}" height="${200 - y}" rx="${Math.min(barSize / 8, 5)}" fill="url(#barFill)" style="--delay:${Math.round((250 * j) / days.length)}ms" />`,
        )
        .join('')
    : `<path class="areaFill" d="${path} L1000 200 H0 Z" fill="url(#salesFill)"/>
 <path class="dataLine" d="${path}" pathLength="1" fill="none" stroke="#ff0000" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" stroke-width="3"/>`;
  const [x, y] = pts[focus],
    pin =
      max && period === 7
        ? `<span aria-hidden="true" class="highPin ${y < 12 ? 'lowTag' : ''} ${x > 750 ? 'before' : ''} ${x < 250 ? 'after' : ''}" style="left:${x / 10}%;top:${y / 2}%"><bdi>${n(max)}</bdi></span>`
        : '';
  return `<div class="plotFrame ${bars ? 'barView' : ''}" style="--label:${Math.max(26, n(step * 4).length * 7.8 + 7)}px">
 <div class="plot" role="slider" aria-label="بررسی جزئیات روزانه با کلیدهای جهت‌نما" aria-valuemin="1" aria-valuemax="${days.length}" aria-valuenow="${days.length}" tabindex="0" dir="ltr">
 ${ticks}
 <svg viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">
 <defs>
 <linearGradient id="salesFill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#ff0000" stop-opacity=".33"/><stop offset="100%" stop-color="#fa0000" stop-opacity=".017"/></linearGradient>
 <linearGradient id="barFill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#ff0000"/><stop offset="100%" stop-color="#b30000" /></linearGradient>
 </defs>${marks}</svg>
 ${!bars ? pts.map(([x, y], j) => (period === 7 || j === focus ? `<i class="plotPoint ${focus === j && max ? 'maximum' : ''}" style="left:${x / 10}%;top:${y / 2}%"></i>` : '')).join('') : ''}
 ${xtick}${pin}
 <div class="crossHair" hidden><i class="plotPoint"></i></div>
 <div class="plotTip" dir="rtl" hidden></div></div></div>`;
}
function renderChart() {
  const range = series(),
    days = range.slice(period),
    prior = range.slice(0, period),
    total = (arr, m = metric) => arr.reduce((v, d) => v + d[m], 0),
    value = total(days),
    past = total(prior),
    count = total(days, 'count');
  const diff = past ? Math.round(((value - past) * 1000) / past) / 10 : null;
  const change =
    diff === null
      ? value
        ? 'دوره قبل بدون فروش'
        : count
          ? 'سفارش بدون مبلغ'
          : 'بدون فروش'
      : diff === 0
        ? 'بدون تغییر'
        : `<span class="change ${diff < 0 ? 'ruby' : 'mint'}" dir="ltr">${icon(diff < 0 ? 'trending-down' : 'trending-up', 16)} ${n(Math.abs(diff))}%</span> نسبت به دوره قبل`;
  const others = metric === 'amount' ? num(count, 'تراکنش') : num(total(days, 'amount'), 'تومان');
  return `<div class="chartHead"><h2>روند فروش</h2><div class="plotTools">${segmentButtons(
    'range',
    [
      [7, '7 روز'],
      [30, '30 روز'],
      [90, '90 روز'],
    ],
    period,
  )}
 <div class="switchTabs graphStyles">${[
   ['curve', 'نمودار خطی', 'chart-spline'],
   ['bar', 'نمودار ستونی', 'chart-column'],
 ]
   .map(([k, t, i]) => navButton('plotStyle', k, t, i, '', `aria-pressed="${plotStyle === k}"`))
   .join('')}</div></div></div>
 <div class="chartMeta"><div><strong>${num(value, metric === 'amount' ? 'تومان' : 'تراکنش')}</strong>
 <small title="${metric === 'amount' ? money(past) : n(past) + ' تراکنش'}">${change}</small></div>
 <select aria-label="معیار نمودار" id="chartKind"><option value="amount" ${metric === 'amount' ? 'selected' : ''}>مبلغ فروش</option><option value="count" ${metric === 'count' ? 'selected' : ''}>تعداد تراکنش</option></select></div>
 ${count ? salesPlot(days) : `<div class="zeroChart">${icon('chart-no-axes-combined', 33)}<b>هنوز فروشی در این بازه ثبت نشده است.</b><small>فقط پرداخت‌های تأییدشده در نمودار نمایش داده می‌شوند.</small></div>`}
 <div class="chartFoot"><span>${icon('calendar-range', 16)}${dateShort(days[0].at)} تا ${dateShort(days.at(-1).at)}</span><span class="otherStat">${others}</span>${shortLink('reportDays', '', 'جزئیات روزانه')}</div>`;
}
function bindChart() {
  if (!$('#chartKind')) return;
  $('#chartKind').onchange = (e) => {
    metric = e.target.value;
    refreshChart();
    $('#chartKind').focus();
  };
  const chart = $('.plot');
  if (!chart) return;
  const data = series().slice(period),
    cap = 4 * roundStep(Math.max(...data.map((x) => x[metric]))),
    tip = $('.plotTip'),
    hair = $('.crossHair');
  let pos = period - 1;
  chart.setAttribute(
    'aria-valuetext',
    dayFormat(data[pos].at) + '، ' + money(data[pos].amount) + '، ' + n(data[pos].count) + ' تراکنش',
  );
  function point(idx) {
    pos = Math.min(period - 1, Math.max(0, idx));
    const d = data[pos],
      x = pos / (period - 1),
      y = 1 - d[metric] / cap;
    chart.setAttribute('aria-valuenow', pos + 1);
    chart.setAttribute(
      'aria-valuetext',
      dayFormat(d.at) + '، ' + money(d.amount) + '، ' + n(d.count) + ' تراکنش',
    );
    hair.hidden = tip.hidden = false;
    chart.classList.add('pointing');
    hair.style.left = x * 100 + '%';
    hair.firstElementChild.style.top = y * 100 + '%';
    tip.innerHTML = `<small>${dayFormat(d.at)}</small><b>${num(d.amount, 'تومان')}</b><span>${n(d.count)} تراکنش تأییدشده</span>`;
    tip.style.left =
      Math.max(
        -8,
        Math.min(x * chart.clientWidth - tip.offsetWidth / 2, chart.clientWidth - tip.offsetWidth + 10),
      ) + 'px';
    tip.style.top =
      Math.min(
        chart.clientHeight - tip.offsetHeight,
        Math.max(-8, y > 0.48 ? y * chart.clientHeight - tip.offsetHeight - 11 : y * chart.clientHeight + 12),
      ) + 'px';
  }
  function hide() {
    tip.hidden = hair.hidden = true;
  }
  chart.onpointermove = chart.onpointerdown = (e) => {
    const r = chart.getBoundingClientRect();
    point(Math.round(((e.clientX - r.left) * (period - 1)) / r.width));
  };
  chart.onpointerleave = (e) => {
    if (e.pointerType !== 'touch') hide();
  };
  chart.onfocus = (e) => {
    if (e.target.matches(':focus-visible')) point(pos);
  };
  chart.onblur = hide;
  chart.onkeydown = (e) => {
    if (e.key === 'Escape') return hide();
    const next = {
      ArrowLeft: pos - 1,
      ArrowRight: pos + 1,
      ArrowDown: pos - 1,
      ArrowUp: pos + 1,
      Home: 0,
      End: period - 1,
    };
    if (Object.hasOwn(next, e.key)) {
      e.preventDefault();
      point(next[e.key]);
    }
  };
}
function refreshChart() {
  $('#chartCard').innerHTML = renderChart();
  bindChart();
}
function membershipChart() {
  const u = members(),
    all = u.length;
  const items = [
    ['approved', 'تأییدشده', 'mint'],
    ['pending', 'در انتظار تأیید', 'gold'],
    ['rejected', 'مسدود', 'ruby'],
  ].map(([key, l, c]) => ({ key, l, c, value: u.filter((x) => x.status === key).length }));
  let offset = 0;
  const arcs = items
    .map((x) => {
      if (!x.value) return '';
      const count = (x.value * 100) / all,
        cut = count === 100 ? 0 : Math.min(count * 0.1, 1.15);
      const el = `<circle class="${x.c}" cx="60" cy="60" r="48" stroke="currentColor" pathLength="100" stroke-dasharray="${count - cut} 100" stroke-dashoffset="${-offset}" data-key="${x.key}"><title>${x.l}، ${x.value} نفر</title></circle>`;
      offset += count;
      return el;
    })
    .join('');
  const owners = new Set(db.services.filter(active).map((s) => s.uid)),
    withService = u.filter((x) => owners.has(x.id)).length;
  const split = (filter, l, v) =>
    `<button data-a="openList" data-id="users:${filter}"><span>${l}</span>${num(v)}</button>`;
  return `<div class="chartHead"><h2>وضعیت کاربران</h2>${shortLink('openList', 'users:', 'همه کاربران')}</div>
 <div class="donutBody"><div class="dial"><svg viewBox="0 0 120 120" fill="none" stroke-width="13" aria-label="توزیع وضعیت کاربران" role="img"><circle cx="60" cy="60" r="48" stroke="var(--line)"/>${arcs}</svg>
 <div title="حساب مدیر در این عدد محاسبه نشده است.">${num(all)}<small>کل کاربران</small></div></div>
 <div class="legend">${items.map((x) => `<button class="${x.c}" data-a="openList" data-id="users:${x.key}">${dot(x.c)}<span>${x.l}</span>${num(x.value)}<small dir="ltr">${all ? n(Math.round((x.value * 1000) / all) / 10) + '%' : '—'}</small><i class="legendBar"><i style="width:${all ? (x.value * 100) / all : 0}%"></i></i></button>`).join('')}</div></div>
 <div class="memberDetails">${split('hasService', 'دارای سرویس فعال', withService)}${split('noService', 'بدون سرویس فعال', all - withService)}</div>`;
}
function activity(limit = 4) {
  return db.logs.length
    ? `<div class="activityList">${db.logs
        .slice(0, limit)
        .map((l) => {
          const [i, c] = /کاربر|عضو|حساب|ثبت‌نام/.test(l.txt)
            ? ['user-round', 'sky']
            : /پرداخت|رسید|سفارش/.test(l.txt)
              ? ['receipt-text', 'ruby']
              : /تحویل|سرویس/.test(l.txt)
                ? ['package-check', 'mint']
                : ['history', 'lilac'];
          return `<div><i class="${c}">${icon(i, 17)}</i><span>${esc(l.txt)}</span><time title="${dayFormat(l.at)}">${date(l.at)}</time></div>`;
        })
        .join('')}</div>`
    : empty('هنوز رویدادی ثبت نشده است.', '', 'history');
}
function queuePanel() {
  const options = [
    ['users', 'عضویت', waiting()],
    ['tx', 'رسیدها', pendingTx()],
    ['delivery', 'تحویل', due()],
  ];

  const [k, , list] = options.find((x) => x[0] === queueTab);
  const people = k === 'users';
  return `<div class="chartHead"><h2>صف بررسی <span class="queueCount">${n(allTasks())}</span></h2>${segmentButtons(
    'queue',
    options.map(([key, l, items]) => [key, l + ' <b>' + n(items.length) + '</b>']),
    k,
  )}</div>
 ${
   list.length
     ? `<div class="queueList">${list
         .slice(0, 4)
         .map(
           (
             x,
           ) => `<div>${people ? `<button type="button" class="userLink" data-a="userProfile" data-id="${x.id}">${who(x)}</button>` : `<div class="invoiceBrief"><strong>${esc(x.customer)}</strong>${mono(x.id)}</div>`}
 <span>${people ? mono(x.contact) : num(x.amount, 'تومان')}</span><small>${people ? mono(asciiText(x.createdAt)) : date(x.at)}</small>
 <div class="actions">${people ? btn('approveUser', 'تأیید', 'check', 'good sm', x.id) + mini('block', 'رد درخواست عضویت', 'x', x.id, 'danger') : btn('inspect', k === 'tx' ? 'بررسی رسید' : 'تحویل سرویس', 'scan-line', 'sm', x.id)}</div></div>`,
         )
         .join('')}</div>`
     : empty(
         people
           ? 'درخواست عضویتی در صف نیست.'
           : k === 'tx'
             ? 'همه رسیدها بررسی شده‌اند.'
             : 'سفارش آماده تحویل وجود ندارد.',
         '',
         'circle-check',
       )
 }
 ${list.length > 4 ? `<div class="tailLink">${shortLink('openList', people ? 'users:pending' : k === 'tx' ? 'finance:pending_review' : 'finance:due', 'مشاهده همه (' + n(list.length) + ')')}</div>` : ''}`;
}
adminViews.admin = () => {
  if (!{ users: waiting(), tx: pendingTx(), delivery: due() }[queueTab].length)
    queueTab = waiting().length ? 'users' : pendingTx().length ? 'tx' : due().length ? 'delivery' : 'users';
  return (
    statsRow() +
    `<div class="dashboardGrid">
 <section id="chartCard" class="sheet">${renderChart()}</section><section id="peopleCard" class="sheet">${membershipChart()}</section>
 <section class="sheet" id="queueCard">${queuePanel()}</section>
 <section class="sheet" id="activityCard"><div class="chartHead"><h2>آخرین فعالیت‌ها</h2>${shortLink('logbook', '', 'مشاهده همه')}</div>${activity(3)}</section></div>`
  );
};
Object.assign(actions, {
  plotStyle(k) {
    plotStyle = k;
    refreshChart();
    $('[data-a=plotStyle][aria-pressed=true]').focus({ preventScroll: true });
  },
  range(k) {
    period = Number(k);
    refreshChart();
    $('[data-a=range][aria-pressed=true]').focus({ preventScroll: true });
  },
  queue(k) {
    queueTab = k;
    $('#queueCard').innerHTML = queuePanel();
  },
  reportDays() {
    const days = series().slice(period).reverse(),
      total = days.reduce((a, d) => a + d.amount, 0),
      count = days.reduce((a, d) => a + d.count, 0);
    const peak = days.reduce((a, d) => (a.amount >= d.amount ? a : d));
    const info = `<div class="reportSummary"><div><small>مجموع فروش (تومان)</small>${num(total)}</div><div><small>پرداخت‌های موفق</small>${num(count)}</div><div><small>میانگین سفارش (تومان)</small>${count ? num(Math.round(total / count)) : '—'}</div></div>`;
    const high = total ? row('بیشترین فروش در ' + dayFormat(peak.at), num(peak.amount, 'تومان')) : '';
    show(
      'فروش تأییدشده در ' + n(period) + ' روز اخیر',
      info +
        high +
        btn('opsReport', 'دریافت گزارش روزانه', 'download', 'primary') +
        table(
          ['تاریخ', 'تعداد تراکنش', 'مبلغ (تومان)'],
          days.map((d) => [dayFormat(d.at), num(d.count), num(d.amount)]),
        ),
      true,
    );
  },
  opsReport() {
    const data = series().slice(period);
    const cells = [
      ['تاریخ شمسی', 'تعداد تراکنش تأییدشده', 'مبلغ تأییدشده (تومان)'],
      ...data.map((d) => [
        dayFormat(d.at, { day: 'numeric', month: 'numeric', year: 'numeric' }),
        d.count,
        d.amount,
      ]),
    ];
    download(
      'Phoenix-Sales-' + period + 'd.csv',
      '\uFEFF' +
        cells.map((r) => r.map((v) => '"' + digits(v).replaceAll('"', '""') + '"').join(',')).join('\r\n'),
      'text/csv;charset=utf-8',
    );
    toast('گزارش فروش ' + n(period) + ' روز اخیر آماده شد.');
  },
  logbook() {
    show('تاریخچه فعالیت‌ها', activity(100), true);
  },
});

