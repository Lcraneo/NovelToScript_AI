# NovelToScript AI — YAML Script Schema v1.0

> **A structured, human-editable screenplay format for AI-assisted novel adaptation.**
>
> This document defines the YAML output schema for NovelToScript AI. It explains
> not just **what** each field contains, but **why** it was designed that way —
> the trade-offs considered, the problems solved, and the principles that guided each decision.

---

## Table of Contents

1. [Overview & Design Philosophy](#1-overview--design-philosophy)
2. [Top-Level Structure](#2-top-level-structure)
3. [`metadata` — Script Information](#3-metadata--script-information)
4. [`characters` — Character Profiles](#4-characters--character-profiles)
5. [`settings` — Locations & Environments](#5-settings--locations--environments)
6. [`acts` — Acts and Scenes](#6-acts--acts-and-scenes)
7. [Content Elements — The Script Building Blocks](#7-content-elements--the-script-building-blocks)
8. [`uncertainty_flags` — Honest AI Limitations](#8-uncertainty_flags--honest-ai-limitations)
9. [Complete Example](#9-complete-example)
10. [Schema Versioning](#10-schema-versioning)
11. [Comparison with Industry Formats](#11-comparison-with-industry-formats)
12. [Field Reference](#12-field-reference)

---

## 1. Overview & Design Philosophy

### 1.1 What This Schema Is

NovelToScript YAML is an **intermediate representation** for screenplay adaptation.
It sits between raw novel prose and industry-standard delivery formats (Final Draft FDX,
Fountain, PDF). An AI reads the novel and produces this structured YAML; the human
author then edits, polishes, and ultimately converts to their delivery format of choice.

### 1.2 Four Design Principles

**1. Human-Editable**
The output is a starting point, not a finished product. Authors must be able to read,
understand, and modify every field. YAML was chosen over XML or JSON because it is
the most readable structured format for non-programmers — indentation shows hierarchy,
and there are no angle brackets or curly braces to distract from the content.

**2. Machine-Readable**
Structured enough that tools can parse, validate, and transform the output. Stable IDs
(`char_001`, `setting_003`) enable reliable cross-referencing. The discriminated union
of content elements (`type: action | dialogue | transition | note`) means parsers can
handle each element type correctly without guesswork.

**3. Explicit Uncertainty**
This is arguably the most important principle. AI makes mistakes — it misattributes
dialogue, merges scenes incorrectly, or guesses at character identities. Instead of
**silently guessing wrong** (which erodes user trust), the schema surfaces uncertainty
through `uncertainty_flags`. The author knows exactly what to review, rather than
discovering errors while reading. This honest accounting of limitations is what
makes the tool trustworthy.

**4. Stable Identity**
Characters and settings are **defined once** with stable IDs and **referenced everywhere else**
by that ID. This solves the classic name-variation problem in novels: "the old man" in
Chapter 2, "Grandfather" in Chapter 4, and "Mr. Chen" in Chapter 7 all resolve to
`char_003`. Aliases capture all variations, and cross-references never break when a
name is edited.

### 1.3 Why YAML?

| Format | Readability | Structure | Tool Support | Comments |
|--------|------------|-----------|-------------|----------|
| **YAML** | ★★★★★ | ★★★★ | ★★★★ | Best balance for human editing |
| JSON | ★★★ | ★★★★★ | ★★★★★ | Too noisy for prose content |
| XML | ★★ | ★★★★★ | ★★★ | FDX uses this; not human-friendly |
| Markdown | ★★★★★ | ★★ | ★★ | Not structured enough |

YAML's support for **multi-line strings** (via `|` and `>` scalars) is essential
for action lines and dialogue, which often span multiple sentences. Its **comment**
syntax (`#`) lets the generator add context that enriches the editing experience
without polluting the data.

---

## 2. Top-Level Structure

```yaml
schema_version: "1.0"      # Schema version for forward compatibility
metadata:                   # Script-level information
characters:                 # All characters (defined once, referenced by ID)
settings:                   # All locations (deduplicated, referenced by ID)
acts:                       # Acts in order (each maps to one novel chapter)
uncertainty_flags:          # Items flagged for human review
```

**Design Rationale**: The five top-level keys separate **definitions** (characters, settings)
from **content** (acts). This follows the DRY principle — a character who appears in
20 scenes is defined once, not 20 times. The `uncertainty_flags` are elevated to the
top level so the author sees them immediately, not buried inside individual scenes.

---

## 3. `metadata` — Script Information

```yaml
metadata:
  title: "Pride and Prejudice — Screenplay Adaptation"
  author: "Jane Austen"
  source: "Pride and Prejudice (1813)"
  generated_by: "NovelToScript AI v0.1.0"
  generation_date: "2026-06-06T12:00:00Z"
  total_acts: 3
  total_scenes: 12
  processing_notes:
    - "Detected 3 chapters with English chapter markers"
    - "2 ambiguous dialogue attributions flagged for review"
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `title` | string | Yes | Script title (auto-detected or user-provided) |
| `author` | string | Yes | Original novel author |
| `source` | string | No | Original novel title for attribution |
| `generated_by` | string | Yes | Tool and version identifier |
| `generation_date` | datetime | Yes | ISO 8601 timestamp of generation |
| `total_acts` | integer | Yes | Total number of acts |
| `total_scenes` | integer | Yes | Total scenes across all acts |
| `processing_notes` | list[string] | No | Warnings, assumptions, and processing notes |

**Design Rationale**: The metadata block serves as a **provenance record** — it tells
any reader (or downstream tool) where this script came from, when it was generated,
and what version of the tool produced it. The `generated_by` field is critical for
debugging: if a script has quality issues, knowing the exact tool version helps
diagnose whether it was a model issue, a pipeline bug, or a schema mismatch.

The `processing_notes` field is a catch-all for information the author should know:
"Chapter 3 had no dialogue — scenes may lack character interaction" or
"3 ambiguous dialogue attributions were resolved by context." It's the first place
an author should look when reviewing the output.

---

## 4. `characters` — Character Profiles

### 4.1 The Name Variation Problem

In novels, characters are referred to in multiple ways. Jane Austen's Elizabeth Bennet
appears as "Elizabeth," "Lizzy," "Eliza," "Miss Bennet," "Miss Elizabeth," "my daughter,"
and simply "she." If the AI creates a separate character entry for each variation, the
script becomes chaotic — the same person has six different dialogue attributions.

The schema solves this with **stable IDs + aliases**:

```yaml
characters:
  - id: char_001
    name: "Elizabeth Bennet"
    aliases: ["Lizzy", "Eliza", "Miss Bennet", "Miss Elizabeth", "my daughter"]
    role: protagonist
    description: "20 years old, intelligent and witty, with fine dark eyes. Second eldest Bennet daughter."
    first_appearance:
      act: 1
      scene: 1
    relationships:
      - character_id: char_002
        type: family
        description: "Elder sister and closest confidante"
      - character_id: char_005
        type: romantic
        description: "Initial prejudice gives way to respect and love"
    arc_summary: "Overcomes her initial prejudice against Darcy through a journey of self-reflection and growth."
```

### 4.2 Character Model

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | string (`char_\d{3}`) | Yes | Stable unique identifier across the entire script |
| `name` | string | Yes | Canonical/primary name |
| `aliases` | list[string] | No | All other names, nicknames, titles used in the text |
| `role` | enum | Yes | `protagonist`, `antagonist`, `supporting`, `minor`, `cameo` |
| `description` | string | No | Physical description and personality traits from the text |
| `first_appearance` | LocationRef | No | Where the character first appears (act:scene) |
| `relationships` | list[Relationship] | No | Known relationships to other characters |
| `arc_summary` | string | No | Summary of the character's arc across the novel |

### 4.3 Relationship Model

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `character_id` | string (`char_\d{3}`) | Yes | The related character's stable ID |
| `type` | enum | Yes | `friend`, `enemy`, `family`, `mentor`, `romantic`, `rival`, `colleague`, `other` |
| `description` | string | No | Brief description of the relationship dynamics |

**Design Rationale**: Relationships reference characters **by ID, not by name**. If the
author later changes "Elizabeth Bennet" to "Lizzie Bennet," the relationship from
`char_002` (Jane) still correctly points to `char_001`. This indirection is a small
cost in readability for a large gain in edit-robustness.

The `role` enum is deliberately coarse. Fine-grained roles ("anti-hero," "mentor figure,"
"comic relief") would be harder for the AI to assign consistently and less useful for
the author's editing workflow. Five categories is enough to sort characters by importance
without over-claiming precision.

---

## 5. `settings` — Locations & Environments

```yaml
settings:
  - id: setting_001
    name: "Longbourn — Drawing Room"
    description: "Comfortable but not ostentatious. Morning sunlight streams through east-facing windows. Faded wallpaper suggests genteel poverty."
    type: interior
    time_period: "Regency era (early 19th century)"
    appearances:
      - act: 1
      - scene: 1
      - act: 2
      - scene: 3
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | string (`setting_\d{3}`) | Yes | Stable unique identifier |
| `name` | string | Yes | Short, memorable name |
| `description` | string | No | Atmosphere, mood, key visual details |
| `type` | enum | Yes | `interior`, `exterior`, `abstract` |
| `time_period` | string | No | Time period if specified in the text |
| `appearances` | list[LocationRef] | No | All act:scene references where this setting appears |

**Design Rationale**: Settings are **deduplicated at the script level**. If the
Longbourn drawing room appears in scenes across three acts, it is defined once
and referenced by `setting_id` in each scene. This enables:

- **Consistent descriptions**: The AI won't describe the same room differently in
  different scenes (a common LLM failure mode)
- **Production utility**: A production designer can see at a glance which sets
  are needed and where they appear
- **Efficient editing**: Fix the description once, and it updates everywhere

The `type` field uses `abstract` for non-physical settings — dream sequences, memories,
flashbacks, or narrator address. This category exists because not all narrative content
happens in a concrete location, and standard screenplay slug lines (INT./EXT.)
don't cover these cases well.

---

## 6. `acts` — Acts and Scenes

### 6.1 Act-to-Chapter Mapping

**Each act maps to one novel chapter by default** (1:1 mapping). This is the simplest
and most intuitive mapping for authors reviewing the output — they can directly compare
Act 3 to Chapter 3 of their novel.

This 1:1 mapping is a **starting point, not a constraint**. The author can later:
- Merge multiple chapters into one act for pacing
- Split a long chapter into multiple acts
- Reorder acts for dramatic structure

### 6.2 Act Model

```yaml
acts:
  - act_number: 1
    title: "The Arrival at Netherfield"
    source_chapter: 1
    summary: "The Bennet family learns of Netherfield Park's new tenant, Mr. Bingley, setting the central romantic plot in motion."
    characters_present: ["char_001", "char_002", "char_003", "char_004"]
    settings_used: ["setting_001", "setting_002"]
    scenes:
      - scene_number: 1
        heading:
          type: slug_line
          text: "INT. LONGBOURN DRAWING ROOM - MORNING"
        setting_id: setting_001
        description: "Mr. Bennet teases his family about visiting Mr. Bingley."
        content:
          # ... content elements (see Section 7) ...
        scene_notes:
          - "Preserved the comedic timing of the original through dialogue pacing."
```

### 6.3 Scene Model

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `scene_number` | integer (≥1) | Yes | Scene number within the act (1-based) |
| `heading` | SceneHeading | No | Slug line (INT./EXT. LOCATION - TIME) |
| `setting_id` | string (`setting_\d{3}`) | No | Reference to a setting in the settings list |
| `description` | string | No | Brief prose summary of what happens |
| `content` | list[ContentElement] | No | Ordered list of script elements |
| `scene_notes` | list[string] | No | Adaptation rationale for this scene |

**Design Rationale**: The `characters_present` and `settings_used` fields at the
act level serve as **quick-reference indexes**. A director or script editor can
glance at an act and immediately know who's in it and where it takes place, without
scanning through every scene's content.

Scene `description` and `scene_notes` serve different purposes:
- **description**: What happens (narrative summary)
- **scene_notes**: Why it was adapted this way (creative rationale)

This separation lets the author quickly understand the scene (description) and then
decide whether to accept or override the AI's adaptation choices (scene_notes).

---

## 7. Content Elements — The Script Building Blocks

### 7.1 Why an Ordered List?

A screenplay is **inherently sequential**: action line, dialogue, action line, dialogue,
transition. This schema represents that directly — `content` is an **ordered list of
typed elements**, not a dict keyed by line number or a flat text block.

Each element has a `type` field that acts as a **discriminator** — it determines what
other fields the element contains:

- `type: action` → has `text` and `characters_involved`
- `type: dialogue` → has `character_id`, `character_name`, `line`, `parenthetical`, `direction`
- `type: transition` → has `text`
- `type: note` → has `text`

This design is:
- **Type-safe**: A parser always knows what fields to expect
- **Extensible**: New types (`voiceover`, `montage`, `chorus`, `flashback`) can be added without breaking existing content
- **Human-readable**: The `type` field makes the structure obvious even to non-technical readers

### 7.2 `action` — Action & Description

```yaml
- type: action
  text: "JANE (30s, weathered coat) picks her way through debris. Her flashlight catches a glint of metal."
  characters_involved: ["char_001"]
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `type` | literal `"action"` | Yes | Element discriminator |
| `text` | string | Yes | Action/description in present tense |
| `characters_involved` | list[string] | No | Character IDs present in this action |

**Design Rationale**: `characters_involved` is an optional cross-reference, not a
display field. It lets tools answer "which scenes is char_001 in?" without parsing
the action text. The character name in the action text itself (e.g., "JANE") is
the display value — it follows the screenplay convention of ALL CAPS for character
introductions.

### 7.3 `dialogue` — Character Dialogue

```yaml
- type: dialogue
  character_id: "char_001"
  character_name: "JANE"
  line: "I know you're here."
  parenthetical: "(whispering, tense)"
  direction: null
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `type` | literal `"dialogue"` | Yes | Element discriminator |
| `character_id` | string (`char_\d{3}`) | Yes | Stable character ID of the speaker |
| `character_name` | string | Yes | Display name in the dialogue header |
| `line` | string | Yes | The spoken dialogue (no quotes) |
| `parenthetical` | string | No | Actor direction in parentheses |
| `direction` | string | No | Stage direction attached to this line |

**Design Rationale**: `character_id` is the machine reference; `character_name` is
the human-readable display. They can differ — the character might be defined as
"Elizabeth Bennet" but appear in dialogue headers as "LIZZY" for a particular scene
tone. Including both means the tool can always resolve the speaker's identity while
giving the author control over how they appear on the page.

The `parenthetical` is for **subtext and delivery** — "(wryly)", "(tense)",
"(under his breath)". These are standard in screenwriting. The `direction` field
is for **physical stage directions** attached to a specific line — "stands abruptly,"
"crosses to the window." When both are present, the direction typically comes
before the parenthetical.

### 7.4 `transition` — Scene Transitions

```yaml
- type: transition
  text: "SMASH CUT TO:"
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `type` | literal `"transition"` | Yes | Element discriminator |
| `text` | string | Yes | Transition text |

**Design Rationale**: Transitions are **pacing and editing cues**. They should be used
sparingly — most scenes don't need explicit transitions. The AI is instructed to add
them only when the narrative has a meaningful pacing beat (smash cut for surprise,
fade to black for finality, dissolve for time passage). Over-use of transitions is a
common novice screenwriting mistake, and the AI's conservatism here is intentional.

### 7.5 `note` — Adaptation Notes

```yaml
- type: note
  text: "[NOTE: This scene merges two separate conversations from Chapter 2. The original dinner table discussion and the later drawing room exchange are combined for pacing.]"
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `type` | literal `"note"` | Yes | Element discriminator |
| `text` | string | Yes | The adaptation note |

**Design Rationale**: Notes are **meta-commentary from the AI to the author**. They are
not part of the screenplay itself — they won't appear in a rendered PDF or FDX export.
They exist to explain **why** the AI made a particular adaptation choice:

- "I merged these two scenes for pacing."
- "I changed this dialogue's attribution because the original was ambiguous."
- "I converted this internal monologue to a voiceover — consider whether it works better as action."
- "This character's description is inferred from context; the novel never explicitly describes them."

Notes are the AI saying "here's what I did and why — feel free to override." They make
the adaptation process **transparent and collaborative** rather than opaque.

---

## 8. `uncertainty_flags` — Honest AI Limitations

### 8.1 Why Uncertainty Matters

Most AI tools present their output as if it were perfect. When the output is wrong
(and it will be wrong sometimes), the user discovers the error themselves — which
erodes trust and wastes time. This schema takes the opposite approach: **the AI
admits what it doesn't know.**

```yaml
uncertainty_flags:
  - type: ambiguous_speaker
    location: "1:3"
    detail: "The line 'I cannot believe it' could be spoken by Elizabeth or Jane based on context. Attributed to Elizabeth as the more likely speaker given the preceding paragraph."
    suggested_review: true

  - type: unclear_setting
    location: "2:1"
    detail: "The conversation appears to move from the garden to indoors without an explicit transition. Scene begins in the garden; the location shift is inferred."
    suggested_review: true
```

### 8.2 Uncertainty Types

| Type | Meaning | Author Should... |
|------|---------|------------------|
| `ambiguous_speaker` | Couldn't determine who is speaking | Check dialogue attribution |
| `unclear_setting` | Location/time is ambiguous | Verify or add slug line |
| `uncertain_chapter_boundary` | Chapter detection was uncertain | Confirm chapter split |
| `merged_scene` | Multiple scenes merged for pacing | Review scene boundaries |
| `low_confidence_attribution` | Dialogue attribution is a best guess | Confirm speaker identity |

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `type` | UncertaintyType enum | Yes | Category of uncertainty |
| `location` | string | Yes | Where in the script (format: "act:scene") |
| `detail` | string | Yes | What was uncertain and how it was resolved |
| `suggested_review` | boolean | Yes | Whether the author should review this |

**Design Rationale**: The `detail` field always includes **both** the uncertainty
and the AI's resolution. This is crucial — it doesn't just say "I wasn't sure about
something in scene 1:3." It says "I wasn't sure who spoke this line, so I attributed
it to Elizabeth because she was the last named speaker." The author can judge whether
the AI's guess was reasonable without re-reading the entire source chapter.

`suggested_review` defaults to `true` but can be set to `false` for minor issues
that are flagged for completeness but unlikely to matter. This lets the author
filter to only high-priority review items.

### 8.3 Design Principle: Failing Loudly

The alternative to uncertainty flags is **silent failure** — the AI guesses, gets it
wrong, and the author doesn't discover it until someone reads the script aloud and
realizes the wrong character is speaking. Uncertainty flags make failures **visible
and actionable**. They transform "the AI made a mistake" into "the AI flagged something
for me to check" — which is a fundamentally different user experience.

---

## 9. Complete Example

Below is an annotated, complete example showing a single-scene script with all
element types demonstrated:

```yaml
schema_version: "1.0"

metadata:
  title: "Pride and Prejudice — Screenplay Adaptation"
  author: "Jane Austen"
  source: "Pride and Prejudice (1813)"
  generated_by: "NovelToScript AI v0.1.0"
  generation_date: "2026-06-06T12:00:00Z"
  total_acts: 3
  total_scenes: 12
  processing_notes:
    - "Detected 3 chapters with English chapter markers"
    - "2 ambiguous dialogue attributions flagged for review"

characters:
  - id: char_001
    name: "Elizabeth Bennet"
    aliases: ["Lizzy", "Eliza", "Miss Bennet", "Miss Elizabeth"]
    role: protagonist
    description: "20 years old, intelligent and witty, with fine dark eyes that hold both mischief and judgment. Second eldest of five sisters."
    first_appearance:
      act: 1
      scene: 1
    relationships:
      - character_id: char_002
        type: family
        description: "Elder sister and closest confidante"
      - character_id: char_005
        type: romantic
        description: "Initial prejudice gives way to respect and love"
    arc_summary: "Overcomes prejudice against Darcy through self-reflection, learns to balance wit with wisdom."

  - id: char_002
    name: "Jane Bennet"
    aliases: ["Miss Jane", "the eldest Miss Bennet"]
    role: supporting
    description: "22 years old, exceptionally beautiful with a gentle, trusting nature. Elizabeth's dearest sister."
    relationships:
      - character_id: char_001
        type: family
        description: "Younger sister and closest confidante"

  - id: char_003
    name: "Mrs. Bennet"
    aliases: ["Mama", "Mrs. Bennet of Longbourn"]
    role: supporting
    description: "50s, anxious, excitable. Her singular obsession is marrying off her five daughters. Voice can be shrill when agitated."
    relationships:
      - character_id: char_001
        type: family
        description: "Mother — often exasperated by Elizabeth's independence"
    arc_summary: "Embodies the social pressures her daughters must navigate."

  - id: char_004
    name: "Mr. Bennet"
    aliases: ["Papa"]
    role: supporting
    description: "50s, dry wit, prefers his library to family drama. Fond of Elizabeth above his other daughters. Uses humor as armor against his wife's anxieties."
    relationships:
      - character_id: char_001
        type: family
        description: "Father — shares a special bond of wit with Elizabeth"

settings:
  - id: setting_001
    name: "Longbourn — Drawing Room"
    description: "Comfortable but not ostentatious. Morning sunlight streams through east-facing windows. Well-worn furniture suggests a family home lived in for generations. Faded wallpaper testifies to genteel financial strain."
    type: interior
    time_period: "Regency era (early 19th century)"
    appearances:
      - act: 1
      - scene: 1

acts:
  - act_number: 1
    title: "Chapter 1 — The Arrival at Netherfield"
    source_chapter: 1
    summary: "The Bennet family learns that Netherfield Park has been let to a wealthy young man, Mr. Bingley. Mrs. Bennet sees an opportunity; Mr. Bennet sees an opportunity to amuse himself at his family's expense."
    characters_present: ["char_001", "char_002", "char_003", "char_004"]
    settings_used: ["setting_001"]
    scenes:
      - scene_number: 1
        heading:
          type: slug_line
          text: "INT. LONGBOURN DRAWING ROOM - MORNING"
        setting_id: setting_001
        description: "Mr. Bennet teases his family about visiting Mr. Bingley, revealing he has already done so."
        content:
          - type: action
            text: "Morning light fills the comfortable drawing room. MRS. BENNET (50s, anxious energy poorly concealed) works at her needlepoint with unnecessary force. MR. BENNET (50s, expression of studied indifference) sits in his favorite armchair, a book open in his lap though his eyes aren't moving."
            characters_involved: ["char_003", "char_004"]

          - type: action
            text: "ELIZABETH BENNET (20, fine dark eyes that miss nothing) sits by the window, a letter in hand. JANE BENNET (22, serene beauty) occupies the settee nearby, embroidery in her lap."
            characters_involved: ["char_001", "char_002"]

          - type: dialogue
            character_id: char_003
            character_name: "MRS. BENNET"
            line: "My dear Mr. Bennet, have you heard that Netherfield Park is let at last?"
            parenthetical: "(eager, leaning forward in her chair)"

          - type: action
            text: "Mr. Bennet does not look up from his book. A long beat of silence. Mrs. Bennet's needlepoint grows more agitated."
            characters_involved: ["char_004", "char_003"]

          - type: dialogue
            character_id: char_004
            character_name: "MR. BENNET"
            line: "I have not."
            parenthetical: "(without looking up, the faintest trace of a smile)"

          - type: action
            text: "Elizabeth catches Jane's eye. A silent exchange — Jane's look says 'be patient.' Elizabeth's reply says 'here we go again.'"
            characters_involved: ["char_001", "char_002"]

          - type: dialogue
            character_id: char_003
            character_name: "MRS. BENNET"
            line: "But it is! Mrs. Long has just been here, and she told me all about it."
            parenthetical: "(waves her needlepoint for emphasis)"

          - type: action
            text: "Mr. Bennet turns a page he hasn't read. Silence stretches. Mrs. Bennet looks ready to explode."
            characters_involved: ["char_004", "char_003"]

          - type: dialogue
            character_id: char_003
            character_name: "MRS. BENNET"
            line: "Do you not want to know who has taken it?"
            parenthetical: "(voice rising, needlepoint now abandoned)"

          - type: dialogue
            character_id: char_004
            character_name: "MR. BENNET"
            line: "You want to tell me, and I have no objection to hearing it."
            parenthetical: "(closes his book with deliberate slowness)"

          - type: action
            text: "Elizabeth hides a smile behind her letter. Jane keeps her eyes fixed on her embroidery, but her needle has stopped moving."
            characters_involved: ["char_001", "char_002"]

          - type: note
            text: "[NOTE: The novel's famous ironic opening line ('It is a truth universally acknowledged...') is conveyed through Mr. Bennet's dry delivery and the visual irony of the scene rather than narration. This preserves the tone without voiceover.]"

          - type: note
            text: "[NOTE: Elizabeth and Jane's silent exchange is added — the novel describes their relationship but doesn't show it in this scene. Adding it establishes their bond visually.]"

        scene_notes:
          - "Preserved Austen's comedic timing through dialogue pacing and Mr. Bennet's strategic silences."
          - "Elizabeth and Jane's non-speaking presence in this scene establishes the sisterly dynamic for later scenes."

uncertainty_flags:
  - type: ambiguous_speaker
    location: "1:1"
    detail: "Mrs. Long's original recounting of Bingley's details is relayed secondhand through Mrs. Bennet. The exact words attributed to Mrs. Long vs. Mrs. Bennet's embellishments are ambiguous in the source text."
    suggested_review: true
```

---

## 10. Schema Versioning

The `schema_version` field at the root enables forward compatibility:

| Version Change | Example | Backward Compatible? |
|---------------|---------|---------------------|
| **Major** (1.0 → 2.0) | Fields removed or restructured | No — parsers should reject |
| **Minor** (1.0 → 1.1) | New optional fields added | Yes |
| **Patch** (1.0.0 → 1.0.1) | Documentation clarifications | Yes |

Parsers should check `schema_version` and either handle known versions or
report the version mismatch to the user with a clear message.

---

## 11. Comparison with Industry Formats

| Feature | NovelToScript YAML | Final Draft FDX | Fountain |
|---------|-------------------|-----------------|----------|
| **Human-readable** | Yes (plain YAML) | No (XML, requires app) | Yes (plain text) |
| **Machine-parseable** | Yes (any YAML parser) | Yes (XML parser) | Partially (regex-based) |
| **Character IDs** | Yes (stable, with aliases) | No (name strings only) | No |
| **Uncertainty tracking** | Yes (built-in) | No | No |
| **Deduplicated settings** | Yes (defined once) | No (per-scene) | No |
| **Adaptation notes** | Yes (inline NOTE elements) | No | Limited (/* comments */) |
| **Industry submission** | No (convert first) | Yes (native) | Yes (via converter) |
| **Version control friendly** | Yes (plain text diff) | No (binary XML) | Yes |

### 11.1 Intended Workflow

```
Novel (.txt)
    │
    ▼
NovelToScript AI (this tool)
    │
    ▼
YAML Script (.yaml)  ← YOU EDIT HERE
    │
    ▼
Convert to FDX/Fountain (future tool or manual)
    │
    ▼
Submit to production
```

The YAML format is the **editing format**. It contains information (character
profiles, uncertainty flags, adaptation notes, setting references) that standard
delivery formats don't capture. This information is invaluable during the
**adaptation and polishing phase** but isn't needed for final delivery.

Once the author is satisfied with the script, they can use a converter (to be
built as a separate tool) to produce a standard FDX or Fountain file for
submission to agents, producers, or competitions.

---

## 12. Field Reference

### 12.1 Script (Root)

| Field | Type | Required |
|-------|------|----------|
| `schema_version` | string | Yes |
| `metadata` | ScriptMetadata | Yes |
| `characters` | list[Character] | No |
| `settings` | list[Setting] | No |
| `acts` | list[Act] | No |
| `uncertainty_flags` | list[UncertaintyFlag] | No |

### 12.2 Content Element Types

| `type` value | Has fields | Purpose |
|-------------|-----------|---------|
| `action` | `text`, `characters_involved` | Visual description of what happens on screen |
| `dialogue` | `character_id`, `character_name`, `line`, `parenthetical?`, `direction?` | Spoken lines with attribution and delivery notes |
| `transition` | `text` | Editing/pacing cue between scenes |
| `note` | `text` | AI-to-author adaptation explanation |

### 12.3 Enums

| Enum | Values |
|------|--------|
| `CharacterRole` | `protagonist`, `antagonist`, `supporting`, `minor`, `cameo` |
| `SettingType` | `interior`, `exterior`, `abstract` |
| `RelationshipType` | `friend`, `enemy`, `family`, `mentor`, `romantic`, `rival`, `colleague`, `other` |
| `UncertaintyType` | `ambiguous_speaker`, `unclear_setting`, `uncertain_chapter_boundary`, `merged_scene`, `low_confidence_attribution` |

---

> **Schema Version**: 1.0
> **Last Updated**: 2026-06-06
> **Maintainer**: NovelToScript AI Team
>
> This schema is defined programmatically in `src/noveltoscript/schema/models.py`.
> The canonical source of truth is the Pydantic model definitions; this document
> is auto-generated from them by `src/noveltoscript/output/schema_doc.py` and
> enriched with design rationale.
