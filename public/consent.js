/* Dobre Liczby — baner zgód cookies + Google Consent Mode v2.
   Ładowany synchronicznie w <head> PRZED gtag.js i konfiguracją GA,
   żeby zapisany wybór użytkownika obowiązywał przed wysłaniem zdarzeń. */
(function () {
  'use strict';
  var KEY = 'dobreliczby-cookie-consent-v1';
  var MAX_AGE_MS = 365 * 24 * 60 * 60 * 1000; // 12 miesięcy

  window.dataLayer = window.dataLayer || [];
  if (typeof window.gtag !== 'function') {
    window.gtag = function () { window.dataLayer.push(arguments); };
  }

  function readChoice() {
    try {
      var raw = window.localStorage.getItem(KEY);
      if (!raw) return null;
      var saved = JSON.parse(raw);
      if (!saved || (saved.choice !== 'granted' && saved.choice !== 'denied')) return null;
      if (!saved.ts || (Date.now() - saved.ts) > MAX_AGE_MS) return null;
      return saved.choice;
    } catch (e) { return null; }
  }

  function saveChoice(choice) {
    try {
      window.localStorage.setItem(KEY, JSON.stringify({ choice: choice, ts: Date.now() }));
    } catch (e) { /* localStorage niedostępny — wybór działa tylko w tej sesji */ }
  }

  function applyConsent(choice) {
    window.gtag('consent', 'update', {
      analytics_storage: choice === 'granted' ? 'granted' : 'denied',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied'
    });
  }

  // Domyślnie wszystko denied; zapisana zgoda podnoszona od razu,
  // jeszcze przed konfiguracją GA w kolejnym skrypcie.
  window.gtag('consent', 'default', {
    ad_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied',
    analytics_storage: 'denied',
    wait_for_update: 500
  });
  var choice = readChoice();
  if (choice) applyConsent(choice);

  var banner = null;

  function hideBanner() {
    if (banner && banner.parentNode) banner.parentNode.removeChild(banner);
    banner = null;
  }

  function choose(value) {
    choice = value;
    saveChoice(value);
    applyConsent(value);
    hideBanner();
  }

  function showBanner() {
    if (banner || !document.body) return;
    banner = document.createElement('div');
    banner.className = 'dl-cookie-banner';
    banner.setAttribute('role', 'region');
    banner.setAttribute('aria-label', 'Zgoda na pliki cookie');
    banner.innerHTML =
      '<p class="dl-cookie-text">Używamy plików cookie Google Analytics, żeby wiedzieć, które liczby cieszą się największym zainteresowaniem. ' +
      'Więcej informacji znajdziesz w <a href="/polityka-prywatnosci/">polityce prywatności</a>.</p>' +
      '<div class="dl-cookie-actions">' +
      '<button type="button" class="dl-cookie-btn dl-cookie-accept">Akceptuję</button>' +
      '<button type="button" class="dl-cookie-btn dl-cookie-reject">Odrzucam</button>' +
      '</div>';
    banner.querySelector('.dl-cookie-accept').addEventListener('click', function () { choose('granted'); });
    banner.querySelector('.dl-cookie-reject').addEventListener('click', function () { choose('denied'); });
    document.body.appendChild(banner);
  }

  function injectStyles() {
    if (document.getElementById('dl-cookie-styles')) return;
    var style = document.createElement('style');
    style.id = 'dl-cookie-styles';
    style.textContent =
      '.dl-cookie-banner{position:fixed;left:16px;right:16px;bottom:16px;z-index:1000;max-width:760px;margin:0 auto;' +
      'background:#0b1220;color:#e6eefc;border:1px solid rgba(255,255,255,.16);border-radius:18px;' +
      'box-shadow:0 18px 44px rgba(11,18,32,.35);padding:18px 20px;display:flex;gap:18px;align-items:center;' +
      'font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}' +
      '.dl-cookie-text{margin:0;font-size:15px;line-height:1.55;flex:1 1 auto}' +
      '.dl-cookie-text a{color:#7dd3fc;text-decoration:underline;text-underline-offset:3px}' +
      '.dl-cookie-actions{display:flex;gap:10px;flex:0 0 auto}' +
      '.dl-cookie-btn{font:inherit;font-size:15px;font-weight:750;padding:12px 22px;border-radius:999px;cursor:pointer;' +
      'min-width:128px;text-align:center;border:2px solid transparent}' +
      '.dl-cookie-accept{background:linear-gradient(90deg,#0284c7,#7c3aed);color:#fff}' +
      '.dl-cookie-reject{background:#fff;color:#0b1220;border-color:#fff}' +
      '.dl-cookie-btn:hover{filter:brightness(1.08)}' +
      '.dl-cookie-btn:focus-visible{outline:3px solid #7dd3fc;outline-offset:2px}' +
      '@media (max-width:640px){.dl-cookie-banner{flex-direction:column;align-items:stretch;left:12px;right:12px;bottom:12px;padding:16px}' +
      '.dl-cookie-actions{width:100%}.dl-cookie-btn{flex:1 1 0;min-width:0;padding:12px 10px}}';
    document.head.appendChild(style);
  }

  function init() {
    injectStyles();
    // Linki „Ustawienia cookies” (stopka serwisu, okno metodologii mapy)
    var links = document.querySelectorAll('[data-cookie-settings]');
    for (var i = 0; i < links.length; i++) {
      links[i].addEventListener('click', function (e) {
        e.preventDefault();
        // Zamknij otwarte okna modalne (np. metodologię mapy), żeby baner był klikalny
        var dialogs = document.querySelectorAll('dialog[open]');
        for (var j = 0; j < dialogs.length; j++) {
          if (typeof dialogs[j].close === 'function') dialogs[j].close();
          else dialogs[j].removeAttribute('open');
        }
        showBanner();
      });
    }
    if (!choice) showBanner();
  }

  window.dobreLiczbyCookies = {
    open: showBanner,
    getChoice: function () { return choice; }
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
