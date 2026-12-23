import { api, fields, form, bind, bindModal } from "./api.js";

export async function renderBots(main, actions, button, icon, esc, show) {
  const config = await api("admin/bots");
  if (!main.closest('[data-section="telegram"]')) return;
  const tabs = [["backup", "بکاپ گروه", "database-backup"], ["sales", "فروش و خدمات", "bot-message-square"]];
  const names = {sales:"ربات فروش", backup:"ربات بکاپ"};
  const head = (title, glyph) => `<div class="tgHead"><h2>${icon(glyph,20)}${title}</h2></div>`;
  actions.botTab = kind => {
    const current = config[kind] || {}, archive = kind === "backup";
    main.innerHTML = `<div class="tgRoot"><div class="tgTabs">${tabs.map(([id,label,glyph]) =>
      `<button data-a="botTab" data-id="${id}" aria-pressed="${id===kind}">${icon(glyph,19)}${label}</button>`).join("")}
      <span class="tgMode">${icon("shield-check",17)} فقط یک مدیر</span></div>
      <div class="tgGrid ${archive?"":"tgSales"}"><form id="telegramSettings" class="sheet tgSettings">
        ${head("اتصال "+names[kind],"key-round")}
        ${fields([["token","توکن تازه","password"],["hook","راز مستقل وب‌هوک","password"]],esc)}
        <div class="tgPair pvIdentity">${fields([["owner_id","شناسه عددی مدیر","text",config.sales?.owner_id || current.owner_id || ""],
          ...(archive?[["group_id","شناسه عددی گروه","text",current.group_id || ""]]:[])],esc)}</div>
        <div class="pvOwner"><small>یک مدیر مشترک برای هر دو ربات</small></div>
        ${archive?`<details class="pvExtra" ${current.topic?"open":""}><summary>موضوع گروه (اختیاری)</summary>${fields([["topic","شناسه عددی موضوع","number",current.topic || ""]],esc)}</details>`:""}
        <label><input type="checkbox" required> هویت و مقصد را بررسی کرده‌ام و استعلام از تلگرام را تأیید می‌کنم.</label>
        <div class="tgSave"><button type="submit" class="btn btn-primary">ذخیره تنظیمات</button><button type="reset" class="btn btn-glass sm">بازنشانی فرم</button><output role="alert"></output></div>
      </form><div class="tgLeft"><section class="sheet tgPreview">${head("وضعیت اتصال","shield-check")}
      <div class="tgNote">${icon("info",17)}<span>${current.identity?"@"+esc(current.username)+" · "+esc(current.identity):"هویت تأیید نشده است."}</span></div>
      <p>${archive?"فقط نسخهٔ رمزدار به گروه خصوصی تأییدشده ارسال می‌شود.":"پاسخ فقط در گفت‌وگوی خصوصی حساب متصل مجاز است."}</p>
      ${current.identity?button("disconnectBot","قطع اتصال",kind):""}</section>
      ${archive?`<section class="sheet tgLocal">${head("نسخه رمزدار محلی","file-lock")}${button("ownerPage","پشتیبان‌گیری و زمان‌بندی","backup")}</section>`:""}
      </div></div></div>`;
    bind(main.querySelector("#telegramSettings"),async values=>{
      const body=Object.fromEntries(values);
      await api("admin/bots",{...body,topic:body.topic?Number(body.topic):null,kind,version:current.version || ""});
      await renderBots(main,actions,button,icon,esc,show);
      actions.botTab(kind);
    });
  };
  actions.disconnectBot = (kind) => {
    show("قطع اتصال", form("<p>"+names[kind]+" از پنل جدا می‌شود و دیگر پیامی نمی‌فرستد.</p>","قطع اتصال"));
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
  actions.botTab("backup");
}
