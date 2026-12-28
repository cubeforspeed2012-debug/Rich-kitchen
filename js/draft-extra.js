/* Черновик: примерка цвета, расчёт матраса, галерея.
   Язык, меню и форма — в js/main.js. */
(function () {
  "use strict";
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
  var lang = function () { return document.documentElement.getAttribute("data-lang") === "uz" ? "uz" : "ru"; };

  /* Меняет картинку без рывка: новая ложится поверх старой */
  function swap(stage, src) {
    var last = $$("img", stage).pop();
    if (last.getAttribute("src") === src) return;
    var im = new Image();
    im.alt = last.alt;
    stage.dataset.want = src;
    im.onload = function () {
      if (stage.dataset.want !== src) return;
      im.className = "is-in";
      stage.appendChild(im);
      setTimeout(function () {
        $$("img", stage).forEach(function (x) { if (x !== im && x.nextElementSibling) x.remove(); });
      }, 420);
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
    box.addEventListener("click", function (e) {
      var b = e.target.closest(".chip");
      if (b) {
        press(chips, b);
        name.setAttribute("data-ru", b.dataset.nameRu);
        name.setAttribute("data-uz", b.dataset.nameUz);
        name.textContent = b.getAttribute("data-name-" + lang());
        swap(stage, b.dataset.src);
      }
      if (e.target.closest("[data-picker-order]")) {
        var cur = $('.chip[aria-pressed="true"]', box);
        fill((lang() === "uz" ? "Rang: " : "Цвет: ") + cur.getAttribute("data-name-" + lang()), 0);
      }
    });
    window.addEventListener("load", function () {
      chips.forEach(function (c) { new Image().src = c.dataset.src; });
    });
  });

  /* ---------- Расчёт матраса ---------- */
  var calc = $("#calc");
  if (calc) {
    var tabs = $$(".tabs button", calc), w = $("#mw"), l = $("#ml"), out = $("#msum");
    var cur = $('.tabs button[aria-pressed="true"]', calc);
    var show = function () {
      var a = +w.value, b = +l.value, ok = a >= 60 && a <= 300 && b >= 60 && b <= 300;
      var unit = lang() === "uz" ? " soʻm" : " сум";
      out.textContent = ok
        ? (Math.round(a * b / 10000 * cur.dataset.price / 1000) * 1000).toString().replace(/\B(?=(\d{3})+$)/g, "\u00a0") + unit
        : (lang() === "uz" ? "60–300 sm" : "от 60 до 300 см");
    };
    calc.addEventListener("click", function (e) {
      var b = e.target.closest(".tabs button");
      if (b) { cur = b; press(tabs, b); swap($(".stage", calc), b.dataset.src); show(); }
      if (e.target.closest("#morder")) fill(w.value + "×" + l.value + (lang() === "uz" ? " sm" : " см"), +cur.dataset.opt);
    });
    [w, l].forEach(function (i) { i.addEventListener("input", show); });
    $("#lang").addEventListener("click", function () { setTimeout(show, 0); });
    show();
    window.addEventListener("load", function () { tabs.forEach(function (x) { new Image().src = x.dataset.src; }); });
  }

  /* ---------- Карточка → нужный пункт в форме ---------- */
  document.addEventListener("click", function (e) {
    var a = e.target.closest("a[data-type]");
    if (a && $("#type")) $("#type").selectedIndex = +a.dataset.type;
  });

  /* ---------- Портфолио: фильтр и просмотр ---------- */
  var works = $("#works");
  if (works) {
    var items = $$(".work", works), fbtn = $$("#pfilters button");
    $("#pfilters").addEventListener("click", function (e) {
      var b = e.target.closest("button[data-f]");
      if (!b) return;
      press(fbtn, b);
      fbtn.forEach(function (x) { x.classList.toggle("is-active", x === b); });
      items.forEach(function (it) { it.classList.toggle("is-hidden", b.dataset.f !== "all" && it.dataset.cat !== b.dataset.f); });
      var top = works.getBoundingClientRect().top + window.scrollY - 144;
      if (window.scrollY > top) window.scrollTo(0, top);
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
    var close = function () {
      lb.classList.remove("is-open");
      document.body.style.overflow = "";
      if (back) back.focus();
    };
    works.addEventListener("click", function (e) {
      var it = e.target.closest(".work");
      if (it) open(vis().indexOf(it));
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
