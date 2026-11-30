"""Fast, deterministic paging for the Kali Purple Textual picker.

No Textual imports: both Security and Summary share exactly the same model.
"""
from __future__ import annotations

PAGE_SIZE = 14
GROUPS = ("identify", "protect", "detect", "respond", "recover",
          "forensics", "featured", "selected")


def search_tools(tools, *, group="all", query="", selected=()):
    if group not in ("all", *GROUPS):
        raise ValueError("Unknown Kali Purple picker group")
    needle = query.strip().casefold()
    chosen = set(selected)
    result = []
    for tool in tools:
        if group == "selected" and tool["id"] not in chosen:
            continue
        if group not in ("all", "selected") and group not in tool["groups"]:
            continue
        if needle and not any(needle in str(field).casefold() for field in (
                tool["id"], tool["name"], " ".join(tool["groups"]),
                tool.get("preferred", ""), tool.get("source_url") or ""
        )):
            continue
        result.append(tool)
    return result


def picker_page(tools, *, group="all", query="", selected=(), page=0,
                current=None, focus_current=False, page_size=PAGE_SIZE):
    if not 1 <= page_size <= 25:
        raise ValueError("Invalid Kali Purple page size")
    matches = search_tools(tools, group=group, query=query, selected=selected)
    count = len(matches)
    pages = max(1, (count + page_size - 1) // page_size)
    if focus_current and current is not None:
        offset = next((i for i, tool in enumerate(matches)
                       if tool["id"] == current), None)
        if offset is not None:
            page = offset // page_size
    page = max(0, min(int(page), pages - 1))
    visible = matches[page * page_size:(page + 1) * page_size]
    ids = {tool["id"] for tool in visible}
    chosen = current if current in ids else (
        visible[0]["id"] if visible else None
    )
    return {
        "options": [(tool["name"], tool["id"]) for tool in visible]
                   or [("No matches — refine search", "__none__")],
        "current": chosen,
        "page": page,
        "pages": pages,
        "total": count,
        "selected_count": sum(tool["id"] in selected for tool in matches),
        "page_options": [
            (f"Page {index + 1} / {pages}", index)
            for index in range(pages)
        ],
    }
