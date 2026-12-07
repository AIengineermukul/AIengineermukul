#!/usr/bin/env python3
"""Rebuilds the auto-updating sections of README.md from the GitHub API.

Sections it fills (between the HTML comment markers in README.md):
  PROJECTS - latest public repos (not forks, not the profile repo itself)
  LANGS    - language badges counted across those repos
  SYNC     - "last synced" date
"""
import json
import os
import re
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import quote

USER = os.environ["GH_USER"]
TOKEN = os.environ.get("GH_TOKEN", "")
README = "README.md"
MAX_PROJECTS = 6


def api(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "readme-updater"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(f"https://api.github.com{path}", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def clean(text):
    return " ".join((text or "").split())


def projects_block(repos):
    if not repos:
        return (
            "🚧 My first projects are on the way. "
            "This list fills itself in as soon as I publish one."
        )
    lines = []
    for r in repos[:MAX_PROJECTS]:
        desc = clean(r["description"]) or "No description yet"
        extra = []
        if r["language"]:
            extra.append(f"`{r['language']}`")
        if r["stargazers_count"]:
            extra.append(f"⭐ {r['stargazers_count']}")
        tail = f" · {' · '.join(extra)}" if extra else ""
        lines.append(f"- **[{r['name']}]({r['html_url']})** — {desc}{tail}")
    return "\n".join(lines)


def badge_part(text):
    return quote(text.replace("-", "--").replace("_", "__"), safe="")


def languages_block(repos):
    counts = Counter(r["language"] for r in repos if r["language"])
    if not counts:
        return "_Languages will show up here once I publish some code._"
    badges = []
    for lang, n in counts.most_common():
        label = badge_part(lang)
        value = f"{n}_repo" + ("s" if n > 1 else "")
        badges.append(
            f"![{lang}](https://img.shields.io/badge/{label}-{value}-1f6feb?style=flat-square)"
        )
    return " ".join(badges)


def replace(text, tag, body):
    pattern = re.compile(rf"(<!--{tag}:START-->)(.*?)(<!--{tag}:END-->)", re.S)
    if not pattern.search(text):
        raise SystemExit(f"Marker {tag} not found in {README}")
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", text, count=1)


def main():
    repos = api(f"/users/{USER}/repos?per_page=100&type=owner&sort=pushed")
    repos = [
        r
        for r in repos
        if not r["fork"] and not r["private"] and r["name"].lower() != USER.lower()
    ]
    repos.sort(key=lambda r: r["pushed_at"] or "", reverse=True)

    with open(README, encoding="utf-8") as f:
        text = f.read()

    text = replace(text, "PROJECTS", projects_block(repos))
    text = replace(text, "LANGS", languages_block(repos))
    stamp = datetime.now(timezone.utc).strftime("%d %b %Y")
    # SYNC sits inline in a sentence, so keep it on one line
    text = re.sub(
        r"(<!--SYNC:START-->)(.*?)(<!--SYNC:END-->)",
        lambda m: f"{m.group(1)}{stamp}{m.group(3)}",
        text,
        count=1,
        flags=re.S,
    )

    with open(README, "w", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    main()
