#!/usr/bin/env python3
"""Собирает страницы сайта.

index.html, portfolio.html, matrasy.html, reshetki.html, privacy.html
Стили — css/site.css, поведение — js/main.js (язык, меню, форма) и
js/site.js (примерка цвета, расчёт матраса, галерея).
Правьте тексты здесь, а не в самих html: они перезаписываются.

Запуск:  python3 tools/build-site.py
"""
import hashlib
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEL = "+998903198638"
TEL_T = "+998 90 319-86-38"
IG = "https://instagram.com/bobur.abdumajidov2023"
TG = "https://t.me/+998903198638"
WA = "https://wa.me/998903198638"
MAP = "https://yandex.ru/maps/org/rich_kitchen/243747041936"


def ver(p):
    return hashlib.md5((ROOT / p).read_bytes()).hexdigest()[:8]


def d(ru, uz):
    return f'data-ru="{escape(ru)}" data-uz="{escape(uz)}"'


def t(tag, ru, uz, attrs=""):
    return f'<{tag}{" " + attrs if attrs else ""} {d(ru, uz)}>{ru}</{tag}>'


ICONS = {
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "x": '<path d="M18 6 6 18M6 6l12 12"/>',
    "left": '<path d="m15 18-6-6 6-6"/>',
    "right": '<path d="m9 18 6-6-6-6"/>',
    "up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
}


def ic(n):
    return f'<svg class="i" viewBox="0 0 24 24" aria-hidden="true">{ICONS[n]}</svg>'


def img(src, alt, w, h, lazy=True, extra=""):
    return (f'<img src="assets/img/{src}" alt="{escape(alt)}" width="{w}" height="{h}"'
            f'{" loading=lazy" if lazy else " fetchpriority=high"}{" " + extra if extra else ""}>')


def tones(*c):
    return '<span class="tones" aria-hidden="true">' + "".join(f'<i style="--c:{x}"></i>' for x in c) + "</span>"


NAV = [
    ("index.html#catalog", "Мебель", "Mebel", "home"),
    ("matrasy.html", "Матрасы", "Matraslar", "mat"),
    ("reshetki.html", "Решётки и люки", "Panjara va lyuklar", "gr"),
    ("portfolio.html", "Портфолио", "Portfolio", "pf"),
    ("#contact", "Контакты", "Aloqa", "ct"),
]


SITE = "https://rich-kitchen.uz/"
SCHEMA = """<script type="application/ld+json">
{"@context":"https://schema.org","@type":"FurnitureStore","name":"Rich Kitchen",
"alternateName":["Ричкитчен","Рич Китчен","Rich Kitchen Tashkent"],
"description":"Мебель на заказ в Ташкенте: кухни, гардеробные, гостиные, прихожие, матрасы любого размера, алюминиевые вентиляционные решётки и люки.",
"logo":"https://rich-kitchen.uz/assets/logo/icon-512.png","image":"https://rich-kitchen.uz/assets/img/cover-kitchen-1200x628.jpg",
"url":"https://rich-kitchen.uz/","telephone":"+998903198638","priceRange":"$$$","foundingDate":"2006",
"address":{"@type":"PostalAddress","streetAddress":"МСГ Янгитарнов","addressLocality":"Ташкент","addressRegion":"Юнусабадский район","addressCountry":"UZ"},
"areaServed":"Uzbekistan","openingHours":"Mo-Sa 10:00-19:00",
"sameAs":["https://instagram.com/bobur.abdumajidov2023","https://yandex.ru/maps/org/rich_kitchen/243747041936"]}
</script>
"""
ANALYTICS = """<script async src="https://www.googletagmanager.com/gtag/js?id=G-3KYXX0PM4R"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-3KYXX0PM4R');</script>
<script>(function(m,e,t,r,i,k,a){m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};m[i].l=1*new Date();for(var j=0;j<document.scripts.length;j++){if(document.scripts[j].src===r){return;}}k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)})(window,document,"script","https://mc.yandex.ru/metrika/tag.js","ym");ym(111894339,"init",{clickmap:true,trackLinks:true,accurateTrackBounce:true,webvisor:true});</script>
"""
KEYWORDS = {
    "": "Rich Kitchen, Ричкитчен, рич китчен, мебель на заказ Ташкент, кухни на заказ Ташкент, гардеробные Ташкент, матрасы на заказ Ташкент, вентиляционные решётки Ташкент, алюминиевые решётки, ревизионные люки, кухни Юнусабад",
    "portfolio.html": "портфолио Rich Kitchen, наши работы, кухни Ташкент фото, гардеробные фото, проекты мебели на заказ, Ричкитчен портфолио",
    "matrasy.html": "матрасы на заказ Ташкент, ортопедический матрас, анатомический матрас, беспружинный матрас, матрас любого размера, Rich Kitchen матрасы, Ричкитчен",
    "reshetki.html": "вентиляционные решётки Ташкент, алюминиевые решётки, ревизионные люки, потолочные люки, щелевые решётки, Rich Kitchen",
}


def head(title, desc, preload, path="", og="cover-kitchen-1200x628.jpg"):
    url = SITE + path
    legal = path == "privacy.html"
    return f'''<!DOCTYPE html>
<html lang="ru" data-lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(desc)}">
{'<meta name="robots" content="noindex, follow">' if legal else f'<meta name="keywords" content="{escape(KEYWORDS[path])}">'}
<link rel="canonical" href="{url}">
<meta name="build" content="dev">
<meta name="yandex-verification" content="ffed4576ad894af2">
<meta name="theme-color" content="#26498A">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}assets/img/{og}">
<meta property="og:site_name" content="Rich Kitchen">
<meta property="og:locale" content="ru_RU">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="48x48 96x96 256x256">
<link rel="icon" type="image/png" href="/assets/logo/favicon-96.png" sizes="96x96">
<link rel="icon" type="image/png" href="/assets/logo/icon-192.png" sizes="192x192">
<link rel="apple-touch-icon" href="/assets/logo/apple-touch-icon.png">
<link rel="manifest" href="manifest.webmanifest">
<meta name="apple-mobile-web-app-title" content="Rich Kitchen">
<link rel="preload" href="assets/fonts/madefor-cyrillic.woff2" as="font" type="font/woff2" crossorigin>
{f'<link rel="preload" as="image" href="assets/img/{preload}">' if preload else ""}
<link rel="stylesheet" href="css/site.css?v={ver("css/site.css")}">
{SCHEMA if not path else ""}{ANALYTICS}</head>
<body>
<noscript><img src="https://mc.yandex.ru/watch/111894339" style="position:absolute;left:-9999px" alt=""></noscript>
'''


def header(cur):
    form = "index.html#contact" if cur == "legal" else "#contact"
    links = "".join(t("a", ru, uz, f'href="{form if h == "#contact" else h}"' + (' class="is-current" aria-current="page"' if k == cur and k != "home" else ""))
                    for h, ru, uz, k in NAV)
    cta = ("Оставить заявку", "Ariza qoldirish")
    return f'''<header class="nav" id="nav"><div class="wrap">
<a class="brand" href="index.html" aria-label="Rich Kitchen, главная"><img src="assets/logo/richkitchen-blue.png" alt="Rich Kitchen" width="741" height="507"></a>
<nav class="nav__links" aria-label="Разделы">{links}</nav>
<div class="nav__side">
<a class="nav__tel num" href="tel:{TEL}">{TEL_T}</a>
<div class="lang" id="lang"><button type="button" data-set="ru" class="active" aria-label="Русский">RU</button><button type="button" data-set="uz" aria-label="Oʻzbekcha">UZ</button></div>
{t("a", *cta, f'class="btn btn--s" href="{form}"')}
<button type="button" class="burger" id="burger" aria-label="Меню">{ic("menu")}</button>
</div></div></header>
<div class="mobile" id="mobile">
<div class="mobile__top"><img src="assets/logo/richkitchen-blue.png" alt="Rich Kitchen" width="741" height="507"><button type="button" class="mobile__close" id="mclose" aria-label="Закрыть">{ic("x")}</button></div>
<nav>{links}</nav>
<div class="mobile__foot">{t("a", *cta, f'class="btn" href="{form}"')}<a class="btn btn--line num" href="tel:{TEL}">{TEL_T}</a></div>
</div>
<main id="top">
'''


def order(title, lead, form_title, options, type_label, msg_label, msg_ph, phones=((TEL, TEL_T),)):
    opts = "".join(t("option", *o) for o in options)
    tel = "".join(f'<a class="row num" href="tel:{a}">{b}</a>' for a, b in phones)
    return f'''<section class="order sec on-blue" id="contact"><div class="wrap">
<div>
{t("h2", *title)}
{t("p", *lead, 'class="lead"')}
<ul class="info">
<li>{t("span", "Телефон", "Telefon")}<div>{tel}</div></li>
<li>{t("span", "Написать", "Yozish")}<div class="info__links"><a href="{TG}" target="_blank" rel="noopener">Telegram</a><a href="{WA}" target="_blank" rel="noopener">WhatsApp</a><a href="{IG}" target="_blank" rel="noopener">Instagram</a></div></li>
<li>{t("span", "Шоурум", "Shourum")}{t("a", "Ташкент, Юнусабадский район, МСГ Янгитарнов", "Toshkent, Yunusobod tumani, Yangitarnov MFY", f'href="{MAP}" target="_blank" rel="noopener"')}</li>
<li>{t("span", "Часы", "Ish vaqti")}{t("div", "Пн–Сб, 10:00–19:00", "Du–Sha, 10:00–19:00", 'class="num"')}</li>
</ul>
</div>
<form class="form" id="lead-form" novalidate>
<div class="form__body" id="form-body" style="margin-top:0">
<div>{t("h3", *form_title)}{t("p", "Перезвоним в течение 15 минут в рабочее время и назовём цену", "Ish vaqtida 15 daqiqa ichida qoʻngʻiroq qilib, narxini aytamiz", 'class="form__sub"')}</div>
<input class="trap" type="text" id="company" name="company" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="field--row">
<div class="field">{t("label", "Имя", "Ism", 'for="name"')}<input id="name" name="name" type="text" autocomplete="name" required></div>
<div class="field">{t("label", "Телефон", "Telefon", 'for="phone"')}<input id="phone" name="phone" type="tel" autocomplete="tel" required placeholder="+998 90 000 00 00"></div>
</div>
<div class="field">{t("label", *type_label, 'for="type"')}<select id="type" name="type">{opts}</select></div>
<div class="field">{t("label", *msg_label, 'for="msg"')}<textarea id="msg" name="msg" placeholder="{escape(msg_ph[0])}" data-ph-ru="{escape(msg_ph[0])}" data-ph-uz="{escape(msg_ph[1])}"></textarea></div>
<label class="consent" id="consent-label"><input type="checkbox" id="consent" name="consent"><span>{t("span", "Согласен на обработку персональных данных", "Shaxsiy maʼlumotlarni qayta ishlashga roziman")} {t("a", "Политика", "Siyosat", 'href="privacy.html" target="_blank" rel="noopener"')}</span></label>
<button type="submit" class="btn btn--wide">{t("span", "Отправить заявку", "Arizani yuborish")}</button>
</div>
<div class="form__ok" id="form-ok" style="padding-top:0">{t("h3", "Заявка отправлена", "Ariza yuborildi")}{t("p", "Скоро перезвоним. Если срочно, звоните сами", "Tez orada qoʻngʻiroq qilamiz. Shoshilinch boʻlsa, oʻzingiz qoʻngʻiroq qiling", 'class="form__sub"')}</div>
</form>
</div></section>
'''


def footer(extra="", form="#contact"):
    links = "".join(t("a", ru, uz, f'href="{form if h == "#contact" else h}"') for h, ru, uz, _ in NAV)
    return f'''</main>
<footer class="foot on-blue"><div class="wrap">
<img src="assets/logo/richkitchen-cream.png" alt="Rich Kitchen" width="741" height="507" loading="lazy">
<nav aria-label="Разделы внизу">{links}</nav>
<div class="foot__legal"><span>© <span id="year">2026</span> Rich Kitchen</span>{t("a", "Политика конфиденциальности", "Maxfiylik siyosati", 'href="privacy.html"')}</div>
</div></footer>
<div class="callbar">{t("a", "Позвонить", "Qoʻngʻiroq", f'class="btn btn--line" href="tel:{TEL}"')}{t("a", "Оставить заявку", "Ariza qoldirish", f'class="btn" href="{form}"')}</div>
<button type="button" class="toTop" id="toTop" aria-label="Наверх">{ic("up")}</button>
{extra}<script src="js/main.js?v={ver("js/main.js")}"></script>
<script src="js/site.js?v={ver("js/site.js")}"></script>
</body>
</html>
'''


def picker(kind, stage_cls, prefix, alt, w, h, colors, first, label, cta, note):
    chips = "".join(
        f'<button type="button" class="chip" style="--c:{c}" data-src="assets/img/v2/{prefix}-{k}.webp" '
        f'data-name-ru="{escape(ru)}" data-name-uz="{escape(uz)}" aria-label="{escape(ru)}" aria-pressed="{"true" if k == first else "false"}"></button>'
        for k, c, ru, uz in colors)
    cur = next(x for x in colors if x[0] == first)
    return f'''<div class="hero__view" data-picker="{kind}">
<div class="stage {stage_cls}">{img(f"v2/{prefix}-{first}.webp", alt, w, h, False)}</div>
<div class="tray">
<div class="tray__chips" role="group" aria-label="{escape(label[0])}">{chips}</div>
<div class="tray__name">{t("b", cur[2], cur[3], "data-picker-name")}{t("span", *note, 'class="small muted"')}</div>
<a class="link" href="#contact" data-picker-order>{t("span", *cta)}{ic("arrow")}</a>
</div></div>'''


def steps(items):
    return '<ol class="steps">' + "".join(
        f'<li><span>{i}</span><div>{t("h3", *h)}{t("p", *p)}</div></li>' for i, (h, p) in enumerate(items, 1)) + "</ol>"


# ------------------------------------------------------------------ главная
FACADES = [
    ("teseya", "#C6BBA9", "Тессея серовато-бежевый", "Tesseya kulrang-bej"),
    ("kashemir", "#DBCDB8", "Кашемир", "Kashemir"),
    ("kapuchino", "#B99B7B", "Капучино", "Kapuchino"),
    ("mokkachino", "#A98A70", "Моккочино", "Mokkachino"),
    ("glina", "#8D847A", "Глиняный серый", "Loysimon kulrang"),
    ("teseya-mokka", "#6B5142", "Тессея мокка", "Tesseya mokka"),
]

WORKS = [
    ("kitchen", "kitchen-glass-table", 1600, 900, "Кухня со стеклянным столом", "Oynali stolli oshxona", "Светлые фасады, паркет ёлочкой", "Och fasadlar, archasimon parket", ("#C5ADA1", "#907364", "#5D3F31")),
    ("wardrobe", "bedroom-wardrobe-white", 900, 1600, "Шкаф в спальню", "Yotoqxona shkafi", "Фрезерованные фасады", "Frezerlangan fasadlar", ("#BDBBB6", "#A29991", "#7C7673")),
    ("kitchen", "kitchen-corner-led", 1125, 1362, "Угловая кухня", "Burchakli oshxona", "Скрытая подсветка", "Yashirin yoritish", ("#8B8D86", "#56514A", "#3A3531")),
    ("living", "living-tv-marble", 1280, 720, "ТВ-зона с мраморной вставкой", "Marmar qoʻshimchali TV-zona", "Шпон, открытые ниши, подсветка", "Shpon, ochiq tokchalar, yoritish", ("#CAC4BC", "#937E6A", "#1D1919")),
    ("hallway", "hallway-console-mirror", 900, 1600, "Консоль с зеркалом", "Koʻzguli konsol", "Рифлёный фасад, металлические ножки", "Taram-taram fasad, metall oyoqlar", ("#AB9D7F", "#877451", "#5C4729")),
    ("kitchen", "kitchen-pendant-lights", 900, 1600, "Компактная кухня", "Ixcham oshxona", "Чёрные подвесные светильники", "Qora osma chiroqlar", ("#BCB1AF", "#978E8C", "#665853")),
    ("wardrobe", "bedroom-bed-mattress", 1600, 900, "Спальня под ключ", "Tayyor yotoqxona", "Кровать, матрас, тумбы", "Karavot, matras, tumbalar", ("#D4D2CC", "#AEAAA5", "#847C7A")),
    ("hallway", "hallway-console-round", 900, 1600, "Комплект в прихожую", "Yoʻlak uchun toʻplam", "Консоль и тумба, матовая эмаль", "Konsol va tumba, mat emal", ("#B1A898", "#97917E", "#75614B")),
    ("living", "dressing-table-shelves-a", 900, 1600, "Столик с открытыми полками", "Ochiq tokchali stolcha", "Подсветка, молдинги", "Yoritish, moldinglar", ("#DBDBDE", "#B8B8BF", "#8D8282")),
    ("commercial", "commercial-orange-sinks", 900, 1600, "Умывальная зона", "Yuvinish zonasi", "Крашеный МДФ, металлическая рама", "Boʻyalgan MDF, metall rama", ("#AEB3B3", "#9D885B", "#C8501E")),
]


def src(s):
    return "v2/kitchen-original.webp" if s == "kitchen-corner-led" else f"projects/{s}.jpg"


def shot(slug):
    _, s, w, h, ru, uz, ru2, uz2, c = next(x for x in WORKS if x[1] == slug)
    return (f'<figure class="shot">{img(f"projects/{s}.jpg", ru, w, h)}<figcaption><div>{t("b", ru, uz)}'
            f'{t("span", ru2, uz2, "class=\'small muted\'")}</div>{tones(*c)}</figcaption></figure>')


def cat(cls, src, w, h, name, desc, value):
    return (f'<a class="{cls}" href="#contact" data-type="{value}"><div class="cat__img">{img(src, name[0], w, h)}</div>'
            f'<h3>{t("span", *name)}{ic("arrow")}</h3>{t("p", *desc)}</a>')


def index():
    return (head("Rich Kitchen — мебель на заказ в Ташкенте: кухни, гардеробные, матрасы, вентиляционные решётки и люки",
                 "Rich Kitchen (Ричкитчен) — мебель на заказ в Ташкенте: кухни, гардеробные, гостиные, прихожие, матрасы любого размера и алюминиевые вентиляционные решётки и люки. 20 лет на рынке, 1000+ проектов, гарантия 5 лет.", "v2/kitchen-teseya.webp")
            + header("home") + f'''<section class="hero">
<div class="hero__text on-blue">
{t("h1", "Кухни и&nbsp;мебель по&nbsp;размерам вашего дома", "Uyingiz oʻlchamiga mos oshxona va&nbsp;mebel")}
{t("p", "Замеряем, рисуем проект в&nbsp;3D, делаем на&nbsp;своём производстве в&nbsp;Ташкенте и&nbsp;собираем у&nbsp;вас. Обычно за&nbsp;неделю, с&nbsp;гарантией 5&nbsp;лет.", "Oʻlchaymiz, 3D loyiha chizamiz, Toshkentdagi oʻz ishlab chiqarishimizda tayyorlaymiz va uyingizda yigʻamiz. Odatda bir haftada, 5&nbsp;yil kafolat bilan.", 'class="lead"')}
<div class="hero__cta">{t("a", "Оставить заявку", "Ariza qoldirish", 'class="btn btn--white" href="#contact"')}{t("a", "Наши работы", "Ishlarimiz", 'class="btn btn--line" href="#projects"')}</div>
</div>
{picker("kitchen", "", "kitchen", "Угловая кухня, которую сделали в Rich Kitchen", 1125, 1362, FACADES, "teseya",
        ("Цвет фасадов", "Fasad rangi"), ("Хочу такой цвет", "Shu rangni xohlayman"),
        ("Наша кухня в цветах Ultra Decor", "Ultra Decor ranglari"))}
</section>

<section class="sec" id="catalog"><div class="wrap">
<div class="top">{t("h2", "Что мы делаем", "Nima qilamiz")}{t("p", "Каждую вещь считаем под вашу комнату: ниши, трубы, высоту потолка", "Har bir buyumni xonangizga moslab hisoblaymiz: tokchalar, quvurlar, shift balandligi")}</div>
<div class="cat">
{cat("w", "cover-kitchen-1200x628.jpg", 1200, 628, ("Кухни", "Oshxonalar"), ("Прямые, угловые, до потолка. Со встроенной техникой и подсветкой", "Toʻgʻri, burchakli, shiftgacha. Oʻrnatilgan texnika va yoritish bilan"), "0")}
{cat("", "cat-wardrobe.jpg", 1000, 1250, ("Гардеробные и шкафы", "Garderob va shkaflar"), ("Шкафы-купе, распашные, открытые полки", "Kupe, ochiladigan shkaflar, ochiq tokchalar"), "1")}
{cat("", "projects/hallway-console-round.jpg", 900, 1600, ("Прихожие", "Yoʻlaklar"), ("Консоли, тумбы, места для обуви", "Konsollar, tumbalar, poyabzal uchun joylar"), "4")}
{cat("w", "projects/living-tv-marble.jpg", 1280, 720, ("Гостиные", "Mehmonxonalar"), ("ТВ-зоны, стеллажи, витрины со стеклом и подсветкой", "TV-zonalar, stellajlar, oynali va yoritilgan vitrinalar"), "2")}
</div></div></section>

<section class="sec sec--mist" id="projects">
<div class="wrap"><div class="top">{t("h2", "Сделано и стоит у людей дома", "Tayyor va odamlar uyida turibdi")}<div class="arrows"><a class="link" href="portfolio.html">{t("span", "Все работы", "Barcha ishlar")}{ic("arrow")}</a><button type="button" data-rail="-1" aria-label="Назад">{ic("left")}</button><button type="button" data-rail="1" aria-label="Вперёд">{ic("right")}</button></div></div></div>
<div class="rail" id="rail" tabindex="0" role="group" aria-label="Фотографии работ">{"".join(shot(s) for s in ("kitchen-glass-table", "kitchen-pendant-lights", "bedroom-wardrobe-white", "bedroom-bed-mattress", "dressing-table-shelves-a", "hallway-console-mirror"))}</div>
</section>

<section class="sec" id="about"><div class="wrap make">
<div>
{t("h2", "Всё делаем сами, без посредников", "Hammasini oʻzimiz qilamiz, vositachilarsiz")}
{t("p", "Rich Kitchen 20 лет делает мебель на заказ. Замерщик, конструктор, цех и монтажники работают в одной команде, поэтому за результат отвечаем целиком.", "Rich Kitchen 20 yildan beri buyurtma mebel qiladi. Oʻlchovchi, konstruktor, sex va oʻrnatuvchilar bitta jamoada, shuning uchun natijaga toʻliq javob beramiz.", 'class="lead"')}
<dl class="facts">
<div><dt>{t("span", "20 лет", "20 yil")}</dt>{t("dd", "на рынке", "bozorda")}</div>
<div><dt>1000+</dt>{t("dd", "проектов", "loyiha")}</div>
<div><dt>{t("span", "7 дней", "7 kun")}</dt>{t("dd", "изготовление в среднем", "oʻrtacha tayyorlash")}</div>
<div><dt>{t("span", "5 лет", "5 yil")}</dt>{t("dd", "гарантия по договору", "shartnoma boʻyicha kafolat")}</div>
</dl>
</div>
<div id="process">{steps([
        (("Замер", "Oʻlchov"), ("Приезжаем, снимаем размеры, обсуждаем задачу и бюджет. Бесплатно", "Kelamiz, oʻlchaymiz, vazifa va byudjetni gaplashamiz. Bepul")),
        (("Проект в 3D", "3D loyiha"), ("Показываем, как будет выглядеть. Вместе выбираем материалы и фурнитуру", "Qanday koʻrinishini koʻrsatamiz. Material va furniturani birga tanlaymiz")),
        (("Производство", "Ishlab chiqarish"), ("Пилим, кромим и собираем в своём цехе. Дата готовности записана в договоре", "Oʻzimizning sexda kesamiz, qirralaymiz va yigʻamiz. Tayyor boʻlish sanasi shartnomada yozilgan")),
        (("Монтаж", "Oʻrnatish"), ("Привозим и собираем под ключ", "Olib kelamiz va toʻliq oʻrnatib beramiz")),
    ])}</div>
</div></section>

<section class="sec sec--mist" id="materials"><div class="wrap mat">
<div class="mat__pic">{img("hero.jpg", "Кухня с фасадами под дерево и фартуком под камень", 1200, 1500)}</div>
<div>
{t("h2", "Из чего собираем", "Nimadan yigʻamiz")}
{t("p", "Ставим оригинальную фурнитуру и плиты известных марок. Образцы можно потрогать в шоуруме.", "Original furnitura va taniqli brend plitalarini ishlatamiz. Namunalarni shourumda ushlab koʻrish mumkin.", 'class="lead"')}
<div class="spec">{t("h3", "Плиты и фасады", "Plitalar va fasadlar")}<ul>
<li><b>EGGER{t("small", "Австрия", "Avstriya")}</b>{t("span", "ЛДСП, МДФ, столешницы и кромка. Не боятся влаги", "LDSP, MDF, ish stollari va qirra. Namlikdan qoʻrqmaydi")}</li>
<li><b>Ultra Decor</b>{t("span", "Матовые и глянцевые фасады. Подберём любой оттенок", "Mat va yaltiroq fasadlar. Istalgan tusni tanlaymiz")}</li>
<li><b>{t("span", "Дуб и орех", "Eman va yongʻoq", 'style="color:inherit"')}</b>{t("span", "Массив и шпон", "Massiv va shpon")}</li>
<li><b>{t("span", "Мрамор и кварц", "Marmar va kvars", 'style="color:inherit"')}</b>{t("span", "Столешницы и фартуки", "Ish stollari va fartuklar")}</li>
</ul></div>
<div class="spec" id="hardware">{t("h3", "Фурнитура", "Furnitura")}<ul>
<li><b>Blum{t("small", "Австрия", "Avstriya")}</b>{t("span", "Подъёмники и доводчики. Фасад закрывается плавно и без удара", "Koʻtargich va dovodchiklar. Fasad yumshoq va zarbasiz yopiladi")}</li>
<li><b>Hettich{t("small", "Германия", "Germaniya")}</b>{t("span", "Направляющие и петли на десятилетия", "Oʻn yillarga moʻljallangan yoʻnaltirgich va oshiq-moshiqlar")}</li>
<li><b>Tallsen{t("small", "Китай, Германия", "Xitoy, Germaniya")}</b>{t("span", "Петли, направляющие, системы хранения", "Oshiq-moshiq, yoʻnaltirgich, saqlash tizimlari")}</li>
</ul></div>
</div></div></section>

<section class="sec" id="mattresses" style="padding-bottom:var(--sec)"><div class="wrap">
<div class="top">{t("h2", "Ещё делаем матрасы и решётки", "Matras va panjaralar ham qilamiz")}</div>
<div class="also">
<a class="also__card" style="background:var(--mist)" href="matrasy.html">{img("mattress-ortho.jpg", "Матрас в разрезе: чехол, койра, пружины", 1320, 880)}<div class="also__body">{t("h3", "Матрасы любого размера", "Istalgan oʻlchamdagi matraslar")}{t("p", "Готовы примерно за 3 дня. Цена за м²:", "Taxminan 3 kunda tayyor. Narxi m² uchun:")}
<ul class="prices"><li>{t("span", "Ортопедический", "Ortopedik")}{t("span", "от 580 000 сум", "580 000 soʻmdan")}</li><li>{t("span", "Анатомический", "Anatomik")}{t("span", "от 700 000 сум", "700 000 soʻmdan")}</li><li>{t("span", "Без пружин", "Prujinasiz")}{t("span", "от 1 050 000 сум", "1 050 000 soʻmdan")}</li></ul>
<span class="link">{t("span", "Рассчитать матрас", "Matrasni hisoblash")}{ic("arrow")}</span></div></a>
<a class="also__card" style="background:var(--mist)" href="reshetki.html">{img("v2/grille-blue.webp", "Вентиляционная решётка в синем цвете", 1000, 750)}<div class="also__body">{t("h3", "Решётки и люки", "Panjara va lyuklar")}{t("p", "Вентиляционные решётки и люки из алюминия. По размеру проёма, в любом цвете", "Alyuminiydan ventilyatsiya panjaralari va lyuklar. Teshik oʻlchamiga mos, istalgan rangda")}
<span class="link">{t("span", "Примерить цвет", "Rangni sinab koʻrish")}{ic("arrow")}</span></div></a>
</div></div></section>
''' + order(("Расскажите, что нужно сделать", "Nima qilish kerakligini ayting"),
            ("Замер, 3D-проект и расчёт цены бесплатны. Можно приехать в шоурум и посмотреть образцы.", "Oʻlchov, 3D loyiha va narx hisobi bepul. Shourumga kelib namunalarni koʻrish mumkin."),
            ("Заявка на мебель", "Mebel uchun ariza"),
            [("Кухня", "Oshxona"), ("Гардеробная или шкаф", "Garderob yoki shkaf"), ("Гостиная", "Mehmonxona"), ("Ванная", "Hammom"), ("Прихожая", "Yoʻlak"), ("Мебель во всю квартиру", "Butun kvartira mebeli")],
            ("Что нужно", "Nima kerak"), ("Комментарий, если есть", "Izoh boʻlsa"), ("Например: кухня 3 метра, до потолка", "Masalan: 3 metrli oshxona, shiftgacha")) + footer())


# ------------------------------------------------------------------ портфолио
def portfolio():
    f = [("all", "Все", "Barchasi"), ("kitchen", "Кухни", "Oshxonalar"), ("wardrobe", "Спальни и шкафы", "Yotoqxona va shkaflar"),
         ("living", "Гостиные", "Mehmonxonalar"), ("hallway", "Прихожие", "Yoʻlaklar"), ("commercial", "Коммерческие", "Tijorat")]
    btn = "".join(t("button", ru, uz, f'type="button" data-f="{k}" aria-pressed="{"true" if k == "all" else "false"}"' + (' class="is-active"' if k == "all" else "")) for k, ru, uz in f)
    items = "".join(
        f'<button type="button" class="work" data-cat="{c}" data-full="assets/img/{src(s)}">{img(src(s), ru, w, h, i > 2, 'class="crop"' if s.startswith("commercial") else "")}'
        f'<span class="work__cap"><span>{t("b", ru, uz)}{t("span", ru2, uz2, "class=\'small muted\'")}</span>{tones(*col)}</span></button>'
        for i, (c, s, w, h, ru, uz, ru2, uz2, col) in enumerate(WORKS))
    lb = f'''<div class="lb" id="lb" role="dialog" aria-modal="true" aria-label="Просмотр фотографии">
<div class="lb__top"><button type="button" id="lbx" aria-label="Закрыть">{ic("x")}</button></div>
<div class="lb__mid"><button type="button" id="lbprev" aria-label="Предыдущее фото">{ic("left")}</button><div><img id="lbimg" alt=""></div><button type="button" id="lbnext" aria-label="Следующее фото">{ic("right")}</button></div>
<p class="lb__cap" id="lbcap"></p></div>
'''
    return (head("Портфолио · наши работы — Rich Kitchen, Ташкент", "Портфолио Rich Kitchen: реальные проекты кухонь, гардеробных, гостиных, прихожих и матрасов в Ташкенте. 20 лет опыта, 1000+ сданных проектов.", "", "portfolio.html", "projects/living-tv-marble.jpg")
            + header("pf") + f'''<section class="pagehead"><div class="wrap">{t("h1", "Работы, которые уже стоят у&nbsp;заказчиков", "Buyurtmachilarda turgan ishlarimiz")}{t("p", "Каждое фото сделано на сданном объекте, в квартире или доме заказчика. Рядом образцы его цветов.", "Har bir surat topshirilgan obyektda, buyurtmachining kvartirasi yoki uyida olingan. Yonida ranglari namunasi.", 'class="lead"')}</div></section>
<div class="filters" id="pfilters"><div class="wrap" role="group" aria-label="Тип мебели">{btn}</div></div>
<div class="wrap"><div class="works" id="works">{items}</div></div>
''' + order(("Сделаем и вам", "Sizga ham qilamiz"),
            ("Понравилась работа с фото? Напишите какая, посчитаем похожую под ваш размер.", "Suratdagi ish yoqdimi? Qaysi biri ekanini yozing, oʻlchamingizga moslab hisoblaymiz."),
            ("Заявка на мебель", "Mebel uchun ariza"),
            [("Кухня", "Oshxona"), ("Гардеробная или шкаф", "Garderob yoki shkaf"), ("Гостиная", "Mehmonxona"), ("Прихожая", "Yoʻlak"), ("Коммерческий объект", "Tijorat obyekti")],
            ("Что нужно", "Nima kerak"), ("Комментарий, если есть", "Izoh boʻlsa"), ("Например: как «Угловая кухня», 2,5 на 3 метра", "Masalan: «Burchakli oshxona» kabi, 2,5 ga 3 metr"))
            + footer(lb))


# ------------------------------------------------------------------ матрасы
MATS = [
    ("ortho", 580000, "Ортопедический", "Ortopedik", "Жёсткий. Усиленный пружинный блок и кокосовая койра ровно держат спину и долго служат", "Qattiq. Kuchaytirilgan prujina bloki va kokos koyri belni tekis tutadi va uzoq xizmat qiladi"),
    ("anatomic", 700000, "Анатомический", "Anatomik", "Каждая пружина стоит в своём чехле и работает отдельно, поэтому матрас повторяет контур тела", "Har bir prujina oʻz gʻilofida alohida ishlaydi, shuning uchun matras tana shaklini takrorlaydi"),
    ("foam", 1050000, "Без пружин", "Prujinasiz", "Плотный многослойный пенополиуретан. Не скрипит и не проваливается в середине", "Zich koʻp qatlamli penopoliuretan. Gʻijirlamaydi va oʻrtasi choʻkmaydi"),
]


def fmt(n):
    return f"{n:,}".replace(",", "\u00a0")


def mattress():
    tabs = "".join(t("button", ru, uz, f'type="button" data-k="{k}" data-price="{p}" data-src="assets/img/mattress-{k}.jpg" data-opt="{i}" aria-pressed="{"true" if k == "anatomic" else "false"}"')
                   for i, (k, p, ru, uz, *_r) in enumerate(MATS))
    kinds = "".join(
        f'<li>{img(f"mattress-{k}.jpg", ru + " матрас в разрезе", 1320, 880)}<div>{t("h3", ru, uz)}{t("p", a, b)}</div>'
        f'<div>{t("div", f"{fmt(p)} сум", f"{fmt(p)} soʻm", "class=price")}{t("span", "за м², цена договорная", "m² uchun, narx kelishiladi", "class=\'small muted\'")}<br>'
        f'<a class="btn btn--s" href="#contact" data-type="{i}">{t("span", "Заказать", "Buyurtma")}</a></div></li>'
        for i, (k, p, ru, uz, a, b) in enumerate(MATS))
    why = [
        (("Под вас", "Sizga mos"), ("Подбираем жёсткость под вес, рост и то, как вы спите", "Qattiqlikni vazn, boʻy va uxlash odatingizga qarab tanlaymiz")),
        (("Любой размер", "Istalgan oʻlcham"), ("Под нестандартную кровать или нишу", "Nostandart karavot yoki tokchaga")),
        (("Около 3 дней", "3 kun atrofida"), ("Столько занимает изготовление. Доставим в удобное время", "Tayyorlash shuncha vaqt oladi. Qulay vaqtda yetkazamiz")),
        (("Свой цех", "Oʻzimizning sex"), ("Без посредников и наценок", "Vositachilarsiz va ustamasiz")),
    ]
    whyh = "".join(f'<li>{t("h3", *h)}{t("p", *p)}</li>' for h, p in why)
    pins = [(52, 25), (68.5, 34.6), (50, 39.5), (50.5, 57)]
    return (head("Матрасы на заказ в Ташкенте — Rich Kitchen | ортопедические, анатомические, без пружины", "Матрасы на заказ любого размера от Rich Kitchen (Ричкитчен) в Ташкенте: ортопедические, анатомические и беспружинные. Собственное производство, изготовление около 3 дней, бесплатный замер.", "mattress-anatomic.jpg", "matrasy.html", "mattress-ortho.jpg")
            + header("mat") + f'''<section class="hero">
<div class="hero__text on-blue">
{t("h1", "Матрасы любого размера", "Istalgan oʻlchamdagi matraslar")}
{t("p", "Делаем сами под вашу кровать, вес и привычку спать. Готов примерно за&nbsp;3&nbsp;дня. Выберите тип, впишите размер и&nbsp;сразу увидите примерную цену.", "Karavotingiz, vazningiz va uxlash odatingizga moslab oʻzimiz qilamiz. Taxminan 3&nbsp;kunda tayyor. Turini tanlang, oʻlchamni yozing va taxminiy narxni darhol koʻring.", 'class="lead"')}
<div class="hero__cta">{t("a", "Оставить заявку", "Ariza qoldirish", 'class="btn btn--white" href="#contact"')}{t("a", "Сравнить типы", "Turlarni solishtirish", 'class="btn btn--line" href="#catalog-m"')}</div>
</div>
<div class="hero__view" id="calc">
<div class="stage stage--bed">{img("mattress-anatomic.jpg", "Матрас в разрезе", 1320, 880, False)}</div>
<div class="calc">
<div class="tabs" role="group" aria-label="Тип матраса">{tabs}</div>
<div class="calc__row">
<div class="field">{t("label", "Ширина, см", "Eni, sm", 'for="mw"')}<input id="mw" type="number" inputmode="numeric" min="60" max="300" step="1" value="160"></div>
<div class="field">{t("label", "Длина, см", "Boʻyi, sm", 'for="ml"')}<input id="ml" type="number" inputmode="numeric" min="60" max="300" step="1" value="200"></div>
<div class="calc__sum">{t("span", "Примерно", "Taxminan", 'class="small muted"')}<output id="msum" for="mw ml">{fmt(2240000)} сум</output></div>
</div>
<a class="link" href="#contact" id="morder" style="margin-top:-12px">{t("span", "Заказать этот размер", "Shu oʻlchamni buyurtma qilish")}{ic("arrow")}</a>
</div></div>
</section>

<section class="sec"><div class="wrap cut">
<div class="cut__pic" id="cut"><div class="cut__zoom">{img("mattress-ortho.jpg", "Ортопедический матрас в разрезе: чехол, комфортный слой, койра, пружины", 1320, 880)}{"".join(f'<button type="button" style="left:{x}%;top:{y}%" data-x="{x}" data-y="{y}" aria-pressed="false" aria-label="Приблизить слой {n}"><i>{n}</i></button>' for n, (x, y) in enumerate(pins, 1))}</div></div>
<div>{t("h2", "Что внутри матраса", "Matras ichida nima bor")}{steps([
        (("Стёганый чехол", "Qavilgan gʻilof"), ("Дышит, снимается и стирается", "Havo oʻtkazadi, yechiladi va yuviladi")),
        (("Комфортный слой", "Qulaylik qatlami"), ("Пена или войлок, чтобы лежать было мягко", "Yotish yumshoq boʻlishi uchun penka yoki kigiz")),
        (("Кокосовая койра", "Kokos koyri"), ("Натуральный жёсткий слой, держит спину ровно", "Tabiiy qattiq qatlam, belni tekis tutadi")),
        (("Основа", "Asos"), ("Пружинный блок. В матрасе без пружин вместо него монолитная пена", "Prujina bloki. Prujinasiz matrasda oʻrnida yaxlit penka")),
    ])}</div>
</div></section>

<section class="sec sec--mist" id="catalog-m"><div class="wrap">
<div class="top">{t("h2", "Три типа матрасов", "Matrasning uch turi")}{t("p", "Не знаете, какой нужен? Позвоните, подберём по весу и росту", "Qaysi biri kerakligini bilmaysizmi? Qoʻngʻiroq qiling, vazn va boʻyga qarab tanlaymiz")}</div>
<ul class="kinds">{kinds}</ul>
<ul class="why">{whyh}</ul>
</div></section>
''' + order(("Посчитаем точную цену по вашему размеру", "Oʻlchamingiz boʻyicha aniq narxni hisoblaymiz"),
            ("Перезвоним, уточним размер и тип. Замер бесплатный.", "Qoʻngʻiroq qilib, oʻlcham va turini aniqlaymiz. Oʻlchov bepul."),
            ("Заявка на матрас", "Matras uchun ariza"),
            [("Ортопедический", "Ortopedik"), ("Анатомический", "Anatomik"), ("Без пружин", "Prujinasiz"), ("Не знаю, нужна консультация", "Bilmayman, maslahat kerak")],
            ("Тип матраса", "Matras turi"), ("Размер и пожелания", "Oʻlcham va istaklar"), ("Например: 160×200, средняя жёсткость", "Masalan: 160×200, oʻrtacha qattiqlik")) + footer())


# ------------------------------------------------------------------ решётки
GR = [
    ("white", "#F4F3F0", "Белый", "Oq"), ("steel", "#98A6BC", "Серо-голубой", "Kulrang-koʻk"), ("blue", "#3F6BAF", "Синий", "Koʻk"),
    ("navy", "#14305F", "Тёмно-синий", "Toʻq koʻk"), ("graphite", "#33363B", "Графит", "Grafit"), ("bronze", "#7A5A40", "Бронза", "Bronza"),
]
GOODS = [
    ("single", "Однорядные", "Bir qatorli", "Один ряд ламелей, направляют воздух в одной плоскости", "Bir qator lamel, havoni bir tekislikda yoʻnaltiradi"),
    ("double", "Двухрядные", "Ikki qatorli", "Поток регулируется и по горизонтали, и по вертикали", "Oqim gorizontal va vertikal sozlanadi"),
    ("outer", "Наружные", "Tashqi", "Для фасада и вытяжки, защищают от дождя и насекомых", "Fasad va tortish uchun, yomgʻir va hasharotdan himoya"),
    ("slot", "Щелевые", "Tirqishli", "Тонкие линии, почти не видны в интерьере", "Ingichka chiziqlar, interyerda deyarli koʻrinmaydi"),
    ("ceiling-hatch", "Потолочные люки", "Shift lyuklari", "Доступ к трубам и проводке, под покраску или плитку", "Quvur va simlarga kirish, boʻyoq yoki plitka ostida"),
    ("hatch", "Люки-невидимки", "Koʻrinmas lyuklar", "Доступ к коммуникациям в стене, под покраску или плитку", "Devordagi kommunikatsiyalarga kirish, boʻyoq yoki plitka ostida"),
]


def grilles():
    goods = "".join(f'<a href="#contact" data-type="{i}">{img(f"grille-{s}.jpg", ru, 1000, 750)}{t("h3", ru, uz)}{t("p", a, b)}</a>'
                    for i, (s, ru, uz, a, b) in enumerate(GOODS))
    return (head("Вентиляционные решётки и люки на заказ — Rich Kitchen, Ташкент", "Алюминиевые вентиляционные решётки и люки от Rich Kitchen: однорядные, двухрядные, наружные, потолочные, щелевые. Любой размер и цвет.", "v2/grille-blue.webp", "reshetki.html", "grille-single.jpg")
            + header("gr") + f'''<section class="hero">
<div class="hero__text on-blue">
{t("h1", "Решётки и&nbsp;люки в&nbsp;цвет вашей стены", "Devoringiz rangidagi panjara va&nbsp;lyuklar")}
{t("p", "Делаем из алюминия по размеру проёма и красим порошковой краской в любой оттенок.", "Alyuminiydan teshik oʻlchamiga moslab yasaymiz va kukunli boʻyoq bilan istalgan tusga boʻyaymiz.", 'class="lead"')}
<div class="hero__cta">{t("a", "Оставить заявку", "Ariza qoldirish", 'class="btn btn--white" href="#contact"')}{t("a", "Все виды", "Barcha turlari", 'class="btn btn--line" href="#catalog-r"')}</div>
</div>
{picker("grille", "stage--grille", "grille", "Однорядная вентиляционная решётка", 1000, 750, GR, "blue",
        ("Цвет решётки", "Panjara rangi"), ("Хочу такой цвет", "Shu rangni xohlayman"), ("Или любой другой", "Yoki istalgan boshqasi"))}
</section>

<section class="sec" id="catalog-r"><div class="wrap">
<div class="top">{t("h2", "Шесть видов под разные места", "Turli joylar uchun olti tur")}{t("p", "Цена зависит от размера. Назовите его по телефону, посчитаем сразу", "Narx oʻlchamga bogʻliq. Telefonda ayting, darhol hisoblaymiz")}</div>
<div class="goods">{goods}</div>
</div></section>

<section class="sec sec--mist"><div class="wrap make">
<div>{t("h2", "Как делаем", "Qanday qilamiz")}{t("p", "Весь путь проходит у нас: от рулетки до покраски.", "Butun jarayon bizda: ruletkadan boʻyashgacha.", 'class="lead"')}</div>
{steps([
        (("Замер и чертёж", "Oʻlchov va chizma"), ("Снимаем размеры проёма и готовим чертёж", "Teshik oʻlchamini olib, chizma tayyorlaymiz")),
        (("Ламели и рамка", "Lamel va ramka"), ("Режем алюминий и собираем корпус", "Alyuminiyni kesib, korpusni yigʻamiz")),
        (("Покраска", "Boʻyash"), ("Порошковая краска, тон подбираем под интерьер", "Kukunli boʻyoq, tusini interyerga moslaymiz")),
    ])}
</div></section>
''' + order(("Назовите размер, посчитаем цену", "Oʻlchamni ayting, narxini hisoblaymiz"),
            ("Уточним тип, размер и цвет. Если проёмов много, приедем на замер.", "Tur, oʻlcham va rangni aniqlaymiz. Teshiklar koʻp boʻlsa, oʻlchovga kelamiz."),
            ("Заявка на решётку или люк", "Panjara yoki lyuk uchun ariza"),
            [(ru, uz) for _, ru, uz, *_r in GOODS],
            ("Что нужно", "Nima kerak"), ("Размер и цвет", "Oʻlcham va rang"), ("Например: 600×300, белая, 4 штуки", "Masalan: 600×300, oq, 4 dona"),
            ((TEL, TEL_T), ("+998983009309", "+998 98 300-93-09"), ("+998935546604", "+998 93 554-66-04"))) + footer())


def privacy():
    text = (Path(__file__).parent / "content/privacy.html").read_text(encoding="utf-8")
    return (head("Политика конфиденциальности — Rich Kitchen", "Политика конфиденциальности и обработки персональных данных сайта rich-kitchen.uz.", "", "privacy.html")
            + header("legal") + f'<article class="wrap legal sec">{text}</article>' + footer("", "index.html#contact"))


# ---------- Новогоднее оформление ----------
# Пока собирается только черновиком: draft*.html. Основные страницы не меняются.
DRAFTS = {"index.html": "draft.html", "portfolio.html": "draft-portfolio.html", "matrasy.html": "draft-matrasy.html", "reshetki.html": "draft-reshetki.html"}
HELLO = ("С Новым 2027 годом", "Yangi 2027-yil muborak")
SWAG = ('<picture class="swag" aria-hidden="true"><source media="(max-width:860px)" srcset="assets/img/ny/swag-mobile.webp" width="1200" height="485">'
        '<img src="assets/img/ny/swag.webp" alt="" width="2880" height="660" fetchpriority="high"></picture>')
SNOW = '<canvas class="snow" aria-hidden="true"></canvas>'


def wish():
    return f'''<section class="wish on-blue">{SNOW}
<img class="wish__branch" src="assets/img/ny/branch.webp" alt="Еловая ветка с шарами и образцами фасадов" width="1600" height="1200" loading="lazy">
<div class="wrap">{t("h2", "Пусть на&nbsp;кухне собираются все, кого вы&nbsp;любите", "Oshxonangizda sevganlaringiz jam boʻlsin")}
{t("p", "Спасибо, что доверяете нам свой дом. Здоровья, тепла и&nbsp;щедрого стола в&nbsp;новом году.", "Uyingizni bizga ishonganingiz uchun rahmat. Yangi yilda sogʻliq, iliqlik va toʻkin dasturxon tilaymiz.", 'class="lead"')}
{t("p", "Команда Rich Kitchen", "Rich Kitchen jamoasi", 'class="wish__sign"')}
{t("a", "Обсудить проект на 2027 год", "2027-yil loyihasini muhokama qilish", 'class="btn btn--white" href="#contact"')}</div>
</section>
'''


def newyear(html):
    def sub(a, b, need=True):
        nonlocal html
        assert a in html or not need, a
        html = html.replace(a, b, 1)

    sub('<html lang="ru"', '<html class="ny" lang="ru"')
    sub(ANALYTICS, "")
    html = re.sub(r"<noscript><img src=\"https://mc.yandex.*?</noscript>\n?", "", html)
    sub('<meta name="build"', '<meta name="robots" content="noindex">\n<meta name="build"')
    sub("</head>", f'<link rel="stylesheet" href="css/ny.css?v={ver("css/ny.css")}">\n</head>')
    bar = (f'<div class="ny-bar">{t("span", *HELLO, "data-ny-hello")}'
           '<button type="button" id="ny-switch"></button></div>\n')
    sub('<header class="nav"', bar + '<header class="nav"')
    if '<section class="hero">' in html:
        sub('<section class="hero">', '<section class="hero">' + SWAG)
        sub('<div class="hero__text on-blue">', '<div class="hero__text on-blue">' + SNOW)
    else:
        sub('<section class="pagehead">', '<section class="pagehead">' + SWAG + SNOW)
    if 'data-picker="kitchen"' in html:
        html = re.sub(r'(data-picker="kitchen">\s*<div class="stage[^>]*>)', r'\1<span class="stage__night" aria-hidden="true"></span>', html, count=1)
        assert "stage__night" in html
        sub("<h1", t("p", *HELLO, 'class="ny-hello" data-ny-hello') + "<h1")
        sub('<section class="sec" id="about">', wish() + '<section class="sec" id="about">')
    sub('<script src="js/main.js', f'<script src="js/ny.js?v={ver("js/ny.js")}"></script>\n<script src="js/main.js')
    for a, b in DRAFTS.items():
        html = re.sub(rf'href="{re.escape(a)}(?=["#])', f'href="{b}', html)
    return html


if __name__ == "__main__":
    for name, fn in (("index.html", index), ("portfolio.html", portfolio), ("matrasy.html", mattress), ("reshetki.html", grilles), ("privacy.html", privacy)):
        page = fn()
        (ROOT / name).write_text(page, encoding="utf-8")
        print(name)
        if name in DRAFTS:
            (ROOT / DRAFTS[name]).write_text(newyear(page), encoding="utf-8")
            print(DRAFTS[name])
