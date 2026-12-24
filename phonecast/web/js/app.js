/**
 * PhoneCast — интерфейс и склейка всего вместе.
 */

import { AudioEngine, EQ_BANDS, PRESETS } from './audio-engine.js';

const $ = (id) => document.getElementById(id);
const WS_BASE = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}`;

const STORE_KEY = 'phonecast.settings.v1';

const state = {
  engine: new AudioEngine(),
  audioWs: null,
  statsWs: null,
  wantAudio: false,
  format: null,
  wakeLock: null,

  bytesWindow: 0,
  bytesStamp: performance.now(),
  throughputKbps: 0,

  pingId: 0,
  pingSent: new Map(),
  pingMs: null,

  audioRetry: 0,
  statsRetry: 0,
  gestureArmed: false,
  sameMachine: false,
  machine: null,
};

const settings = loadSettings();

/* ===================================================================
 * Настройки
 * =================================================================== */
function loadSettings() {
  const defaults = {
    volume: 100,
    targetMs: 120,
    preset: 'flat',
    gains: PRESETS.flat.gains.slice(),
    width: 100,
    compressor: false,
    wakelock: true,
    autoconnect: true,
    seconds: true,
  };
  try {
    const raw = JSON.parse(localStorage.getItem(STORE_KEY) || '{}');
    return { ...defaults, ...raw, gains: raw.gains || defaults.gains };
  } catch (e) {
    return defaults;
  }
}

let saveTimer = null;
function saveSettings() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify(settings));
    } catch (e) {
      /* приватный режим — просто не сохраняем */
    }
  }, 250);
}

/* ===================================================================
 * Мелкие помощники
 * =================================================================== */
let toastTimer = null;
function toast(message, ms = 2600) {
  const el = $('toast');
  el.textContent = message;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, ms);
}

function setText(id, value) {
  const el = $(id);
  if (el && el.textContent !== value) el.textContent = value;
}

/** Значение с единицей измерения: число крупно, единица мелко. */
function setValue(id, value, unit) {
  const el = $(id);
  if (!el) return;
  const html = value === null || value === undefined
    ? '—'
    : `${value}<u>${unit}</u>`;
  if (el.innerHTML !== html) el.innerHTML = html;
}

function setClass(id, cls, on) {
  const el = $(id);
  if (el) el.classList.toggle(cls, on);
}

function fmtNum(value, digits = 0, suffix = '') {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return value.toFixed(digits) + suffix;
}

function fmtDuration(seconds) {
  if (!seconds && seconds !== 0) return '—';
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (d > 0) return `${d} д ${h} ч`;
  if (h > 0) return `${h} ч ${m} мин`;
  return `${m} мин`;
}

function fmtGB(mb) {
  if (mb === null || mb === undefined) return '—';
  return mb >= 1024 ? `${(mb / 1024).toFixed(1)} ГБ` : `${Math.round(mb)} МБ`;
}

function heatClass(value, warn, bad) {
  if (value === null || value === undefined) return '';
  if (value >= bad) return 'is-bad';
  if (value >= warn) return 'is-warn';
  return '';
}

function setGauge(arcId, percent, warn = 85, bad = 96) {
  const arc = $(arcId);
  if (!arc) return;
  const C = 2 * Math.PI * 52;
  const p = Math.max(0, Math.min(100, percent || 0));
  arc.style.strokeDashoffset = String(C * (1 - p / 100));
  arc.style.stroke = p >= bad
    ? 'var(--bad)'
    : p >= warn ? 'var(--warn)' : 'var(--accent)';
}

function setBar(barId, percent, warn = 85, bad = 95) {
  const bar = $(barId);
  if (!bar) return;
  const p = Math.max(0, Math.min(100, percent || 0));
  bar.style.width = `${p}%`;
  bar.style.background = p >= bad
    ? 'var(--bad)'
    : p >= warn ? 'var(--warn)' : 'var(--cool)';
}

/* ===================================================================
 * Часы
 * =================================================================== */
const WEEKDAYS = ['воскресенье', 'понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота'];
const MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
  'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];

function tickClock() {
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, '0');
  const mm = String(now.getMinutes()).padStart(2, '0');
  setText('clock-hm', `${hh}:${mm}`);

  const secEl = $('clock-sec');
  if (settings.seconds) {
    secEl.hidden = false;
    secEl.textContent = String(now.getSeconds()).padStart(2, '0');
  } else {
    secEl.hidden = true;
  }

  setText(
    'clock-date',
    `${WEEKDAYS[now.getDay()]}, ${now.getDate()} ${MONTHS[now.getMonth()]}`
  );

  // Следующий тик — ровно в начале следующей секунды, чтобы цифры
  // не «дрожали» и не отставали.
  setTimeout(tickClock, 1000 - (Date.now() % 1000) + 4);
}

/* ===================================================================
 * Эквалайзер — интерфейс
 * =================================================================== */
function buildEq() {
  const host = $('eq');
  host.innerHTML = '';

  EQ_BANDS.forEach((freq, i) => {
    const band = document.createElement('div');
    band.className = 'eq-band';

    const db = document.createElement('span');
    db.className = 'eq-db';
    db.id = `eq-db-${i}`;

    const slot = document.createElement('div');
    slot.className = 'eq-slot';

    const slider = document.createElement('input');
    slider.type = 'range';
    slider.className = 'eq-slider';
    slider.min = '-12';
    slider.max = '12';
    slider.step = '0.5';
    slider.value = String(settings.gains[i] ?? 0);
    slider.setAttribute('aria-label', `${freq} Гц`);

    slider.addEventListener('input', () => {
      const value = parseFloat(slider.value);
      settings.gains[i] = value;
      settings.preset = 'custom';
      state.engine.setBandGain(i, value);
      paintBandLabel(i, value);
      markPreset('custom');
      saveSettings();
    });

    const label = document.createElement('span');
    label.className = 'eq-freq';
    label.textContent = freq >= 1000 ? `${freq / 1000}к` : String(freq);

    const rail = document.createElement('span');
    rail.className = 'eq-rail';

    slot.append(rail, slider);
    band.append(db, slot, label);
    host.appendChild(band);
    paintBandLabel(i, settings.gains[i] ?? 0);
  });
}

function paintBandLabel(index, value) {
  const el = $(`eq-db-${index}`);
  if (!el) return;
  el.textContent = value === 0 ? '' : (value > 0 ? `+${value}` : String(value));
  el.classList.toggle('is-set', value !== 0);
}

function buildPresets() {
  const host = $('presets');
  host.innerHTML = '';
  Object.entries(PRESETS).forEach(([key, preset]) => {
    const chip = document.createElement('button');
    chip.className = 'chip';
    chip.dataset.preset = key;
    chip.textContent = preset.label;
    chip.addEventListener('click', () => applyPreset(key));
    host.appendChild(chip);
  });
  markPreset(settings.preset);
}

function applyPreset(key) {
  const preset = state.engine.applyPreset(key);
  if (!preset) return;
  settings.preset = key;
  settings.gains = preset.gains.slice();
  settings.width = Math.round(preset.width * 100);
  settings.compressor = preset.compressor;
  saveSettings();

  syncEqControls();
  markPreset(key);
  setText('preset-hint', preset.hint);
}

function markPreset(key) {
  document.querySelectorAll('#presets .chip').forEach((chip) => {
    chip.classList.toggle('is-active', chip.dataset.preset === key);
  });
  if (key === 'custom') setText('preset-hint', 'Своя настройка');
}

function syncEqControls() {
  document.querySelectorAll('.eq-slider').forEach((slider, i) => {
    slider.value = String(settings.gains[i] ?? 0);
    paintBandLabel(i, settings.gains[i] ?? 0);
  });
  $('width').value = String(settings.width);
  setText('width-value', `${(settings.width / 100).toFixed(2)}×`);
  $('compressor').checked = settings.compressor;
}

/* ===================================================================
 * Телеметрия
 * =================================================================== */
function connectStats() {
  const ws = new WebSocket(`${WS_BASE}/ws/stats`);
  state.statsWs = ws;

  ws.onopen = () => {
    state.statsRetry = 0;
    setLink('ok');
    sendPing();
  };

  ws.onmessage = (event) => {
    let msg;
    try {
      msg = JSON.parse(event.data);
    } catch (e) {
      return;
    }
    if (msg.t === 'stats') renderStats(msg);
    else if (msg.t === 'machine') renderMachine(msg.machine);
    else if (msg.t === 'pong') {
      const sent = state.pingSent.get(msg.id);
      if (sent !== undefined) {
        state.pingMs = performance.now() - sent;
        state.pingSent.delete(msg.id);
      }
    }
  };

  ws.onclose = () => {
    state.statsWs = null;
    setLink('down');
    const delay = Math.min(8000, 600 * 2 ** state.statsRetry++);
    setTimeout(connectStats, delay);
  };

  ws.onerror = () => ws.close();
}

function sendPing() {
  const ws = state.statsWs;
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  const id = ++state.pingId;
  state.pingSent.set(id, performance.now());
  // Чистим «потерянные» метки, чтобы карта не росла бесконечно.
  if (state.pingSent.size > 20) {
    for (const key of state.pingSent.keys()) {
      if (key < id - 15) state.pingSent.delete(key);
    }
  }
  ws.send(JSON.stringify({ t: 'ping', id }));
}

setInterval(sendPing, 2000);

function renderMachine(machine) {
  state.machine = machine;
  setText('gpu-name', machine.gpuName || '—');
  setText('cpu-name', machine.cpuName || '—');

  const parts = [];
  if (machine.hostname) parts.push(machine.hostname);
  if (machine.os) parts.push(machine.os);
  if (machine.cpuThreads) {
    parts.push(`${machine.cpuCores || '?'} ядер / ${machine.cpuThreads} потоков`);
  }
  if (machine.ramTotalMB) parts.push(`${fmtGB(machine.ramTotalMB)} ОЗУ`);
  setText('machine-note', parts.join(' · ') || '—');

  if (!machine.cpuTempSource) {
    const note = $('machine-note');
    note.textContent += '\nТемпература процессора недоступна: Windows отдаёт её только через LibreHardwareMonitor — запусти его, и значение появится.';
  }
}

function renderStats(data) {
  /* ---------------------------- GPU ---------------------------- */
  const gpu = data.gpu || {};
  if (gpu.available) {
    setGauge('gpu-arc', gpu.load);
    setText('gpu-load', gpu.load === null || gpu.load === undefined ? '—' : Math.round(gpu.load));

    setText('gpu-temp', fmtNum(gpu.tempC, 0, '°'));
    setClass('gpu-temp', 'is-warn', heatClass(gpu.tempC, 75, 84) === 'is-warn');
    setClass('gpu-temp', 'is-bad', heatClass(gpu.tempC, 75, 84) === 'is-bad');

    // Лимит уводим в мелкий шрифт вместе с единицей: крупно читается
    // текущее потребление, а «из скольки» остаётся рядом и влезает
    // даже в узкую плитку на телефоне, повёрнутом боком.
    setValue(
      'gpu-power',
      gpu.powerW === null || gpu.powerW === undefined ? null : Math.round(gpu.powerW),
      gpu.powerLimitW ? `/${Math.round(gpu.powerLimitW)} Вт` : ' Вт'
    );

    setValue('gpu-clock', gpu.clockMHz ? Math.round(gpu.clockMHz) : null, ' МГц');
    setText('gpu-fan', gpu.fanPercent === null || gpu.fanPercent === undefined
      ? '—' : `${Math.round(gpu.fanPercent)}%`);

    if (gpu.memTotalMB) {
      const pct = (gpu.memUsedMB / gpu.memTotalMB) * 100;
      setBar('gpu-mem-bar', pct);
      setText('gpu-mem', `${fmtGB(gpu.memUsedMB)} / ${fmtGB(gpu.memTotalMB)}`);
    }

    renderGpuVerdict(gpu);
  } else {
    setText('gpu-load', '—');
    setText('gpu-verdict', gpu.name || 'Видеокарта NVIDIA не найдена');
  }

  /* ---------------------------- CPU ---------------------------- */
  const cpu = data.cpu || {};
  if (cpu.available) {
    setGauge('cpu-arc', cpu.load);
    setText('cpu-load', Math.round(cpu.load));
    setText('cpu-temp', cpu.cpuTempC ? `${Math.round(cpu.cpuTempC)}°` : '—');
    setClass('cpu-temp', 'is-warn', heatClass(cpu.cpuTempC, 80, 92) === 'is-warn');
    setClass('cpu-temp', 'is-bad', heatClass(cpu.cpuTempC, 80, 92) === 'is-bad');
    setValue('cpu-clock', cpu.freqMHz ? (cpu.freqMHz / 1000).toFixed(2) : null, ' ГГц');
    setText('cpu-cores', cpu.cores ? String(cpu.cores.length) : '—');
    if (cpu.cores && cpu.cores.length) {
      setText('cpu-peak', `${Math.round(Math.max(...cpu.cores))}%`);
      renderCores(cpu.cores);
    }
  }

  /* -------------------------- Система -------------------------- */
  const ram = data.ram;
  if (ram) {
    setBar('ram-bar', ram.load);
    setText('ram-val', `${fmtGB(ram.usedMB)} / ${fmtGB(ram.totalMB)}`);
  }

  const net = data.net;
  setValue('net-down', net ? net.downMbps.toFixed(0) : null, ' Мб/с');
  setValue('net-up', net ? net.upMbps.toFixed(0) : null, ' Мб/с');

  const disk = data.disk;
  setValue('disk-read', disk ? disk.readMBps.toFixed(0) : null, ' МБ/с');
  setValue('disk-write', disk ? disk.writeMBps.toFixed(0) : null, ' МБ/с');

  setText('pc-uptime', `ПК: ${fmtDuration(data.uptimeSec)}`);

  /* ---------------------------- Звук --------------------------- */
  const audio = data.audio || {};
  if (audio.error) {
    setText('audio-note', `Источник: ${audio.error}`);
  } else {
    const listeners = audio.listeners === 1
      ? '1 слушатель' : `${audio.listeners || 0} слушателей`;
    setText('audio-note', `Источник: ${audio.device || '—'} · ${listeners}`);
  }
}

function renderGpuVerdict(gpu) {
  const el = $('gpu-verdict');
  const throttle = gpu.throttle || [];
  let cls = '';
  let text;

  if (throttle.length) {
    cls = throttle.includes('перегрев') || throttle.includes('тепловой лимит')
      ? 'is-bad' : 'is-warn';
    text = `Карта сбрасывает частоты: ${throttle.join(', ')}.`;
    if (cls === 'is-bad') {
      text += ' Стоит почистить от пыли или поджать кривую вентилятора.';
    } else if (gpu.load >= 85) {
      text += ' Под полной нагрузкой это штатно — карта держит свой лимит.';
    } else {
      text += ' Нагрузка невысокая, так что беспокоиться не о чем.';
    }
  } else if (gpu.tempC >= 84) {
    cls = 'is-bad';
    text = `${Math.round(gpu.tempC)}° — горячо. Проверь продув корпуса.`;
  } else if (gpu.tempC >= 75) {
    cls = 'is-warn';
    text = `${Math.round(gpu.tempC)}° — тепло, но в допуске. Под нагрузкой это штатно.`;
  } else {
    text = gpu.load > 50
      ? `Под нагрузкой, ${Math.round(gpu.tempC)}° — всё в норме.`
      : `Простаивает, ${Math.round(gpu.tempC)}° — всё в норме.`;
  }

  el.className = `verdict ${cls}`;
  el.textContent = text;
}

let coreEls = [];
function renderCores(values) {
  const host = $('cores');
  if (coreEls.length !== values.length) {
    host.innerHTML = '';
    coreEls = values.map(() => {
      const core = document.createElement('div');
      core.className = 'core';
      const fill = document.createElement('i');
      core.appendChild(fill);
      host.appendChild(core);
      return fill;
    });
  }
  values.forEach((value, i) => {
    const fill = coreEls[i];
    fill.style.height = `${Math.max(2, value)}%`;
    fill.style.background = value >= 92
      ? 'var(--bad)' : value >= 70 ? 'var(--warn)' : 'var(--accent)';
  });
}

/* ===================================================================
 * Аудио
 * =================================================================== */
async function startAudio({ silent = false } = {}) {
  state.wantAudio = true;
  paintAudioButton('connecting');

  try {
    const info = await fetch('/api/info', { cache: 'no-store' }).then((r) => r.json());

    // Страница открыта в браузере на самом компьютере: включать звук
    // здесь нельзя — он уйдёт в петлю и начнёт выть. Дашборд при этом
    // работает как обычно, поэтому просто не даём включить звук.
    if (info.server && info.server.sameMachine) {
      state.sameMachine = true;
      state.wantAudio = false;
      paintAudioButton('same-machine');
      setText(
        'audio-note',
        'Это тот же компьютер, с которого берётся звук. Если включить воспроизведение здесь, звук пойдёт по кругу и начнётся вой. Открой адрес на телефоне — там всё заработает.'
      );
      return;
    }

    const format = info.audio && info.audio.format;
    if (!format) {
      const reason = (info.audio && info.audio.error) || 'сервер не отдаёт звук';
      throw new Error(reason);
    }
    state.format = format;

    await state.engine.start({
      sampleRate: format.sampleRate,
      channels: format.channels,
      targetMs: settings.targetMs,
    });

    state.engine.setVolume(settings.volume / 100);
    state.engine.setGains(settings.gains);
    state.engine.setWidth(settings.width / 100);
    state.engine.setCompressor(settings.compressor);
    state.engine.onStatus = paintAudioStatus;

    openAudioSocket();
    await acquireWakeLock();
    setupMediaSession();
  } catch (err) {
    state.wantAudio = false;
    await state.engine.stop();

    if (err.needsGesture) {
      // Автозапуск при открытии: браузер ждёт касания. Молча встаём
      // в ожидание и стартуем от первого же касания экрана.
      paintAudioButton('needs-gesture');
      armGestureStart();
      return;
    }

    paintAudioButton('idle');
    if (!silent) toast(`Не удалось включить звук: ${err.message}`, 5000);
  }
}

/** Один раз ловим касание страницы и запускаем звук. */
function armGestureStart() {
  if (state.gestureArmed) return;
  state.gestureArmed = true;

  const fire = () => {
    document.removeEventListener('pointerdown', fire);
    state.gestureArmed = false;
    if (!state.wantAudio) startAudio();
  };
  document.addEventListener('pointerdown', fire, { once: true });
}

function openAudioSocket() {
  if (state.audioWs) {
    try { state.audioWs.close(); } catch (e) { /* уже закрыт */ }
  }

  const ws = new WebSocket(`${WS_BASE}/ws/audio`);
  ws.binaryType = 'arraybuffer';
  state.audioWs = ws;

  ws.onopen = () => {
    state.audioRetry = 0;
    state.engine.resetBuffer();
    paintAudioButton('live');
  };

  ws.onmessage = (event) => {
    if (typeof event.data === 'string') {
      let msg;
      try { msg = JSON.parse(event.data); } catch (e) { return; }

      if (msg.t === 'error') {
        toast(msg.message, 5000);
        stopAudio();
        return;
      }
      if (msg.t === 'format') {
        // Переключили устройство вывода на ПК — пересобираем тракт
        // под новую частоту, иначе поедет скорость воспроизведения.
        if (
          state.format &&
          (msg.sampleRate !== state.format.sampleRate ||
            msg.channels !== state.format.channels)
        ) {
          toast(`Устройство сменилось: ${msg.device}`);
          restartAudio();
        }
        setText('audio-note', `Источник: ${msg.device}`);
      }
      return;
    }

    state.bytesWindow += event.data.byteLength;
    state.engine.pushPcm(event.data);
  };

  ws.onclose = () => {
    state.audioWs = null;
    if (!state.wantAudio) {
      paintAudioButton('idle');
      return;
    }
    paintAudioButton('connecting');
    const delay = Math.min(5000, 400 * 2 ** state.audioRetry++);
    setTimeout(() => { if (state.wantAudio) openAudioSocket(); }, delay);
  };

  ws.onerror = () => ws.close();
}

async function stopAudio() {
  state.wantAudio = false;
  if (state.audioWs) {
    try { state.audioWs.close(); } catch (e) { /* уже закрыт */ }
    state.audioWs = null;
  }
  await state.engine.stop();
  releaseWakeLock();
  if ('mediaSession' in navigator) navigator.mediaSession.playbackState = 'paused';
  paintAudioButton('idle');
  setText('a-buffer', '—');
  setText('a-rate', '—');
  $('meter').style.width = '0%';
}

async function restartAudio() {
  await stopAudio();
  await startAudio();
}

function paintAudioButton(mode) {
  const btn = $('btn-listen');
  const pill = $('audio-pill');

  if (mode === 'live') {
    btn.classList.add('is-live');
    setText('listen-icon', '■');
    setText('listen-title', 'Выключить звук');
    setText('listen-sub', 'телефон играет то, что идёт на ПК');
    pill.textContent = 'играет';
    pill.className = 'pill is-on';
  } else if (mode === 'same-machine') {
    btn.classList.remove('is-live');
    btn.disabled = true;
    setText('listen-icon', '🖥');
    setText('listen-title', 'Звук только на телефоне');
    setText('listen-sub', 'здесь он ушёл бы по кругу — это дашборд');
    pill.textContent = 'дашборд';
    pill.className = 'pill';
  } else if (mode === 'needs-gesture') {
    btn.classList.remove('is-live');
    setText('listen-icon', '▶');
    setText('listen-title', 'Коснись, чтобы включить');
    setText('listen-sub', 'браузер запускает звук только после касания');
    pill.textContent = 'ждёт касания';
    pill.className = 'pill';
  } else if (mode === 'connecting') {
    btn.classList.remove('is-live');
    setText('listen-icon', '…');
    setText('listen-title', 'Подключаюсь');
    setText('listen-sub', 'секунду');
    pill.textContent = 'подключение';
    pill.className = 'pill';
  } else {
    btn.classList.remove('is-live');
    setText('listen-icon', '▶');
    setText('listen-title', 'Включить звук');
    setText('listen-sub', 'нажми, чтобы телефон стал колонкой');
    pill.textContent = 'выключен';
    pill.className = 'pill';
  }
}

function paintAudioStatus(status) {
  setValue('a-buffer', Math.round(status.bufferMs), ' мс');
  setText('a-under', String(status.underruns));
  setClass('a-under', 'is-warn', status.underruns > 0 && status.underruns < 8);
  setClass('a-under', 'is-bad', status.underruns >= 8);
}

/* Пропускная способность и индикатор уровня — раз в 250 мс. */
setInterval(() => {
  const now = performance.now();
  const dt = (now - state.bytesStamp) / 1000;
  if (dt >= 0.24) {
    state.throughputKbps = (state.bytesWindow * 8) / dt / 1000;
    state.bytesWindow = 0;
    state.bytesStamp = now;
    if (state.engine.ready) {
      setValue('a-rate', (state.throughputKbps / 1000).toFixed(1), ' Мб/с');
    }
  }
  setValue('a-ping', state.pingMs === null ? null : Math.round(state.pingMs), ' мс');
}, 250);

function paintMeter() {
  if (state.engine.ready) {
    const level = state.engine.level();
    // Корень из амплитуды: ухо слышит громкость логарифмически,
    // поэтому линейная шкала выглядела бы почти неподвижной.
    const pct = Math.min(100, Math.sqrt(level) * 100);
    $('meter').style.width = `${pct}%`;
  }
  requestAnimationFrame(paintMeter);
}

/* ===================================================================
 * Экран и системный плеер
 * =================================================================== */
async function acquireWakeLock() {
  if (!settings.wakelock || !('wakeLock' in navigator)) return;
  try {
    state.wakeLock = await navigator.wakeLock.request('screen');
    state.wakeLock.addEventListener('release', () => { state.wakeLock = null; });
  } catch (e) {
    /* телефон отказал — не страшно */
  }
}

function releaseWakeLock() {
  if (state.wakeLock) {
    state.wakeLock.release().catch(() => {});
    state.wakeLock = null;
  }
}

document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible') {
    if (state.wantAudio) acquireWakeLock();
    // После возвращения из фона буфер мог «уехать» — пересобираем запас.
    if (state.engine.ready) state.engine.resetBuffer();
  }
});

function setupMediaSession() {
  if (!('mediaSession' in navigator)) return;
  navigator.mediaSession.metadata = new MediaMetadata({
    title: 'Звук с компьютера',
    artist: state.machine ? state.machine.hostname : 'PhoneCast',
    album: 'PhoneCast',
  });
  navigator.mediaSession.playbackState = 'playing';
  try {
    navigator.mediaSession.setActionHandler('pause', () => stopAudio());
    navigator.mediaSession.setActionHandler('stop', () => stopAudio());
    navigator.mediaSession.setActionHandler('play', () => startAudio());
  } catch (e) {
    /* часть действий может быть не поддержана */
  }
}

/* ===================================================================
 * Связь: индикатор
 * =================================================================== */
function setLink(mode) {
  const dot = $('link-dot');
  dot.className = 'dot';
  if (mode === 'ok') {
    dot.classList.add('is-live');
    setText('link-text', 'ПК на связи');
  } else if (mode === 'down') {
    dot.classList.add('is-bad');
    setText('link-text', 'нет связи с ПК');
  } else {
    dot.classList.add('is-wait');
    setText('link-text', 'подключаюсь');
  }
}

/* ===================================================================
 * Диагностика
 * =================================================================== */
setInterval(() => {
  if ($('sheet').hidden) return;
  const s = state.engine.status;
  const ctx = state.engine.ctx;
  const lines = [
    `Частота потока:   ${state.format ? state.format.sampleRate : '—'} Гц`,
    `Каналов:          ${state.format ? state.format.channels : '—'}`,
    `Буфер сейчас:     ${Math.round(s.bufferMs)} мс (цель ${Math.round(s.targetMs)})`,
    `Задержка выхода:  ${ctx ? Math.round((ctx.outputLatency || 0) * 1000) : '—'} мс`,
    `Пинг до ПК:       ${state.pingMs === null ? '—' : Math.round(state.pingMs)} мс`,
    `Поток:            ${(state.throughputKbps / 1000).toFixed(2)} Мбит/с`,
    `Провалы буфера:   ${s.underruns}`,
    `Сбросы буфера:    ${s.overflows}`,
    `Коррекций дрейфа: ${s.driftCorrections}`,
    `Проиграно:        ${fmtDuration(Math.round(s.playedSec))}`,
  ];
  $('diag').textContent = lines.join('\n');
}, 500);

/* ===================================================================
 * Привязка интерфейса
 * =================================================================== */
function bindUi() {
  $('btn-listen').addEventListener('click', () => {
    if (state.wantAudio) stopAudio();
    else startAudio();
  });

  const volume = $('volume');
  volume.value = String(settings.volume);
  setText('volume-value', `${settings.volume}%`);
  volume.addEventListener('input', () => {
    settings.volume = parseInt(volume.value, 10);
    setText('volume-value', `${settings.volume}%`);
    state.engine.setVolume(settings.volume / 100);
    saveSettings();
  });

  document.querySelectorAll('#latency-modes .chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      setTargetMs(parseInt(chip.dataset.target, 10));
    });
  });

  const width = $('width');
  width.addEventListener('input', () => {
    settings.width = parseInt(width.value, 10);
    setText('width-value', `${(settings.width / 100).toFixed(2)}×`);
    state.engine.setWidth(settings.width / 100);
    saveSettings();
  });

  $('compressor').addEventListener('change', (e) => {
    settings.compressor = e.target.checked;
    state.engine.setCompressor(settings.compressor);
    saveSettings();
  });

  $('btn-eq-reset').addEventListener('click', () => applyPreset('flat'));

  // --- шторка настроек ---
  $('btn-settings').addEventListener('click', () => { $('sheet').hidden = false; });
  document.querySelectorAll('[data-close]').forEach((el) => {
    el.addEventListener('click', () => { $('sheet').hidden = true; });
  });

  const optTarget = $('opt-target');
  optTarget.value = String(settings.targetMs);
  setText('opt-target-value', `${settings.targetMs} мс`);
  optTarget.addEventListener('input', () => {
    setTargetMs(parseInt(optTarget.value, 10), false, false);
  });

  bindSwitch('opt-wakelock', 'wakelock', (on) => {
    if (on && state.wantAudio) acquireWakeLock();
    else if (!on) releaseWakeLock();
  });
  bindSwitch('opt-autoconnect', 'autoconnect');
  bindSwitch('opt-seconds', 'seconds');

  $('btn-reset-counters').addEventListener('click', () => {
    state.engine.resetCounters();
    toast('Счётчики обнулены');
  });

  $('btn-reconnect').addEventListener('click', () => {
    if (state.wantAudio) restartAudio();
    else startAudio();
    $('sheet').hidden = true;
  });
}

function bindSwitch(id, key, onChange) {
  const el = $(id);
  el.checked = !!settings[key];
  el.addEventListener('change', () => {
    settings[key] = el.checked;
    saveSettings();
    if (onChange) onChange(el.checked);
  });
}

function setTargetMs(ms, syncSlider = true, resync = true) {
  settings.targetMs = ms;
  state.engine.setTargetMs(ms, resync);
  saveSettings();

  setText('opt-target-value', `${ms} мс`);
  if (syncSlider) $('opt-target').value = String(ms);

  document.querySelectorAll('#latency-modes .chip').forEach((chip) => {
    chip.classList.toggle('is-active', parseInt(chip.dataset.target, 10) === ms);
  });
}

/* ===================================================================
 * Старт
 * =================================================================== */
function init() {
  buildEq();
  buildPresets();
  bindUi();
  syncEqControls();
  setTargetMs(settings.targetMs, true, false);
  setLink('wait');
  tickClock();
  paintMeter();
  connectStats();

  const preset = PRESETS[settings.preset];
  if (preset) setText('preset-hint', preset.hint);

  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  }

  if (settings.autoconnect) {
    // Если сайт уже добавлен на рабочий стол или ему выдавали разрешение,
    // звук поднимется сам. Если нет — встанем в ожидание касания, без ошибок.
    startAudio({ silent: true }).catch(() => {});
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
