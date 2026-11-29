// Instant navigation for browsers without Speculation Rules (Safari, Firefox): when the pointer rests on a link, or a
// finger touches it, the page is fetched into the browser cache (pages are cacheable for 2 minutes), so the click that
// follows opens it without waiting for the network. Chrome and Edge use the <script type="speculationrules"> in the layout instead.
(function () {
    if (HTMLScriptElement.supports && HTMLScriptElement.supports('speculationrules')) return;
    var c = navigator.connection;
    if (c && (c.saveData || /2g/.test(c.effectiveType || ''))) return;
    var seen = new Set(), timer = null, skip = /^\/(admin|ajax|img|feed|lock|unlock|contact|_lscache)(\/|$)|\.xml$/;
    function link(e) {
        var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
        if (!a || a.origin !== location.origin || a.target === '_blank' || a.hasAttribute('download') || skip.test(a.pathname)) return null;
        var url = a.origin + a.pathname + a.search;
        return url === location.origin + location.pathname + location.search || seen.has(url) ? null : url;
    }
    function warm(url) {
        if (seen.size >= 30) return;
        seen.add(url);
        fetch(url, { credentials: 'same-origin' }).catch(function () {});
    }
    document.addEventListener('pointerover', function (e) {
        if (e.pointerType === 'touch') return;
        var url = link(e);
        clearTimeout(timer);
        if (url) timer = setTimeout(function () { warm(url); }, 90);
    }, { passive: true });
    document.addEventListener('pointerout', function () { clearTimeout(timer); }, { passive: true });
    document.addEventListener('touchstart', function (e) { var url = link(e); if (url) warm(url); }, { passive: true });
})();
