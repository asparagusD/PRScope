// The review film on the home page (C12.6a, ADR-0050): under reduced motion only the still is
// in the page; with motion the video arrives when the figure is on screen, plays only while it is
// and the tab is visible, follows the theme and the width, and never replaces a still the
// browser cannot play over.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { REDUCED, setMedia } from '../../../tests/support/browser';
import { startReviewFilm, VP9 } from './review-film';

let seen: (visible: boolean) => void;
let play: ReturnType<typeof vi.fn>;
let pause: ReturnType<typeof vi.fn>;
let playable = 'probably';
let width = 720;

function figure(): HTMLElement {
  document.body.innerHTML = `<figure data-review-film data-base="/PRScope/demos/">
    <div class="screen"><img class="still" alt="" /></div><figcaption>Demo</figcaption></figure>`;
  return document.querySelector('figure') as HTMLElement;
}

beforeEach(() => {
  playable = 'probably';
  width = 720;
  play = vi.fn(() => Promise.resolve());
  pause = vi.fn();
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(
    play as unknown as () => Promise<void>,
  );
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(pause as unknown as () => void);
  vi.spyOn(HTMLMediaElement.prototype, 'load').mockImplementation(() => {});
  vi.spyOn(HTMLMediaElement.prototype, 'canPlayType').mockImplementation((type) =>
    type === VP9 ? (playable as CanPlayTypeResult) : '',
  );
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(
    () => ({ width, height: 420, top: 0, left: 0, right: width, bottom: 420 }) as DOMRect,
  );
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      constructor(cb: IntersectionObserverCallback) {
        seen = (visible) =>
          cb([{ isIntersecting: visible } as IntersectionObserverEntry], this as never);
      }
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
    },
  );
  setMedia(REDUCED, false);
  delete document.documentElement.dataset['theme'];
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  setMedia(REDUCED, false);
  Object.defineProperty(document, 'hidden', { configurable: true, value: false });
  document.body.innerHTML = '';
});

const video = () => document.querySelector('video');

describe('the review film', () => {
  it('is only its still under reduced motion, even on screen', () => {
    setMedia(REDUCED, true);
    const f = figure();
    startReviewFilm(f, window);
    seen(true);
    expect(video()).toBeNull();
    expect(f.querySelector('img.still')).not.toBeNull();
  });

  it('arrives on screen, muted and hidden from assistive technology, and plays', () => {
    const f = figure();
    startReviewFilm(f, window);
    expect(video()).toBeNull();
    seen(true);
    const v = video();
    expect(v?.getAttribute('src')).toBe('/PRScope/demos/review-day-wide.webm');
    expect(v?.muted).toBe(true);
    expect(v?.loop).toBe(true);
    expect(v?.getAttribute('aria-hidden')).toBe('true');
    expect(play).toHaveBeenCalled();
    // The still stays until the video really plays.
    expect(f.hasAttribute('data-playing')).toBe(false);
    v?.dispatchEvent(new Event('playing'));
    expect(f.hasAttribute('data-playing')).toBe(true);
  });

  it('stops off screen and while the tab is hidden', () => {
    startReviewFilm(figure(), window);
    seen(true);
    pause.mockClear();
    seen(false);
    expect(pause).toHaveBeenCalled();
    play.mockClear();
    seen(true);
    expect(play).toHaveBeenCalled();
    pause.mockClear();
    play.mockClear();
    Object.defineProperty(document, 'hidden', { configurable: true, value: true });
    document.dispatchEvent(new Event('visibilitychange'));
    expect(pause).toHaveBeenCalled();
    expect(play).not.toHaveBeenCalled();
    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
    document.dispatchEvent(new Event('visibilitychange'));
    expect(play).toHaveBeenCalled();
  });

  it('follows the theme and the width', async () => {
    startReviewFilm(figure(), window);
    seen(true);
    document.documentElement.dataset['theme'] = 'night';
    await new Promise((r) => setTimeout(r, 0));
    expect(video()?.getAttribute('src')).toBe('/PRScope/demos/review-night-wide.webm');
    width = 358;
    window.dispatchEvent(new Event('resize'));
    expect(video()?.getAttribute('src')).toBe('/PRScope/demos/review-night-compact.webm');
  });

  it('leaves the still alone where VP9 WebM cannot play', () => {
    playable = '';
    startReviewFilm(figure(), window);
    seen(true);
    expect(video()).toBeNull();
  });

  it('goes back to the still when reduced motion turns on, and cleans up', () => {
    const f = figure();
    const stop = startReviewFilm(f, window);
    seen(true);
    expect(video()).not.toBeNull();
    setMedia(REDUCED, true);
    expect(video()).toBeNull();
    setMedia(REDUCED, false);
    seen(true);
    expect(video()).not.toBeNull();
    stop();
    expect(video()).toBeNull();
    expect(f.hasAttribute('data-playing')).toBe(false);
  });

  it('has a pause button with the film, which stays paused back on screen (C12.7, WCAG 2.2.2)', () => {
    const f = figure();
    const stop = startReviewFilm(f, window);
    expect(f.querySelector('button')).toBeNull();
    seen(true);
    const button = f.querySelector('button');
    expect(button?.getAttribute('type')).toBe('button');
    expect(button?.textContent).toBe('Pause the demo');
    pause.mockClear();
    button?.click();
    expect(pause).toHaveBeenCalled();
    expect(button?.textContent).toBe('Play the demo');
    play.mockClear();
    seen(false);
    seen(true);
    expect(play).not.toHaveBeenCalled();
    button?.click();
    expect(play).toHaveBeenCalled();
    expect(button?.textContent).toBe('Pause the demo');
    // The button goes with the film.
    setMedia(REDUCED, true);
    expect(f.querySelector('button')).toBeNull();
    stop();
  });
});
