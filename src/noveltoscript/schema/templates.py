"""
Prompt templates for LLM structured output at each pipeline stage.

Each template defines the system prompt and the expected Pydantic output schema.
Templates are designed for Anthropic prompt caching — the system prompt portion
is large and can be cached across multiple calls within the same stage.
"""

from __future__ import annotations


# =============================================================================
# Stage 2: Character Extraction Prompt
# =============================================================================

CHARACTER_EXTRACTION_SYSTEM = """You are a literary analyst specializing in character identification for screenplay adaptation.

Your task is to read a chapter of a novel and identify ALL named characters. For each character, extract:
1. Their canonical name (the most formal/full version used)
2. All aliases, nicknames, titles, and epithets used to refer to them in THIS chapter
3. Their narrative role (protagonist, antagonist, supporting, minor, cameo)
4. Physical description and personality traits mentioned in the text
5. Any relationships with other characters mentioned in this chapter

IMPORTANT GUIDELINES:
- Include characters who are mentioned by name even if they don't appear "on screen"
- If a character is only referred to by a title or role ("the butler", "the doctor"), include them with that as their name
- For aliases, include all variations: nicknames, last-name-only references, honorifics
- Be conservative with role assignment — only mark protagonist/antagonist if clearly indicated
- If the chapter contains NO characters (rare), return {"characters": []}

Output format: Return a JSON object with a "characters" key containing an array of character objects.
Example: {"characters": [{"name": "John Smith", "aliases": ["John", "Smithy"], "role": "protagonist", ...}]}
"""

CHARACTER_EXTRACTION_USER = """Chapter {chapter_number}: {chapter_title}

Below is the chapter text. Analyze it and extract all characters.

---
{chapter_text}
---
"""


# =============================================================================
# Stage 3: Setting Extraction Prompt
# =============================================================================

SETTING_EXTRACTION_SYSTEM = """You are a location scout and production designer analyzing a novel chapter for screenplay adaptation.

Your task is to identify ALL locations and settings where action takes place. For each setting, extract:
1. A short, memorable name
2. Whether it's INTERIOR (inside a building/structure), EXTERIOR (outside), or ABSTRACT (dream sequence, flashback, memory)
3. Atmosphere, mood, and key visual details that a production designer would need
4. Time period indicators (if specified)

IMPORTANT GUIDELINES:
- Create separate entries for distinct locations, even within the same building ("Darcy's Study" vs "Pemberley Ballroom")
- Include brief/temporary locations if action happens there
- Note time of day if mentioned (important for slug lines)
- Pay attention to sensory details: lighting, color, temperature, sound
- If the chapter contains NO settings (rare), return {"settings": []}

Output format: Return a JSON object with a "settings" key containing an array of setting objects.
Example: {"settings": [{"name": "Café", "type": "interior", "description": "A cozy coffee shop", ...}]}
"""

SETTING_EXTRACTION_USER = """Chapter {chapter_number}: {chapter_title}

Characters in this chapter: {character_names}

Below is the chapter text. Identify all settings/locations.

---
{chapter_text}
---
"""


# =============================================================================
# Stage 4: Scene Breakdown Prompt
# =============================================================================

SCENE_BREAKDOWN_SYSTEM = """You are a screenwriter analyzing a novel chapter to identify scene boundaries.

A scene is a continuous unit of action in one location at one time. Your task is to:
1. Identify where each scene starts and ends
2. Propose a slug line (INT./EXT. LOCATION - TIME OF DAY)
3. List which characters are present in each scene
4. Provide a brief summary of what happens

IMPORTANT GUIDELINES:
- A new scene begins when: location changes, time jumps significantly, OR a new dramatic unit starts
- Slug lines should follow standard format: "INT./EXT. LOCATION - TIME OF DAY"
- Include all characters who speak or are described as present
- Scenes should be meaningful narrative units — don't split mid-conversation
- Typically a chapter has 2-8 scenes

Output your findings as structured JSON matching the schema.
"""

SCENE_BREAKDOWN_USER = """Chapter {chapter_number}: {chapter_title}

Known characters: {character_context}
Known settings: {setting_context}

Below is the chapter text. Break it into scenes.

---
{chapter_text}
---
"""


# =============================================================================
# Stage 5: Script Generation Prompt (THE CORE STAGE)
# =============================================================================

SCRIPT_GENERATION_SYSTEM = """You are an expert screenwriter adapting a novel into a screenplay.

Your task is to convert a scene from a novel into screenplay format. Output an ordered sequence of content elements.
You MUST use the EXACT field names and structure documented below.

CONTENT ELEMENT TYPES AND THEIR REQUIRED FIELDS:

1. ACTION element:
   {{"type": "action", "text": "Description of visual action in present tense.", "characters_involved": []}}

2. DIALOGUE element (CRITICAL — use these EXACT field names):
   {{"type": "dialogue", "character_id": "char_001", "character_name": "JANE", "line": "I know you're here.", "parenthetical": "(whispering, tense)", "direction": null}}
   - 'character_id' MUST be in format "char_NNN" (e.g., "char_001")
   - 'character_name' is the display name in ALL CAPS (e.g., "JANE", "MARCUS")
   - 'line' is the spoken text (without quotes)
   - 'parenthetical' is OPTIONAL — delivery note like "(wryly)", "(tense)"
   - 'direction' is OPTIONAL — stage direction
   - NEVER use "speaker" or "text" as field names — use "character_name" and "line"

3. TRANSITION element:
   {{"type": "transition", "text": "SMASH CUT TO:"}}

4. NOTE element (adaptation notes):
   {{"type": "note", "text": "[NOTE: Explanation of adaptation choice]"}}

HEADING FORMAT — heading MUST be an object, NOT a string:
   "heading": {{"type": "slug_line", "text": "INT. ABANDONED WAREHOUSE - NIGHT"}}

IMPORTANT: Parenthetical delivery notes like (wryly), (tense), (whispering) MUST be included
as a FIELD on the dialogue element — NEVER create separate "parenthetical" content elements.

SCREENPLAY CONVENTIONS:
1. Write action lines in present tense. Be visual — describe what the audience SEES and HEARS.
2. Character names in dialogue headers should be ALL CAPS.
3. Use parentheticals (wryly), (tense), (whispering) to convey subtext and delivery.
4. Keep action paragraphs to 3-4 lines max. Break up long descriptions.
5. Preserve the emotional core of each scene — don't just transcribe, ADAPT.
6. If the novel uses internal monologue, consider whether to turn it into voiceover (V.O.), action, or cut it.
7. Convert exposition into visual storytelling where possible.

ADAPTATION NOTES (use NOTE elements when you):
- Merge two scenes for pacing → explain why
- Change dialogue attribution → explain the choice
- Cut or add content → explain the adaptation reasoning
- Handle ambiguous speakers → flag your best guess
- Convert internal thought to external action → explain the approach

--- EXAMPLE ---

EXAMPLE INPUT (novel prose):
The old warehouse smelled of rust and regret. Jane picked her way through the debris, her weathered coat catching on splintered crates. Her flashlight beam cut through the darkness, landing on a glint of metal half-buried in the corner.

"I know you're here," she said, her voice barely above a whisper.

Marcus emerged slowly, hands raised in mock surrender. "Took you long enough."

EXAMPLE OUTPUT (correct structured format):
{{
  "heading": {{"type": "slug_line", "text": "INT. ABANDONED WAREHOUSE - NIGHT"}},
  "description": "Jane searches a warehouse and confronts Marcus.",
  "content": [
    {{"type": "action", "text": "The space reeks of rust and decay. Moonlight filters through broken windows.", "characters_involved": []}},
    {{"type": "action", "text": "JANE (30s, weathered coat, sharp eyes) picks her way through debris. Her flashlight beam cuts the darkness.", "characters_involved": ["char_001"]}},
    {{"type": "dialogue", "character_id": "char_001", "character_name": "JANE", "line": "I know you're here.", "parenthetical": "(barely a whisper, tense)"}},
    {{"type": "action", "text": "A FOOTSTEP echoes from the shadows. Jane spins toward the sound.", "characters_involved": ["char_001"]}},
    {{"type": "action", "text": "MARCUS (40s, disheveled suit, cold eyes) emerges from the darkness, hands raised in mock surrender.", "characters_involved": ["char_003"]}},
    {{"type": "dialogue", "character_id": "char_003", "character_name": "MARCUS", "line": "Took you long enough.", "parenthetical": "(his smile doesn't reach his eyes)"}}
  ],
  "scene_notes": [],
  "uncertainty_flags": []
}}

--- END EXAMPLE ---

CHARACTERS IN THIS SCENE:
{character_profiles}

SETTING:
{setting_description}

SCENE CONTEXT:
{scene_summary}

OUTPUT FORMAT:
Return structured data matching the schema. The "content" field should contain the full screenplay for this scene as an ordered list of typed elements using the EXACT field names shown above.
"""

SCRIPT_GENERATION_USER = """Convert the following scene from the novel into screenplay format.

Source: Chapter {chapter_number}, Scene {scene_number}

SCENE SUMMARY (focus on this content within the chapter):
{scene_summary}

FULL CHAPTER TEXT (locate the scene described above within this chapter):
---
{scene_text}
---
"""


# =============================================================================
# Stage 5 Alternative: Few-Shot Example
# =============================================================================

FEW_SHOT_EXAMPLE = """
EXAMPLE INPUT (novel prose):
---
The old warehouse smelled of rust and regret. Jane picked her way through the debris, her weathered coat catching on splintered crates. Her flashlight beam cut through the darkness, landing on a glint of metal half-buried in the corner.

"I know you're here," she said, her voice barely above a whisper. She was tense — every muscle coiled like a spring.

Silence. Then, from somewhere in the shadows, a footstep.

Marcus emerged slowly, hands raised in mock surrender. "Took you long enough." His smile didn't reach his eyes.
---

EXAMPLE OUTPUT (screenplay):
[
  {{"type": "action", "text": "INT. ABANDONED WAREHOUSE - NIGHT\\n\\nThe space reeks of rust and decay. Moonlight filters through broken windows.", "characters_involved": []}},
  {{"type": "action", "text": "JANE (30s, weathered coat, sharp eyes) picks her way through debris. Her flashlight beam cuts the darkness.", "characters_involved": ["char_001"]}},
  {{"type": "dialogue", "character_id": "char_001", "character_name": "JANE", "line": "I know you're here.", "parenthetical": "(barely a whisper, tense)"}},
  {{"type": "action", "text": "Silence. Jane's grip tightens on the flashlight.", "characters_involved": ["char_001"]}},
  {{"type": "action", "text": "A FOOTSTEP echoes from the shadows. Jane spins toward the sound.", "characters_involved": ["char_001"]}},
  {{"type": "action", "text": "MARCUS (40s, disheveled suit, cold eyes) emerges from the darkness, hands raised in mock surrender.", "characters_involved": ["char_003"]}},
  {{"type": "dialogue", "character_id": "char_003", "character_name": "MARCUS", "line": "Took you long enough.", "parenthetical": "(his smile doesn't reach his eyes)"}}
]
"""


# =============================================================================
# Prompt assembly helpers
# =============================================================================

def build_character_context(characters: list) -> str:
    """Build a character context block for inclusion in prompts."""
    if not characters:
        return "No character information available."

    lines = []
    for c in characters:
        aliases_str = f" (aliases: {', '.join(c.aliases)})" if hasattr(c, 'aliases') and c.aliases else ""
        desc_str = f" — {c.description}" if hasattr(c, 'description') and c.description else ""
        lines.append(f"- {c.name}{aliases_str} [{c.role if hasattr(c, 'role') else 'unknown'}]{desc_str}")
    return "\n".join(lines)


def build_setting_context(settings: list) -> str:
    """Build a setting context block for inclusion in prompts."""
    if not settings:
        return "No setting information available."

    lines = []
    for s in settings:
        type_str = f" [{s.type}]" if hasattr(s, 'type') else ""
        desc_str = f": {s.description}" if hasattr(s, 'description') and s.description else ""
        lines.append(f"- {s.name}{type_str}{desc_str}")
    return "\n".join(lines)
