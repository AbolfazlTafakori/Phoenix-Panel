// The site inside Telegram's mini app window. Placed in every page by the server and
// idle outside Telegram. It speaks Telegram's own events, so nothing loads from telegram.org.
(() => {
  const store = (() => { try { return sessionStorage; } catch { return null; } })();
  if (!store?.getItem("pvTelegram")) return;
  const send = (type, data = {}) => {
    if (window.TelegramWebviewProxy) window.TelegramWebviewProxy.postEvent(type, JSON.stringify(data));
    else if (window.external && "notify" in window.external) window.external.notify(JSON.stringify({ eventType: type, eventData: data }));
    else if (parent !== window) parent.postMessage(JSON.stringify({ eventType: type, eventData: data }), "https://web.telegram.org");
  };
  const hear = (type) => {
    if (type !== "back_button_pressed") return;
    const from = location.href;
    history.back();
    // The bot may have opened this very page; then there is nothing behind it.
    setTimeout(() => { if (location.href === from) location.hash = "home"; }, 300);
  };
  window.Telegram = { WebView: { receiveEvent: hear } };
  window.TelegramGameProxy = { receiveEvent: hear };
  window.TelegramGameProxy_receiveEvent = hear;
  addEventListener("message", (e) => {
    if (e.source !== parent || e.origin !== "https://web.telegram.org") return;
    try { hear(JSON.parse(e.data).eventType); } catch {}
  });
  document.documentElement.classList.add("inTelegram");
  send("web_app_ready");
  send("web_app_expand");
  for (const part of ["header", "background", "bottom_bar"]) send("web_app_set_" + part + "_color", { color: "#030612" });
  // Scrolling a long page must not close the window.
  send("web_app_setup_swipe_behavior", { allow_vertical_swipe: false });
  const back = () => send("web_app_setup_back_button", { is_visible: !["", "#home", "#admin"].includes(location.hash) });
  // The site moves with pushState, which announces nothing by itself.
  for (const step of ["pushState", "replaceState"]) {
    const plain = history[step];
    history[step] = function (...given) { plain.apply(this, given); back(); };
  }
  for (const type of ["hashchange", "popstate"]) addEventListener(type, back);
  back();
  // The gateway and other sites open in the browser, where bank pages work; t.me stays in Telegram.
  window.pvOpen = (url) => {
    const to = new URL(url, location.href);
    if (to.host === "t.me") send("web_app_open_tg_link", { path_full: to.pathname + to.search });
    else if (to.origin !== location.origin) send("web_app_open_link", { url: to.href });
    else location.href = to.href;
  };
  document.addEventListener("click", (e) => {
    const link = e.target.closest?.("a[href]");
    if (!link || !/^https?:$/.test(link.protocol) || link.origin === location.origin) return;
    e.preventDefault();
    window.pvOpen(link.href);
  });
  // Who opened the window; the site asks before it links this Telegram to the account.
  try {
    const data = new URLSearchParams(store.getItem("pvTelegram"));
    const user = JSON.parse(data.get("user"));
    if (Date.now() / 1000 - Number(data.get("auth_date")) < 3000)
      window.pvTelegram = { id: String(user.id), name: [user.first_name, user.last_name].filter(Boolean).join(" ") };
  } catch {}
})();
