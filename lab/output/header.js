(function () {
  function fit() {
    var nav = document.querySelector('.hdr-bar .nav-main'), more = document.querySelector('.hdr-bar .nav-more');
    if (! nav || ! more) return;
    var links = [].slice.call(nav.querySelectorAll('a'));
    links.forEach(function (a) { a.hidden = false; });
    more.classList.remove('on');
    if (getComputedStyle(nav).display === 'none') return;
    if (nav.scrollWidth <= nav.clientWidth + 1) { fill(more, []); return; }
    more.classList.add('on');
    var out = [];
    for (var i = links.length - 1; i > 0 && nav.scrollWidth > nav.clientWidth + 1; i--) { links[i].hidden = true; out.unshift(links[i]); }
    fill(more, out);
  }
  function fill(more, out) {
    var panel = more.querySelector('.nav-more-panel');
    panel.innerHTML = '';
    out.forEach(function (a) { var c = a.cloneNode(true); c.hidden = false; c.removeAttribute('class'); panel.appendChild(c); });
  }
  function init() {
    var more = document.querySelector('.hdr-bar .nav-more');
    if (! more) return;
    var btn = more.querySelector('button'), panel = more.querySelector('.nav-more-panel');
    function close() { panel.hidden = true; btn.setAttribute('aria-expanded', 'false'); }
    btn.addEventListener('click', function (e) { e.stopPropagation(); var open = panel.hidden; panel.hidden = ! open; btn.setAttribute('aria-expanded', open ? 'true' : 'false'); });
    document.addEventListener('click', function (e) { if (! more.contains(e.target)) close(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
    var t; window.addEventListener('resize', function () { clearTimeout(t); t = setTimeout(function () { close(); fit(); }, 80); });
    fit();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
    if (window.ResizeObserver) new ResizeObserver(function () { fit(); }).observe(document.querySelector('.hdr-bar .nav-main'));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
