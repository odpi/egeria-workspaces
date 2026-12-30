/* SPDX-License-Identifier: Apache-2.0
 * Copyright Contributors to the ODPi Egeria project.
 *
 * sign-in-ended.js: tells the person on an open page that their sign-in has expired.
 *
 * The server marks such an answer with the header X-Portal-Sign-In: ended (server_auth_gate.py). Whatever the page itself
 * does with the failed request, the words and a link to the sign-in page then stay at the top. Freshstart only.
 * Load it in <head>, before any script that calls the server. No framework.
 */
(function () {
  if (window._signInEnded) return;
  window._signInEnded = true;
  var shown = false;

  function show() {
    if (shown) return;
    if (!document.body) { document.addEventListener('DOMContentLoaded', show); return; }
    shown = true;
    var el = document.createElement('div');
    el.id = '_sign-in-ended';
    el.setAttribute('role', 'alert');
    el.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:100000;background:#f5b74e;color:#1a1a2e;' +
      'font-family:system-ui,-apple-system,sans-serif;font-size:.9rem;font-weight:600;text-align:center;padding:9px 14px;' +
      'box-shadow:0 2px 8px rgba(0,0,0,.25)';
    var link = document.createElement('a');
    link.href = '/login';
    link.textContent = 'Sign in again.';
    link.style.cssText = 'color:#1a1a2e;text-decoration:underline';
    el.appendChild(document.createTextNode('Your sign-in has expired. '));
    el.appendChild(link);
    document.body.appendChild(el);
  }

  var real = window.fetch;
  window.fetch = function () {
    return real.apply(window, arguments).then(function (r) {
      if (r.status === 401 && r.headers.get('X-Portal-Sign-In') === 'ended') show();
      return r;
    });
  };
})();
