import { api, fields, form, bindModal } from "./api.js";
export async function renderBots(main, actions, button, card, esc, show) {
  const config = await api("admin/bots");
  const names = { sales: "ربات فروش", backup: "ربات پشتیبان" };
  actions.botTab = (kind) => {
    const info = config[kind];
    main.innerHTML =
      '<div class="actions">' +
      button("botTab", names.sales, "sales") +
      button("botTab", names.backup, "backup") +
      "</div>" +
      card(
        names[kind],
        (info?.identity
          ? "<bdi>@" +
            esc(info.username) +
            " · " +
            esc(info.identity) +
            "</bdi>"
          : "هویت تأیید نشده است.") +
          "<p>" +
          (kind === "sales"
            ? "پاسخ فقط در گفت‌وگوی خصوصی حساب متصل مجاز است."
            : "فقط نسخهٔ رمزدار به گروه خصوصی تأییدشده ارسال می‌شود.") +
          "</p>" +
          button("configureBot", "تنظیم یا تعویض", kind) +
          (info?.identity ? button("disconnectBot", "قطع اتصال", kind) : ""),
      );
  };
  actions.configureBot = (kind) => {
    const current = config[kind] || {};
    const group = kind === "backup";
    const inputs = [
      ["owner_id", "شناسه عددی مالک", "text", config.sales?.owner_id || ""],
      ["token", "توکن تازه", "password"],
      ["hook", "راز مستقل وب‌هوک", "password"],
    ];
    if (group)
      inputs.push(
        ["group_id", "شناسه گروه خصوصی", "text", current.group_id || ""],
        ["topic", "شناسه موضوع اختیاری", "number", current.topic || ""],
      );
    show(
      names[kind],
      form(
        fields(inputs, esc) +
          '<label><input type="checkbox" required> هویت و مقصد را بررسی کرده‌ام و استعلام از تلگرام را تأیید می‌کنم.</label>',
      ),
    );
    bindModal(async (f) => {
      const body = Object.fromEntries(f);
      body.topic = body.topic ? Number(body.topic) : null;
      await api("admin/bots", {
        ...body,
        kind,
        version: current.version || "",
      });
      location.reload();
    });
  };
  actions.disconnectBot = (kind) => {
    show("قطع اتصال", form(names[kind]));
    bindModal(async () => {
      await api("admin/bots", {
        kind,
        version: config[kind].version,
        disconnect: true,
        token: "",
        hook: "",
        owner_id: config[kind].owner_id,
      });
      location.reload();
    });
  };
  actions.botTab("sales");
}
