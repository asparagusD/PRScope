# Design references

Status: research for the Soundings design (Chunk CD1, subchunk CD1.0). Date: 2026-12-04.

**Method.** Every item below was opened on 2026-12-04 in headless Chrome through the playwright MCP server (1440 × 900), and a study screenshot was saved to `design/references/` (git-ignored: never committed, never shipped). NOAA's U.S. Chart No. 1 (13th edition) and NGA Pub. 1310 were downloaded as PDFs, read with `pdftotext`, and their key pages were rendered in the same browser. Page numbers are the PDF's own printed numbers. Where a fact came from a secondary source, the row says so. Items we could not reach are listed at the end; nothing is described from memory.

**Principles only.** No asset, logo, layout, colour value or text is copied from any reference. "We leave" names what we will not copy.

**The mark grammar these references test** (design-review skill): solid = confirmed, dashed = conditional, dotted = heuristic, hatched = not analysed, magenta = this pull request.

## a. Developer tools with real craft

| Reference | By | We take | We leave |
|---|---|---|---|
| [Linear](https://linear.app) | Linear | The product is the hero: a two-line headline over the real app, shown dimmed, on a near-black ground (body measured at rgb(8, 9, 10)). The type does the hierarchy, and nothing is drawn that the app does not contain. | The dark-only marketing chrome, Inter Variable with Berkeley Mono, and the "AI era" positioning. |
| [Zed](https://zed.dev) | Zed Industries | A drafting sheet: hairline rules with small marks where they cross, panels framed like plates, real code at reading size. Construction lines may show when they carry measure. | The italic serif headline voice, their faces (writer, plexSerif, zedMono) and the key-hint badge on every button. |
| [Raycast](https://www.raycast.com) | Raycast | The hero demo holds real values (hex colours, URLs, an image size), not lorem. Show real data, never placeholder text. | The red diagonal light-streak hero and glow on black. |
| [Geist colours](https://vercel.com/geist/colors) | Vercel | Each step of a 10-step scale has one job: steps 1–3 are component backgrounds (default, hover, active), 4–6 borders, 7–8 high-contrast fills, 9–10 text and icons. Also "draw each border once" and translucent shadows. Our tokens are named by job, and a step is never used outside its job. | Geist's hues, and its Gauge and Pie Gauge components. |
| [Geist typography](https://vercel.com/geist/typography) | Vercel | Type is a short list of named presets (size, line height, tracking and weight together) with Subtle and Strong modifiers. | Their class names and faces. |
| [Stripe docs: Accept a payment](https://docs.stripe.com/payments/accept-a-payment) | Stripe | A three-column reading frame (navigation, prose, "On this page"). Optional steps say "Optional" in muted text instead of being hidden. "Integration effort" is four dots with the word beside them ("Low code"). A scale always carries its word. | The indigo accent, and the "Ask AI" and "Copy for LLM" toolbar. |
| [GitHub pull request page](https://github.com/asparagusD/PRScope/pull/8) | GitHub | The surface our comment lives in: one column about 800 px wide at a 1440 px window (measured from the screenshot), Mona Sans, Primer's Markdown tables and `code` pills, and no CSS of ours. The comment must read in GitHub's light and dark themes with no colour of its own. Basis therefore goes in words and glyphs. GitHub already uses purple for "Merged", so our states never use purple. | Octicons, and the green and red diff colours as impact colours. |
| [Primer: colour usage](https://primer.style/product/getting-started/foundations/color-usage/) | GitHub | Three token tiers: base tokens are never used directly, then functional tokens, then component tokens. Neutral steps have jobs. Contrast is computed against the muted background, and high-contrast themes aim for 7:1. Semantic colours come in muted and emphasis pairs. | Primer's hues and token names. |
| [Primer: data visualization](https://primer.style/product/ui-patterns/data-visualization/) | GitHub | Mark lines are 2 px. The first line is solid, and later lines use other stroke styles so they can be told apart without colour. Markers differ per line, a line chart has at most five lines, and axes reach 3:1. GitHub readers already know stroke style as a channel. Primer uses it to tell series apart, not to show certainty, so the claim we borrow is only that the channel is familiar. | Their chart catalogue (we draw no line charts). |

## b. Drawing conventions that state how well something is known

| Reference | By | We take | We leave |
|---|---|---|---|
| [U.S. Chart No. 1, 13th ed.](https://nauticalcharts.noaa.gov/publications/us-chart-1.html): colours (p. 7) | NOAA Office of Coast Survey with NGA | Magenta emphasizes the elements navigation depends on: one class (lights, compass roses and regulated areas), not one object. Blue marks potential hazards, and white is deep water *believed* clear. This is a partial precedent for reserving one colour for one class of thing; for us that class is this pull request. Magenta also shifts towards blue for some colour-blind readers, so it never stands alone and never sits beside a blue mark. | Chart colour values and symbols. |
| Chart No. 1: positions B 7–8; depths I 1–4 | NOAA / NGA | PA (position approximate), PD (position doubtful), ED (existence doubtful), SD (sounding doubtful), Rep (reported, not confirmed) and Rep (2011) with its year. Each is a short fixed abbreviation printed beside the symbol, and ECDIS draws a separate "low accuracy" symbol instead. A basis travels with its mark, not only in a legend. | The abbreviations themselves. Ours are our four basis words. |
| Chart No. 1: lettering (p. 6), soundings I 10 and I 14 | NOAA / NGA | Letterform carries certainty, but only with a legend. On NOAA charts a landmark legend in capitals means accurately positioned and mixed case means approximate. In fathoms and feet, reliable soundings are upright and unreliable ones sloping, and in metres it is the reverse (I 10, I 14). Because the cue flips with the unit, we take the lesson and not the device: a qualified number carries its qualifier as text. | Capitals or slant for status. Italic reads as emphasis in Markdown, and screen readers do not announce it. |
| Chart No. 1: I 25 and C 1–2, notes A 16–17 (p. 11, 18, 46) | NOAA / NGA | An unsurveyed area is a dashed boundary with a label ("Unsurveyed, see ZOC diagram"). ECDIS fills it with a pattern. Unsurveyed coastline is drawn differently from surveyed coastline. The source diagram warns where surveys are inadequate, and cautionary notes are read before use. "Not analysed" is drawn, bounded and named. A blank never looks like safe water, and our limitations section is the cautionary note: always printed, in SPEC §5 F6's order. | The ZOC diagram format. |
| Chart No. 1: day, dusk and night palettes (p. 9) | NOAA / NGA (from IHO ECDIS tables) | Three colour tables. Day has white water. Dusk has black water and subdued colours. Night has black water and muted shades, so the eye need not readapt. Every symbol is re-specified per table, so our themes are designed tables, not inversions. ECDIS depth labels sit upright with a light halo (p. 47), so graph labels get a halo of the ground colour. | The tables' values. A third (night) theme stays safe-to-cut item 3. |
| [Maneuvering board 5090](https://www.sliderulemuseum.com/Manuals/Pub1310_RadarNavigationAndManeuveringBoardManual.pdf), described in Pub. 1310 ch. 3, p. 66 | NGA (Pub. 1310 manual) | A polar sheet printed in one colour (green on white). Radials are dotted every 10°. Of the ten concentric circles, only the inner circle and the outer 10-inch circle are solid. Dots and small crosses graduate every degree, and the inner circle every 5°. Reciprocal bearings are printed inside the outer circle (0° is also 180°). Margin scales: 2:1 and 3:1 on the left, 4:1 and 5:1 on the right. A logarithmic time-speed-distance nomogram sits at the bottom, and the user circles the scale in use. Mapped onto PRScope: own ship = the change at the centre; rings = hops; ticks instead of gridlines; the scale named in the margin; every edge readable both ways (imports and imported by). We change one thing. The sheet's dotted rings would spend a dash pattern on a guide, and dash patterns are reserved for basis, so our guides are neutral hairlines and ticks. We also take no log scale: it cannot draw zero (honest-impact rule 7), and it shrinks large results. | The artwork, its green and its exact ring geometry. The 5090 sheet itself was not found as an official PDF; Pub. 1310 describes it. |
| [Engineering drawing: line types](https://en.wikipedia.org/wiki/Engineering_drawing#Line_styles_and_types) | Wikipedia, summarising drafting standards (secondary source) | Visible = continuous, hidden = short dashes, centre = long-short chain, phantom = context outside the part, section = hatching, outlines thickest. A second tradition in which line style states what is seen. The mapping is a metaphor, not a standard: conditional is like the hidden line (real, but behind a condition), and not analysed is like section hatching, an area fill for a node or region, never for an edge. | Dash lengths from the standards (ISO 128 and ASME Y14.2 themselves not read). |

## c. Graph and data visualization

| Reference | By | We take | We leave |
|---|---|---|---|
| [Royal Constellations](https://www.visualcinnamon.com/portfolio/royal-constellations/), [portfolio](https://www.visualcinnamon.com/portfolio/) | Nadieh Bremer (Visual Cinnamon) | 3,000 people in one web. Hovering or clicking reveals the shortest path between two of them, and the rest stays as dim context. Light the path asked about and dim everything else. | The starfield glow and her bespoke palettes. |
| [Notebook](https://www.shirleywu.studio/notebook) (sxywu.com redirects here) | Shirley Wu | Only the index was read: its 2025 titles include a look back at a decade of interactive graphics and "slow down and dream small". We take only the direction of those titles: one considered form over a kit of defaults. | Her art and print work. |
| [Projects](https://truth-and-beauty.net/projects) | Moritz Stefaner (Truth & Beauty) | The WHO Data Design Language: a written language of marks for a whole organisation, not one-off charts. Our mark grammar is written down as rules, so every later figure is a sentence in it. | The flower and globe glyphs. |
| [Radial tidy tree](https://observablehq.com/@d3/radial-tree/2) | Mike Bostock (D3) | A deterministic layout: children sorted by name, siblings closer than cousins, spacing shrinking with depth. This matches ADR-0014's sorted, integer layout. | The code (we write our own). |
| [Hierarchical edge bundling II](https://observablehq.com/@d3/hierarchical-edge-bundling/2) | Mike Bostock (D3) | Imports in a class hierarchy, routed through the hierarchy so thousands of edges read as a few bundles. The hierarchy, not physics, places the nodes. It is also a warning: rotated radial labels are slow to read, and bundles hide the single edge we must explain on focus. | The blue-to-red source/target gradient (red would read as danger). |
| [dependency-cruiser](https://github.com/sverweij/dependency-cruiser), [real-world samples](https://github.com/sverweij/dependency-cruiser/blob/main/doc/real-world-samples.md) | sverweij on GitHub | Folders drawn as nested boxes, externals greyed, a red edge only for a rule violation. Its own graph (the SVG on the main branch, 2026-12-04) has 186 nodes and 326 edges on a 1997 × 4268 pt sheet, and fitted to 1440 × 900 no label is readable. The whole-repository graph is the wrong default. | Graphviz's yellow node fills and default look. |
| [madge](https://github.com/pahen/madge) | pahen on GitHub | Counter-example: status by colour alone (blue has dependencies, green none, red circular), neon on black, no basis. | All of it. |
| [Nx: explore the graph](https://nx.dev/docs/features/explore-graph) | Nx | The docs admit the full graph is unmanageable even in small repositories. Their answer: focus on one project, proximity, group by folder, trace a path from start to end, and click an edge to see which file created it. Focus plus "why this edge" is our `why` and basis. | Their UI. |
| [CodeScene hotspots](https://codescene.io/docs/guides/technical/hotspots.html) | CodeScene | Circle packing follows the directory tree, with hotspots in red. The docs need red callout arrows to explain the map. Packing shows containment and size but not dependency direction, and a map that needs arrows to be read has failed its legend. | Red heat for risk. |

## d. Explanation and scroll craft

| Reference | By | We take | We leave |
|---|---|---|---|
| [Moon](https://ciechanow.ski/moon/) (Dec 2024) | Bartosz Ciechanowski | Every figure is a live model. Words in the prose are links that put the figure into the state they name ("from above", "halfway"). A sentence on the site can set the explorer to the state it describes. | The black figure panels, the typography and 3D rendering. |
| [The Real Kevin Bacon](https://pudding.cool/2026/10/kevin-bacon) (Oct 2026) | The Pudding | One path lit white over dim grey edges, stepped with "click to continue or use the keyboard". The path is also stated in words under the figure ("two movies away"), and that caption is the text alternative. | The purple-black ground and script logo. |
| [Stripe home page](https://stripe.com/) | Stripe | Counter-example: a ticking hero figure ("Global GDP running on Stripe") with eight decimal places. A real number, but its precision is decoration. We round, and we state the basis. | Gradient waves and ticking counters. |
| [Linear Documents launch](https://linear.app/now/documents) (3 Dec 2026), [changelog](https://linear.app/changelog) | Karri Saarinen (Linear) | A dated, signed launch post in the first person that says why before what. The changelog gives every entry an anchor. Our site's narrative is dated and specific, and every claim can be linked to. | Their imagery. |

**Galleries** (checked 2026-12-04): godly.website now redirects to [recent.design](https://recent.design/websites). [Awwwards](https://www.awwwards.com/websites/technology/) was read through Sites of the Day and the Technology category. land-book.com showed a Cloudflare bot check, which we did not try to pass. Mobbin has no connected server. Recent data pieces came from Datawrapper's [Data Vis Dispatch](https://www.datawrapper.de/blog/category/data-vis-dispatch).

Developer-tool sites from the last 18 months, not in the list above (the gallery's date in brackets):

| Reference | By | We take | We leave |
|---|---|---|---|
| [Interfere](https://interfere.com/) [recent.design, 2026-07-01] | Interfere | The hero is a real issue: "Problem detected", status, and a finding phrased as "may cause", over a diff with red and green line numbers. The finding keeps its hedged voice, and changes are marked in the gutter. | The pink gradient wash and the app chrome. |
| [Mintlify](https://www.mintlify.com/) [recent.design, 2026-06-27] | Mintlify | `llms.txt` is the first link in the navigation: a machine-readable twin one click away. Our site links report.json's schema the same way. | The live "82.859%" counter, the quickstart card grid and the green wave lines. |
| [Photon](https://photon.codes/) [Awwwards, 2026-11-28] | Photon | A claim linked to its evidence: the "99.95% Enterprise SLA" pill names its live status page. "Copy Agent Instruction" sits beside "Get Started". | The rainbow stack of translucent cards. |
| [ARG Software](https://arg.software/) [Awwwards, 2026-11-28] | ARG Software | Counter-example: the intro loader lists analysis-like steps with counts ("map src/modules, 38 modules", "resolve dependencies, 214 pkgs") and a percentage while the page loads, under a purple blob. The step-and-count log is a good format, but only with real numbers from a real run. | The fake progress, the blob and the purple. |
| [content.software](https://content.software/) [Awwwards, 2026-11-30] | content.software | Numbered note markers (1)–(4) set inline after claims, and the install command as a first-class control. Inline numbered notes suit our limitations. | The pink-violet gradient field and highlighter blocks behind words. |
| [Kerny](https://www.kerny.io/) [Awwwards, 2026-11-29] | Kerny | Only the copy pattern: it "spots what's hurting conversions" and "shows why". Every flag comes with its reason. | The visual kit (one coloured headline word, a mascot, a waitlist band). |

Data-visualization pieces from the last 18 months, not in the list above:

| Reference | By | We take | We leave |
|---|---|---|---|
| [The Shapes of Rivers](https://dominicroye.github.io/shapes-of-rivers/) (Dispatch, 17 Nov 2026) | Dominic Royé | 1,323 river lines from one source point. Four are named and drawn in white, and the rest are a thin blue mass. Controls fold into four quiet rows. The many are texture and the few are named lines, which is how dependents behind the focus should read. | Blue glow on navy. |
| [How much CO2 can the world emit…](https://ourworldindata.org/data-insights/how-much-co2-can-the-world-emit-while-limiting-global-temperature-rise) (12 Nov 2026) | Hannah Ritchie, Pablo Rosado (Our World in Data) | The estimate's basis sits in the chart's own subtitle (a 50% likelihood), and the text says which way certainty would move it (a guaranteed budget is much smaller). Annotations are attached directly to the bars. | OWID's styles. |
| [東京彩る400種の街路樹](https://vdata.nikkei.com/newsgraphics/urban-tree-dilemma/) (15 Nov 2026) | Nikkei graphics team | A method note directly under the figure says what the area encodes (each species' share) and that names follow the source agency's spelling. Every figure gets a method note. | The watercolour illustration. |
| [The Museum of Software Disasters](https://tms-outsource.com/t/software-disasters/) (Awwwards, 1 Dec 2026) | Bogdan Sandu for TMS Outsource | Counter-example: 14 bugs staged as exhibits in a spot-lit 3D hall. We describe potential impact, never disaster, with no drama. | The 3D hall, spotlights and italic display serif. |

## e. Craft in objects and motion

| Reference | By | We take | We leave |
|---|---|---|---|
| [OP–1 field](https://teenage.engineering/products/op-1) and its [guide](https://teenage.engineering/guides/op-1) | teenage engineering | Four colour-coded encoders (blue, ochre, gray, orange) each turn the on-screen parameter of the same colour. The guide's conventions draw some keys gray "for context but not active". In the explorer, a mark's colour equals the colour of its control or filter, and inactive context is drawn in neutral grey. | The palette, the glyph icons and the lowercase voice. |
| [Good design](https://www.vitsoe.com/us/about/good-design) | Dieter Rams (Braun), via Vitsœ | "Good design is honest": a product must not appear more powerful than it is. And as little design as possible. Honest impact is a visual rule, not only a copy rule. | Braun product forms. |
| [Great Animations](https://emilkowal.ski/ui/great-animations), [7 Practical Animation Tips](https://emilkowal.ski/ui/7-practical-animation-tips) | Emil Kowalski | Great animations are fast, purposeful, interruptible and accessible. Press scale is 0.97, nothing starts from scale(0), later tooltips open without delay, and motion starts from its origin. | His demos and code. |
| [Invisible Details of Interaction Design](https://rauno.me/craft/interaction-design) (Jul 2023), [Craft](https://rauno.me/craft) | Rauno Freiberg | Frequency and novelty: do not animate what is used hundreds of times a day. Spatial consistency: things come from where they live. Scroll landmarks: let people return to their place. Focus grows from the clicked node, and switching between graph and table keeps the selection. | His prototypes. |

## What everyone else's version looks like

Name these in later prompts as things to avoid. Each was seen this session unless marked.

- **The purple gradient hero.** ARG Software (blob on violet), content.software (pink-violet field), Kerny (violet band). We use no gradient grounds and no purple states (GitHub's "Merged" is purple).
- **The glowing node hairball.** dependency-cruiser's 186-node self-graph and madge's neon-on-black. We draw no whole-repository graph by default, no glow and no physics.
- **The speedometer for risk.** Geist ships Gauge and Pie Gauge components; no risk dial was seen this session. Our score is a number on a labelled linear scale beside its factors, never a dial.
- **Traffic-light dots.** madge's blue, green and red status, and Geist's Status Dot. Colour is never the only channel, and impact gets no red, amber and green (they imply breakage or safety).
- **The bento grid of feature cards.** Mintlify's quickstart cards; the frontend-design skill's "SaaS-card kit".
- **Live counters with false precision.** Stripe's eight-decimal GDP share and Mintlify's "82.859%".
- **Fake analysis progress.** ARG Software's loader. Progress only ever reports real work.
- **Disaster framing.** The Museum of Software Disasters. No "breaks", "disaster" or alarm red.
- **One accent word in the headline.** Kerny's coloured "proactive", and content.software's highlighter blocks.

## Ten design principles for PRScope

Revised after a second opinion (see Review below).

1. **One colour, one meaning, never alone.** Magenta is this pull request and nothing else. The change also has a non-colour cue (its central place and the word "changed"), and no blue mark sits beside magenta. *Traced to:* the OP–1 field encoders; Chart No. 1's magenta as a partial precedent.
2. **Dash patterns are reserved for basis.** Edges are solid (confirmed), dashed (conditional) or dotted (heuristic). A not-analysed node or region is hatched. Guides, rings and axes use neutral hairlines and ticks, never a dash. An edge too short for one full dash period hands its basis to the word on focus and to the table. *Traced to:* engineering line types; Primer's stroke channel; the maneuvering board's dotted rings as the thing we change; madge as the counter-example.
3. **Basis travels as words.** The basis word appears on focus, along a lit path, in the table and in the comment. The overview shows counts per basis, not a word on every mark. *Traced to:* Chart No. 1 B 7–8 and I 1–4; Stripe's "a scale carries its word".
4. **Draw what was not analysed, in a fixed place.** Not-analysed files get a hatched, named place with a count (they have no hop distance, so no ring). Nothing is left blank, and the limitations are always printed. *Traced to:* Chart No. 1 I 25 and A 16–17.
5. **Qualifiers are text, and precision is honest.** A lower bound reads "≥ 43 (lower bound)". Counts are split by basis, and no number shows more precision than the data has. No slant or capitals carry certainty; slant marks tests only, as the brief's lettering rule, and always with the test mark shape (narrowed in CD1.1, ADR-0034). *Traced to:* Our World in Data's basis in the subtitle; Rams's honesty; Chart No. 1's unit-dependent slant as the warning; Stripe's counter as the counter-example.
6. **Start at the change, on linear scales.** The change sits at the centre, rings are hops, and the scale is named in the margin. Counts are linear and printed as numbers, and zero stays visible. Only ring radius is compressed, as ADR-0014 says. *Traced to:* maneuvering board 5090; Nx focus; dependency-cruiser as the counter-example.
7. **Context recedes but never upgrades.** A lit path keeps each edge's own pattern, and its sentence names the weakest basis ("reaches X through a conditional import"). The dimmed mass is aggregated with weakest-basis marks and counts per basis (ADR-0014) and stays at 3:1. *Traced to:* The Shapes of Rivers; Royal Constellations; The Real Kevin Bacon.
8. **Every theme is its own table, with numbers.** Day and dusk each re-specify every token by job. Text reaches 4.5:1, and marks, hatch strokes and magenta reach 3:1 on both grounds. Each theme is checked in forced-colors mode. *Traced to:* ECDIS day, dusk and night; Geist and Primer scales.
9. **Every picture has a text twin.** A sortable table carries the same basis words, and every figure has a caption and a method note. The comment reads in GitHub's own styles without colour, and the Mermaid graph puts basis in edge labels. Site sentences are generated from a committed sample report, never typed. *Traced to:* Nikkei's method note; The Real Kevin Bacon's caption; the GitHub pull-request page; ADR-0014's table view.
10. **Motion shows what changed, by token.** Durations are tokens under 300 ms. There is no motion on the graph–table switch or on roving focus, and nothing imitates work. Reduced motion is a complete design. *Traced to:* Emil Kowalski; Rauno Freiberg (frequency and novelty); ARG Software as the counter-example.

## Review

The second-opinion subagent verdict was "agree with changes".

**Adopted:**
- Ring guides lose their dash patterns (principle 2).
- Slant becomes text qualifiers (principle 5). The reviewer flagged slant as unit-dependent from memory, and the Chart No. 1 text read here confirms that I 10 and I 14 flip it.
- No log scale (principle 6).
- Lit paths and dimmed context keep the basis (principle 7).
- Magenta gets a redundant cue (principle 1).
- Table parity (principle 9).
- Contrast numbers (principle 8).
- Corrected traces: magenta, Primer, Raycast, Shirley Wu and the engineering line-weight claim.

**Not adopted:** Wayback archive links. Each row instead records the date it was observed.

**Deferred:** the strongest alternative, making words the primary channel and line style the backup, is CD1.1's choice between directions.

## Not reached

- land-book.com and the MoMA collection page (Braun ET 66): Cloudflare bot checks, not bypassed.
- FlowingData and the Los Angeles Times: the server refused access (403).
- Mobbin: no connected server.
- ISO 128 and ASME Y14.2: paid standards, not read. Wikipedia's summary was used instead.
- An official chart 5090 PDF: not found. The sheet is described from Pub. 1310.
