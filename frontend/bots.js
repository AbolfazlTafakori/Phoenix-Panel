import { api, fields, form, bind, bindModal } from "./api.js";

export async function renderBots(main, actions, button, icon, esc, show) {
  const config = await api("admin/bots");
  if (!main.closest('[data-section="telegram"]')) return;
  const tabs = [["sales", "فروش و خدمات", "bot-message-square"], ["backup", "بکاپ گروه", "database-backup"]];
  const names = {sales:"ربات فروش", backup:"ربات بکاپ"};
  const head = (title, glyph) => `<div class="tgHead"><h2>${icon(glyph,20)}${title}</h2></div>`;
  actions.botTab = kind => {
    const current = config[kind] || {}, archive = kind === "backup";
    main.innerHTML = `<div class="tgRoot"><div class="tgTabs">${tabs.map(([id,label,glyph]) =>
      `<button data-a="botTab" data-id="${id}" aria-pressed="${id===kind}">${icon(glyph,19)}${label}</button>`).join("")}
      <span class="tgMode">${icon("shield-check",17)} فقط یک مدیر</span></div>
      <div class="tgGrid ${archive?"":"tgSales"}"><form id="telegramSettings" class="sheet tgSettings">
        ${head("اتصال "+names[kind],"key-round")}
        ${archive?"":`<ol class="botSteps"><li>در تلگرام به <bdi dir="ltr">@BotFather</bdi> بروید، <bdi dir="ltr">/newbot</bdi> را بزنید و توکنی را که می‌دهد کپی کنید.</li>
        <li>ربات تازه را باز کنید و <b>Start</b> را بزنید تا بتواند به شما پیام بدهد.</li><li>شناسهٔ عددی خودتان را از رباتی مثل <bdi dir="ltr">@userinfobot</bdi> بگیرید.</li></ol>`}
        ${fields([["token",current.identity?"توکن ربات (خالی یعنی همان قبلی)":"توکن ربات","password","",(current.identity?"":"required ")+'autocomplete="off" dir="ltr"']],esc)}
        <div class="tgPair pvIdentity">${fields([["owner_id","شناسه عددی مدیر","text",config.sales?.owner_id || current.owner_id || "",'required inputmode="numeric" pattern="[1-9][0-9]*" title="فقط عدد" dir="ltr"'],
          ...(archive?[["group_id","شناسه عددی گروه","text",current.group_id || ""]]:[])],esc)}</div>
        ${archive?`<details class="pvExtra" ${current.topic?"open":""}><summary>موضوع گروه (اختیاری)</summary>${fields([["topic","شناسه عددی موضوع","number",current.topic || ""]],esc)}</details>`:""}
        ${archive?"":`<details class="pvExtra"><summary>ایموجی پریمیوم (اختیاری)</summary>${fields([["pack","لینک بستهٔ ایموجی","text","",'placeholder="https://t.me/addemoji/..." autocomplete="off" dir="ltr"']],esc)}
          <small>اگر اکانتی که ربات را ساخته Telegram Premium داشته باشد، ایموجی‌های متحرک خودکار استفاده می‌شوند. اگر بستهٔ دلخواه دارید لینکش را بدهید.</small></details>`}
        ${archive?`<label><input type="checkbox" required> نسخه‌های بکاپ به این گروه خصوصی فرستاده شود.</label>`:""}
        <div class="tgSave"><button type="submit" class="btn btn-primary">${current.identity?"ذخیره تنظیمات":"اتصال ربات"}</button><button type="reset" class="btn btn-glass sm">بازنشانی فرم</button><output role="alert"></output></div>
      </form><div class="tgLeft"><section class="sheet tgPreview">${head("وضعیت اتصال","shield-check")}
      <div class="tgNote">${icon("info",17)}<span>${current.identity?"@"+esc(current.username)+" · "+esc(current.identity):"هنوز وصل نشده است."}</span></div>
      <p>${archive?"فقط نسخهٔ رمزدار به گروه خصوصی تأییدشده ارسال می‌شود.":"مشتری از «حساب من» در سایت، تلگرامش را وصل می‌کند و بعد خرید، تمدید، پرداخت و اعلان‌ها را داخل خود ربات دارد. ربات به کسی که حسابش وصل نیست جواب نمی‌دهد."}</p>
      ${current.identity?button("disconnectBot","قطع اتصال",kind):""}</section>
      ${archive?`<section class="sheet tgLocal">${head("نسخه رمزدار محلی","file-lock")}${button("ownerPage","پشتیبان‌گیری و زمان‌بندی","backup")}</section>`:""}
      </div></div></div>`;
    bind(main.querySelector("#telegramSettings"),async values=>{
      const body=Object.fromEntries(values);
      const saved=await api("admin/bots",{...body,topic:body.topic?Number(body.topic):null,kind,version:current.version || ""});
      await renderBots(main,actions,button,icon,esc,show);
      actions.botTab(kind);
      if (!archive) show("ربات وصل شد", saved.reached
        ? "پیام آزمایشی به تلگرام شما فرستاده شد. "+(saved.premium?"ایموجی پریمیوم فعال است.":"ایموجی پریمیوم فعال نشد؛ اکانت سازندهٔ ربات باید Telegram Premium داشته باشد. فعلاً ایموجی معمولی استفاده می‌شود.")
        : "ربات کار می‌کند، ولی نتوانست به شما پیام بدهد. رباتتان را در تلگرام باز کنید و Start را بزنید؛ اگر جواب نداد، شناسهٔ عددی را بررسی کنید.");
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
        owner_id: config[kind].owner_id,
      });
      location.reload();
    });
  };
  actions.botTab("sales");
}
