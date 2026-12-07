// A Web Animation that moves nothing, for the motion tests in jsdom: it records its target,
// keyframes, timing and playback rate, and finishes only when a test tells it to. The real
// engine is checked in Chrome by `dev.py shots`.
import { vi } from 'vitest';

export class Recorded {
  static all: Recorded[] = [];
  currentTime: number | null = 0;
  rate = 1;
  cancelled = false;
  /** Asked to play at least once. */
  played = false;
  readonly finished: Promise<Recorded>;
  #done!: (a: Recorded) => void;
  #fail!: (e: Error) => void;
  constructor(
    readonly target: Element,
    readonly keyframes: Keyframe[],
    readonly timing: KeyframeAnimationOptions,
  ) {
    this.finished = new Promise((ok, fail) => {
      this.#done = ok;
      this.#fail = fail;
    });
    this.finished.catch(() => {});
    Recorded.all.push(this);
  }
  get start(): number {
    return Number(this.timing.delay ?? 0);
  }
  get end(): number {
    return this.start + Number(this.timing.duration ?? 0);
  }
  /** Every keyframe property the animation writes. */
  get writes(): string[] {
    return [...new Set(this.keyframes.flatMap((k) => Object.keys(k)))];
  }
  pause() {}
  play() {
    this.played = true;
  }
  updatePlaybackRate(rate: number) {
    this.rate = rate;
  }
  finish() {
    this.#done(this);
  }
  cancel() {
    this.cancelled = true;
    this.#fail(new Error('cancelled'));
  }
  /** The animations still on the page. */
  static live(): Recorded[] {
    return Recorded.all.filter((a) => !a.cancelled);
  }
}

/** Replaces Element.animate with Recorded; returns the restore function. */
export function recordAnimations(): () => void {
  Recorded.all = [];
  const spy = vi.spyOn(Element.prototype, 'animate').mockImplementation(function (
    this: Element,
    frames,
    options,
  ) {
    return new Recorded(
      this,
      frames as Keyframe[],
      (options ?? {}) as KeyframeAnimationOptions,
    ) as unknown as Animation;
  });
  return () => spy.mockRestore();
}
