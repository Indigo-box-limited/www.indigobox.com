---
layout: null
---
/*
 * The reader's language. On the top page (<html data-auto-lang>), a reader coming from outside
 * the site is moved to their language: the one they chose in the language switch before (kept in
 * localStorage), or else the first of navigator.languages that the site has (English if none).
 * Japanese readers stay. Crawlers are never moved: they find every language by hreflang.
 * Without JavaScript nothing happens, and every page can still be read.
 * The languages come from _data/languages.yml. scripts/check.py tests this file with Node.
 */
(function (root) {
  var LANGS = { {% for l in site.data.languages %}"{{ l.code }}": "/{{ l.folder }}"{% unless forloop.last %}, {% endunless %}{% endfor %} };
  var ORIGINAL = "ja";
  var FALLBACK = "en";
  var KEY = "lang";

  function has(code) {
    return Object.prototype.hasOwnProperty.call(LANGS, code);
  }

  // The site's language for a BCP 47 tag: the same tag, a longer one (pt-BR → pt) or the same base
  // language (zh-TW → zh-CN), or null.
  function match(tag) {
    var wanted = String(tag).toLowerCase();
    var base = wanted.split("-")[0];
    var sameBase = null;
    for (var code in LANGS) {
      var own = code.toLowerCase();
      if (wanted === own || wanted.indexOf(own + "-") === 0) return code;
      if (!sameBase && own.split("-")[0] === base) sameBase = code;
    }
    return sameBase;
  }

  // The language to move to from the top page, or null to stay.
  function pick(saved, languages) {
    var chosen = saved && has(saved) ? saved : null;
    if (!chosen) {
      if (!languages || !languages.length) return null;
      for (var i = 0; i < languages.length && !chosen; i++) chosen = match(languages[i]);
      chosen = chosen || FALLBACK;
    }
    return chosen === ORIGINAL ? null : chosen;
  }

  function bot(userAgent) {
    return /bot|crawl|spider|slurp|mediapartners|facebookexternalhit|lighthouse|headless/i.test(userAgent || "");
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { LANGS: LANGS, pick: pick, bot: bot };
    return;
  }

  var doc = root.document;
  doc.addEventListener("click", function (event) {
    var link = event.target.closest && event.target.closest("a[hreflang]");
    var code = link && link.getAttribute("hreflang");
    if (code && has(code)) {
      try { root.localStorage.setItem(KEY, code); } catch (e) { /* storage off: nothing to keep */ }
    }
  });

  if (!doc.documentElement.hasAttribute("data-auto-lang") || bot(root.navigator.userAgent)) return;
  if (doc.referrer.indexOf(root.location.origin + "/") === 0) return; // came from this site: stay
  var saved = null;
  try { saved = root.localStorage.getItem(KEY); } catch (e) { /* storage off */ }
  var to = pick(saved, root.navigator.languages || [root.navigator.language]);
  if (to) root.location.replace(LANGS[to] + root.location.hash);
})(typeof window !== "undefined" ? window : this);
