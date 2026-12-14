"""Reproduce the selected proofs with macOS faces, or a self-contained font pair."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from PIL import ImageFont

MAC = Path("/System/Library/Fonts")
BUNDLED = Path(__file__).resolve().parents[1] / "assets" / "fonts"


@dataclass(frozen=True)
class Face:
    path: Path
    family: str
    style: str
    index: int = 0
    weight: int | None = None

    def load(self, size: int) -> ImageFont.FreeTypeFont:
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        font = ImageFont.truetype(str(self.path), size, index=self.index)
        family, style = font.getname()
        if family != self.family or (self.weight is None and style != self.style):
            raise ValueError(f"字型不匹配 {self.path} #{self.index} ({family}, {style})")
        if self.weight is not None:
            axes = font.get_variation_axes()
            if len(axes) != 1 or not axes[0]["minimum"] <= self.weight <= axes[0]["maximum"]:
                raise ValueError(f"字体缺少所需字重 {self.path} {self.weight}")
            font.set_variation_by_axes([self.weight])
        return font

    def describe(self) -> dict:
        return {"file": str(self.path), "family": self.family, "style": self.style,
                "index": self.index, "weight_axis": self.weight}


@dataclass(frozen=True)
class Pair:
    profile: str
    title: Face
    country: Face
    note: Face

    def validate(self):
        for face in (self.title, self.country, self.note):
            face.load(32)
        return self


def resolve_pair(language: str, portable: bool = False) -> Pair:
    if language == "zh":
        song = MAC / "Supplemental/Songti.ttc"
        rounded = Face(BUNDLED / "ResourceHanRoundedCN-Medium.ttf", "Resource Han Rounded CN", "Medium")
        native = Pair("macos", Face(song, "Songti SC", "Bold", 1),
                      Face(song, "Songti SC", "Black", 0), rounded)
        serif = BUNDLED / "NotoSerifSC.ttf"
        fallback = Pair("portable", Face(serif, "Noto Serif SC", "Bold", weight=700),
                        Face(serif, "Noto Serif SC", "Black", weight=900), rounded)
    else:
        bask = MAC / "Supplemental/Baskerville.ttc"
        native = Pair("macos", Face(bask, "Baskerville", "SemiBold Italic", 5),
                      Face(bask, "Baskerville", "Bold Italic", 3),
                      Face(MAC / "Avenir Next.ttc", "Avenir Next", "Medium", 5))
        italic = BUNDLED / "LibreBaskerville-Italic.ttf"
        fallback = Pair("portable", Face(italic, "Libre Baskerville", "SemiBold Italic", weight=600),
                        Face(italic, "Libre Baskerville", "Bold Italic", weight=700),
                        Face(BUNDLED / "Onest-Medium.ttf", "Onest", "Medium"))
    if not portable:
        try:
            return native.validate()
        except (OSError, ValueError):
            # A missing or different collection must not silently select a different face.
            pass
    return fallback.validate()
