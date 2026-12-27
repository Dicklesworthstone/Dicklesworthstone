#!/usr/bin/env python3
"""List public repositories and sites the profile neither shows nor skips.

Reads ``gh repo list --json name,description,isArchived,isEmpty,isFork,...``
output on stdin and prints, as a JSON array, every public, non-fork,
non-archived, non-empty repository that README.md does not link outside its
generated ``AUTO-*`` sections and that scripts/profile_exclusions.json does
not exclude. An exclusion whose
``revisit`` date has arrived is reported again, with its recorded reason, so
an early project gets a second look once it may have matured.

It also prints sites missing from the README's Products table, the page's full
list of them, as entries with a ``site`` key. Twelve FrankenSuite sites had no
Products row or Live Demos card until Dec 26, 2026, because this check only
looked for repositories and theirs were already listed or excluded. Two public
signals together name all twelve: the website field on a listed repository, and
the sites jeffreyemanuel.com lists. Pass that site's ``lib/content.ts`` as the
optional argument to include the second one.

The nightly job hands this list to an unattended Claude Code run, which adds
each entry to the README or records why it stays off. An empty list means there
is nothing to curate.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
EXCLUSIONS = ROOT / "scripts" / "profile_exclusions.json"
OWNER = "Dicklesworthstone"
LINKED_REPO = re.compile(
    rf"github\.com/{OWNER}/([A-Za-z0-9_.-]+)", flags=re.IGNORECASE
)
GENERATED_SECTION = re.compile(
    r"<!-- BEGIN (AUTO-[A-Z-]+) -->.*?<!-- END \1 -->", flags=re.DOTALL
)
PRODUCTS_SECTION = re.compile(
    r"^## Products$.*?(?=^## |\Z)", flags=re.DOTALL | re.MULTILINE
)
URL_HOST = re.compile(r"https?://([A-Za-z0-9.-]+)", flags=re.IGNORECASE)
# One entry of a `Site` list in the personal site's lib/content.ts.
SITE_ENTRY = re.compile(
    r'\btagline:\s*"(?:[^"\\]|\\.)*",\s*url:\s*"(https?://[^"]+)"'
)
# A website field on one of these names a package, a discussion or a deploy
# preview, not a site of its own.
SHARED_HOSTS = (
    "github.com", "github.io", "vercel.app", "pages.dev", "workers.dev",
    "crates.io", "docs.rs", "npmjs.com", "pypi.org", "visualstudio.com",
    "ycombinator.com",
)


def linked_repos(readme: str) -> set[str]:
    # Building Now links every busy repo, listed or not, and stage 1 rewrites
    # it just before this check runs. Counting those links hid franken_mining's
    # Nov 29, 2026 revisit, and would let a new busy repo skip its decision.
    names = set()
    for match in LINKED_REPO.finditer(GENERATED_SECTION.sub("", readme)):
        name = match.group(1)
        if name.lower().endswith(".git"):
            name = name[:-4]
        names.add(name.casefold())
    return names


def load_exclusions(data: object, kind: str = "repos") -> dict[str, dict[str, Any]]:
    if not isinstance(data, dict):
        raise ValueError("exclusions must be a JSON object")
    if "description_exact" in data:
        # Matching on a description silently un-excluded nine dashboards when
        # repo descriptions were rewritten on Dec 2, 2026.
        raise ValueError("exclude repositories by name under 'repos', not by description")
    excluded = data.get(kind, {})
    if not isinstance(excluded, dict):
        raise ValueError(f"{kind} must be an object")
    entries: dict[str, dict[str, Any]] = {}
    for name, entry in excluded.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("reason"), str):
            raise ValueError(f"exclusion for {name} needs a reason")
        revisit = entry.get("revisit")
        if revisit is not None:
            date.fromisoformat(revisit)
        entries[name.casefold()] = entry
    return entries


def still_excluded(entry: dict[str, Any] | None, today: date) -> bool:
    if entry is None:
        return False
    revisit = entry.get("revisit")
    return revisit is None or date.fromisoformat(revisit) > today


def url_host(url: str) -> str:
    match = URL_HOST.match(url.strip())
    return match.group(1).lower().rstrip(".").removeprefix("www.") if match else ""


def unlinked_sites(
    repos: list[dict[str, Any]],
    site_source: str,
    readme: str,
    exclusions: object,
    today: date,
) -> list[dict[str, Any]]:
    """Sites of listed repositories, or on jeffreyemanuel.com, Products lacks."""
    excluded_repos = load_exclusions(exclusions)
    excluded_sites = load_exclusions(exclusions, "sites")
    products = PRODUCTS_SECTION.search(readme)
    if products is None:
        raise ValueError("README.md has no Products section to check sites against")
    linked = {url_host(m.group(0)) for m in URL_HOST.finditer(products.group(0))}
    listed = linked_repos(readme)
    found: dict[str, dict[str, Any]] = {}

    def add(url: str, source: str) -> None:
        host = url_host(url)
        shared = any(host == name or host.endswith(f".{name}") for name in SHARED_HOSTS)
        entry = excluded_sites.get(host)
        if not host or shared or host in linked or still_excluded(entry, today):
            return
        item = found.setdefault(host, {"site": host, "foundIn": []})
        item["foundIn"].append(source)
        if entry is not None:
            item["previousExclusion"] = entry

    for repo in repos:
        name = repo["name"].casefold()
        # An unlisted repository is reported on its own, website included.
        if name in listed and name not in excluded_repos:
            add(repo.get("homepageUrl") or "", f"website field of {repo['name']}")
    entries = SITE_ENTRY.findall(site_source)
    for url in entries:
        add(url, "jeffreyemanuel.com")
    if site_source.strip() and not entries:
        # Say so where it gets fixed: a check that silently finds nothing is
        # how the twelve sites went unnoticed.
        found["lib/content.ts"] = {
            "problem": "SITE_ENTRY in scripts/profile_coverage.py matched no site in "
            "the personal site's lib/content.ts; update the pattern to its format"
        }
    return [found[host] for host in sorted(found)]


def uncovered(
    repos: object,
    readme: str,
    exclusions: object,
    today: date,
) -> list[dict[str, Any]]:
    if not isinstance(repos, list):
        raise ValueError("repository metadata must be a JSON array")
    excluded = load_exclusions(exclusions)
    linked = linked_repos(readme)
    found: list[dict[str, Any]] = []
    for repo in repos:
        if not isinstance(repo, dict) or not isinstance(repo.get("name"), str):
            raise ValueError("repository metadata entry needs a name")
        name = repo["name"]
        if (
            repo.get("isFork") is not False
            or repo.get("isArchived") is not False
            or repo.get("isEmpty") is True
            or name.casefold() in linked
        ):
            continue
        entry = excluded.get(name.casefold())
        item = {
            "name": name,
            "description": repo.get("description") or "",
            "stars": repo.get("stargazerCount"),
            "homepageUrl": repo.get("homepageUrl") or "",
            "createdAt": repo.get("createdAt"),
            "pushedAt": repo.get("pushedAt"),
        }
        if still_excluded(entry, today):
            continue
        if entry is not None:
            item["previousExclusion"] = entry
        found.append(item)
    found.sort(key=lambda item: item["name"].casefold())
    return found


def main() -> int:
    try:
        repos = json.loads(sys.stdin.read())
        readme = README.read_text(encoding="utf-8")
        exclusions = json.loads(EXCLUSIONS.read_text(encoding="utf-8"))
        result = uncovered(repos, readme, exclusions, date.today())
        site_source = (
            Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else ""
        )
        if len(sys.argv) > 1 and not site_source.strip():
            print(
                "warning: no copy of the personal site's list; checked only "
                "repository website fields",
                file=sys.stderr,
            )
        sites = unlinked_sites(repos, site_source, readme, exclusions, date.today())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        f"{len(result)} public repositories need a profile decision"
        + (": " + ", ".join(item["name"] for item in result) if result else ""),
        file=sys.stderr,
    )
    print(
        f"{len(sites)} sites need a profile decision"
        + (": " + ", ".join(i.get("site", "problem") for i in sites) if sites else ""),
        file=sys.stderr,
    )
    json.dump(result + sites, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
