"""Regenerate the four-glyph launcher font with FontTools 4.58.5."""

from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen


OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "navigation-arrows.ttf"
DIRECTIONS = ("west", "north", "east", "south")
# Draw the west arrow around the origin, then rotate it for the other directions.
ARROW = ((-360, 0), (-40, 270), (-40, 90), (360, 90),
         (360, -90), (-40, -90), (-40, -270))


def main():
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder([".notdef", *DIRECTIONS])
    builder.setupCharacterMap(dict(enumerate(DIRECTIONS, start=0x1F878)))
    glyphs = {".notdef": TTGlyphPen(None).glyph()}
    metrics = {".notdef": (1000, 0)}
    points = ARROW
    for direction in DIRECTIONS:
        outline = [(x + 500, y + 350) for x, y in points]
        pen = TTGlyphPen(None)
        pen.moveTo(outline[0])
        for point in outline[1:]:
            pen.lineTo(point)
        pen.closePath()
        glyphs[direction] = pen.glyph()
        metrics[direction] = (1000, min(x for x, _ in outline))
        points = tuple((y, -x) for x, y in points)
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(ascent=900, descent=-200)
    builder.setupOS2(sTypoAscender=900, sTypoDescender=-200, usWinAscent=900, usWinDescent=200)
    builder.setupNameTable({
        "familyName": "LAC Navigation Arrows",
        "styleName": "Regular",
        "uniqueFontIdentifier": "LAC Navigation Arrows Regular 1.0",
        "fullName": "LAC Navigation Arrows Regular",
        "psName": "LACNavigationArrows-Regular",
        "version": "Version 1.0",
    })
    builder.setupPost()
    builder.setupHead(created=2082844800, modified=2082844800)
    builder.font.recalcTimestamp = False
    builder.save(OUTPUT)


if __name__ == "__main__":
    main()
