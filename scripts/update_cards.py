#!/usr/bin/env python3
"""Generate theme-aware SVG cards for mgonzs13's GitHub profile README.

Stats are aggregated across all public non-fork repositories owned by the
configured user plus a curated list of repositories from organizations.
The generated files are committed by .github/workflows/update-cards.yml.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

API_BASE = "https://api.github.com"
WEB_BASE = "https://github.com"

LANGUAGE_COLORS = {
    "Python": "#3572A5",
    "C++": "#f34b7d",
    "C": "#555555",
    "CMake": "#DA3434",
    "Shell": "#89e051",
    "Dockerfile": "#384d54",
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "Java": "#b07219",
    "Jupyter Notebook": "#DA5B0B",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Rust": "#dea584",
    "Go": "#00ADD8",
    "Makefile": "#427819",
    "Lua": "#000080",
    "MATLAB": "#e16737",
    "TeX": "#3D6117",
}

ORG_DISPLAY_NAMES = {
    "OmniPlannig": "OmniPlanning",
}

ORG_TAGLINES = {
    "AI4ROS": "ROS 2 packages bringing modern perception, speech, and LLM capabilities to robots.",
    "OmniPlannig": "Task planning and execution for ROS 2, extensible with plugins for planners and knowledge sources.",
    "uleroboticsgroup": "Robotics group at the University of León, home of YASMIN and open-source robotics tools.",
    "VAULT-Localization": "Outdoor localization for ROS 2 fusing Visual SLAM, GNSS/RTK, IMU, and visual odometry.",
    "QAXON-rmw": "High-performance ROS 2 middleware with a Rust transport core and quantum-safe key establishment.",
}

ORG_ACCENTS = {
    "AI4ROS": {"light": "#0969da", "dark": "#58a6ff"},
    "OmniPlannig": {"light": "#8250df", "dark": "#bc8cff"},
    "uleroboticsgroup": {"light": "#1a7f37", "dark": "#3fb950"},
    "VAULT-Localization": {"light": "#0b7285", "dark": "#39c5cf"},
    "QAXON-rmw": {"light": "#bc4c00", "dark": "#f0883e"},
}

REPO_DESCRIPTION_OVERRIDES = {
    "AI4ROS/chatbot_ros": "Voice assistant for ROS 2 combining speech, LLM reasoning, and text-to-speech.",
    "OmniPlannig/omni_plan_llm": "LLM integration for OmniPlan.",
    "OmniPlannig/omni_plan_pyrobosim": "OmniPlan integration with pyrobosim for restaurant and warehouse domains.",
    "OmniPlannig/omni_plan_knowledge_planner_experiments": "Experiments comparing 14 task planners across knowledge backends.",
    "uleroboticsgroup/yasmin": "C++ and Python library for building robot behaviors with finite state machines in ROS 2.",
    "VAULT-Localization/VAULT": "Outdoor localization kit for ROS 2 fusing Visual SLAM, GNSS/RTK, IMU, and visual odometry.",
    "QAXON-rmw/rmw_qaxon": "High-performance ROS 2 middleware with a Rust transport core and quantum-safe key establishment.",
}

THEMES = {
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "text": "#1f2328",
        "muted": "#656d76",
        "tile_bg": "#f6f8fa",
        "tile_border": "#d8dee4",
        "bar_bg": "#eaeef2",
        "star": "#bf8700",
        "fork": "#0969da",
        "repo": "#1a7f37",
        "people": "#8250df",
        "levels": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
    },
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "tile_bg": "#161b22",
        "tile_border": "#30363d",
        "bar_bg": "#21262d",
        "star": "#e3b341",
        "fork": "#58a6ff",
        "repo": "#3fb950",
        "people": "#bc8cff",
        "levels": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
    },
}

ICON_PATHS = {
    "star": (
        "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279"
        "l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 "
        "0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668"
        "A.75.75 0 0 1 8 .25Zm0 2.445L6.615 5.5a.75.75 0 0 1-.564.41l-3.097.45 2.24 "
        "2.184a.75.75 0 0 1 .216.664l-.528 3.084 2.769-1.456a.75.75 0 0 1 .698 0"
        "l2.77 1.456-.53-3.084a.75.75 0 0 1 .216-.664l2.24-2.183-3.096-.45a.75.75 0 0 "
        "1-.564-.41L8 2.694Z"
    ),
    "repo": (
        "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75"
        "h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 "
        "1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 "
        "1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 "
        "0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z"
    ),
    "fork": (
        "M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 "
        "1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0"
        "V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75"
        ".75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 "
        "0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"
    ),
    "people": (
        "M2 5.5a3.5 3.5 0 1 1 5.898 2.549 5.508 5.508 0 0 1 3.034 4.084.75.75 0 1 1"
        "-1.482.235 4 4 0 0 0-6.9 0 .75.75 0 0 1-1.482-.236A5.507 5.507 0 0 1 3.666 "
        "8.05 3.493 3.493 0 0 1 2 5.5ZM5.5 4a2 2 0 1 0 0 4 2 2 0 0 0 0-4Zm5.322-.145a"
        ".75.75 0 0 1 1.035-.247 3.5 3.5 0 0 1 1.645 3.95 5.5 5.5 0 0 1 2.6 3.678.75"
        ".75 0 1 1-1.47.298 4 4 0 0 0-2.535-2.922.75.75 0 0 1-.34-1.063 2 2 0 0 0-.688"
        "-2.66.75.75 0 0 1-.247-1.034Z"
    ),
}


def format_int(value: int) -> str:
    return f"{int(value):,}"


def _esc(value: Any) -> str:
    return escape(str(value))


def _theme(name: str) -> dict[str, Any]:
    try:
        return THEMES[name]
    except KeyError as exc:
        raise ValueError(f"Unknown theme: {name}") from exc


def aggregate_repo_stats(repos: list[dict[str, Any]]) -> dict[str, int]:
    """Sum stars, forks and repository count over the selected repositories."""
    return {
        "stars": sum(int(repo.get("stargazers_count", 0)) for repo in repos),
        "forks": sum(int(repo.get("forks_count", 0)) for repo in repos),
        "repos": len(repos),
    }


def top_languages(language_maps: list[dict[str, Any]], limit: int = 6) -> list[dict[str, Any]]:
    """Merge GitHub language byte counts and return the largest languages."""
    totals: dict[str, int] = {}
    for mapping in language_maps:
        for name, byte_count in (mapping or {}).items():
            count = int(byte_count or 0)
            if count > 0:
                totals[name] = totals.get(name, 0) + count

    total_bytes = sum(totals.values())
    if total_bytes == 0:
        return []

    ordered = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    return [
        {
            "name": name,
            "bytes": byte_count,
            "percent": round(byte_count * 100 / total_bytes, 1),
        }
        for name, byte_count in ordered[:limit]
    ]


class _ContributionParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.cells: dict[str, dict[str, Any]] = {}
        self.tooltips: dict[str, str] = {}
        self._tooltip_for: str | None = None
        self._tooltip_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "td":
            classes = (attributes.get("class") or "").split()
            date_value = attributes.get("data-date")
            if "ContributionCalendar-day" in classes and date_value:
                cell_id = attributes.get("id") or f"cell-{len(self.cells)}"
                try:
                    level = int(attributes.get("data-level") or 0)
                except ValueError:
                    level = 0
                self.cells[cell_id] = {"date": date_value, "level": level}
        elif tag == "tool-tip":
            self._tooltip_for = attributes.get("for")
            self._tooltip_chunks = []

    def handle_data(self, data: str) -> None:
        if self._tooltip_for is not None:
            self._tooltip_chunks.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "tool-tip" and self._tooltip_for is not None:
            self.tooltips[self._tooltip_for] = "".join(self._tooltip_chunks).strip()
            self._tooltip_for = None
            self._tooltip_chunks = []


def _parse_tooltip_count(tooltip: str) -> int:
    match = re.search(r"([\d,]+)\s+contributions?", tooltip, re.IGNORECASE)
    if match:
        return int(match.group(1).replace(",", ""))
    return 0


def parse_contributions_html(html: str) -> list[dict[str, Any]]:
    """Parse GitHub's public contribution-calendar HTML fragment."""
    parser = _ContributionParser()
    parser.feed(html)
    days: list[dict[str, Any]] = []
    for cell_id, cell in parser.cells.items():
        tooltip = parser.tooltips.get(cell_id, "")
        days.append(
            {
                "date": cell["date"],
                "count": _parse_tooltip_count(tooltip),
                "level": cell["level"],
            }
        )
    days.sort(key=lambda item: item["date"])
    return days


def summarize_contributions(
    days: list[dict[str, Any]], today: date | None = None
) -> dict[str, Any]:
    """Compute totals, streaks and best day from parsed contribution days."""
    today = today or date.today()
    today_iso = today.isoformat()
    filtered = sorted(
        (day for day in days if day["date"] <= today_iso),
        key=lambda item: item["date"],
    )
    counts_by_date = {day["date"]: int(day["count"]) for day in filtered}

    total = sum(counts_by_date.values())
    active_days = sum(1 for count in counts_by_date.values() if count > 0)

    longest_streak = 0
    running = 0
    previous_date: date | None = None
    for day in filtered:
        current = date.fromisoformat(day["date"])
        count = int(day["count"])
        if count > 0:
            if previous_date is not None and current - previous_date == timedelta(days=1):
                running += 1
            else:
                running = 1
            longest_streak = max(longest_streak, running)
        else:
            running = 0
        previous_date = current

    cursor = today
    if counts_by_date.get(today_iso, 0) == 0:
        cursor = today - timedelta(days=1)
    current_streak = 0
    while counts_by_date.get(cursor.isoformat(), 0) > 0:
        current_streak += 1
        cursor -= timedelta(days=1)

    active = [day for day in filtered if int(day["count"]) > 0]
    if active:
        best = max(active, key=lambda item: (int(item["count"]), item["date"]))
        best_day = {"date": best["date"], "count": int(best["count"])}
    else:
        best_day = None

    return {
        "total": total,
        "active_days": active_days,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "best_day": best_day,
        "days": filtered,
    }


def _open_svg(width: int, height: int, title: str, description: str) -> list[str]:
    return [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">'
        ),
        f'<title id="title">{_esc(title)}</title>',
        f'<desc id="desc">{_esc(description)}</desc>',
        '<g font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif">',
    ]


def _icon(name: str, x: int, y: int, size: int, color: str) -> str:
    scale = size / 16
    return (
        f'<g transform="translate({x} {y}) scale({scale:.3f})">'
        f'<path fill="{color}" d="{ICON_PATHS[name]}"/></g>'
    )


def _header(
    title: str,
    subtitle: str,
    theme: dict[str, Any],
    width: int,
    username: str = "mgonzs13",
) -> list[str]:
    return [
        (
            f'<text x="28" y="40" font-size="20" font-weight="700" '
            f'fill="{theme["text"]}">{_esc(title)}</text>'
        ),
        (
            f'<text x="{width - 28}" y="40" text-anchor="end" font-size="11" '
            f'fill="{theme["muted"]}">{_esc(username)}</text>'
        ),
        (
            f'<text x="28" y="62" font-size="13" '
            f'fill="{theme["muted"]}">{_esc(subtitle)}</text>'
        ),
    ]


def render_stats_svg(
    stats: dict[str, int], theme_name: str, username: str = "mgonzs13"
) -> str:
    theme = _theme(theme_name)
    width, height = 820, 212
    parts = _open_svg(
        width,
        height,
        "GitHub Stats",
        "Total stars, forks, repositories and followers across personal and organization repositories.",
    )
    parts.append(
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>'
    )
    parts.extend(
        _header(
            "GitHub Stats",
            "Across personal and organization repositories",
            theme,
            width,
            username,
        )
    )

    metrics = [
        ("Total Stars", stats["stars"], "star", theme["star"]),
        ("Total Forks", stats["forks"], "fork", theme["fork"]),
        ("Repositories", stats["repos"], "repo", theme["repo"]),
        ("Followers", stats["followers"], "people", theme["people"]),
    ]
    for index, (label, value, icon_name, color) in enumerate(metrics):
        x = 28 + index * 194
        y, tile_width, tile_height = 86, 182, 96
        parts.append(
            f'<rect x="{x}" y="{y}" width="{tile_width}" height="{tile_height}" rx="12" '
            f'fill="{theme["tile_bg"]}" stroke="{theme["tile_border"]}"/>'
        )
        parts.append(_icon(icon_name, x + 16, y + 16, 20, color))
        parts.append(
            f'<text x="{x + 16}" y="{y + 56}" font-size="12" '
            f'fill="{theme["muted"]}">{_esc(label)}</text>'
        )
        parts.append(
            f'<text x="{x + 16}" y="{y + 84}" font-size="26" font-weight="700" '
            f'fill="{theme["text"]}">{_esc(format_int(value))}</text>'
        )
    parts.append("</g></svg>")
    return "\n".join(parts)


def render_languages_svg(
    languages: list[dict[str, Any]],
    theme_name: str,
    repo_count: int | None = None,
    username: str = "mgonzs13",
) -> str:
    theme = _theme(theme_name)
    width = 820
    subtitle = "By code bytes across your repositories"
    if repo_count is not None:
        subtitle = f"By code bytes across {format_int(repo_count)} repositories"

    if not languages:
        height = 160
        parts = _open_svg(
            width, height, "Top Languages", "Top programming languages by code bytes."
        )
        parts.append(
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" '
            f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>'
        )
        parts.extend(_header("Top Languages", subtitle, theme, width, username))
        parts.append(
            f'<text x="28" y="112" font-size="14" fill="{theme["muted"]}">'
            "No language data available yet.</text>"
        )
        parts.append("</g></svg>")
        return "\n".join(parts)

    row_height = 34
    height = 96 + (len(languages) - 1) * row_height + 8 + 26
    parts = _open_svg(
        width, height, "Top Languages", "Top programming languages by code bytes."
    )
    parts.append(
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>'
    )
    parts.extend(_header("Top Languages", subtitle, theme, width))

    for index, language in enumerate(languages):
        label_y = 96 + index * row_height
        bar_y = label_y + 8
        color = LANGUAGE_COLORS.get(language["name"], theme["muted"])
        percent = float(language["percent"])
        bar_width = max(6.0, round(764 * percent / 100, 1))
        parts.append(
            f'<text x="28" y="{label_y}" font-size="14" font-weight="600" '
            f'fill="{theme["text"]}">{_esc(language["name"])}</text>'
        )
        parts.append(
            f'<text x="792" y="{label_y}" text-anchor="end" font-size="13" '
            f'fill="{theme["muted"]}">{percent:.1f}%</text>'
        )
        parts.append(
            f'<rect x="28" y="{bar_y}" width="764" height="8" rx="4" '
            f'fill="{theme["bar_bg"]}"/>'
        )
        parts.append(
            f'<rect x="28" y="{bar_y}" width="{bar_width}" height="8" rx="4" '
            f'fill="{color}"/>'
        )
    parts.append("</g></svg>")
    return "\n".join(parts)


def _truncate(text: str, limit: int) -> str:
    compact = " ".join(str(text).split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"


def org_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _initials(name: str) -> str:
    letters = re.sub(r"[^A-Za-z0-9]", "", name)
    return (letters[:2] or "GH").upper()


def _avatar_data_uri(data: bytes | None) -> str | None:
    if not data:
        return None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif data.startswith(b"GIF8"):
        mime = "image/gif"
    else:
        return None
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def _org_stat_item(
    icon_name: str,
    count: int,
    noun: str,
    x: int,
    baseline: int,
    theme: dict[str, Any],
    color: str,
) -> tuple[list[str], int]:
    label = f"{format_int(count)} {noun}"
    parts = [
        _icon(icon_name, x, baseline - 11, 14, color),
        (
            f'<text x="{x + 20}" y="{baseline}" font-size="12" font-weight="600" '
            f'fill="{theme["text"]}">{_esc(label)}</text>'
        ),
    ]
    return parts, 20 + len(label) * 7.2 + 20


def render_org_card_svg(org_data: dict[str, Any], theme_name: str) -> str:
    theme = _theme(theme_name)
    width = 820
    login = org_data.get("login") or ""
    display_name = org_data.get("display_name") or login
    tagline = org_data.get("tagline") or f"Open-source repositories maintained by {display_name}."
    stats = org_data.get("stats") or {"stars": 0, "forks": 0, "repos": 0}
    repos = org_data.get("repos") or []
    accent = ORG_ACCENTS.get(login, {}).get(theme_name, theme["star"])
    height = 192 + (max(1, len(repos)) - 1) * 48

    parts = _open_svg(
        width,
        height,
        f"{display_name} organization",
        f"Organization card for {display_name} with repository stats and projects.",
    )
    parts.append(
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>'
    )

    avatar_uri = org_data.get("avatar_uri")
    if avatar_uri:
        parts.append(
            '<defs><clipPath id="org-avatar"><circle cx="60" cy="56" r="32"/></clipPath></defs>'
        )
        parts.append(
            f'<image x="28" y="24" width="64" height="64" href="{avatar_uri}" '
            'clip-path="url(#org-avatar)" preserveAspectRatio="xMidYMid slice"/>'
        )
        parts.append(
            f'<circle cx="60" cy="56" r="32" fill="none" '
            f'stroke="{theme["tile_border"]}" stroke-width="1"/>'
        )
    else:
        parts.append(f'<circle cx="60" cy="56" r="32" fill="{accent}"/>')
        parts.append(
            f'<text x="60" y="63" text-anchor="middle" font-size="20" font-weight="700" '
            f'fill="{theme["bg"]}">{_esc(_initials(display_name))}</text>'
        )

    parts.append(
        f'<text x="108" y="50" font-size="24" font-weight="700" '
        f'fill="{theme["text"]}">{_esc(display_name)}</text>'
    )
    parts.append(
        f'<text x="792" y="50" text-anchor="end" font-size="11" '
        f'fill="{accent}">github.com/{_esc(login)}</text>'
    )
    parts.append(
        f'<text x="108" y="74" font-size="13" '
        f'fill="{theme["muted"]}">{_esc(_truncate(tagline, 100))}</text>'
    )

    stat_x = 108
    stat_baseline = 100
    star_count = int(stats["stars"])
    fork_count = int(stats["forks"])
    repo_count = int(stats["repos"])
    for icon_name, count, noun, color in (
        ("star", star_count, "star" if star_count == 1 else "stars", theme["star"]),
        ("fork", fork_count, "fork" if fork_count == 1 else "forks", theme["fork"]),
        (
            "repo",
            repo_count,
            "repository" if repo_count == 1 else "repositories",
            theme["repo"],
        ),
    ):
        item, item_width = _org_stat_item(
            icon_name, count, noun, stat_x, stat_baseline, theme, color
        )
        parts.extend(item)
        stat_x += item_width

    parts.append(
        f'<line x1="28" y1="116" x2="792" y2="116" '
        f'stroke="{theme["tile_border"]}" stroke-width="1"/>'
    )

    if not repos:
        parts.append(
            f'<text x="28" y="148" font-size="13" fill="{theme["muted"]}">'
            "No curated repositories yet.</text>"
        )
    for index, repo in enumerate(repos):
        row_y = 136 + index * 48
        name = repo.get("name") or ""
        language = repo.get("language") or ""
        parts.append(
            f'<text x="28" y="{row_y + 16}" font-size="15" font-weight="700" '
            f'fill="{theme["text"]}">{_esc(name)}</text>'
        )
        if language:
            language_x = 28 + len(name) * 8.2 + 12
            language_color = LANGUAGE_COLORS.get(language, theme["muted"])
            parts.append(
                f'<circle cx="{language_x:.1f}" cy="{row_y + 11}" r="4" '
                f'fill="{language_color}"/>'
            )
            parts.append(
                f'<text x="{language_x + 9:.1f}" y="{row_y + 16}" font-size="11" '
                f'fill="{theme["muted"]}">{_esc(language)}</text>'
            )

        parts.append(
            f'<rect x="704" y="{row_y + 1}" width="88" height="22" rx="11" '
            f'fill="{theme["tile_bg"]}" stroke="{theme["tile_border"]}"/>'
        )
        parts.append(_icon("star", 713, row_y + 5, 12, theme["star"]))
        parts.append(
            f'<text x="730" y="{row_y + 16}" font-size="11" font-weight="600" '
            f'fill="{theme["text"]}">{_esc(format_int(repo.get("stars", 0)))}</text>'
        )

        description = repo.get("description") or "No description provided."
        parts.append(
            f'<text x="28" y="{row_y + 34}" font-size="12" '
            f'fill="{theme["muted"]}">{_esc(_truncate(description, 95))}</text>'
        )
        if index < len(repos) - 1:
            parts.append(
                f'<line x1="28" y1="{row_y + 43}" x2="792" y2="{row_y + 43}" '
                f'stroke="{theme["tile_border"]}" stroke-width="1" stroke-opacity="0.6"/>'
            )

    parts.append("</g></svg>")
    return "\n".join(parts)


def _short_date(iso_date: str) -> str:
    parsed = date.fromisoformat(iso_date)
    return f"{parsed.strftime('%b')} {parsed.day}, {parsed.year}"


def render_contributions_svg(
    summary: dict[str, Any], theme_name: str, username: str = "mgonzs13"
) -> str:
    theme = _theme(theme_name)
    width = 820
    days = summary.get("days", [])

    if not days:
        height = 210
        parts = _open_svg(
            width, height, "Contributions", "GitHub contributions over the last 12 months."
        )
        parts.append(
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" '
            f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>'
        )
        parts.extend(
            _header(
                "Contributions",
                "Last 12 months of public activity",
                theme,
                width,
                username,
            )
        )
        parts.append(
            f'<text x="28" y="112" font-size="14" fill="{theme["muted"]}">'
            "No contribution data available yet.</text>"
        )
        parts.append("</g></svg>")
        return "\n".join(parts)

    grid_x, grid_y = 56, 148
    first_day = date.fromisoformat(days[0]["date"])
    last_day = date.fromisoformat(days[-1]["date"])
    start_sunday = first_day - timedelta(days=(first_day.weekday() + 1) % 7)
    weeks = max(1, ((last_day - start_sunday).days // 7) + 1)
    step = min(14, max(8, (width - grid_x - 24) // weeks))
    cell = max(5, step - 3)
    height = grid_y + 7 * step + 40

    parts = _open_svg(
        width,
        height,
        "Contributions",
        "GitHub contribution heatmap and streaks over the last 12 months.",
    )
    parts.append(
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>'
    )
    parts.extend(
        _header(
            "Contributions",
            "Last 12 months of public activity",
            theme,
            width,
            username,
        )
    )

    best_day = summary.get("best_day")
    if best_day:
        best_value = f'{format_int(best_day["count"])} on {_short_date(best_day["date"])}'
    else:
        best_value = "—"
    metrics = [
        ("Total Contributions", format_int(summary.get("total", 0))),
        ("Current Streak", f'{summary.get("current_streak", 0)} days'),
        ("Longest Streak", f'{summary.get("longest_streak", 0)} days'),
        ("Best Day", best_value),
    ]
    for index, (label, value) in enumerate(metrics):
        x = 28 + index * 191
        parts.append(
            f'<text x="{x}" y="94" font-size="11" fill="{theme["muted"]}">{_esc(label)}</text>'
        )
        value_size = 20 if index < 3 else 14
        parts.append(
            f'<text x="{x}" y="118" font-size="{value_size}" font-weight="700" '
            f'fill="{theme["text"]}">{_esc(value)}</text>'
        )

    for label, row in (("Mon", 1), ("Wed", 3), ("Fri", 5)):
        y = grid_y + row * step + cell - 2
        parts.append(
            f'<text x="{grid_x - 10}" y="{y}" text-anchor="end" font-size="10" '
            f'fill="{theme["muted"]}">{label}</text>'
        )

    for day in days:
        parsed = date.fromisoformat(day["date"])
        row = (parsed.weekday() + 1) % 7
        column = (parsed - start_sunday).days // 7
        x = grid_x + column * step
        y = grid_y + row * step
        level = max(0, min(4, int(day.get("level", 0))))
        count = int(day.get("count", 0))
        if count == 0:
            tooltip = f"No contributions on {day['date']}"
        elif count == 1:
            tooltip = f"1 contribution on {day['date']}"
        else:
            tooltip = f"{format_int(count)} contributions on {day['date']}"
        parts.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" '
            f'fill="{theme["levels"][level]}"><title>{_esc(tooltip)}</title></rect>'
        )

    legend_y = grid_y + 7 * step + 14
    parts.append(
        f'<text x="{grid_x}" y="{legend_y + cell - 2}" font-size="10" '
        f'fill="{theme["muted"]}">Less</text>'
    )
    legend_x = grid_x + 32
    for level in range(5):
        x = legend_x + level * (cell + 3)
        parts.append(
            f'<rect x="{x}" y="{legend_y}" width="{cell}" height="{cell}" rx="2" '
            f'fill="{theme["levels"][level]}"/>'
        )
    more_x = legend_x + 5 * (cell + 3) + 4
    parts.append(
        f'<text x="{more_x}" y="{legend_y + cell - 2}" font-size="10" '
        f'fill="{theme["muted"]}">More</text>'
    )

    parts.append("</g></svg>")
    return "\n".join(parts)


class GitHubClient:
    def __init__(
        self,
        token: str | None = None,
        api_base: str = API_BASE,
        web_base: str = WEB_BASE,
    ) -> None:
        self.token = token
        self.api_base = api_base.rstrip("/")
        self.web_base = web_base.rstrip("/")

    def _fetch(self, url: str, authenticated: bool = True) -> bytes:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "mgonzs13-profile-cards",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if authenticated and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"Request failed ({exc.code}) for {url}: {body}") from exc

    def _get_json(self, url: str) -> Any:
        return json.loads(self._fetch(url).decode("utf-8"))

    def _get_paginated(self, url: str) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        page = 1
        separator = "&" if "?" in url else "?"
        while True:
            batch = self._get_json(f"{url}{separator}per_page=100&page={page}")
            if not isinstance(batch, list):
                raise RuntimeError(f"Expected a list from {url}, got {type(batch).__name__}")
            results.extend(batch)
            if len(batch) < 100:
                return results
            page += 1

    def get_user(self, username: str) -> dict[str, Any]:
        return self._get_json(f"{self.api_base}/users/{username}")

    def get_user_repos(self, username: str) -> list[dict[str, Any]]:
        return self._get_paginated(f"{self.api_base}/users/{username}/repos")

    def get_org_repos(self, org: str) -> list[dict[str, Any]]:
        return self._get_paginated(f"{self.api_base}/orgs/{org}/repos")

    def get_org_avatar(self, org: str) -> bytes:
        return self._fetch(f"{self.web_base}/{org}.png?size=96", authenticated=False)

    def get_languages(self, owner: str, name: str) -> dict[str, int]:
        return self._get_json(f"{self.api_base}/repos/{owner}/{name}/languages")

    def get_contributions_html(self, username: str) -> str:
        url = f"{self.web_base}/users/{username}/contributions"
        return self._fetch(url, authenticated=False).decode("utf-8", errors="replace")


def load_config(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def update_cards(
    client: Any,
    config: dict[str, Any],
    out_dir: str | Path,
    today: date | None = None,
) -> dict[str, Any]:
    username = config["username"]
    organizations = config.get("organizations", {})

    selected: list[tuple[str, str, dict[str, Any]]] = []
    seen: set[str] = set()
    org_cards: list[dict[str, Any]] = []

    for repo in client.get_user_repos(username):
        if repo.get("fork"):
            continue
        full_name = repo.get("full_name") or ""
        owner, _, name = full_name.partition("/")
        if not owner or not name or full_name in seen:
            continue
        seen.add(full_name)
        selected.append((owner, name, repo))

    avatar_loader = getattr(client, "get_org_avatar", None)
    for org, repo_names in organizations.items():
        org_repos = {repo.get("name"): repo for repo in client.get_org_repos(org)}
        org_selected: list[dict[str, Any]] = []
        for repo_name in repo_names:
            repo = org_repos.get(repo_name)
            if repo is None:
                raise ValueError(
                    f"Curated repository {org}/{repo_name} was not found in the public repositories of {org}"
                )
            if repo.get("fork"):
                continue
            full_name = repo.get("full_name") or f"{org}/{repo_name}"
            if full_name in seen:
                continue
            seen.add(full_name)
            selected.append((org, repo_name, repo))
            org_selected.append(repo)

        display_name = ORG_DISPLAY_NAMES.get(org, org)
        tagline = ORG_TAGLINES.get(
            org, f"Open-source repositories maintained by {display_name}."
        )
        avatar_bytes = None
        if avatar_loader is not None:
            try:
                avatar_bytes = avatar_loader(org)
            except Exception:
                avatar_bytes = None

        card_repos = []
        for repo in org_selected:
            full_name = repo.get("full_name") or ""
            description = (
                REPO_DESCRIPTION_OVERRIDES.get(full_name)
                or repo.get("description")
                or "No description provided."
            )
            card_repos.append(
                {
                    "name": repo.get("name") or full_name.partition("/")[2],
                    "stars": int(repo.get("stargazers_count", 0)),
                    "description": description,
                    "language": repo.get("language") or "",
                }
            )

        org_cards.append(
            {
                "login": org,
                "display_name": display_name,
                "tagline": tagline,
                "stats": aggregate_repo_stats(org_selected),
                "repos": card_repos,
                "avatar_uri": _avatar_data_uri(avatar_bytes),
            }
        )

    language_maps = [
        client.get_languages(owner, name) for owner, name, _ in selected
    ]
    user = client.get_user(username)
    stats = aggregate_repo_stats([repo for _, _, repo in selected])
    stats["followers"] = int(user.get("followers", 0))
    languages = top_languages(language_maps, limit=int(config.get("top_languages", 6)))

    contributions_html = client.get_contributions_html(username)
    contribution_summary = summarize_contributions(
        parse_contributions_html(contributions_html), today=today
    )

    destination = Path(out_dir)
    destination.mkdir(parents=True, exist_ok=True)
    for theme in ("light", "dark"):
        (destination / f"stats-{theme}.svg").write_text(
            render_stats_svg(stats, theme, username=username), encoding="utf-8"
        )
        (destination / f"languages-{theme}.svg").write_text(
            render_languages_svg(
                languages, theme, repo_count=stats["repos"], username=username
            ),
            encoding="utf-8",
        )
        (destination / f"contributions-{theme}.svg").write_text(
            render_contributions_svg(contribution_summary, theme, username=username),
            encoding="utf-8",
        )
        for org_card in org_cards:
            slug = org_slug(org_card["display_name"])
            (destination / f"org-{slug}-{theme}.svg").write_text(
                render_org_card_svg(org_card, theme), encoding="utf-8"
            )

    return {
        "stats": stats,
        "languages": languages,
        "contributions": {
            key: value
            for key, value in contribution_summary.items()
            if key != "days"
        },
        "organizations": [
            {
                "login": org_card["login"],
                "display_name": org_card["display_name"],
                "stats": org_card["stats"],
                "repos": len(org_card["repos"]),
            }
            for org_card in org_cards
        ],
    }


def main(argv: list[str] | None = None) -> int:
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        default=str(script_dir / "repos.json"),
        help="Path to the curated repositories JSON config.",
    )
    parser.add_argument(
        "--out-dir",
        default=str(repo_root / "assets"),
        help="Directory where generated SVG cards are written.",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"),
        help="Optional GitHub token (defaults to GITHUB_TOKEN or GH_TOKEN).",
    )
    args = parser.parse_args(argv)

    config = load_config(args.config)
    client = GitHubClient(token=args.token)
    result = update_cards(client, config, args.out_dir)

    stats = result["stats"]
    contributions = result["contributions"]
    print(
        "Updated cards: "
        f"{stats['repos']} repos, {stats['stars']} stars, {stats['forks']} forks, "
        f"{stats['followers']} followers, {contributions['total']} contributions."
    )
    print("Top languages: " + ", ".join(lang["name"] for lang in result["languages"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
