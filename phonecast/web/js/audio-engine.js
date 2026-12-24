/**
 * PhoneCast — звуковой тракт на телефоне.
 *
 * Схема прохождения сигнала:
 *
 *   WebSocket → pcm-player (кольцевой буфер в аудиопотоке)
 *       → 10-полосный эквалайзер
 *       → стерео-расширитель (mid/side)
 *       → компрессор (ночной режим)
 *       → общая громкость → динамик
 *
 * Про «Atmos»: настоящий Dolby Atmos — лицензируемый кодек, вшить его
 * нельзя. Но то, что в плеерах называют «объёмом», на деле почти всегда
 * сводится к расширению стереобазы и подрезке середины — это здесь есть,
 * и это честно работает.
 */

export const EQ_BANDS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000];

export const PRESETS = {
  flat: {
    label: 'Ровно',
    hint: 'Ничего не трогаем — как на ПК',
    gains: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    width: 1.0,
    compressor: false,
  },
  bass: {
    label: 'Бас',
    hint: 'Низ плотнее, середина чуть назад',
    gains: [6, 5.5, 4, 2, 0, -1, -0.5, 0, 1, 1.5],
    width: 1.1,
    compressor: false,
  },
  vocal: {
    label: 'Голос',
    hint: 'Разборчивая речь — подкасты, стримы, созвоны',
    gains: [-3, -2.5, -1, 1, 3, 4, 3.5, 2, 0, -1],
    width: 0.8,
    compressor: true,
  },
  movie: {
    label: 'Кино',
    hint: 'Широкая сцена, внятные диалоги, крепкий низ',
    gains: [4, 3, 1, -0.5, 1, 2.5, 2, 1.5, 2, 2.5],
    width: 1.45,
    compressor: true,
  },
  night: {
    label: 'Ночь',
    hint: 'Громкое тише, тихое громче — не разбудит соседей',
    gains: [-4, -3, -1, 0.5, 2, 2.5, 1.5, 0.5, -1, -2],
    width: 0.9,
    compressor: true,
  },
  game: {
    label: 'Игры',
    hint: 'Шаги и щелчки слышно, бубнёж убран',
    gains: [1, 0, -2, -2.5, -1, 1.5, 4, 5, 4, 2],
    width: 1.25,
    compressor: false,
  },
};

const COMPRESSOR_ON = {
  threshold: -28,
  knee: 24,
  ratio: 6,
  attack: 0.006,
  release: 0.22,
};

const COMPRESSOR_OFF = {
  threshold: -2,
  knee: 1,
  ratio: 1.2,
  attack: 0.01,
  release: 0.15,
};

export class AudioEngine {
  constructor() {
    this.ctx = null;
    this.node = null;
    this.ready = false;

    this.filters = [];
    this.gains = EQ_BANDS.map(() => 0);
    this.width = 1.0;
    this.volume = 1.0;
    this.compressorOn = false;
    this.preamp = 1.0;

    this.status = {
      bufferMs: 0,
      targetMs: 0,
      primed: false,
      underruns: 0,
      overflows: 0,
      driftCorrections: 0,
      playedSec: 0,
    };

    this.onStatus = null;
  }

  /**
   * Поднять тракт. Вызывается только по нажатию кнопки: браузер не даёт
   * запустить звук без действия пользователя.
   *
   * Контекст создаётся на ТОЙ ЖЕ частоте, что и поток с ПК, — тогда
   * пересчёта частоты нет вообще, а значит нет ни задержки, ни искажений
   * от ресемплинга.
   */
  async start({ sampleRate, channels, targetMs }) {
    if (this.ctx) await this.stop();

    this.ctx = new (window.AudioContext || window.webkitAudioContext)({
      sampleRate,
      latencyHint: 'interactive',
    });

    await this.ctx.audioWorklet.addModule('/js/pcm-worklet.js');

    this.node = new AudioWorkletNode(this.ctx, 'pcm-player', {
      numberOfInputs: 0,
      numberOfOutputs: 1,
      outputChannelCount: [2],
      processorOptions: { channels, sampleRate, targetMs },
    });

    this.node.port.onmessage = (event) => {
      if (event.data && event.data.type === 'status') {
        this.status = event.data;
        if (this.onStatus) this.onStatus(this.status);
      }
    };

    this.buildGraph();
    this.applyGains();
    this.setWidth(this.width);
    this.setCompressor(this.compressorOn);
    this.setVolume(this.volume);

    if (this.ctx.state === 'suspended') {
      try {
        await this.ctx.resume();
      } catch (e) {
        /* политика автозапуска — разберёмся ниже */
      }
    }

    // Браузер не выпускает звук, пока пользователь не коснётся страницы.
    // Это не поломка, а штатное поведение — отличаем его от настоящей
    // ошибки отдельным признаком, чтобы не пугать человека красным тостом.
    if (this.ctx.state !== 'running') {
      const err = new Error('нужно касание экрана');
      err.needsGesture = true;
      await this.stop();
      throw err;
    }

    this.ready = true;
    return {
      sampleRate: this.ctx.sampleRate,
      baseLatencyMs: (this.ctx.baseLatency || 0) * 1000,
      outputLatencyMs: (this.ctx.outputLatency || 0) * 1000,
    };
  }

  buildGraph() {
    const ctx = this.ctx;

    // --- эквалайзер -------------------------------------------------
    this.preampNode = ctx.createGain();
    this.filters = EQ_BANDS.map((freq, i) => {
      const filter = ctx.createBiquadFilter();
      if (i === 0) {
        filter.type = 'lowshelf';
      } else if (i === EQ_BANDS.length - 1) {
        filter.type = 'highshelf';
      } else {
        filter.type = 'peaking';
        filter.Q.value = 1.2;
      }
      filter.frequency.value = freq;
      filter.gain.value = 0;
      return filter;
    });

    let tail = this.preampNode;
    for (const filter of this.filters) {
      tail.connect(filter);
      tail = filter;
    }

    // --- стерео-расширитель ----------------------------------------
    // Раскладываем на середину (то, что одинаково в обоих каналах) и
    // стороны (то, чем каналы отличаются), усиливаем стороны и собираем
    // обратно. Моносовместимость при этом не теряется.
    const splitter = ctx.createChannelSplitter(2);
    const invert = ctx.createGain();
    invert.gain.value = -1;

    const mid = ctx.createGain();
    mid.gain.value = 0.5;
    const side = ctx.createGain();
    side.gain.value = 0.5;

    tail.connect(splitter);
    splitter.connect(mid, 0);
    splitter.connect(mid, 1);
    splitter.connect(side, 0);
    splitter.connect(invert, 1);
    invert.connect(side);

    this.sideGain = ctx.createGain();
    this.sideGain.gain.value = 1;
    side.connect(this.sideGain);

    const sideInvert = ctx.createGain();
    sideInvert.gain.value = -1;
    this.sideGain.connect(sideInvert);

    const leftBus = ctx.createGain();
    const rightBus = ctx.createGain();
    mid.connect(leftBus);
    this.sideGain.connect(leftBus);
    mid.connect(rightBus);
    sideInvert.connect(rightBus);

    const merger = ctx.createChannelMerger(2);
    leftBus.connect(merger, 0, 0);
    rightBus.connect(merger, 0, 1);

    // --- компрессор и громкость ------------------------------------
    this.compressor = ctx.createDynamicsCompressor();
    this.master = ctx.createGain();

    merger.connect(this.compressor);
    this.compressor.connect(this.master);
    this.master.connect(ctx.destination);

    // --- измеритель уровня (для индикатора) -------------------------
    this.analyser = ctx.createAnalyser();
    this.analyser.fftSize = 1024;
    this.analyser.smoothingTimeConstant = 0.6;
    this.master.connect(this.analyser);
    this.levelData = new Float32Array(this.analyser.fftSize);

    this.node.connect(this.preampNode);
  }

  // ------------------------------------------------------------------
  // Управление
  // ------------------------------------------------------------------
  pushPcm(arrayBuffer) {
    if (!this.node) return;
    this.node.port.postMessage({ type: 'pcm', buffer: arrayBuffer }, [arrayBuffer]);
  }

  /** @param resync — срезать лишний запас немедленно (переключение режима). */
  setTargetMs(ms, resync = false) {
    if (this.node) {
      this.node.port.postMessage({ type: 'target', value: ms, resync });
    }
  }

  setMuted(muted) {
    if (this.node) this.node.port.postMessage({ type: 'mute', value: muted });
  }

  resetBuffer() {
    if (this.node) this.node.port.postMessage({ type: 'reset' });
  }

  resetCounters() {
    if (this.node) this.node.port.postMessage({ type: 'resetCounters' });
  }

  setBandGain(index, db) {
    this.gains[index] = db;
    if (this.filters[index]) {
      this.filters[index].gain.setTargetAtTime(db, this.ctx.currentTime, 0.02);
    }
    this.updatePreamp();
  }

  setGains(gains) {
    this.gains = gains.slice();
    this.applyGains();
  }

  applyGains() {
    if (!this.ctx) return;
    this.gains.forEach((db, i) => {
      if (this.filters[i]) {
        this.filters[i].gain.setTargetAtTime(db, this.ctx.currentTime, 0.02);
      }
    });
    this.updatePreamp();
  }

  /**
   * Автоматический предусилитель: если полосы подняты, сигнал может уйти
   * в клиппинг — это как раз те самые «артефакты». Поэтому заранее
   * убавляем вход ровно на столько, на сколько подняли самую громкую полосу.
   */
  updatePreamp() {
    if (!this.preampNode) return;
    const boost = Math.max(0, ...this.gains);
    this.preamp = Math.pow(10, -boost / 20);
    this.preampNode.gain.setTargetAtTime(this.preamp, this.ctx.currentTime, 0.05);
  }

  setWidth(width) {
    this.width = width;
    if (this.sideGain) {
      this.sideGain.gain.setTargetAtTime(width, this.ctx.currentTime, 0.05);
    }
  }

  setCompressor(on) {
    this.compressorOn = on;
    if (!this.compressor) return;
    const p = on ? COMPRESSOR_ON : COMPRESSOR_OFF;
    const t = this.ctx.currentTime;
    this.compressor.threshold.setTargetAtTime(p.threshold, t, 0.05);
    this.compressor.knee.setTargetAtTime(p.knee, t, 0.05);
    this.compressor.ratio.setTargetAtTime(p.ratio, t, 0.05);
    this.compressor.attack.setTargetAtTime(p.attack, t, 0.05);
    this.compressor.release.setTargetAtTime(p.release, t, 0.05);
  }

  setVolume(value) {
    this.volume = value;
    if (this.master) {
      this.master.gain.setTargetAtTime(value, this.ctx.currentTime, 0.03);
    }
  }

  applyPreset(name) {
    const preset = PRESETS[name];
    if (!preset) return null;
    this.setGains(preset.gains);
    this.setWidth(preset.width);
    this.setCompressor(preset.compressor);
    return preset;
  }

  /** Текущий уровень 0..1 для полоски громкости. */
  level() {
    if (!this.analyser) return 0;
    this.analyser.getFloatTimeDomainData(this.levelData);
    let peak = 0;
    for (let i = 0; i < this.levelData.length; i += 4) {
      const v = Math.abs(this.levelData[i]);
      if (v > peak) peak = v;
    }
    return Math.min(1, peak);
  }

  get outputLatencyMs() {
    if (!this.ctx) return 0;
    return ((this.ctx.outputLatency || this.ctx.baseLatency || 0) * 1000) || 0;
  }

  async stop() {
    this.ready = false;
    if (this.node) {
      try {
        this.node.port.onmessage = null;
        this.node.disconnect();
      } catch (e) {
        /* уже отключён */
      }
      this.node = null;
    }
    if (this.ctx) {
      try {
        await this.ctx.close();
      } catch (e) {
        /* уже закрыт */
      }
      this.ctx = null;
    }
    this.filters = [];
  }
}
