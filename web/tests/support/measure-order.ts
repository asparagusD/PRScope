// Whether an engine measures every stroke before it writes any (C12.7): a read after a write
// forces a style and layout flush, once per leg. Three legs, each logging its length read and
// its dash write in order.
import { place, type Engine, type Step } from '$web/motion/sequencer';

const SVG = 'http://www.w3.org/2000/svg';

export function measureOrder(engine: Engine, host: Element): string[] {
  const log: string[] = [];
  const svg = host.appendChild(document.createElementNS(SVG, 'svg'));
  const legs = [0, 1, 2].map((i) => {
    const leg = svg.appendChild(document.createElementNS(SVG, 'path'));
    Object.assign(leg, {
      getTotalLength: () => {
        log.push(`read ${i}`);
        return 40;
      },
    });
    let dash = '';
    Object.defineProperty(leg.style, 'strokeDasharray', {
      configurable: true,
      get: () => dash,
      set: (value: string) => {
        log.push(`write ${i}`);
        dash = value;
      },
    });
    return leg;
  });
  const steps: Step[] = [
    {
      targets: legs,
      from: { draw: 0 },
      to: { draw: 1 },
      duration: 'course-leg',
      easing: 'out',
      stagger: 'course-leg',
    },
  ];
  const { placed, total } = place(steps);
  engine(placed, total).kill();
  svg.remove();
  return log;
}
