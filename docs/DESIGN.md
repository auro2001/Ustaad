# Ustaad UI design plan

Written with the `frontend-design` skill (`.claude/skills/frontend-design`). The brief: a phone in a
gloved hand on a noisy plant floor, read at arm's length; a high-contrast dark theme; judges must
see grounding, actions, learning and latency.

## Subject

Field technicians at client plants. Their visual world is **safety signage and machine control
panels**: ISO safety yellow on dark steel, mandatory-action blue, green "safe/confirmed", red
"stop"; big mushroom push-buttons; maintenance tags hung on machines; job cards; gauges.

## Pass 1 (first draft)

- Dark navy background, amber accent, uppercase section labels, rounded cards everywhere, a header
  full of toggles, monospace IDs.

## Review against the brief and the skill

- It was cliché 2 (near-black #0b0f14 plus one bright accent) and cliché 5 (ALL-CAPS eyebrows on
  every panel, middle-dot meta strings "Latency · median", monospace data labels) and cliché 4
  (identical rounded cards with the same border).
- The most characteristic element of the product, **talking**, was a small "Start" button in a
  crowded header. The hero must be the voice control.
- Settings (mic mode, noise suppression, factory noise, demo) competed with the job. Moved to one
  "Site controls" row that stays out of the way.

## Pass 2 (built)

### Colour (dark theme, as the brief requires, but steel instead of near-black)

| Name | Hex | Use |
|---|---|---|
| Blued steel | `#1E262E` | page background |
| Panel steel | `#28323C` | surfaces |
| Paint white | `#F2F4F5` | text (15.6:1 on blued steel) |
| Safety yellow | `#F5C518` | the one bold element: the talk button and its ring; never for text on light |
| Mandatory blue | `#5B9BE6` | links, focus-adjacent interactive accents, the user's speech |
| Go green | `#4FBF7F` | confirmed, learned, high confidence |
| Stop red | `#F0635A` | errors, critical priority, stop |

Muted text `#AEB9C4` (7.2:1). Yellow is reserved: if it is everywhere it means nothing.

### Type

- **Barlow** (body, 400/600) and **Barlow Semi Condensed** (display, 600/700): one superfamily drawn
  from highway and industrial signage, legible at distance, with tabular figures for IDs and
  latency. Noto Sans Devanagari and Noto Sans Tamil cover Hindi and Tamil transcripts.
- Scale (1.25): 13 / 16 / 18 / 22 / 28 / 44. Transcript text is 18 px for arm's-length reading.
- Sentence-case headings. No all-caps, no monospace labels.

### Layout

Mobile (single column, the talk control stays reachable at the bottom):

```
[ Kavya at Comp4 Foods        Change ]   job tag
[ conversation ...                    ]
[ conversation ...                    ]
[  ( ●  Talk )   Answered in 1.2 s    ]  sticky talk dock
[ Why this answer: source tags, graph ]
[ Work orders | Knowledge base | Gaps ]
[ Site controls (collapsed)           ]
```

Desktop (three columns, left-aligned throughout):

```
| Job tag + controls ...................................................... |
| Conversation          | Why this answer          | Actions and learning  |
| ...                   |  source tags             |  knowledge base       |
| ...                   |  knowledge graph         |  work orders          |
| ( ● Talk ) 1.2 s      |                          |  gaps, tool log       |
| Metrics strip ............................................................ |
```

## Pass 3 (user feedback: buttons not uniform; wants more elegance and colour)

Audit: six button treatments (bare, small, quiet, ghost, stop, segmented), three heights (36/44/48),
2 px outlines next to filled buttons, a disclosure styled as a button. Single yellow accent made the
rest monochrome.

Revised system:

- **One button component**, four variants, two sizes, nothing else:
  `btn-primary` (filled signal blue, white text), `btn-secondary` (raised steel, 1 px edge),
  `btn-ghost` (text only, tint on hover), `btn-danger` (red tint, red text). Sizes 44 px (`md`) and
  36 px (`sm`). Radius 8 px for every button, 999 px only for pills. Every button has an icon and a
  verb. Toggles are a segmented control with a sliding filled state.
- **Colour with meaning.** Each panel takes the colour of the kind of knowledge it shows, the same
  colour the graph uses for that node type, so colour links the panels to the graph (and every
  colour also has an icon and a word):

| Role | Hex |
|---|---|
| Signal blue: primary action, your speech | `#3B7DDD` (white text 4.6:1) |
| Teal: answers and sources | `#2FB8A6` |
| Violet: manuals, the graph | `#9C82EA` |
| Green: confirmed fixes, learning | `#45C07A` |
| Amber: work orders, symptoms | `#F0A33A` |
| Coral: gaps, errors, stop | `#EF6B61` |
| Safety yellow: only the talk button | `#F5C518` |

- **Elegance through restraint:** surfaces get a 1 px top highlight and one shared elevation
  instead of heavy shadows; the page background carries a faint blueprint grid (engineering
  drawings), visible only up close; heading icons sit in small tinted chips.

### What makes it Ustaad's

- The talk control is an industrial push-button: a yellow ring with a dark core, the ring breathes
  with the microphone level (motion that answers the user), and its label says the state in words.
- Sources are **maintenance tags**: a punched-hole tab with the type in words, and confidence shown
  as a 10-segment gauge with the percentage written next to it (not colour alone).
- "Another client site" uses a hatched tag, the sign for restricted areas; "this site" is solid.
- Latency is written as an answer time ("Answered in 1.2 s") with the median beside it.
- Copy is plain: "Start talking", "Hold to talk", "Save fix" read-backs, and empty states that say
  what to do next.
