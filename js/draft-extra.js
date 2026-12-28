/* Черновик: примерка цвета, расчёт матраса, галерея.
   Язык, меню и форма — в js/main.js. */
(function () {
  "use strict";
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
  var lang = function () { return document.documentElement.getAttribute("data-lang") === "uz" ? "uz" : "ru"; };

  var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* Новый цвет проходит по фото, как валик: в сторону выбранного образца */
  function swap(stage, src, left) {
    var last = $$("img", stage).pop();
    stage.dataset.want = src;
    if (last.getAttribute("src") === src) return;
    var im = new Image();
    im.alt = last.alt;
    im.onload = function () {
      if (stage.dataset.want !== src) return;
      im.className = "is-in";
      stage.dataset.dir = left ? "left" : "right";
      var old = $(".stage__edge", stage);
      if (old) old.remove();
      stage.appendChild(im);
      if (!calm) {
        var edge = document.createElement("span");
        edge.className = "stage__edge";
        stage.appendChild(edge);
        setTimeout(function () { edge.remove(); }, 920);
      }
      setTimeout(function () {
        var all = $$("img", stage), at = all.indexOf(im);
        all.forEach(function (x, i) { if (i < at) x.remove(); });
      }, 940);
    };
    im.src = src;
  }
  function press(list, cur) {
    list.forEach(function (b) { b.setAttribute("aria-pressed", b === cur ? "true" : "false"); });
  }

  /* Подставляет выбор в форму. Чужой текст клиента не трогает */
  var auto = "";
  function fill(text, opt) {
    var msg = $("#msg"), type = $("#type");
    if (msg && (!msg.value.trim() || msg.value === auto)) { msg.value = text; auto = text; }
    if (type && opt != null && type.options[opt]) type.selectedIndex = opt;
  }

  /* ---------- Примерка цвета ---------- */
  $$("[data-picker]").forEach(function (box) {
    var chips = $$(".chip", box), stage = $(".stage", box), name = $("[data-picker-name]", box);
    var pick = function (b) {
        var from = chips.indexOf($('.chip[aria-pressed="true"]', box)), to = chips.indexOf(b);
        press(chips, b);
        name.setAttribute("data-ru", b.dataset.nameRu);
        name.setAttribute("data-uz", b.dataset.nameUz);
        name.textContent = b.getAttribute("data-name-" + lang());
        swap(stage, b.dataset.src, to < from);
    };
    var touched = false;
    box.addEventListener("pointerdown", function () { touched = true; });
    box.addEventListener("click", function (e) {
      touched = true;
      var b = e.target.closest(".chip");
      if (b) pick(b);
      if (e.target.closest("[data-picker-order]")) {
        var cur = $('.chip[aria-pressed="true"]', box);
        fill((lang() === "uz" ? "Rang: " : "Цвет: ") + cur.getAttribute("data-name-" + lang()), 0);
      }
    });
    window.addEventListener("load", function () {
      chips.forEach(function (c) { new Image().src = c.dataset.src; });
      /* Один раз за визит показываем, что цвет можно менять */
      var key = "rk-demo-" + box.dataset.picker, seen = null;
      try { seen = sessionStorage.getItem(key); sessionStorage.setItem(key, "1"); } catch (e) {}
      if (seen || calm) return;
      [[1500, chips.length - 1], [3700, 1]].forEach(function (s) {
        setTimeout(function () { if (!touched && window.scrollY < 300) pick(chips[s[1]]); }, s[0]);
      });
    });
  });

  /* ---------- Расчёт матраса ---------- */
  var calc = $("#calc");
  if (calc) {
    var tabs = $$(".tabs button", calc), w = $("#mw"), l = $("#ml"), out = $("#msum");
    var cur = $('.tabs button[aria-pressed="true"]', calc);
    var raf = 0, shown = 0;
    var show = function () {
      var a = +w.value, b = +l.value, ok = a >= 60 && a <= 300 && b >= 60 && b <= 300;
      var unit = lang() === "uz" ? " soʻm" : " сум";
      var fmt = function (n) { return n.toString().replace(/\B(?=(\d{3})+$)/g, "\u00a0") + unit; };
      cancelAnimationFrame(raf);
      if (!ok) { out.textContent = lang() === "uz" ? "60–300 sm" : "от 60 до 300 см"; return; }
      var to = Math.round(a * b / 10000 * cur.dataset.price / 1000) * 1000, from = shown || to, t0 = performance.now();
      if (calm || from === to) { shown = to; out.textContent = fmt(to); return; }
      (function step(now) {
        var k = Math.min(Math.max((now - t0) / 450, 0), 1), v = from + (to - from) * (1 - Math.pow(1 - k, 3));
        shown = k < 1 ? v : to;
        out.textContent = fmt(k < 1 ? Math.round(v / 1000) * 1000 : to);
        if (k < 1) raf = requestAnimationFrame(step);
      })(t0);
    };
    calc.addEventListener("click", function (e) {
      var b = e.target.closest(".tabs button");
      if (b) { var was = tabs.indexOf(cur); cur = b; press(tabs, b); swap($(".stage", calc), b.dataset.src, tabs.indexOf(b) < was); show(); }
      if (e.target.closest("#morder")) fill(w.value + "×" + l.value + (lang() === "uz" ? " sm" : " см"), +cur.dataset.opt);
    });
    [w, l].forEach(function (i) { i.addEventListener("input", show); });
    $("#lang").addEventListener("click", function () { setTimeout(show, 0); });
    show();
    window.addEventListener("load", function () { tabs.forEach(function (x) { new Image().src = x.dataset.src; }); });
  }

  /* ---------- Разрез матраса: приближаем слой ---------- */
  var cut = $("#cut");
  if (cut) {
    var pins = $$("button", cut), list = $(".cut .steps"), rows = $$("li", list), zoom = $(".cut__zoom", cut);
    var focusLayer = function (i) {
      var on = i > -1 && !pins[i].classList.contains("on");
      pins.concat(rows).forEach(function (x) { x.classList.remove("on"); });
      pins.forEach(function (p, n) { p.setAttribute("aria-pressed", on && n === i ? "true" : "false"); });
      cut.classList.toggle("is-zoom", on);
      list.classList.toggle("is-zoom", on);
      if (on) {
        pins[i].classList.add("on");
        rows[i].classList.add("on");
        var k = 1.9, x = Math.min(Math.max(50 - pins[i].dataset.x * k, 100 - 100 * k), 0), y = Math.min(Math.max(50 - pins[i].dataset.y * k, 100 - 100 * k), 0);
        zoom.style.transformOrigin = "0 0";
        zoom.style.transform = "translate(" + x + "%," + y + "%) scale(" + k + ")";
      } else zoom.style.transform = "";
      pins.forEach(function (p) { p.style.transform = on ? "scale(.55)" : ""; });
    };
    pins.forEach(function (p, i) { p.addEventListener("click", function (e) { e.stopPropagation(); focusLayer(i); }); });
    rows.forEach(function (r, i) { r.addEventListener("click", function () { focusLayer(i); }); });
    cut.addEventListener("click", function () { focusLayer(-1); });
  }

  /* ---------- Лента работ: стрелки и перетаскивание ---------- */
  var rail = $("#rail");
  if (rail) {
    var ar = $$("[data-rail]");
    var ends = function () {
      ar[0].disabled = rail.scrollLeft < 8;
      ar[1].disabled = rail.scrollLeft > rail.scrollWidth - rail.clientWidth - 8;
    };
    ar.forEach(function (b) {
      b.addEventListener("click", function () {
        rail.scrollBy({ left: b.dataset.rail * rail.clientWidth * .6, behavior: calm ? "auto" : "smooth" });
      });
    });
    rail.addEventListener("scroll", ends, { passive: true });
    window.addEventListener("load", ends);
    ends();
    var down = null;
    rail.addEventListener("pointerdown", function (e) {
      if (e.pointerType === "mouse" && e.button === 0) down = { x: e.clientX, l: rail.scrollLeft };
    });
    window.addEventListener("pointermove", function (e) {
      if (!down) return;
      if (Math.abs(e.clientX - down.x) > 4) rail.classList.add("is-drag");
      rail.scrollLeft = down.l - (e.clientX - down.x);
    });
    ["pointerup", "pointercancel", "blur"].forEach(function (n) {
      window.addEventListener(n, function () { down = null; rail.classList.remove("is-drag"); });
    });
    rail.addEventListener("dragstart", function (e) { e.preventDefault(); });
  }

  /* ---------- Карточка → нужный пункт в форме ---------- */
  document.addEventListener("click", function (e) {
    var a = e.target.closest("a[data-type]");
    if (a && $("#type")) $("#type").selectedIndex = +a.dataset.type;
  });

  /* ---------- Портфолио: фильтр и просмотр ---------- */
  var works = $("#works");
  if (works) {
    var smooth = !calm && typeof document.startViewTransition === "function";
    /* фото вырастает из своей карточки и возвращается обратно */
    var morph = function (from, to, change) {
      if (!smooth || !from) return change();
      document.documentElement.classList.add("vt-photo");
      from.style.viewTransitionName = "photo";
      document.startViewTransition(function () {
        from.style.viewTransitionName = "";
        change();
        var el = to();
        if (el) el.style.viewTransitionName = "photo";
        return el && el.decode ? el.decode().catch(function () {}) : null;
      }).finished.finally(function () {
        var el = to();
        if (el) el.style.viewTransitionName = "";
        document.documentElement.classList.remove("vt-photo");
      });
    };
    var items = $$(".work", works), fbtn = $$("#pfilters button");
    $("#pfilters").addEventListener("click", function (e) {
      var b = e.target.closest("button[data-f]");
      if (!b) return;
      press(fbtn, b);
      var apply = function () {
        fbtn.forEach(function (x) { x.classList.toggle("is-active", x === b); });
        items.forEach(function (it) { it.classList.toggle("is-hidden", b.dataset.f !== "all" && it.dataset.cat !== b.dataset.f); });
        var top = works.getBoundingClientRect().top + window.scrollY - $("#nav").offsetHeight - $("#pfilters").offsetHeight + 1;
        if (window.scrollY > top) window.scrollTo(0, top);
      };
      if (!smooth) return apply();
      items.forEach(function (it, i) { it.style.viewTransitionName = "work-" + i; });
      document.startViewTransition(apply).finished.finally(function () {
        items.forEach(function (it) { it.style.viewTransitionName = ""; });
      });
    });

    var lb = $("#lb"), im = $("#lbimg"), cap = $("#lbcap"), idx = 0, back = null;
    var vis = function () { return items.filter(function (i) { return !i.classList.contains("is-hidden"); }); };
    var open = function (i) {
      var v = vis();
      idx = (i + v.length) % v.length;
      im.src = v[idx].dataset.full;
      im.alt = cap.textContent = $("b", v[idx]).textContent;
      if (!lb.classList.contains("is-open")) {
        back = document.activeElement;
        lb.classList.add("is-open");
        document.body.style.overflow = "hidden";
        $("#lbx").focus();
      }
    };
    var hide = function () {
      lb.classList.remove("is-open");
      document.body.style.overflow = "";
      if (back) back.focus({ preventScroll: true });
    };
    var close = function () {
      var th = $("img", vis()[idx]), b = th.getBoundingClientRect();
      if (b.bottom < 0 || b.top > window.innerHeight) return hide();
      morph(im, function () { return th; }, hide);
    };
    works.addEventListener("click", function (e) {
      var it = e.target.closest(".work");
      if (it) morph($("img", it), function () { return im; }, function () { open(vis().indexOf(it)); });
    });
    $("#lbx").addEventListener("click", close);
    $("#lbprev").addEventListener("click", function () { open(idx - 1); });
    $("#lbnext").addEventListener("click", function () { open(idx + 1); });
    lb.addEventListener("click", function (e) { if (!e.target.closest("button, img")) close(); });
    document.addEventListener("keydown", function (e) {
      if (!lb.classList.contains("is-open")) return;
      if (e.key === "Escape") close();
      else if (e.key === "ArrowLeft") open(idx - 1);
      else if (e.key === "ArrowRight") open(idx + 1);
      else if (e.key === "Tab") {
        var f = $$("button", lb), n = f.indexOf(document.activeElement) + (e.shiftKey ? -1 : 1);
        e.preventDefault();
        f[(n + f.length) % f.length].focus();
      }
    });
  }
})();
