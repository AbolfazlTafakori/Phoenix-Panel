import { api, date, money } from "./api.js";
export async function renderReport(main, actions, button, card) {
  let days = 7,
    metric = "amount",
    style = "line",
    data;
  const paint = () => {
    const sum = (rows) => rows.reduce((a, r) => a + r[metric], 0);
    const max = Math.max(1, ...data.current.map((r) => r[metric]));
    const format = (x) => (metric === "amount" ? money(x) : String(x));
    const points = data.current.map((r, i) => ({
      x: ((i + 0.5) * 900) / days,
      y: 205 - (190 * r[metric]) / max,
      title: date(r.day) + " · " + format(r[metric]),
    }));
    const line =
      style === "line"
        ? '<polyline stroke="#FF0000" stroke-width="3" fill="none" points="' +
          points.map((p) => p.x + "," + p.y).join(" ") +
          '"/>'
        : "";
    const marks = points
      .map((p) =>
        style === "line"
          ? '<circle cx="' +
            p.x +
            '" cy="' +
            p.y +
            '" r="5"><title>' +
            p.title +
            "</title></circle>"
          : '<rect x="' +
            (p.x - 300 / days) +
            '" y="' +
            p.y +
            '" width="' +
            600 / days +
            '" height="' +
            (206 - p.y) +
            '"><title>' +
            p.title +
            "</title></rect>",
      )
      .join("");
    main.innerHTML =
      card(
        "اعضا و سرویس‌ها",
        "تأییدشده " +
          (data.members.approved || 0) +
          " · در انتظار " +
          (data.members.pending || 0) +
          " · رد یا مسدود " +
          (data.members.rejected || 0) +
          " · سرویس فعال " +
          data.services.active +
          " · نزدیک انقضا " +
          data.services.soon,
      ) +
      card(
        "فروش تأییدشده",
        '<div class="actions">' +
          [7, 30, 90]
            .map((d) => button("range", d + " روز", String(d)))
            .join("") +
          button(
            "metric",
            metric === "amount" ? "نمایش تعداد" : "نمایش مبلغ",
            "",
          ) +
          button("plotStyle", style === "line" ? "ستونی" : "خطی", "") +
          "</div><p>" +
          format(sum(data.current)) +
          " · دوره قبل " +
          format(sum(data.previous)) +
          '</p><svg viewBox="0 0 900 220" fill="#FF0000">' +
          line +
          marks +
          '</svg><a href="/api/v1/admin/report?download=true&days=' +
          days +
          '">دریافت CSV</a>' +
          data.current
            .map(
              (r) =>
                "<p>" +
                date(r.day).split("،")[0] +
                " · " +
                money(r.amount) +
                " · " +
                r.count +
                " سفارش · لغو " +
                money(r.revoked) +
                "</p>",
            )
            .join(""),
      );
  };
  actions.range = async (id) => {
    days = Number(id);
    data = await api("admin/report?days=" + days);
    if (location.hash === "#admin") paint();
  };
  actions.metric = () => {
    metric = metric === "amount" ? "count" : "amount";
    paint();
  };
  actions.plotStyle = () => {
    style = style === "line" ? "bar" : "line";
    paint();
  };
  await actions.range(days);
}
