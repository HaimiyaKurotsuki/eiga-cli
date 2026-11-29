(function () {
  if (window.ttPev) return;
  var q = [], ctx = {}, sid = (Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2)).slice(0, 10);
  function dev() { var w = window.innerWidth || 1024; return w < 768 ? 'p' : (w < 1024 ? 't' : 'd'); }
  function flush() {
    if (! q.length) return;
    var b = JSON.stringify({ sid: sid, host: location.hostname, dev: dev(), kind: ctx.kind === 'tv' ? 't' : 'm', tmdb: ctx.tmdb || null, se: ctx.se == null ? null : ctx.se, ep: ctx.ep == null ? null : ctx.ep, e: q.splice(0, 40) });
    try { if (! (navigator.sendBeacon && navigator.sendBeacon('/ajax/pev', new Blob([b], { type: 'application/json' })))) fetch('/ajax/pev', { method: 'POST', body: b, keepalive: true, headers: { 'Content-Type': 'application/json' } }).catch(function () {}); } catch (e) {}
  }
  window.ttPevCtx = function (c) { for (var k in c) ctx[k] = c[k]; };
  window.ttPev = function (ev, server, val, qq, reason) { try { q.push([String(ev), server || '', val == null ? null : Math.round(val), qq || '', reason || '']); if (q.length >= 30) flush(); } catch (e) {} };
  setInterval(flush, 10000);
  addEventListener('pagehide', flush);
  document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden') flush(); });
})();
window.srvMixin = function (servers, kind) {
  return {
    servers: (servers || []).filter(function (s) { return ! s.test || s.n === 'LightServ' || /(?:^|;\s*)wt_on=1(?:;|$)/.test(document.cookie); }).sort(function (a, b) { return (b.n === 'LightServ' ? 1 : 0) - (a.n === 'LightServ' ? 1 : 0); }),    sv: 0,       dead: '', loaded: false, _srvT: null, srvKind: kind, fk: 0, nudge: false, _nudgeT: null,

    _talkers: (function () { var seed = { 'VidFast': 1, 'VidRift': 1, 'VidZee': 1, 'VidNest': 1, '111movies': 1, 'MoviesAPI': 1, 'VidSpark': 1 }; try { var l = JSON.parse(localStorage.getItem('tt_srv_talks') || '{}'); for (var k in l) seed[k] = 1; } catch (e) {} return seed; })(),
    srvTalks(name) { if (! this._talkers[name]) { this._talkers[name] = 1; try { localStorage.setItem('tt_srv_talks', JSON.stringify(this._talkers)); } catch (e) {} } },
    srvNudgeArm() {
      clearTimeout(this._nudgeT); this.nudge = false; this._anyMsg = false; var me = this, name = this.srvLabel();
      if (! this._talkers[name] || this.servers.length < 2) return;

      this._nudgeT = setTimeout(function () { if (me.open && ! me._playing && ! me.dead && ! me._anyMsg && me.srvLabel() === name) me.nudge = true; }, 20000);
    },
    srvInit() {
      try { var u0 = this.srvUrl(0) || '', m0 = u0.match(/tmdb=(\d+)/) || u0.match(/\/(?:movie|tv)\/(\d+)/); window.ttPevCtx && window.ttPevCtx({ kind: this.srvKind, tmdb: m0 ? +m0[1] : null }); } catch (e) {}
      try { var k = localStorage.getItem('tt_srv'); var i = this.servers.findIndex(function (s) { return s.n === k; }); if (i > 0 && this.servers[i].st !== 'down') this.sv = i; } catch (e) {}

      var me = this; try { document.querySelectorAll('a.btn-play[href="#watch"]').forEach(function (b) { ['pointerenter', 'touchstart', 'focus'].forEach(function (t) { b.addEventListener(t, function () { me.srvPre(); }, { once: true, passive: true }); }); }); } catch (e) {}
    },

    srvPre() {
      if (this._pre || this.open) return; var s = this.servers[this.sv]; if (! s || s.n !== 'LightServ') return; var u = this.srvUrl(this.sv); if (! u) return;
      this._pre = true;
      try { var f = document.createElement('iframe'); f.src = u.split('#')[0] + '#pre'; f.setAttribute('aria-hidden', 'true'); f.tabIndex = -1; f.title = 'preload';
        f.style.cssText = 'position:absolute;width:1px;height:1px;left:-9999px;top:0;border:0;opacity:0;pointer-events:none'; document.body.appendChild(f);
        setTimeout(function () { try { f.remove(); } catch (e) {} }, 90000); } catch (e) {}
    },
    srvUrl(i) {
      var s = this.servers[i == null ? this.sv : i]; if (! s) return '';
      if (this.srvKind === 'movie') return s.u || '';
      return (s.t || '').replace('{season}', String(this.cs || this.ss || 1)).replace('{episode}', String(this.ce || 1));
    },
    srvLabel(i) { var s = this.servers[i == null ? this.sv : i]; return s ? s.n : ''; },
    srvNextIdx() { return this.servers.length ? (this.sv + 1) % this.servers.length : 0; },
    srvPick(i, how) {
      if (! this.servers[i]) return;
      var from = this.srvLabel(); window.ttPev && window.ttPev(how === 'auto' ? 'auto' : (how === 'next' ? 'next' : 'pick'), this.servers[i].n, null, '', from);
      this.sv = i; if (how !== 'auto') { try { localStorage.setItem('tt_srv', this.servers[i].n); } catch (e) {} }
      if (how === undefined && this.servers[i].n === 'LightServ') { try { sessionStorage.setItem('ls_force', String(Date.now())); } catch (e) {} }
      this.src = this.srvUrl(); this.fk++; this._playing = false; clearTimeout(this._nfT); this.srvArm(); this.srvReveal();
    },
    srvNext() { if (this.servers.length > 1) { if (this.open && ! this._playing) this.srvBeacon('fail'); this.srvPick(this.srvNextIdx(), 'next'); } },

    srvHandover(reason) {
      if (this.srvLabel() !== 'LightServ') return;
      var cur = this.srvLabel(), names = this.servers.map(function (s) { return s.n; });
      if (reason === 'nofile') { this.servers = this.servers.filter(function (s) { return s.n !== 'LightServ'; }); this.sv = 0; names = this.servers.map(function (s) { return s.n; }); }
      var to = names.indexOf('VidSrc VIP'); if (to < 0) to = names.findIndex(function (n) { return n !== cur; });
      if (to < 0) return;
      window.ttPev && window.ttPev('handover', 'LightServ', null, '', reason);
      this.srvPick(to, 'auto');
      if (reason !== 'cold') try { window.dispatchEvent(new CustomEvent('tt-toast', { detail: reason === 'stuck' ? 'Switched to ' + this.srvLabel() : (reason === 'busy' ? 'LightServ is busy right now, playing on ' + this.srvLabel() : 'LightServ couldn\'t start this one, switched to ' + this.srvLabel()) })); } catch (e) {}
    },

    srvBeacon(e) { try { var n = this.srvLabel(); if (! n) return; var k = n + ':' + this.fk + ':' + e; if (this._bc === k) return; this._bc = k; window.ttPev && window.ttPev(e === 'ok' ? 'ok' : 'fail', n, this._armT ? Date.now() - this._armT : null, '', e === 'ok' ? '' : (this.dead || 'next')); var b = new Blob([JSON.stringify({ s: n, e: e })], { type: 'application/json' }); if (navigator.sendBeacon) navigator.sendBeacon('/ajax/play', b); else fetch('/ajax/play', { method: 'POST', body: b, keepalive: true }); } catch (x) {} },
    srvArm() {
      this._armT = Date.now(); try { if (this.srvKind === 'tv') window.ttPevCtx && window.ttPevCtx({ se: this.cs || this.ss || null, ep: this.ce || null }); } catch (e) {} window.ttPev && window.ttPev('arm', this.srvLabel());
      clearTimeout(this._srvT); this.dead = ''; this.loaded = false; this._playing = false; clearTimeout(this._nfT); this.srvNudgeArm(); this.srvReveal(); var me = this;
      this._srvT = setTimeout(function () { if (me.open && me.src && ! me.loaded) { me.dead = 'timeout'; me.srvBeacon('fail'); } }, 20000);
    },
    srvLoaded() { this.loaded = true; if (this.dead === 'timeout') this.dead = ''; },
    srvMsg(e) {
      var d = e && e.data, o = String((e && e.origin) || '');
      if (d && typeof d === 'object' && d.type === 'LIGHTSERV' && o === location.origin) {
        if (d.ev === 'handover') this.srvHandover(String(d.reason || ''));
        else if (d.ev === 'playing' && this.open && this.srvLabel() === 'LightServ') { if (! this._playing) this.srvBeacon('ok'); this._playing = true; clearTimeout(this._nfT); clearTimeout(this._nudgeT); this.nudge = false; }
        return;
      }
      if (! d || ! this.open || ! this.servers.some(function (s) { return (s.h && o.indexOf(s.h) !== -1) || (s.fh && o.indexOf(s.fh) !== -1); })) return;
      if (typeof d !== 'object') return;
      this._anyMsg = true;

      if (d.type === 'MEDIA_NOT_FOUND') {
        var me = this; clearTimeout(this._nfT); this._nfT = setTimeout(function () { if (me.open && ! me._playing) { me.dead = 'nomedia'; me.srvBeacon('fail'); } }, 4000);
        return;
      }

      var inner = d.data && typeof d.data === 'object' ? d.data : null;
      var ev = String((inner && inner.event) || d.event || d.type || '').toLowerCase();
      var st = String((inner && inner.player_status) || '').toLowerCase();
      var playing = /^(play|playing|timeupdate|seeked|progress|vidrift:progress|vidrift:unpaused)$/.test(ev) || /^(playing|timeupdate|seeked)$/.test(st) || typeof d.currentTime === 'number' || (typeof d.progress === 'number' && d.progress > 0) || (inner && (typeof inner.currentTime === 'number' || (typeof inner.player_progress === 'number' && inner.player_duration > 0)));
      if (playing) { if (! this._playing) this.srvBeacon('ok'); this._playing = true; clearTimeout(this._nfT); clearTimeout(this._nudgeT); this.nudge = false; if (this.dead === 'nomedia') this.dead = ''; this.srvTalks(this.srvLabel()); }
      this.cwProgress(d);
    },
    srvReport() { return this.servers.length ? ' · server ' + (this.sv + 1) + ' ' + this.srvLabel() : ''; },

    srvCanScroll: false,
    srvEdges() { var r = this.$refs && this.$refs.srvRow; this.srvCanScroll = !! (r && r.scrollWidth > r.clientWidth + 8); },
    srvScroll(dir) { var r = this.$refs && this.$refs.srvRow; if (! r) return; r.scrollBy({ left: dir * Math.max(160, r.clientWidth * 0.7), behavior: 'smooth' }); },
    srvReveal() { var me = this; setTimeout(function () { var r = me.$refs && me.$refs.srvRow, el = r && r.querySelector('.srv-pill.is-on'); me.srvEdges(); if (r && el) { var left = el.offsetLeft - (r.clientWidth - el.clientWidth) / 2; r.scrollTo({ left: Math.max(0, left), behavior: 'smooth' }); } }, 60); },

    cwTouch() {
      if (! window.ttCW || ! this.cw) return;
      var c = this.cw, s = this.srvKind === 'tv' ? (this.cs || this.ss || null) : null, e = this.srvKind === 'tv' ? (this.ce || null) : null;
      var u = c.u; if (this.srvKind === 'tv') { try { u = location.pathname + '#watch'; } catch (x) {} }
      var me = this, entry = { k: c.k, id: c.id, u: u, l: this.label || c.l, s: s, e: e };
      clearTimeout(this._cwPend); this._cwEntry = null; this._cwTok = (this._cwTok || 0) + 1;

      if (window.ttCW.all().some(function (x) { return x.k === c.k && x.id === c.id; })) { window.ttCW.touch(entry); return; }
      this._cwEntry = entry; var tok = this._cwTok = (this._cwTok || 0) + 1;
      this._cwPend = setTimeout(function () { if (me.open && me._cwTok === tok && me._cwEntry) { window.ttCW.touch(entry); me._cwEntry = null; } }, 90000);
    },
    cwProgress(d) {
      if (! window.ttCW || ! this.cw || ! d) return;
      var cur = null, dur = null, x = d.data && typeof d.data === 'object' ? d.data : d;
      if (typeof x.progress === 'number' && x.progress <= 1) { cur = x.progress; dur = 1; }
      else if (typeof x.currentTime === 'number' && x.duration > 0) { cur = x.currentTime; dur = x.duration; }
      else if (typeof x.time === 'number' && x.duration > 0) { cur = x.time; dur = x.duration; }
      else if (typeof x.watched === 'number' && x.duration > 0) { cur = x.watched; dur = x.duration; }
      else if (typeof x.player_progress === 'number' && x.player_duration > 0) { cur = x.player_progress; dur = x.player_duration; }
      if (cur === null) return;
      var p = cur / dur;
      if (this._cwEntry && p > 0) { clearTimeout(this._cwPend); window.ttCW.touch(JSON.parse(JSON.stringify(this._cwEntry))); this._cwEntry = null; }
      var now = Date.now(); if (this._cwT && now - this._cwT < 15000 && p < 0.96) return; this._cwT = now;
      window.ttCW.progress(this.cw.k, this.cw.id, p);
    }
  };
};

(function () {
  if (window.__ttDs1) return; window.__ttDs1 = true;
  try {
    var s = document.createElement('style'); s.id = 'tt-ds1';
    s.textContent = '@media (min-width:900px) and (orientation:landscape){.hero-player{max-width:calc((100vh - 150px) * 16 / 9);max-width:calc((100dvh - 150px) * 16 / 9);margin-inline:auto}}'
      + '@layer utilities{@media (pointer:coarse){.hero-bar .btn{min-height:2.25rem!important}}}'
      + 'html.tt-playing #tt-poll{display:none!important}';
    (document.head || document.documentElement).appendChild(s);
  } catch (e) {}
  var on = null;
  function tick() { var p = !! document.querySelector('.hero-screen'); if (p !== on) { on = p; document.documentElement.classList.toggle('tt-playing', p); } }
  setInterval(tick, 600); tick();
})();
