"""
Share card: a PNG summing up the market pay range for a role in a state.

Only market data goes on the card by default. Personal figures (the
resume score) appear only when the user opts in.
"""

from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

# 1200x630 is the preview size LinkedIn, X and most chat apps use.
WIDTH, HEIGHT = 1200, 630
MARGIN = 72

BACKGROUND = "#0f172a"
ACCENT = "#257de0"
TEXT = "#f8fafc"
MUTED = "#94a3b8"


def format_range(low, high, dash="–"):
    """62_400, 78_100 -> '$62–78K'."""
    return f"${round(low / 1000)}{dash}{round(high / 1000)}K"


def _font(size):
    return ImageFont.load_default(size=size)


def _fit(draw, text, size, max_width):
    """Largest font up to `size` at which `text` fits in max_width."""
    while size > 20:
        font = _font(size)
        if draw.textlength(text, font=font) <= max_width:
            return font
        size -= 4
    return _font(size)


def make_share_card(role, state, low, high, occupation, source,
                    label="Market Range",
                    description="Middle 50% of annual pay",
                    resume_score=None):
    """Render the card and return PNG bytes."""
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    text_width = WIDTH - 2 * MARGIN

    draw.rectangle([0, 0, 16, HEIGHT], fill=ACCENT)

    draw.text(
        (MARGIN, 64),
        f"{label.upper()} · {state.upper()}",
        font=_font(30),
        fill=ACCENT
    )
    draw.text(
        (MARGIN, 112),
        role,
        font=_fit(draw, role, 64, text_width),
        fill=TEXT
    )
    draw.text(
        (MARGIN, 210),
        # Pillow's built-in font has no en dash glyph.
        format_range(low, high, dash="-"),
        font=_font(150),
        fill=TEXT
    )
    draw.text(
        (MARGIN, 385),
        description,
        font=_fit(draw, description, 34, text_width),
        fill=MUTED
    )

    if resume_score is not None:
        draw.text(
            (MARGIN, 440),
            f"My resume score: {resume_score:g}/10",
            font=_font(34),
            fill=ACCENT
        )

    footer = f"Source: {source} · occupation: {occupation}"
    draw.text(
        (MARGIN, 530),
        footer,
        font=_fit(draw, footer, 24, text_width),
        fill=MUTED
    )
    draw.text(
        (MARGIN, 566),
        "Made with CareerIQ",
        font=_font(24),
        fill=MUTED
    )

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
