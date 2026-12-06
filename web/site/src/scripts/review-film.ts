// The review film on the home page (C12.6a, ADR-0050). The page ships the poster stills; this
// adds the filmed loop only where it helps: never under reduced motion (the still is the whole
// demo there), only where VP9 WebM plays, only once the figure is on screen. It plays while the
// figure is on screen and the tab is visible, and pauses otherwise. The source follows the site's
// theme and the figure's width (the compact film below 600 px, as the scene's own compact
// design). The video is decorative (aria-hidden); the figure's caption says what it shows.
// A button comes with the film and goes with it: a loop that runs longer than five seconds must
// be pausable (WCAG 2.2.2), and a reader's pause holds until they play it again (C12.7).
export const VP9 = 'video/webm; codecs="vp9"';
const REDUCED = '(prefers-reduced-motion: reduce)';
const DARK = '(prefers-color-scheme: dark)';
/** Below this width the compact film shows (the stage's compact design switches at 600). */
const COMPACT_BELOW = 600;

/** Starts the film on one figure; returns its clean-up. */
export function startReviewFilm(figure: HTMLElement, win: Window): () => void {
  const doc = win.document;
  const screen = figure.querySelector<HTMLElement>('.screen');
  const base = figure.dataset['base'] ?? '';
  if (!screen) return () => {};
  const reduced = win.matchMedia(REDUCED);
  const dark = win.matchMedia(DARK);
  let video: HTMLVideoElement | null = null;
  let control: HTMLButtonElement | null = null;
  let visible = false;
  let held = false;

  const theme = () => {
    const chosen = doc.documentElement.dataset['theme'];
    return chosen === 'night' || (chosen !== 'day' && dark.matches) ? 'night' : 'day';
  };
  const layout = () => (screen.getBoundingClientRect().width < COMPACT_BELOW ? 'compact' : 'wide');
  const playable = () => !reduced.matches && doc.createElement('video').canPlayType(VP9) !== '';

  const remove = () => {
    if (!video) return;
    video.pause();
    video.removeAttribute('src');
    video.load();
    video.remove();
    video = null;
    control?.remove();
    control = null;
    held = false;
    figure.removeAttribute('data-playing');
  };

  const label = () => (held ? 'Play the demo' : 'Pause the demo');

  const sync = () => {
    if (!playable()) return remove();
    if (!video && !visible) return;
    if (!video) {
      const v = doc.createElement('video');
      v.muted = true;
      v.defaultMuted = true;
      v.loop = true;
      v.playsInline = true;
      v.preload = 'auto';
      v.disablePictureInPicture = true;
      v.setAttribute('aria-hidden', 'true');
      v.className = 'film';
      v.addEventListener('playing', () => figure.setAttribute('data-playing', ''));
      screen.append(v);
      video = v;
      const b = doc.createElement('button');
      b.type = 'button';
      b.className = 'film-control';
      b.textContent = label();
      b.addEventListener('click', () => {
        held = !held;
        b.textContent = label();
        sync();
      });
      screen.append(b);
      control = b;
    }
    const src = `${base}review-${theme()}-${layout()}.webm`;
    if (video.getAttribute('src') !== src) {
      figure.removeAttribute('data-playing');
      video.setAttribute('src', src);
    }
    if (visible && !doc.hidden && !held) void video.play().catch(() => {});
    else video.pause();
  };

  const seen = new IntersectionObserver((entries) => {
    visible = entries.some((e) => e.isIntersecting);
    sync();
  });
  seen.observe(figure);
  const resized = new ResizeObserver(sync);
  resized.observe(screen);
  const themed = new MutationObserver(sync);
  themed.observe(doc.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  reduced.addEventListener('change', sync);
  dark.addEventListener('change', sync);
  doc.addEventListener('visibilitychange', sync);
  win.addEventListener('resize', sync);

  return () => {
    seen.disconnect();
    resized.disconnect();
    themed.disconnect();
    reduced.removeEventListener('change', sync);
    dark.removeEventListener('change', sync);
    doc.removeEventListener('visibilitychange', sync);
    win.removeEventListener('resize', sync);
    remove();
  };
}
