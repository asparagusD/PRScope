// The home page's review demo (C12.6a, ADR-0050), built on Stageshow (vendored in ../kit, MIT).
// What a reviewer meets: a pull request in a neutral drawing of a code host (no real host's mark
// or styling), a commit lands, PRScope's comment arrives with its verdict line, and the reviewer
// opens the explorer from it, selects a module and its course line draws back to the change.
// Every name and number is made up (a fictional acme/shop repository), and the page around the
// film says so. The comment's words follow reporting/markdown.py; the plot follows the explorer's
// mark grammar: solid = confirmed, dashed = conditional, magenta = the change only.
import type { Act } from '../kit/act';
import type { Layout } from '../kit/looks';
import { Collapse } from '../kit/motion';
import { Stage } from '../kit/stage';
import { Bar, Text, Window } from '../kit/window';
import './look.css';
import './review.css';

type S = {
  commit: boolean;
  comment: boolean;
  explorer: boolean;
  selected: boolean;
  /** Legs of the course line drawn so far, from the change outward. */
  legs: number;
};

const initial: S = { commit: false, comment: false, explorer: false, selected: false, legs: 0 };
/** The frame that tells the story on its own (reduced motion and the poster). */
const POSTER: S = { commit: true, comment: true, explorer: true, selected: true, legs: 2 };

const SHA = 'e4c1a07';
const REST = { wide: { x: 620, y: 40 }, compact: { x: 300, y: 200 } };

async function script(a: Act<S>) {
  // film-review.mjs records one loop: from this mark, past 'payoff', to the next 'start'.
  a.mark('start');
  await a.wait(700);
  await a.set({ commit: true });
  await a.wait(1300);
  await a.set({ comment: true });
  await a.wait(1700);
  // The comment's footer names the explorer; the reviewer opens it.
  await a.move({ at: 'report', x: 0.8, y: 0.6 });
  await a.wait(250);
  await a.click();
  await a.set({ explorer: true });
  await a.wait(1000);
  await a.move('pick');
  await a.wait(250);
  await a.click();
  await a.set({ selected: true });
  await a.wait(300);
  await a.set({ legs: 1 });
  await a.wait(700);
  await a.set({ legs: 2 });
  await a.wait(800);
  await a.mark('payoff');
  await a.move('rest');
  await a.wait(2000);
  // Closing the explorer is the reset's cause; what the story added then leaves, newest first.
  await a.move('close');
  await a.wait(200);
  await a.click();
  await a.set({ explorer: false });
  await a.wait(500);
  await a.snap({ selected: false, legs: 0 });
  await a.set({ comment: false });
  await a.wait(140);
  await a.set({ commit: false });
  await a.move('rest');
  await a.wait(300);
}

export function ReviewDemo({ theme }: { theme: 'light' | 'dark' }) {
  return (
    <Stage
      width={720}
      height={420}
      compact={{ below: 600, width: 358, height: 356 }}
      initial={initial}
      poster={POSTER}
      script={script}
      cursor={{ at: REST }}
      theme={theme}
      fidelity="standard"
      className="rv"
    >
      {(s, _rect, layout) => (
        <>
          <Window
            url={`code.example/acme/shop/pull/42`}
            urlShape="pill"
            lights="grey"
            className="rv-pr"
            receded={s.explorer}
          >
            <div className="rv-page">
              <div className="rv-main">
                <div className="rv-head">
                  <span className="rv-title">Read settings from one loader</span>
                  <span className="rv-number">#42</span>
                </div>
                <div className="rv-meta">
                  <span className="rv-state">Open</span>
                  <Bar w={layout === 'compact' ? 120 : 160} tone={3} />
                </div>
                <div className="rv-tabs">
                  <span className="rv-tab" data-active>
                    Conversation
                  </span>
                  <Bar w={46} tone={3} />
                  <Bar w={38} tone={3} />
                </div>
                <div className="rv-timeline">
                  <Collapse open={s.commit}>
                    <div className="rv-item rv-commit">
                      <span className="rv-commit-dot" />
                      <Text className="rv-commit-text">
                        Move parse_config into settings/loader.py
                      </Text>
                      <span className="rv-sha">{SHA}</span>
                    </div>
                  </Collapse>
                  <Collapse open={s.comment} reveal="drop">
                    <Comment layout={layout} />
                  </Collapse>
                </div>
              </div>
              {layout === 'wide' && (
                <aside className="rv-side">
                  {[64, 48, 72].map((w, i) => (
                    <div key={i} className="rv-side-group">
                      <Bar w={w} tone={4} />
                      <Bar w={w + 30} tone={2} />
                    </div>
                  ))}
                </aside>
              )}
            </div>
          </Window>

          <Window
            title="explorer.html"
            lights="grey"
            className="rv-explorer"
            data-show={s.explorer}
          >
            <div className="rv-explorer-body">
              <Plot selected={s.selected} legs={s.legs} />
              <div className="rv-why" data-shown={s.legs > 1 || undefined}>
                <code>app/checkout.py</code> · 2 hops · conditional
              </div>
            </div>
          </Window>
          <span data-target="close" className="rv-close" />
          <span
            data-target="rest"
            style={{ position: 'absolute', left: REST[layout].x, top: REST[layout].y }}
          />
        </>
      )}
    </Stage>
  );
}

/** PRScope's comment, in the renderer's words: the verdict line, the summary, the direct list
 *  and the footer that names the explorer. */
function Comment({ layout }: { layout: Layout }) {
  return (
    <div className="rv-item rv-bot">
      <span className="rv-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24">
          <rect x="0.75" y="0.75" width="22.5" height="22.5" className="rv-mark-frame" />
          <path d="M7 17L11.5 11.5L17.5 7" className="rv-mark-line" />
          <circle cx="11.5" cy="11.5" r="1.9" className="rv-mark-node" />
          <circle cx="17.5" cy="7" r="1.9" className="rv-mark-node" />
          <circle cx="7" cy="17" r="2.6" className="rv-mark-dot" />
        </svg>
      </span>
      <div className="rv-card rv-comment">
        <div className="rv-comment-head">
          <span className="rv-author">prscope</span>
          <span className="rv-badge">bot</span>
          <Bar w={36} tone={2} />
        </div>
        <div className="rv-verdict">Potential change impact: 41/100 · MEDIUM</div>
        <div className="rv-summary">
          <span>Directly affected</span>
          <span>Transitively affected</span>
          <span>Related tests</span>
          <b>3</b>
          <b>9</b>
          <b>6</b>
        </div>
        <div className="rv-list-title">Directly affected (3)</div>
        <div className="rv-list">
          {['app/orders.py', 'app/billing.py'].map((path) => (
            <div key={path} className="rv-row">
              <code>{path}</code>
              <Bar w={layout === 'wide' ? 84 : 52} tone={2} />
              <span className="rv-basis">confirmed</span>
            </div>
          ))}
        </div>
        <div className="rv-footer">
          Interactive report:{' '}
          <span className="rv-link" data-target="report" data-cursor="hand">
            explorer.html
          </span>
        </div>
      </div>
    </div>
  );
}

// The plot: a small redrawing of the explorer's sheet (rings are hops from the change).
const C = 150;
const RINGS = [
  { hop: 1, inner: 34, outer: 72, count: 3 },
  { hop: 2, inner: 72, outer: 108, count: 5 },
  { hop: 3, inner: 108, outer: 140, count: 4 },
];
const at = (r: number, deg: number) => ({
  x: C + r * Math.cos((deg * Math.PI) / 180),
  y: C + r * Math.sin((deg * Math.PI) / 180),
});
/** The selected module's course: app/orders.py on the first ring, app/checkout.py on the second. */
const ORDERS = { id: '1-0', ring: 1, ...at(53, 100) };
const CHECKOUT = { id: '2-0', ring: 2, ...at(90, 118) };
const MARKS = [
  ORDERS,
  ...[220, 340].map((d, i) => ({ id: `1-${i + 1}`, ring: 1, ...at(53, d) })),
  CHECKOUT,
  ...[190, 250, 315, 30].map((d, i) => ({ id: `2-${i + 1}`, ring: 2, ...at(90, d) })),
  ...[160, 285, 345, 55].map((d, i) => ({ id: `3-${i}`, ring: 3, ...at(124, d) })),
];
/** From the change outward: settings/loader.py, then app/orders.py (confirmed), then
 *  app/checkout.py (conditional: its import runs only under a condition). */
const LEGS = [
  { from: { x: C, y: C }, to: ORDERS, basis: 'confirmed', label: 'orders.py:4' },
  { from: ORDERS, to: CHECKOUT, basis: 'conditional', label: 'checkout.py:12' },
] as const;
const ON_COURSE = new Set([ORDERS.id, CHECKOUT.id]);

function Plot({ selected, legs }: { selected: boolean; legs: number }) {
  return (
    <svg className="rv-plot" viewBox="0 0 300 300" data-selected={selected || undefined}>
      {RINGS.map((r) => (
        <circle
          key={r.hop}
          className={`rv-band rv-band-${r.hop}`}
          cx={C}
          cy={C}
          r={(r.inner + r.outer) / 2}
          strokeWidth={r.outer - r.inner}
        />
      ))}
      <circle className="rv-disc" cx={C} cy={C} r={34} />
      {[34, ...RINGS.map((r) => r.outer)].map((r) => (
        <circle key={r} className="rv-rule" cx={C} cy={C} r={r} />
      ))}
      {RINGS.map((r) => (
        <text key={r.hop} className="rv-ring-label" x={C} y={C - r.outer + 12} textAnchor="middle">
          {r.hop} {r.hop === 1 ? 'hop' : 'hops'} {r.count}
        </text>
      ))}
      {LEGS.map((leg, i) => {
        const length = Math.ceil(Math.hypot(leg.to.x - leg.from.x, leg.to.y - leg.from.y));
        return (
          <g key={i} data-drawn={legs > i || undefined}>
            <mask
              id={`rv-leg-${i}`}
              maskUnits="userSpaceOnUse"
              x="0"
              y="0"
              width="300"
              height="300"
            >
              <line
                className="rv-reveal"
                x1={leg.from.x}
                y1={leg.from.y}
                x2={leg.to.x}
                y2={leg.to.y}
                style={{ strokeDasharray: length, ['--len' as string]: length }}
              />
            </mask>
            <line
              className={`rv-leg rv-${leg.basis}`}
              x1={leg.from.x}
              y1={leg.from.y}
              x2={leg.to.x}
              y2={leg.to.y}
              mask={`url(#rv-leg-${i})`}
            />
          </g>
        );
      })}
      {MARKS.map((m) => (
        <circle
          key={m.id}
          className="rv-node"
          cx={m.x}
          cy={m.y}
          r={4.5}
          data-dim={(selected && !ON_COURSE.has(m.id)) || undefined}
          {...(m === CHECKOUT ? { 'data-target': 'pick', 'data-cursor': 'hand' } : {})}
        />
      ))}
      <circle
        className="rv-select"
        cx={CHECKOUT.x}
        cy={CHECKOUT.y}
        r={8.5}
        data-show={selected || undefined}
      />
      <circle className="rv-changed" cx={C} cy={C} r={6} />
      <text className="rv-changed-label" x={C} y={C - 17} textAnchor="middle">
        loader.py
      </text>
      {LEGS.map((leg, i) => {
        const mid = { x: (leg.from.x + leg.to.x) / 2, y: (leg.from.y + leg.to.y) / 2 };
        return (
          <g key={i} className="rv-leg-detail" data-shown={legs > i || undefined}>
            <circle className="rv-badge-ring" cx={mid.x} cy={mid.y} r={8} />
            <text className="rv-badge-num" x={mid.x} y={mid.y} textAnchor="middle">
              {i + 1}
            </text>
            <text className="rv-leg-label" x={mid.x + 12} y={mid.y}>
              {leg.label}
            </text>
          </g>
        );
      })}
      <rect className="rv-neat-outer" x="1" y="1" width="298" height="298" />
      <rect className="rv-neat-inner" x="5" y="5" width="290" height="290" />
    </svg>
  );
}
