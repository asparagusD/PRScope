// The sequencer contract, run against a real engine: the GSAP engine under Vitest (jsdom) and the
// Web Animations engine in a browser (the lab's motion sheet). It needs the tokens stylesheet on
// the page, so every duration is the real one. Test support; nothing ships it but the lab.
import { createSequencer, type Direction, type Engine, type Step } from './sequencer';

export interface Outcome {
  name: string;
  ok: boolean;
  detail: string;
}

const SVG = 'http://www.w3.org/2000/svg';
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Three rows and one leg, as in a short course line: rows rise in turn, then the leg draws. */
function stage(host: Element): { steps: Step[]; nodes: Element[] } {
  const box = document.createElement('div');
  const rows = [0, 1, 2].map(() => box.appendChild(document.createElement('div')));
  const svg = box.appendChild(document.createElementNS(SVG, 'svg'));
  const leg = svg.appendChild(document.createElementNS(SVG, 'path'));
  leg.setAttribute('d', 'M0 0 H40');
  host.appendChild(box);
  const steps: Step[] = [
    {
      targets: rows,
      from: { opacity: 0, y: 8 },
      to: { opacity: 1, y: 0 },
      duration: 'course-detail',
      easing: 'out',
      stagger: 'score-stagger',
    },
    {
      targets: [leg],
      from: { draw: 0 },
      to: { draw: 1 },
      duration: 'course-leg',
      easing: 'in-out',
    },
  ];
  return { steps, nodes: [...rows, leg] };
}

function snapshot(nodes: Element[]): string {
  return nodes
    .map((n) => {
      const s = getComputedStyle(n);
      return `${s.opacity}|${s.transform}|${s.strokeDashoffset}`;
    })
    .join(' ; ');
}

export async function runContract(engine: Engine, host: Element): Promise<Outcome[]> {
  const out: Outcome[] = [];
  const check = (name: string, ok: boolean, detail = '') => out.push({ name, ok, detail });
  const make = (reduced = false) => {
    const { steps, nodes } = stage(host);
    const done: Direction[] = [];
    const seq = createSequencer(steps, {
      engine,
      reduced: () => reduced,
      oncomplete: (d) => done.push(d),
    });
    return { seq, nodes, done };
  };

  const a = make();
  const arrived = await a.seq.play();
  await wait(0);
  const end = snapshot(a.nodes);
  check('finishing completes once', arrived && a.done.join() === 'forward', a.done.join());

  const r = make(true);
  const reducedArrived = await r.seq.play();
  await wait(0);
  check(
    'reduced motion jumps to the end',
    reducedArrived && snapshot(r.nodes) === end,
    snapshot(r.nodes),
  );
  check('reduced motion still completes', r.done.join() === 'forward', r.done.join());

  const s = make();
  void s.seq.play();
  await wait(60);
  s.seq.skip();
  await wait(0);
  check('skipping mid-sequence lands on the end', snapshot(s.nodes) === end, snapshot(s.nodes));
  check('skipping completes once', s.done.join() === 'forward', s.done.join());

  const z = make(true);
  await z.seq.reverse();
  const start = snapshot(z.nodes);
  const back = await a.seq.reverse(2);
  await wait(0);
  check('reverse returns to the start', back && snapshot(a.nodes) === start, snapshot(a.nodes));
  check('reverse completes as reverse', a.done.join() === 'forward,reverse', a.done.join());

  const i = make();
  void i.seq.play();
  await wait(60);
  i.seq.interrupt();
  const held = snapshot(i.nodes);
  await wait(60);
  check('interrupting holds the current frame', snapshot(i.nodes) === held && i.done.length === 0);
  const resumed = await i.seq.play();
  await wait(0);
  check('play after an interruption finishes', resumed && snapshot(i.nodes) === end, i.done.join());

  const d = make();
  void d.seq.play();
  d.seq.destroy();
  await wait(400);
  check('destroy: no completion afterwards', d.done.length === 0, d.done.join());

  host.replaceChildren();
  return out;
}
