/* Новогоднее оформление: поздравление по дате, снег, выключатель. */
(function () {
  "use strict";
  var root = document.documentElement;
  var $$ = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };
  /* праздники прошли: класс ny не ставится (см. скрипт в <head>), убираем лишнее */
  if (!root.classList.contains("ny")) {
    $$(".ny-bar,.swag,.snow,.stage__night,.ny-hello,.wish").forEach(function (el) { el.remove(); });
    return;
  }
  var KEY = "rk-ny-off";

  /* До полуночи по Ташкенту — «с наступающим», после — «с Новым годом» */
  var midnight = Date.UTC(2026, 11, 31, 19, 0, 0);
  var left = midnight - Date.now();
  var hello = function (el, ru, uz) {
    el.setAttribute("data-ru", ru);
    el.setAttribute("data-uz", uz);
    el.innerHTML = root.getAttribute("data-lang") === "uz" ? uz : ru;
  };
  if (left > 0) {
    var set = $$("[data-ny-hello]").map(function (el) { return [el, el.getAttribute("data-ru"), el.getAttribute("data-uz")]; });
    set.forEach(function (x) { hello(x[0], "С наступающим 2027 годом", "Kirib kelayotgan 2027-yil muborak"); });
    if (left < 864e5) setTimeout(function () { set.forEach(function (x) { hello(x[0], x[1], x[2]); }); }, left);
  }

  /* Снег. Рисуется, только пока его видно */
  var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var scenes = calm ? [] : $$(".snow").map(function (cv) {
    var c = cv.getContext("2d"), w = 0, h = 0, flakes = [], raf = 0, last = 0, seen = false;
    var size = function () {
      var r = cv.getBoundingClientRect(), k = Math.min(window.devicePixelRatio || 1, 2);
      if (!r.width) return;
      w = r.width; h = r.height;
      cv.width = w * k; cv.height = h * k;
      c.setTransform(k, 0, 0, k, 0, 0);
      var n = Math.min(Math.round(w * h / 9000), 90);
      flakes = [];
      for (var i = 0; i < n; i++) {
        var z = Math.pow(Math.random(), 1.8);
        flakes.push({ x: Math.random() * w, y: Math.random() * h, r: .8 + z * 2.4, v: 14 + z * 30, a: .25 + z * .4, p: Math.random() * 6.3, s: 6 + Math.random() * 12 });
      }
    };
    var draw = function (t) {
      var dt = Math.min((t - last) / 1000, .05);
      last = t;
      c.clearRect(0, 0, w, h);
      c.fillStyle = "#fff";
      flakes.forEach(function (f) {
        f.y += f.v * dt;
        f.p += dt * .7;
        if (f.y > h + 4) { f.y = -4; f.x = Math.random() * w; }
        c.globalAlpha = f.a;
        c.beginPath();
        c.arc(f.x + Math.sin(f.p) * f.s, f.y, f.r, 0, 6.3);
        c.fill();
      });
      raf = requestAnimationFrame(draw);
    };
    var api = {
      sync: function () {
        var on = seen && !root.classList.contains("ny-off");
        if (on && !raf) { last = performance.now(); raf = requestAnimationFrame(draw); }
        if (!on && raf) { cancelAnimationFrame(raf); raf = 0; }
      }
    };
    size();
    if (window.ResizeObserver) new ResizeObserver(size).observe(cv);
    new IntersectionObserver(function (e) { seen = e[e.length - 1].isIntersecting; api.sync(); }).observe(cv);
    return api;
  });

  /* Выключатель. Выбор запоминается */
  var btn = document.getElementById("ny-switch");
  var apply = function (off) {
    root.classList.toggle("ny-off", off);
    btn.setAttribute("aria-label", off ? "Включить огни и снег" : "Выключить огни и снег");
    /* на телефоне остаётся одно слово */
    var ru = (off ? "Включить" : "Выключить") + "<span> огни и снег</span>", uz = "<span>Chiroq va qorni </span>" + (off ? "yoqish" : "oʻchirish");
    hello(btn, ru, uz);
    scenes.forEach(function (s) { s.sync(); });
  };
  var off = false;
  try { off = localStorage.getItem(KEY) === "1"; } catch (e) {}
  apply(off);
  btn.addEventListener("click", function () {
    off = !off;
    try { localStorage.setItem(KEY, off ? "1" : "0"); } catch (e) {}
    apply(off);
  });
})();
