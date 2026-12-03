"""Editing one worksheet's XML in place.

Every rule here exists because of something the real vendor template does:

* Cells carry a style index (`s="144"`). Replacing a value must keep it, or the
  cell loses the formatting the form supplies — this writer never creates a
  style, it populates a formatted template.
* Strings are written **inline**. Appending to `sharedStrings.xml` would mean
  keeping its `count`/`uniqueCount` correct for no benefit; cells we do not
  touch keep using it, and that part is copied through untouched.
* Numbers must be written as numbers. The template's summary block is a `SUMIF`
  over the duration column, and it silently returns 0 when the durations are
  text.
* A formula cell caches its last value (`<f>…</f><v>0.389…</v>`). Writing a
  literal over one without removing the `<f>`, or leaving a stale `<v>` beside a
  formula, shows the old number until Excel recalculates.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

from . import refs
from .xmlns import serialize

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
ET.register_namespace("", MAIN)


def q(tag: str) -> str:
    return f"{{{MAIN}}}{tag}"


#: The row attributes that are formatting rather than content.
ROW_FORMAT_ATTRIBUTES = ("s", "customFormat", "ht", "customHeight", "outlineLevel")


@dataclass(frozen=True)
class RowFormat:
    attributes: dict[str, str]
    #: Column index -> style index.
    styles: dict[int, str]


class Sheet:
    """One `xl/worksheets/sheetN.xml`."""

    def __init__(self, data: bytes) -> None:
        self.root = ET.fromstring(data)
        self._original = data

    # -- structure ---------------------------------------------------------

    @property
    def sheet_data(self) -> ET.Element:
        node = self.root.find(q("sheetData"))
        if node is None:
            node = ET.SubElement(self.root, q("sheetData"))
        return node

    def _row(self, number: int) -> ET.Element:
        rows = self.sheet_data.findall(q("row"))
        for row in rows:
            if int(row.get("r", 0)) == number:
                return row
        element = ET.Element(q("row"), {"r": str(number)})
        position = len(rows)
        for index, row in enumerate(rows):
            if int(row.get("r", 0)) > number:
                position = index
                break
        self.sheet_data.insert(position, element)
        return element

    def cell(self, ref: str, *, create: bool = True) -> ET.Element | None:
        column, row_number = refs.split(ref)
        row = self._row(row_number) if create else None
        if row is None:
            for candidate in self.sheet_data.findall(q("row")):
                if int(candidate.get("r", 0)) == row_number:
                    row = candidate
                    break
            if row is None:
                return None
        cells = row.findall(q("c"))
        for element in cells:
            if refs.split(element.get("r", "A1"))[0] == column:
                return element
        if not create:
            return None
        element = ET.Element(q("c"), {"r": refs.cell(column, row_number)})
        position = len(cells)
        for index, existing in enumerate(cells):
            if refs.split(existing.get("r", "A1"))[0] > column:
                position = index
                break
        row.insert(position, element)
        return element

    # -- values ------------------------------------------------------------

    @staticmethod
    def _empty(element: ET.Element) -> None:
        """Strip value and type, keeping the style the template supplies."""
        for tag in ("f", "v", "is"):
            for child in element.findall(q(tag)):
                element.remove(child)
        element.attrib.pop("t", None)

    def set_text(self, ref: str, value: str) -> None:
        element = self.cell(ref)
        self._empty(element)
        element.set("t", "inlineStr")
        wrapper = ET.SubElement(element, q("is"))
        text = ET.SubElement(wrapper, q("t"))
        text.text = value
        if value != value.strip():
            text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

    def set_number(self, ref: str, value: float) -> None:
        element = self.cell(ref)
        self._empty(element)
        node = ET.SubElement(element, q("v"))
        node.text = str(int(value)) if float(value).is_integer() else repr(float(value))

    def set_formula(self, ref: str, formula: str) -> None:
        element = self.cell(ref)
        self._empty(element)
        node = ET.SubElement(element, q("f"))
        node.text = formula.lstrip("=")

    def clear(self, ref: str) -> None:
        element = self.cell(ref, create=False)
        if element is not None:
            self._empty(element)

    def clear_range(self, range_ref: str) -> None:
        for ref in refs.expand(range_ref):
            self.clear(ref)

    def style_of(self, ref: str) -> str | None:
        element = self.cell(ref, create=False)
        return element.get("s") if element is not None else None

    def set_style(self, ref: str, style: str | None) -> None:
        if style is None:
            return
        self.cell(ref).set("s", style)

    def value_of(self, ref: str) -> str | None:
        """The literal text in a cell — inline string, or a cached value."""
        element = self.cell(ref, create=False)
        if element is None:
            return None
        inline = element.find(f"{q('is')}/{q('t')}")
        if inline is not None:
            return inline.text or ""
        value = element.find(q("v"))
        return value.text if value is not None else None

    # -- rows and columns ----------------------------------------------------

    def _row_element(self, number: int) -> ET.Element | None:
        for row in self.sheet_data.findall(q("row")):
            if int(row.get("r", 0)) == number:
                return row
        return None

    def insert_rows(self, before: int, count: int) -> None:
        """Make room for `count` rows above row `before`.

        Rows at and below `before` move down, with their cells and every merged
        range that starts there; a merge spanning the boundary grows. Formulas
        are *not* rewritten: a writer that inserts rows rewrites the formulas
        it owns, and a template formula pointing into the moved block would
        need a real parser to move safely.
        """
        if count <= 0:
            return
        for row in self.sheet_data.findall(q("row")):
            number = int(row.get("r", 0))
            if number < before:
                continue
            row.set("r", str(number + count))
            for element in row.findall(q("c")):
                column, _ = refs.split(element.get("r", "A1"))
                element.set("r", refs.cell(column, number + count))
        ranges = self.merges()
        if ranges:
            moved = []
            for value in ranges:
                first, last = value.split(":")
                (c1, r1), (c2, r2) = refs.split(first), refs.split(last)
                if r1 >= before:
                    r1, r2 = r1 + count, r2 + count
                elif r2 >= before:
                    r2 += count
                moved.append(f"{refs.cell(c1, r1)}:{refs.cell(c2, r2)}")
            self.set_merges(moved)

    def row_format(self, number: int) -> RowFormat:
        """A snapshot of a row's formatting: its own attributes and each cell's style.

        Taken before a writer starts, so a prototype row it later writes over
        still hands its *template* formatting to the rows copied from it.
        """
        row = self._row_element(number)
        if row is None:
            return RowFormat({}, {})
        attributes = {name: row.get(name) for name in ROW_FORMAT_ATTRIBUTES if row.get(name)}
        styles = {}
        for element in row.findall(q("c")):
            if element.get("s") is not None:
                styles[refs.split(element.get("r", "A1"))[0]] = element.get("s")
        return RowFormat(attributes, styles)

    def apply_row_format(self, row_format: RowFormat, target: int) -> None:
        """Give row `target` this formatting and no values.

        The target's existing cells are discarded first, so a sample row's
        shading does not survive under the row written over it.
        """
        dst = self._row(target)
        for element in list(dst.findall(q("c"))):
            dst.remove(element)
        for name in ROW_FORMAT_ATTRIBUTES:
            if name in row_format.attributes:
                dst.set(name, row_format.attributes[name])
            else:
                dst.attrib.pop(name, None)
        for column, style in sorted(row_format.styles.items()):
            self.cell(refs.cell(column, target)).set("s", style)

    def copy_row_format(self, source: int, target: int) -> None:
        self.apply_row_format(self.row_format(source), target)

    def row_style(self, number: int) -> str | None:
        row = self._row_element(number)
        return row.get("s") if row is not None else None

    def extend_column_width(self, column: int, through: int) -> None:
        """Stretch the `<col>` run covering `column` so it reaches `through`.

        A template sized for two weeks of day columns is narrow only for those
        two weeks; the days written after them would otherwise fall into the
        default-width run and spread the calendar across several screens.
        """
        node = self.root.find(q("cols"))
        if node is None:
            return
        runs = node.findall(q("col"))
        owner = next(
            (run for run in runs if int(run.get("min", 0)) <= column <= int(run.get("max", 0))),
            None,
        )
        if owner is None or int(owner.get("max", 0)) >= through:
            return
        owner.set("max", str(through))
        for run in runs:
            if run is owner:
                continue
            low, high = int(run.get("min", 0)), int(run.get("max", 0))
            if low > column and low <= through:
                if high <= through:
                    node.remove(run)
                else:
                    run.set("min", str(through + 1))

    def set_auto_filter(self, range_ref: str) -> None:
        node = self.root.find(q("autoFilter"))
        if node is not None:
            node.set("ref", range_ref)

    # -- sheet-level -------------------------------------------------------

    def refs_present(self) -> list[str]:
        return [
            element.get("r")
            for row in self.sheet_data.findall(q("row"))
            for element in row.findall(q("c"))
            if element.get("r")
        ]

    def update_dimension(self) -> None:
        """Excel treats `dimension` as a hint; LibreOffice trusts it."""
        node = self.root.find(q("dimension"))
        if node is None:
            node = ET.Element(q("dimension"))
            self.root.insert(0, node)
        node.set("ref", refs.bounds(self.refs_present()))

    def set_merges(self, ranges: list[str]) -> None:
        for existing in self.root.findall(q("mergeCells")):
            self.root.remove(existing)
        if not ranges:
            return
        node = ET.Element(q("mergeCells"), {"count": str(len(ranges))})
        for value in ranges:
            ET.SubElement(node, q("mergeCell"), {"ref": value})
        # Schema order: mergeCells sits after sheetData.
        children = list(self.root)
        index = children.index(self.sheet_data) + 1
        self.root.insert(index, node)

    def merges(self) -> list[str]:
        return [
            element.get("ref", "")
            for node in self.root.findall(q("mergeCells"))
            for element in node.findall(q("mergeCell"))
        ]

    def to_bytes(self) -> bytes:
        return serialize(self.root, self._original)


__all__ = ["MAIN", "RowFormat", "Sheet", "q"]
