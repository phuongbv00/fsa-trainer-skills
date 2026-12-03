"""Writing a part back with the namespace prefixes it was read with.

ElementTree renames every prefix it has not been told about (`xr:uid` comes
back as `ns2:uid`) and declares only the namespaces an element or attribute
still uses. Both break a rule Office enforces: `mc:Ignorable="x14ac xr xr2 xr3"`
names prefixes, so once they are renamed or undeclared the attribute points at
nothing. So the prefixes the vendor forms use are registered here, and a
rewritten part gets back every declaration its root carried.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

#: Every prefix the shipped forms declare, with its namespace.
PREFIXES = {
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "x14": "http://schemas.microsoft.com/office/spreadsheetml/2009/9/main",
    "x14ac": "http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac",
    "x15": "http://schemas.microsoft.com/office/spreadsheetml/2010/11/main",
    "x15ac": "http://schemas.microsoft.com/office/spreadsheetml/2010/11/ac",
    "x16r2": "http://schemas.microsoft.com/office/spreadsheetml/2015/02/main",
    "xcalcf": "http://schemas.microsoft.com/office/spreadsheetml/2018/calcfeatures",
    "xda": "http://schemas.microsoft.com/office/spreadsheetml/2017/dynamicarray",
    "xr": "http://schemas.microsoft.com/office/spreadsheetml/2014/revision",
    "xr2": "http://schemas.microsoft.com/office/spreadsheetml/2015/revision2",
    "xr3": "http://schemas.microsoft.com/office/spreadsheetml/2016/revision3",
    "xr6": "http://schemas.microsoft.com/office/spreadsheetml/2016/revision6",
    "xr9": "http://schemas.microsoft.com/office/spreadsheetml/2016/revision9",
    "xr10": "http://schemas.microsoft.com/office/spreadsheetml/2016/revision10",
    "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "etc": "http://www.wps.cn/officeDocument/2017/etCustomData",
}
#: The default namespace every worksheet and workbook part is written in.
SPREADSHEET = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"

for _prefix, _uri in PREFIXES.items():
    ET.register_namespace(_prefix, _uri)

_ROOT_TAG = re.compile(rb"<(?![?!])[^>]*>")
_DECLARATION = re.compile(rb'\sxmlns:([\w.-]+)="([^"]*)"')


def serialize(root: ET.Element, original: bytes) -> bytes:
    """`root` as bytes, its start tag carrying every declaration `original`'s did."""
    # The root's own namespace stays the default one, as it was: a content-types
    # or relationships part is otherwise written as `ns0:Types`.
    namespace = root.tag[1:].split("}")[0] if root.tag.startswith("{") else None
    if namespace is None or namespace == SPREADSHEET:
        data = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
    else:
        ET.register_namespace("", namespace)
        try:
            data = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
        finally:
            ET.register_namespace("", SPREADSHEET)
    old_tag = _ROOT_TAG.search(original)
    new_tag = _ROOT_TAG.search(data)
    if old_tag is None or new_tag is None:
        return data
    present = {prefix for prefix, _ in _DECLARATION.findall(new_tag.group(0))}
    missing = [
        (prefix, uri)
        for prefix, uri in _DECLARATION.findall(old_tag.group(0))
        if prefix not in present
    ]
    if not missing:
        return data
    tag = new_tag.group(0)
    end = len(tag) - (2 if tag.endswith(b"/>") else 1)
    extra = b"".join(b' xmlns:%s="%s"' % (prefix, uri) for prefix, uri in missing)
    return data[: new_tag.start()] + tag[:end] + extra + tag[end:] + data[new_tag.end() :]


__all__ = ["PREFIXES", "serialize"]
