"""
TradeRoast Card Renderer — generates a shareable PNG trading card.
"""

from PIL import Image, ImageDraw, ImageFont
from typing import Optional
import os


# ── Color palette ────────────────────────────────────────────────────────────

BG = "#0a0a0f"
TITLE_PINK = "#ff2d78"
POS_GREEN = "#00ff88"
NEG_RED = "#ff4444"
WHITE = "#ffffff"
GRAY = "#888888"
DARK_PANEL = "#16161f"
PANEL_BORDER = "#2a2a3a"

SEVERITY_COLORS = {
    "mild": POS_GREEN,
    "medium": "#ffaa00",
    "brutal": NEG_RED,
    "legendary": "#aa44ff",
}

CARD_W, CARD_H = 1200, 675


# ── Helpers ──────────────────────────────────────────────────────────────────


def _hex(hex_str: str) -> tuple:
    """Convert '#rrggbb' to (r, g, b)."""
    h = hex_str.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _try_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Try loading a reasonable sans/mono font, fall back to default."""
    candidates = [
        # Common system sans-serif fonts
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-Bold.ttf" if bold else "/usr/share/fonts/truetype/ubuntu/Ubuntu-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf" if bold else "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    # Fall back to PIL default
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size) if bold else ImageFont.truetype("DejaVuSans.ttf", size)
    except Exception:
        return ImageFont.load_default()


def _draw_rounded_rect(draw: ImageDraw.ImageDraw, xy, radius, fill, outline=None):
    """Draw a rounded rectangle."""
    x0, y0, x1, y1 = xy
    # Clamp radius
    radius = min(radius, (x1 - x0) // 2, (y1 - y0) // 2)
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline)


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Word-wrap text to fit within max_width pixels."""
    lines = []
    # Handle explicit newlines first
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            lines.append("")
            continue
        words = paragraph.split()
        current_line = ""
        for word in words:
            test_line = f"{current_line} {word}".strip()
            bbox = font.getbbox(test_line)
            w = bbox[2] - bbox[0]
            if w <= max_width:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)
    return lines


def _draw_pill(draw: ImageDraw.ImageDraw, x, y, text, bg_color, font, text_color="#ffffff", pad_x=14, pad_y=5):
    """Draw a colored pill badge and return its width."""
    bbox = font.getbbox(text)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pw = tw + pad_x * 2
    ph = th + pad_y * 2
    _draw_rounded_rect(draw, (x, y, x + pw, y + ph), radius=ph // 2, fill=bg_color)
    draw.text((x + pad_x, y + pad_y - 2), text, font=font, fill=text_color)
    return pw


def _format_usd(val: float) -> str:
    """Format a USD value with sign and commas."""
    sign = "+" if val >= 0 else ""
    if abs(val) >= 1_000_000:
        return f"{sign}${val / 1_000_000:.1f}M"
    if abs(val) >= 1_000:
        return f"{sign}${val / 1_000:.1f}K"
    return f"{sign}${val:,.0f}"


def _format_pct(val: float) -> str:
    sign = "+" if val >= 0 else ""
    return f"{sign}{val:.1f}%"


# ── Main renderer ────────────────────────────────────────────────────────────


def render_card(metrics, roast_result, output_path: str) -> str:
    """
    Generate a 1200×675 shareable PNG card.

    Args:
        metrics: TradeMetrics dataclass (or compatible) with trading stats.
        roast_result: RoastResult dataclass with roast_text, severity, category.
        output_path: Where to save the PNG.

    Returns:
        The output_path string.
    """

    img = Image.new("RGB", (CARD_W, CARD_H), _hex(BG))
    draw = ImageDraw.Draw(img)

    # ── Fonts ────────────────────────────────────────────────────────────
    font_title = _try_font(32, bold=True)
    font_big = _try_font(72, bold=True)
    font_label = _try_font(18)
    font_stat_val = _try_font(28, bold=True)
    font_stat_label = _try_font(14)
    font_roast = _try_font(17)
    font_badge = _try_font(15, bold=True)
    font_category = _try_font(14)
    font_footer = _try_font(13)
    font_red_flag = _try_font(15)

    # ── Background gradient overlay (subtle) ─────────────────────────────
    for y in range(CARD_H):
        alpha = int(12 * (y / CARD_H))
        draw.line([(0, y), (CARD_W, y)], fill=(alpha, 0, alpha))

    # ── Top bar ──────────────────────────────────────────────────────────
    bar_h = 60
    draw.rectangle([(0, 0), (CARD_W, bar_h)], fill=_hex("#111118"))
    # Pink accent line
    draw.rectangle([(0, bar_h), (CARD_W, bar_h + 3)], fill=_hex(TITLE_PINK))

    # Title
    draw.text((30, 15), "🔥 TRADE ROAST", font=font_title, fill=_hex(WHITE))

    # Severity pill on the right of the bar
    severity = getattr(roast_result, "severity", "medium").lower()
    sev_color = SEVERITY_COLORS.get(severity, SEVERITY_COLORS["medium"])
    sev_text = severity.upper()
    pill_w = _draw_pill(
        draw,
        CARD_W - 200,
        15,
        f"🔥 {sev_text}",
        sev_color,
        font_badge,
        text_color=_hex(BG) if severity == "mild" else _hex(WHITE),
    )

    # ── Layout dimensions ────────────────────────────────────────────────
    left_x = 30
    right_x = int(CARD_W * 0.58)
    content_top = bar_h + 20
    content_bottom = CARD_H - 40

    # ── Left panel: Stats ───────────────────────────────────────────────
    panel_left = (left_x, content_top)
    panel_right = (right_x - 20, content_bottom)
    _draw_rounded_rect(draw, (panel_left[0], panel_left[1], panel_right[0], panel_right[1]),
                       radius=12, fill=_hex(DARK_PANEL), outline=_hex(PANEL_BORDER))

    inner_x = left_x + 20
    cur_y = content_top + 20

    # ── Big win rate number ─────────────────────────────────────────────
    win_rate = getattr(metrics, "win_rate", 0)
    wr_color = POS_GREEN if win_rate >= 50 else NEG_RED
    wr_text = f"{win_rate:.0f}%"
    draw.text((inner_x, cur_y), wr_text, font=font_big, fill=_hex(wr_color))
    # "WIN RATE" label below
    wr_bbox = font_big.getbbox(wr_text)
    wr_w = wr_bbox[2] - wr_bbox[0]
    draw.text((inner_x, cur_y + 85), "WIN RATE", font=font_label, fill=_hex(GRAY))
    cur_y += 115

    # ── Divider ─────────────────────────────────────────────────────────
    draw.line([(inner_x, cur_y), (panel_right[0] - 20, cur_y)], fill=_hex(PANEL_BORDER), width=1)
    cur_y += 15

    # ── Stats row ───────────────────────────────────────────────────────
    stats = [
        ("Total Trades", str(getattr(metrics, "total_trades", 0))),
        ("Volume", _format_usd(getattr(metrics, "total_volume_usd", 0))),
        ("PnL", _format_usd(getattr(metrics, "total_pnl_usd", 0))),
        ("ROI", _format_pct(getattr(metrics, "roi_percentage", 0))),
    ]

    stat_col_w = (panel_right[0] - inner_x - 20) // 2
    for i, (label, value) in enumerate(stats):
        col = i % 2
        row = i // 2
        sx = inner_x + col * stat_col_w
        sy = cur_y + row * 60

        # Color PnL and ROI based on sign
        if label in ("PnL", "ROI"):
            val = getattr(metrics, "total_pnl_usd" if label == "PnL" else "roi_percentage", 0)
            val_color = POS_GREEN if val >= 0 else NEG_RED
        else:
            val_color = WHITE

        draw.text((sx, sy), value, font=font_stat_val, fill=_hex(val_color))
        draw.text((sx, sy + 32), label, font=font_stat_label, fill=_hex(GRAY))

    cur_y += 135

    # ── Red flags section ───────────────────────────────────────────────
    draw.line([(inner_x, cur_y), (panel_right[0] - 20, cur_y)], fill=_hex(PANEL_BORDER), width=1)
    cur_y += 12

    draw.text((inner_x, cur_y), "🚩 RED FLAGS", font=font_stat_label, fill=_hex(NEG_RED))
    cur_y += 25

    red_flags = [
        ("FOMO Buys", getattr(metrics, "fomo_buys", 0)),
        ("Rugs", getattr(metrics, "rug_count", 0)),
        ("Panic Sells", getattr(metrics, "panic_sells", 0)),
        ("Buy High/Sell Low", getattr(metrics, "buy_high_sell_low_count", 0)),
    ]

    for i, (label, count) in enumerate(red_flags):
        col = i % 2
        row = i // 2
        rx = inner_x + col * stat_col_w
        ry = cur_y + row * 42
        draw.text((rx, ry), str(count), font=font_stat_val, fill=_hex(NEG_RED))
        draw.text((rx + 35, ry + 8), label, font=font_red_flag, fill=_hex(GRAY))

    # ── Right panel: Roast ──────────────────────────────────────────────
    rp_left = right_x
    rp_top = content_top
    rp_right = CARD_W - 30
    rp_bottom = content_bottom

    _draw_rounded_rect(draw, (rp_left, rp_top, rp_right, rp_bottom),
                       radius=12, fill=_hex(DARK_PANEL), outline=_hex(PANEL_BORDER))

    inner_rx = rp_left + 20
    inner_ry = rp_top + 20
    text_max_w = rp_right - inner_rx - 20

    # Severity badge
    sev_label = severity.upper()
    _draw_pill(draw, inner_rx, inner_ry, f"🔥 {sev_label}", sev_color, font_badge,
               text_color=_hex(BG) if severity == "mild" else _hex(WHITE))
    inner_ry += 40

    # Roast text (wrapped)
    roast_text = getattr(roast_result, "roast_text", "No roast available.")
    wrapped = _wrap_text(roast_text, font_roast, text_max_w)

    line_height = 22
    max_lines = (rp_bottom - inner_ry - 40) // line_height
    visible_lines = wrapped[:max_lines]
    if len(wrapped) > max_lines:
        visible_lines[-1] = visible_lines[-1][:-3] + "..."

    for line in visible_lines:
        draw.text((inner_rx, inner_ry), line, font=font_roast, fill=_hex(WHITE))
        inner_ry += line_height

    # Category tag
    category = getattr(roast_result, "category", "general")
    _draw_pill(draw, inner_rx, rp_bottom - 35, f"#{category}", _hex("#2a2a3a"), font_category, text_color=_hex(GRAY))

    # ── Bottom bar ──────────────────────────────────────────────────────
    draw.rectangle([(0, CARD_H - 35), (CARD_W, CARD_H)], fill=_hex("#111118"))
    draw.text((CARD_W // 2 - 40, CARD_H - 28), "roast.trade", font=font_footer, fill=_hex(GRAY))

    # ── Save ────────────────────────────────────────────────────────────
    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)
    img.save(output_path, "PNG")
    return output_path
