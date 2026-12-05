// The lab's pages and the handoff image each one is checked against (design/screens/, CD1.5).
// `python tools/dev.py shots` reads the same list from the built lab (window.__labPages).
import components from '../../design/screens/system-components-day-1440.png';
import componentsNight from '../../design/screens/system-components-night-1440.png';
import details from '../../design/screens/craft-details-both-1440.png';
import legibility from '../../design/screens/system-legibility-both-1440.png';
import motion from '../../design/screens/craft-motion-both-1440.png';
import states from '../../design/screens/system-states-both-1440.png';
import tokens from '../../design/screens/system-tokens-both-1440.png';
import plotCalm from '../../design/screens/explorer-plot-calm-day-1440.png';
import plotLarge from '../../design/screens/explorer-large-2000-day-1440.png';
import stress from '../../design/screens/explorer-stress-150-day-1024.png';
import selectedShot from '../../design/screens/explorer-plot-selected-day-1440.png';
import listDay from '../../design/screens/explorer-list-transitive-day-1440.png';
import listNight from '../../design/screens/explorer-list-transitive-night-1440.png';
import calmDay1024 from '../../design/screens/explorer-plot-calm-day-1024.png';
import findingsTests from '../../design/screens/explorer-findings-tests-day-1440.png';
import keyPopover from '../../design/screens/explorer-key-popover-day-1440.png';
import keyReference from '../../design/screens/explorer-key-reference-day-1440.png';
import damagedShot from '../../design/screens/explorer-state-damaged-data-day-1440.png';
import newerShot from '../../design/screens/explorer-state-newer-version-day-1440.png';
import phoneDay from '../../design/screens/explorer-phone-day-390.png';
import scoreDay from '../../design/screens/explorer-score-day-1440.png';
import scoreNight from '../../design/screens/explorer-score-night-1440.png';

export interface Reference {
  src: string;
  /** The artboard, as named in design/handoff/README.md. */
  caption: string;
}

export interface LabPage {
  id:
    | 'tokens'
    | 'marks'
    | 'controls'
    | 'states'
    | 'surfaces'
    | 'overlays'
    | 'dialog'
    | 'motion'
    | 'plot'
    | 'plot-large'
    | 'inspector'
    | 'list'
    | 'score'
    | 'explorer'
    | 'page-states';
  title: string;
  about: string;
  references: Reference[];
}

export const PAGES: readonly LabPage[] = [
  {
    id: 'tokens',
    title: 'Tokens',
    about: 'Every semantic colour, the basis patterns, the type and space scales.',
    references: [
      { src: tokens, caption: 'T01 Tokens, Day and Night' },
      { src: legibility, caption: 'Q01 Legibility: greyscale, contrast, colour removed' },
    ],
  },
  {
    id: 'marks',
    title: 'Marks',
    about: 'The mark grammar: line styles, node marks, chips, numerals, levels, labels, the Key.',
    references: [{ src: details, caption: 'D01 Details at 400 %' }],
  },
  {
    id: 'controls',
    title: 'Controls',
    about: 'Every control, live: use the mouse and the keyboard.',
    references: [
      { src: components, caption: 'C01 Components, Day' },
      { src: componentsNight, caption: 'C02 Components, Night' },
    ],
  },
  {
    id: 'states',
    title: 'States',
    about:
      'Each control in all six states. Hover, active and focus-visible are forced by the shots harness; in a browser, use the pointer and keyboard.',
    references: [{ src: states, caption: 'C03 States and completion' }],
  },
  {
    id: 'surfaces',
    title: 'Surfaces',
    about: 'Tooltips, popover, dialog, toast, banners, rows, title blocks and empty states.',
    references: [
      { src: components, caption: 'C01 Components, Day' },
      { src: componentsNight, caption: 'C02 Components, Night' },
    ],
  },
  {
    id: 'overlays',
    title: 'Overlays',
    about: 'The tooltip, popover and toast open, as shots show them.',
    references: [
      { src: components, caption: 'C01 Components, Day' },
      { src: componentsNight, caption: 'C02 Components, Night' },
    ],
  },
  {
    id: 'dialog',
    title: 'Dialog',
    about: 'The modal dialog open, alone: it makes the page behind it inert.',
    references: [
      { src: components, caption: 'C01 Components, Day' },
      { src: componentsNight, caption: 'C02 Components, Night' },
    ],
  },
  {
    id: 'motion',
    title: 'Motion',
    about: 'The course line on the explorer engine and the sequencer contract.',
    references: [{ src: motion, caption: 'D02 Motion storyboards' }],
  },
  {
    id: 'plot',
    title: 'Plot',
    about:
      "The plot of this repository's C8 merge (web/samples/prscope-c8.json), from real CLI output.",
    references: [
      { src: plotCalm, caption: 'E01 Plot, calm, Day 1440' },
      { src: stress, caption: 'E11 150-module stress, Day 1024' },
    ],
  },
  {
    id: 'plot-large',
    title: 'Plot, 2,000',
    about:
      'The 2,000-module synthetic (web/samples/large-synthetic-2000.json): aggregated sectors.',
    references: [{ src: plotLarge, caption: 'E09 2,000 modules, Day 1440' }],
  },
  {
    id: 'inspector',
    title: 'Inspector',
    about:
      'Select a module: its course line on the plot and why it is here beside it. ?sample= picks the sample.',
    references: [{ src: selectedShot, caption: 'E02 Plot selected, Day 1440' }],
  },
  {
    id: 'list',
    title: 'List',
    about:
      'Plot · List, basis chips, Show tests and search on one state, shared through the URL fragment. ?sample= picks the sample.',
    references: [
      { src: listDay, caption: 'E05 List transitive, Day 1440' },
      { src: listNight, caption: 'E05 List transitive, Night 1440' },
    ],
  },
  {
    id: 'score',
    title: 'Score',
    about:
      'Potential change impact: the side-column summary and the full explanation. ?sample= picks the sample; ?floor=1 shows a constructed floor case.',
    references: [
      { src: scoreDay, caption: 'E06 Score, Day 1440' },
      { src: scoreNight, caption: 'E06 Score, Night 1440' },
    ],
  },
  {
    id: 'explorer',
    title: 'Explorer',
    about:
      'The whole shell: title block, toolbar, findings strip, findings, test impact, limits, score, inspector and the Key. 1440 has three columns; below it one side column with tabs. #view=key opens the Key page.',
    references: [
      { src: plotCalm, caption: 'E01 Plot, calm, Day 1440' },
      { src: calmDay1024, caption: 'E01 Plot, calm, Day 1024' },
      { src: findingsTests, caption: 'E07 Findings and tests, Day 1440' },
      { src: keyPopover, caption: 'E08a Key popover, Day 1440' },
      { src: keyReference, caption: 'E08b Key reference, Day 1440' },
      { src: phoneDay, caption: 'E10f Phone, Day 390' },
    ],
  },
  {
    id: 'page-states',
    title: 'Page states',
    about:
      'No report, damaged data, a newer report format: ?problem=missing|damaged|newer. Each made by the real reader.',
    references: [
      { src: damagedShot, caption: 'E10e Damaged data, Day 1440' },
      { src: newerShot, caption: 'E10d Newer version, Day 1440' },
    ],
  },
];

export function pageById(id: string | null): LabPage {
  return PAGES.find((p) => p.id === id) ?? (PAGES[0] as LabPage);
}
