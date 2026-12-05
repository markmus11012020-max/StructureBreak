"""Build a print-ready PDF version of the technical specification.

Usage:
    python scripts/build_tz_pdf.py

Requires:
    pip install -e ".[docs]"
"""

from __future__ import annotations

import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "TZ_StructureBreak.md"
OUTPUT = ROOT / "TZ_StructureBreak.pdf"

PAGE_WIDTH, PAGE_HEIGHT = A4
LEFT = RIGHT = 15 * mm
TOP = 20 * mm
BOTTOM = 18 * mm
CONTENT_WIDTH = PAGE_WIDTH - LEFT - RIGHT

DARK = colors.HexColor("#0e2238")
ACCENT = colors.HexColor("#1f6f8b")
MUTED = colors.HexColor("#7a8798")
BORDER = colors.HexColor("#c7d2df")
SOFT = colors.HexColor("#fafbfd")
HEADER_BG = colors.HexColor("#eaf0f6")
CODE_BG = colors.HexColor("#f4f6f8")
CODE_BORDER = colors.HexColor("#d8e0e9")
QUOTE_BG = colors.HexColor("#fbf7ee")
QUOTE_BORDER = colors.HexColor("#c58a1a")


def register_fonts() -> None:
    fonts = {
        "Arial": ("arial.ttf", None),
        "Arial-Bold": ("arialbd.ttf", None),
        "Arial-Italic": ("ariali.ttf", None),
        "Arial-BoldItalic": ("arialbi.ttf", None),
        "Consolas": ("consola.ttf", None),
        "Consolas-Bold": ("consolab.ttf", None),
    }
    for name, (filename, _) in fonts.items():
        path = Path("C:/Windows/Fonts") / filename
        if not path.exists():
            raise SystemExit(f"font not found: {path}")
        pdfmetrics.registerFont(TTFont(name, str(path)))
    registerFontFamily(
        "Arial",
        normal="Arial",
        bold="Arial-Bold",
        italic="Arial-Italic",
        boldItalic="Arial-BoldItalic",
    )
    registerFontFamily("Consolas", normal="Consolas", bold="Consolas-Bold")


register_fonts()

STYLES = {
    "body": ParagraphStyle(
        "Body",
        fontName="Arial",
        fontSize=9.1,
        leading=12.2,
        alignment=TA_JUSTIFY,
        spaceAfter=4,
        textColor=colors.HexColor("#182230"),
    ),
    "body_left": ParagraphStyle(
        "BodyLeft",
        fontName="Arial",
        fontSize=9.1,
        leading=12.2,
        alignment=TA_LEFT,
        spaceAfter=4,
        textColor=colors.HexColor("#182230"),
    ),
    "h2": ParagraphStyle(
        "H2",
        fontName="Arial-Bold",
        fontSize=14,
        leading=17,
        spaceBefore=0,
        spaceAfter=4,
        textColor=DARK,
        keepWithNext=1,
    ),
    "h3": ParagraphStyle(
        "H3",
        fontName="Arial-Bold",
        fontSize=11,
        leading=14,
        spaceBefore=10,
        spaceAfter=4,
        textColor=colors.HexColor("#14506a"),
        keepWithNext=1,
    ),
    "h4": ParagraphStyle(
        "H4",
        fontName="Arial-Bold",
        fontSize=9.8,
        leading=12.5,
        spaceBefore=8,
        spaceAfter=3,
        textColor=colors.HexColor("#14506a"),
        keepWithNext=1,
    ),
    "bullet": ParagraphStyle(
        "Bullet",
        fontName="Arial",
        fontSize=9.1,
        leading=12.2,
        alignment=TA_LEFT,
        leftIndent=14,
        bulletIndent=3,
        spaceAfter=2,
        textColor=colors.HexColor("#182230"),
    ),
    "code": ParagraphStyle(
        "Code",
        fontName="Consolas",
        fontSize=7.2,
        leading=8.8,
        backColor=CODE_BG,
        borderColor=CODE_BORDER,
        borderWidth=0.5,
        borderPadding=5,
        spaceBefore=4,
        spaceAfter=6,
        textColor=colors.HexColor("#1f2d3d"),
    ),
    "quote": ParagraphStyle(
        "Quote",
        fontName="Arial",
        fontSize=8.9,
        leading=12,
        leftIndent=8,
        rightIndent=4,
        backColor=QUOTE_BG,
        borderColor=QUOTE_BORDER,
        borderWidth=0,
        borderPadding=5,
        spaceBefore=4,
        spaceAfter=6,
        textColor=colors.HexColor("#4a3b20"),
    ),
    "table_header": ParagraphStyle(
        "TableHeader",
        fontName="Arial-Bold",
        fontSize=7.4,
        leading=9.2,
        textColor=DARK,
    ),
    "table_cell": ParagraphStyle(
        "TableCell",
        fontName="Arial",
        fontSize=7.4,
        leading=9.2,
        textColor=colors.HexColor("#182230"),
    ),
    "toc_title": ParagraphStyle(
        "TocTitle",
        fontName="Arial-Bold",
        fontSize=16,
        leading=20,
        textColor=DARK,
        spaceAfter=10,
    ),
    "cover_kicker": ParagraphStyle(
        "CoverKicker",
        fontName="Arial-Bold",
        fontSize=9,
        leading=12,
        textColor=ACCENT,
        spaceAfter=10,
    ),
    "cover_title": ParagraphStyle(
        "CoverTitle",
        fontName="Arial-Bold",
        fontSize=40,
        leading=44,
        textColor=DARK,
        spaceAfter=8,
    ),
    "cover_subtitle": ParagraphStyle(
        "CoverSubtitle",
        fontName="Arial",
        fontSize=13,
        leading=18,
        textColor=colors.HexColor("#3f5063"),
        spaceAfter=18,
    ),
    "cover_label": ParagraphStyle(
        "CoverLabel",
        fontName="Arial",
        fontSize=8.6,
        leading=12,
        textColor=MUTED,
    ),
    "cover_value": ParagraphStyle(
        "CoverValue",
        fontName="Arial",
        fontSize=8.6,
        leading=12,
        textColor=DARK,
    ),
    "cover_note": ParagraphStyle(
        "CoverNote",
        fontName="Arial",
        fontSize=8.2,
        leading=12.2,
        textColor=colors.HexColor("#6b7787"),
    ),
    "cover_footer": ParagraphStyle(
        "CoverFooter",
        fontName="Arial",
        fontSize=7.5,
        leading=10,
        textColor=MUTED,
    ),
}


class TZDocTemplate(BaseDocTemplate):
    def __init__(self, filename: str, **kwargs) -> None:
        super().__init__(filename, **kwargs)
        self._toc_counter = 0

    def afterFlowable(self, flowable) -> None:
        if not isinstance(flowable, Paragraph):
            return
        style = flowable.style.name
        if style not in {"H2", "H3"}:
            return
        level = 0 if style == "H2" else 1
        text = flowable.getPlainText()
        self._toc_counter += 1
        key = f"toc-{self._toc_counter}"
        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(text, key, level=level, closed=False)
        self.notify("TOCEntry", (level, text, self.page))


def body_page(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Arial", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(LEFT, PAGE_HEIGHT - 12 * mm, "StructureBreak · Техническое задание")
    canvas.drawRightString(PAGE_WIDTH - RIGHT, PAGE_HEIGHT - 12 * mm, "v1.0 · 05.12.2026")
    canvas.setStrokeColor(colors.HexColor("#d5dee8"))
    canvas.setLineWidth(0.4)
    canvas.line(LEFT, PAGE_HEIGHT - 14 * mm, PAGE_WIDTH - RIGHT, PAGE_HEIGHT - 14 * mm)
    canvas.setFont("Arial", 8)
    canvas.setFillColor(MUTED)
    canvas.drawCentredString(PAGE_WIDTH / 2, 10 * mm, f"Стр. {doc.page}")
    canvas.restoreState()


def cover_page(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFillColor(ACCENT)
    canvas.rect(0, PAGE_HEIGHT - 9 * mm, PAGE_WIDTH, 9 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.HexColor("#eef3f7"))
    canvas.rect(0, 0, PAGE_WIDTH, 7 * mm, fill=1, stroke=0)
    canvas.restoreState()


def cover_story() -> list:
    story: list = [Spacer(1, 26 * mm)]
    story.append(Paragraph("ТЕХНИЧЕСКОЕ ЗАДАНИЕ · v1.0", STYLES["cover_kicker"]))
    story.append(Paragraph("StructureBreak", STYLES["cover_title"]))
    story.append(
        Paragraph(
            "Торговый комплекс для USDT-M фьючерсов Binance: "
            "BOS/CHoCH, профиль объёма, детерминированное ядро, "
            "ИИ-ассистент и HITL",
            STYLES["cover_subtitle"],
        )
    )

    meta_rows = [
        ("Документ", "Техническое задание"),
        ("Версия", "1.0"),
        ("Дата", "05.12.2026"),
        ("Статус", "Рабочая версия, согласована с Заказчиком"),
        ("Репозиторий", "github.com/markmus11012020-max/StructureBreak"),
        ("Инструменты", "BTCUSDT · PAXGUSDT · USDT-M perpetual"),
    ]
    meta = Table(
        [
            [
                Paragraph(label, STYLES["cover_label"]),
                Paragraph(value, STYLES["cover_value"]),
            ]
            for label, value in meta_rows
        ],
        colWidths=[38 * mm, CONTENT_WIDTH - 38 * mm],
    )
    meta.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LINEABOVE", (0, 0), (-1, 0), 1.2, ACCENT),
                ("LINEBELOW", (0, -1), (-1, -1), 0.5, BORDER),
            ]
        )
    )
    story.append(meta)
    story.append(Spacer(1, 12 * mm))

    note = Table(
        [
            [
                Paragraph(
                    "Документ описывает функциональные и нефункциональные требования, "
                    "архитектуру, стратегию, HITL, ИИ-агента, мультитенантность и порядок приёмки. "
                    "Не является инвестиционной рекомендацией. Торговля фьючерсами связана "
                    "с риском потери средств.",
                    STYLES["cover_note"],
                )
            ]
        ],
        colWidths=[CONTENT_WIDTH],
    )
    note.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), QUOTE_BG),
                ("LINEBEFORE", (0, 0), (0, -1), 2.5, QUOTE_BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(note)
    story.append(Spacer(1, 34 * mm))
    story.append(Paragraph("StructureBreak · confidential · 2026", STYLES["cover_footer"]))
    return story


def inline(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(
        r"`([^`]+)`",
        r'<font name="Consolas" size="8">\1</font>',
        text,
    )
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<link href="\2">\1</link>', text)
    return text


def split_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_separator(row: list[str]) -> bool:
    return bool(row) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in row)


def table_widths(header: list[str], ncols: int) -> list[float]:
    lower = [cell.lower() for cell in header]
    if ncols == 3 and (
        (lower and lower[0] in {"id", "№"}) or "приоритет" in " ".join(lower)
    ):
        weights = [0.14, 0.74, 0.12]
    elif ncols == 2:
        weights = [0.36, 0.64]
    elif ncols == 4:
        weights = [0.18, 0.22, 0.32, 0.28]
    else:
        weights = [1.0 / ncols] * ncols
    return [CONTENT_WIDTH * weight for weight in weights]


def make_table(header: list[str], rows: list[list[str]]) -> Table:
    ncols = max(len(header), max((len(row) for row in rows), default=0))
    header = header + [""] * (ncols - len(header))
    normalized: list[list[str]] = []
    for row in rows:
        row = row + [""] * (ncols - len(row))
        normalized.append(row[:ncols])

    data = [[Paragraph(inline(cell), STYLES["table_header"]) for cell in header]]
    for row in normalized:
        data.append([Paragraph(inline(cell), STYLES["table_cell"]) for cell in row])

    table = Table(
        data,
        colWidths=table_widths(header, ncols),
        repeatRows=1,
        splitByRow=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SOFT]),
            ]
        )
    )
    return table


def body_story(markdown_text: str) -> list:
    lines = markdown_text.splitlines()
    story: list = []
    i = 0
    first_h2 = True

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped.startswith("```"):
            i += 1
            code_lines: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < len(lines):
                i += 1
            code = "\n".join(code_lines)
            story.append(Preformatted(code, STYLES["code"], maxLineLength=105))
            continue

        heading = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if heading:
            level = len(heading.group(1))
            text = heading.group(2).strip()
            if level == 2:
                if not first_h2:
                    story.append(PageBreak())
                first_h2 = False
                story.append(Paragraph(inline(text), STYLES["h2"]))
                story.append(
                    HRFlowable(
                        width="100%",
                        thickness=1.2,
                        color=ACCENT,
                        spaceBefore=1,
                        spaceAfter=8,
                    )
                )
            elif level == 3:
                story.append(Paragraph(inline(text), STYLES["h3"]))
            else:
                story.append(Paragraph(inline(text), STYLES["h4"]))
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and lines[i + 1].strip().startswith("|"):
            table_lines: list[str] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            parsed = [split_row(row) for row in table_lines]
            if len(parsed) >= 2 and is_separator(parsed[1]):
                header = parsed[0]
                rows = parsed[2:]
            else:
                header = parsed[0]
                rows = parsed[1:]
            story.append(make_table(header, rows))
            story.append(Spacer(1, 3))
            continue

        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER, spaceBefore=4, spaceAfter=6))
            i += 1
            continue

        if stripped.startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            story.append(Paragraph(inline(" ".join(quote_lines)), STYLES["quote"]))
            continue

        bullet = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        if bullet:
            indent = len(bullet.group(1).replace("\t", "    "))
            style = ParagraphStyle(
                f"Bullet{indent}",
                parent=STYLES["bullet"],
                leftIndent=14 + indent * 2.2,
                bulletIndent=3 + indent * 2.2,
            )
            story.append(Paragraph(inline(bullet.group(2)), style, bulletText="•"))
            i += 1
            continue

        numbered = re.match(r"^(\s*)(\d+)\.\s+(.*)$", line)
        if numbered:
            indent = len(numbered.group(1).replace("\t", "    "))
            style = ParagraphStyle(
                f"Numbered{indent}",
                parent=STYLES["bullet"],
                leftIndent=14 + indent * 2.2,
                bulletIndent=3 + indent * 2.2,
            )
            story.append(
                Paragraph(inline(numbered.group(3)), style, bulletText=f"{numbered.group(2)}.")
            )
            i += 1
            continue

        paragraph_lines = [stripped]
        i += 1
        while i < len(lines):
            next_line = lines[i]
            next_stripped = next_line.strip()
            if not next_stripped:
                break
            if re.match(r"^(#{2,4})\s+", next_stripped):
                break
            if next_stripped.startswith("```") or next_stripped.startswith("|"):
                break
            if re.match(r"^(\s*)[-*]\s+", next_line) or re.match(r"^(\s*)\d+\.\s+", next_line):
                break
            if next_stripped.startswith(">"):
                break
            paragraph_lines.append(next_stripped)
            i += 1
        story.append(Paragraph(inline(" ".join(paragraph_lines)), STYLES["body"]))

    return story


def build() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    marker = "## 0. Глоссарий"
    if marker not in text:
        raise SystemExit(f"marker not found in {SOURCE}")
    body_md = (
        text[text.index(marker) :]
        .replace("USDⓈ-M", "USDT-M")
        .replace("Ⓢ", "S")
    )

    doc = TZDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        leftMargin=LEFT,
        rightMargin=RIGHT,
        topMargin=TOP,
        bottomMargin=BOTTOM,
        title="StructureBreak — Техническое задание",
        author="StructureBreak",
        subject="Техническое задание v1.0",
        creator="StructureBreak PDF builder",
    )

    cover_frame = Frame(
        LEFT,
        BOTTOM,
        CONTENT_WIDTH,
        PAGE_HEIGHT - TOP - BOTTOM,
        id="cover_frame",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    body_frame = Frame(
        LEFT,
        BOTTOM,
        CONTENT_WIDTH,
        PAGE_HEIGHT - TOP - BOTTOM,
        id="body_frame",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc.addPageTemplates(
        [
            PageTemplate(id="cover", frames=[cover_frame], onPage=cover_page),
            PageTemplate(id="body", frames=[body_frame], onPage=body_page),
        ]
    )

    story = cover_story()
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())

    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle(
            name="TOC1",
            fontName="Arial-Bold",
            fontSize=9.0,
            leading=11.4,
            spaceBefore=2.6,
            leftIndent=0,
            textColor=DARK,
        ),
        ParagraphStyle(
            name="TOC2",
            fontName="Arial",
            fontSize=8.0,
            leading=9.7,
            leftIndent=12,
            textColor=colors.HexColor("#3f5063"),
        ),
    ]
    story.append(Paragraph("Содержание", STYLES["toc_title"]))
    story.append(toc)
    story.append(PageBreak())
    story.extend(body_story(body_md))

    doc.multiBuild(story)
    print(f"written: {OUTPUT} ({OUTPUT.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build()
