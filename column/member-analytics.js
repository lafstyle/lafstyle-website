/* LaFS Journal public pages only. Never load on LINE authentication pages. */
(function () {
  'use strict';
  if (location.origin !== 'https://lafstyle.jp') return;
  const path = location.pathname.replace(/\/?$/, '/');
  const match = path.match(/^\/column\/(line-[a-z0-9-]{1,75}|members)\/$/);
  if (!match || window.__lafsMemberPublicAnalytics) return;
  // Unknown query strings and fragments may contain private information.
  // Do not initialize analytics in that case.
  const params = new URLSearchParams(location.search);
  const allowed = {
    utm_source: ['line'],
    utm_medium: ['message'],
    utm_campaign: ['lafs_journal']
  };
  for (const [key, value] of params) {
    if (!Object.prototype.hasOwnProperty.call(allowed, key) ||
        !allowed[key].includes(value) || params.getAll(key).length !== 1) return;
  }
  if (location.hash) return;
  window.__lafsMemberPublicAnalytics = true;
  const library = match[1] === 'members';
  const slug = library ? '' : match[1];
  const cleanURL = location.origin + path;
  let referrer = '';
  try {
    const u = new URL(document.referrer);
    if (u.origin === location.origin &&
        /^\/(?:column\/(?:[a-z0-9-]+\/)?|)$/.test(u.pathname)) {
      referrer = u.origin + u.pathname;
    }
  } catch (_) {}
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };
  const gtag = window.gtag;
  gtag('js', new Date());
  gtag('config', 'G-0BVVTLFEC9', {
    allow_google_signals: false,
    allow_ad_personalization_signals: false,
    send_page_view: false,
    page_location: cleanURL,
    page_referrer: referrer
  });
  function event(name, extra) {
    gtag('event', name, Object.assign({
      send_to: 'G-0BVVTLFEC9',
      page_location: cleanURL,
      page_referrer: referrer,
      placement: library ? 'member_library' : 'member_excerpt'
    }, extra || {}));
  }
  const details = slug ? {article_id: slug} : {};
  if (params.get('utm_source') === 'line' && params.get('utm_medium') === 'message' &&
      params.get('utm_campaign') === 'lafs_journal') {
    details.journal_source = 'line_message';
  }
  event('page_view', details);
  event(library ? 'line_journal_library_view' : 'line_journal_preview_view', details);
  document.addEventListener('click', function (e) {
    const a = e.target && e.target.closest && e.target.closest('a[href]');
    if (!a) return;
    let url;
    try { url = new URL(a.href); } catch (_) { return; }
    const article = url.pathname.match(/^\/2013387550-zi4LUFSL\/article\/(line-[a-z0-9-]{1,75})\/?$/);
    if (url.origin === 'https://liff.line.me' && article && !url.search && !url.hash) {
      event('line_journal_click', {article_id: article[1]});
      return;
    }
    const preview = url.pathname.match(/^\/column\/(line-[a-z0-9-]{1,75})\/$/);
    if (library && url.origin === location.origin && preview && !url.search && !url.hash) {
      event('line_journal_preview_click', {article_id: preview[1]});
      return;
    }
    if (url.origin === location.origin && url.pathname === '/' && url.hash === '#contact') {
      event('line_journal_contact_click', details);
    }
  });
  const tag = document.createElement('script');
  tag.async = true;
  tag.src = 'https://www.googletagmanager.com/gtag/js?id=G-0BVVTLFEC9';
  document.head.appendChild(tag);
})();
