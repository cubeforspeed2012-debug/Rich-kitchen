/**
 * PhoneCast — приёмник PCM в аудиопотоке реального времени.
 *
 * Работает в отдельном аудио-потоке браузера, поэтому ничто в интерфейсе
 * (перерисовка графиков, анимации, скролл) не может вызвать заикание звука.
 *
 * Внутри — кольцевой буфер. Главная задача: держать запас ровно таким,
 * какой задан (минимум задержки), и при этом никогда не упираться в дно.
 *
 * Часы ПК и часы звуковой карты телефона идут чуть по-разному — обычно
 * на десятки миллионных долей. Без компенсации буфер за несколько минут
 * либо переполнится, либо опустеет. Поэтому здесь есть коррекция дрейфа:
 * когда запас уходит от цели, мы выбрасываем или дублируем РОВНО ОДИН
 * сэмпл за блок. Один сэмпл на 48 000 — это 20 микросекунд, услышать его
 * невозможно, а накопленный дрейф он снимает полностью. Именно так это
 * делается в нормальных аудиомостах, вместо грубой подрезки буфера,
 * которая слышна как щелчок.
 */

const RING_SECONDS = 2;

class PcmPlayerProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();

    const opts = options.processorOptions || {};
    this.srcChannels = opts.channels || 2;
    this.sampleRate = opts.sampleRate || sampleRate;

    this.capacity = Math.ceil(this.sampleRate * RING_SECONDS);
    this.ring = [
      new Float32Array(this.capacity),
      new Float32Array(this.capacity),
    ];

    this.writeIndex = 0;
    this.readIndex = 0;
    this.available = 0;

    // Целевой запас буфера в кадрах. Меняется на лету из интерфейса.
    this.setTargetMs(opts.targetMs || 120);

    this.primed = false;
    this.muted = false;

    // Счётчики для панели диагностики.
    this.underruns = 0;
    this.overflows = 0;
    this.driftCorrections = 0;
    this.framesPlayed = 0;
    this.reportCountdown = 0;

    this.port.onmessage = (event) => this.onMessage(event.data);
  }

  setTargetMs(ms) {
    const clamped = Math.max(10, Math.min(1000, ms));
    this.targetMs = clamped;
    this.targetFrames = Math.round((clamped / 1000) * this.sampleRate);
    // Допуск — четверть цели, но не меньше 5 мс: в этом коридоре
    // коррекция дрейфа молчит и звук идёт сэмпл в сэмпл.
    this.toleranceFrames = Math.max(
      Math.round(0.005 * this.sampleRate),
      Math.round(this.targetFrames * 0.25)
    );
    // Потолок: дальше копить задержку бессмысленно, лучше догнать реальное время.
    this.maxFrames = Math.min(
      this.capacity - 1,
      this.targetFrames * 3 + this.toleranceFrames
    );
  }

  onMessage(msg) {
    if (msg instanceof ArrayBuffer) {
      this.push(new Int16Array(msg));
      return;
    }
    switch (msg.type) {
      case 'pcm':
        this.push(new Int16Array(msg.buffer));
        break;
      case 'target':
        this.setTargetMs(msg.value);
        // Когда человек сам переключил режим задержки, он ждёт, что звук
        // изменится сразу. Плавная коррекция дрейфа ползёт ~8 мс в секунду —
        // ждать её десять секунд было бы странно. Поэтому здесь срезаем
        // лишний запас одним движением: в этот момент короткий стык в звуке
        // воспринимается как отклик на нажатие, а не как сбой.
        if (msg.resync && this.available > this.targetFrames) {
          const jump = this.available - this.targetFrames;
          this.readIndex = (this.readIndex + jump) % this.capacity;
          this.available -= jump;
        }
        break;
      case 'mute':
        this.muted = !!msg.value;
        break;
      case 'reset':
        this.writeIndex = 0;
        this.readIndex = 0;
        this.available = 0;
        this.primed = false;
        break;
      case 'resetCounters':
        this.underruns = 0;
        this.overflows = 0;
        this.driftCorrections = 0;
        break;
      default:
        break;
    }
  }

  /** Записать входной пакет (чередующийся int16) в кольцевой буфер. */
  push(samples) {
    const ch = this.srcChannels;
    const frames = Math.floor(samples.length / ch);
    if (frames <= 0) return;

    // Если пакет не влезает — освобождаем место, сдвигая чтение вперёд.
    // Это происходит только когда соединение «захлебнулось».
    const room = this.capacity - this.available;
    if (frames > room) {
      const drop = frames - room;
      this.readIndex = (this.readIndex + drop) % this.capacity;
      this.available -= drop;
      this.overflows++;
    }

    const left = this.ring[0];
    const right = this.ring[1];
    let w = this.writeIndex;

    if (ch === 2) {
      for (let i = 0, s = 0; i < frames; i++, s += 2) {
        left[w] = samples[s] / 32768;
        right[w] = samples[s + 1] / 32768;
        w = w + 1 === this.capacity ? 0 : w + 1;
      }
    } else {
      for (let i = 0; i < frames; i++) {
        const v = samples[i * ch] / 32768;
        left[w] = v;
        right[w] = v;
        w = w + 1 === this.capacity ? 0 : w + 1;
      }
    }

    this.writeIndex = w;
    this.available += frames;
  }

  process(inputs, outputs) {
    const output = outputs[0];
    const outL = output[0];
    const outR = output.length > 1 ? output[1] : null;
    const need = outL.length;

    if (this.muted) {
      outL.fill(0);
      if (outR) outR.fill(0);
      this.report(need);
      return true;
    }

    // Старт и восстановление после провала: молчим, пока не накопим
    // целевой запас. Иначе сразу после подключения звук будет рваться.
    if (!this.primed) {
      if (this.available >= this.targetFrames) {
        this.primed = true;
      } else {
        outL.fill(0);
        if (outR) outR.fill(0);
        this.report(need);
        return true;
      }
    }

    if (this.available < need) {
      // Данные кончились — сеть не успела. Отдаём тишину и заново копим запас.
      this.underruns++;
      this.primed = false;
      outL.fill(0);
      if (outR) outR.fill(0);
      this.report(need);
      return true;
    }

    // --- коррекция дрейфа: ±1 сэмпл за блок -------------------------
    let extra = 0;
    if (this.available > this.maxFrames) {
      // Задержка уехала далеко (бывает после спящего режима) — догоняем разом.
      const jump = this.available - this.targetFrames;
      this.readIndex = (this.readIndex + jump) % this.capacity;
      this.available -= jump;
      this.overflows++;
    } else if (this.available > this.targetFrames + this.toleranceFrames) {
      extra = 1; // съесть один лишний сэмпл
      this.driftCorrections++;
    } else if (
      this.available < this.targetFrames - this.toleranceFrames &&
      this.available > need + 1
    ) {
      extra = -1; // растянуть на один сэмпл
      this.driftCorrections++;
    }

    const left = this.ring[0];
    const right = this.ring[1];
    let r = this.readIndex;

    const copy = need + (extra > 0 ? 0 : extra); // при extra=-1 копируем на один меньше
    for (let i = 0; i < copy; i++) {
      outL[i] = left[r];
      if (outR) outR[i] = right[r];
      r = r + 1 === this.capacity ? 0 : r + 1;
    }

    if (extra < 0) {
      // Дублируем последний сэмпл — пауза в 20 мкс, на слух неотличима.
      outL[need - 1] = outL[need - 2];
      if (outR) outR[need - 1] = outR[need - 2];
      this.available -= copy;
      this.readIndex = r;
    } else {
      if (extra > 0) {
        r = r + 1 === this.capacity ? 0 : r + 1;
      }
      this.available -= need + extra;
      this.readIndex = r;
    }

    this.framesPlayed += need;
    this.report(need);
    return true;
  }

  /** Раз в ~200 мс отдаём в интерфейс состояние буфера. */
  report(frames) {
    this.reportCountdown -= frames;
    if (this.reportCountdown > 0) return;
    this.reportCountdown = Math.round(this.sampleRate / 5);

    this.port.postMessage({
      type: 'status',
      bufferMs: (this.available / this.sampleRate) * 1000,
      targetMs: this.targetMs,
      primed: this.primed,
      underruns: this.underruns,
      overflows: this.overflows,
      driftCorrections: this.driftCorrections,
      playedSec: this.framesPlayed / this.sampleRate,
    });
  }
}

registerProcessor('pcm-player', PcmPlayerProcessor);
