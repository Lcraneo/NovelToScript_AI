"""
Shared test fixtures for NovelToScript AI test suite.
"""

from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    """Path to the test fixtures directory."""
    return FIXTURES_DIR


@pytest.fixture
def sample_novel_3ch() -> str:
    """Load the 3-chapter sample novel fixture."""
    path = FIXTURES_DIR / "sample_novel_3ch.txt"
    if path.exists():
        return path.read_text(encoding="utf-8")
    # Return inline sample if file doesn't exist yet
    return _build_inline_3ch_novel()


@pytest.fixture
def sample_novel_3ch_path(tmp_path: Path) -> Path:
    """Create a temporary file with sample novel content."""
    content = _build_inline_3ch_novel()
    path = tmp_path / "sample_novel.txt"
    path.write_text(content, encoding="utf-8")
    return path


def _build_inline_3ch_novel() -> str:
    """Build a minimal 3-chapter novel for testing."""
    return """Chapter 1: The Stranger Arrives

The old warehouse on Pier 17 had seen better days. Rain hammered against the rusted
roof as Jane Chen picked her way through the debris. Her flashlight beam cut through
the darkness, catching motes of dust suspended in the air like frozen stars.

"I know you're here," she said, her voice barely above a whisper.

Silence. Then, from somewhere in the shadows, a footstep. Jane's free hand moved to
the pocket of her weathered coat, fingers brushing against cold metal.

Marcus Webb emerged slowly, hands raised in mock surrender. His expensive suit was
rumpled, his tie loosened — a rare crack in his usually impeccable appearance.

"Took you long enough," he said. His smile didn't reach his eyes.

"You left a trail a child could follow." Jane swept her flashlight across the
warehouse. Crates stamped with Blackthorn Industries logos lined the walls. "Arms
dealing, Marcus? This is low, even for you."

Marcus laughed, but it was hollow. "You think I had a choice? After what happened
in Shanghai—"

"Don't." Jane's voice cut like a blade. "You made your choices. Now I'm making mine."

She pulled her hand from her pocket. Not a weapon — a flash drive. "Everything is
on here. Shipping manifests, financial records, the Shanghai operation. It's over."

Marcus stared at the drive. When he spoke again, his voice had changed — quieter,
almost pleading. "You don't understand what they'll do to me."

Jane met his eyes. For a moment, something flickered between them — ten years of
history, partnership, betrayal.

"Maybe I don't care."

Chapter 2: The Safe House

Miles away, in a cramped apartment above a laundromat, Dr. Sarah Webb sorted through
medical records by lamplight. Her brother's face stared up at her from a photograph
clipped to the folder — younger, smiling, before Blackthorn got its hooks into him.

Her phone buzzed. A text from an unknown number: "It's done. Meet at the usual place. —J"

Sarah allowed herself a small breath of relief. Jane had come through. She always did.

The apartment door rattled. Sarah froze. Three sharp knocks — not the code. She
swept the files into a duffel bag and moved to the back window.

The door splintered inward. Two men in dark tactical gear filled the frame.

"Dr. Webb." The taller one's voice was flat, professional. "We have questions about
your brother's recent activities."

Sarah's hand found the window latch. "I don't know what you're talking about."

"Your brother is in possession of company property. Very valuable property." The man
took a step forward. "We believe you know where he is."

"I haven't spoken to Marcus in six months."

The man smiled — a thin, humorless line. "That's not what our surveillance suggests."

Sarah threw the window open and dropped. She hit the fire escape two floors below,
the impact jarring through her knees. Above her, shouts. Below her, the alley was dark.

She ran.

Chapter 3: Reunion at Dawn

Dawn broke over the harbor, painting the water in shades of copper and ash. Jane
stood at the end of the pier, watching a cargo ship inch toward the horizon. The
flash drive felt heavy in her pocket — heavier than it should, for something so small.

Footsteps on the wooden planks behind her. She didn't turn.

"You're late," she said.

Sarah emerged from the morning mist, duffel bag clutched to her chest, a bruise
darkening her cheekbone. "I ran into some of Marcus's friends."

Jane turned then, her eyes finding the bruise. Something hard set in her jaw.
"They found the safe house."

"They found me." Sarah set down the duffel. "But I got out with the files. All of
Marcus's medical research, the trial data, the patient records Blackthorn buried."

"Good." Jane pulled the flash drive from her pocket. "Between this and your files,
we have enough to bring down the entire operation."

"And Marcus?"

The question hung between them. Sarah's brother. Jane's former partner. The man
who had betrayed them both in different ways.

"He made his choices," Jane said quietly. "But maybe... maybe there's a way to give
him a chance. If he's willing to testify."

Sarah nodded slowly. "He's not evil, Jane. He's just... lost."

A cargo horn sounded across the water. Somewhere in the city behind them, sirens
began to wail — getting closer.

Jane allowed herself the smallest of smiles. "Then let's go find him before they do."
"""
