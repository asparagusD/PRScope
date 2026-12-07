// The site's sequencer engine: one paused GSAP timeline per sequence (ADR-0013 keeps GSAP under
// web/site; ADR-0040). Same contract as the explorer's Web Animations engine
// ($web/motion/contract.ts): it moves only transform, opacity and stroke-dashoffset.
import { gsap } from 'gsap';
import { drawLengths, full, type Engine, type Frame, type Placed } from '$web/motion/sequencer';

function vars(frame: Frame, keys: Set<keyof Frame>, length: number): gsap.TweenVars {
  const f = full(frame);
  const v: gsap.TweenVars = {};
  if (keys.has('opacity')) v.opacity = f.opacity;
  if (keys.has('x') || keys.has('y') || keys.has('scale'))
    Object.assign(v, { x: f.x, y: f.y, scale: f.scale });
  if (keys.has('scaleX')) v.scaleX = f.scaleX;
  if (keys.has('draw')) v['strokeDashoffset'] = length * (1 - f.draw);
  return v;
}

/** The placed steps as one paused timeline, which a caller may play or set by progress (the home
 *  page's narrative scrubs it by scroll position, ADR-0051). */
export function timelineOf(placed: readonly Placed[], total: number): gsap.core.Timeline {
  const timeline = gsap.timeline({ paused: true });
  const started = new Set<Element>();
  const lengths = drawLengths(placed);
  for (const p of placed) {
    const keys = new Set([...Object.keys(p.from), ...Object.keys(p.to)] as (keyof Frame)[]);
    const length = lengths.get(p.target) ?? 0;
    if (keys.has('draw')) gsap.set(p.target, { strokeDasharray: `${length} ${length}` });
    // Only a target's first tween renders its start at once; later ones would overwrite it.
    const first = !started.has(p.target);
    started.add(p.target);
    timeline.fromTo(
      p.target,
      vars(p.from, keys, length),
      {
        ...vars(p.to, keys, length),
        duration: p.duration / 1000,
        ease: p.easing.fn,
        immediateRender: first,
      },
      p.start / 1000,
    );
  }
  // Pad to the total, so both engines report the same length.
  if (timeline.duration() < total / 1000) timeline.set({}, {}, total / 1000);
  return timeline;
}

export const gsapEngine: Engine = (placed, total) => {
  const timeline = timelineOf(placed, total);
  let settle: ((arrived: boolean) => void) | undefined;
  const end = (arrived: boolean) => {
    const s = settle;
    settle = undefined;
    s?.(arrived);
  };
  timeline.eventCallback('onComplete', () => end(true));
  timeline.eventCallback('onReverseComplete', () => end(true));

  return {
    run(rate) {
      end(false);
      const at = timeline.progress();
      if (total <= 0) timeline.progress(rate > 0 ? 1 : 0, true);
      if (total <= 0 || (rate > 0 ? at >= 1 : at <= 0)) return Promise.resolve(true);
      return new Promise((resolve) => {
        settle = resolve;
        timeline.timeScale(Math.abs(rate));
        if (rate > 0) timeline.play();
        else timeline.reverse();
      });
    },
    seek(where) {
      end(false);
      timeline.pause();
      timeline.progress(where === 'end' ? 1 : 0, true);
    },
    pause() {
      end(false);
      timeline.pause();
    },
    kill() {
      end(false);
      timeline.revert();
    },
  };
};
