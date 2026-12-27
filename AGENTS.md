# Repository Instructions

## Purpose and generated surfaces

This repository renders Jeffrey Emanuel's GitHub profile. `README.md` is a
hybrid document: its portfolio prose is curated by hand, while delimited
sections, counters, badges, and SVG cards are refreshed by `update-stats.sh`,
`scripts/update_readme.py`, and `scripts/star_history.py`.

Before changing the profile, read this file and all of `README.md`. Read each
generator completely before changing its output contract. Do not hand-edit
content between `BEGIN AUTO-*` and `END AUTO-*` markers; change its generator
and regenerate it.

## Rules for every profile refresh

- Use live GitHub data for repository metadata and public statistics. Keep
  claims about project readiness and capabilities honest to each project's
  current README and implementation.
- The page is a marketing page. Profile prose, table rows and
  `RECENT_DESCRIPTION_OVERRIDES` entries state what a project is or does
  today, with no maturity labels or hedges ("alpha", "pre-alpha", "early",
  "pre-1.0", "in progress", "being built", "not qualified", "so far") and no
  list of what is missing. Honesty comes from naming only capabilities that
  work in code today, never from a caveat. A project that cannot be
  described truthfully without one stays off the curated tables (record it
  in `scripts/profile_exclusions.json`); its Building Now line names only
  what its code already does. Nightly runs added "Alpha …", "Early: …" and
  "Nothing simulates a robot yet" lines in November 2026; Dec 1 replaced
  them, and `test_profile_prose_carries_no_maturity_caveats` now fails on
  those words in any table row or override.
- No counts of crates, lines of code, tests or beads in rows or overrides:
  they go stale within days and say nothing about what the project does.
  Avoid other counts that keep moving (MCP tools, connectors, diagram
  types); a floor that stays true as it grows ("30+ tools") is fine.
  `test_profile_prose_quotes_no_build_stats` enforces the first part
  (`BUILD_STATS`), and Building Now warns on a raw GitHub description that
  quotes one. Jeffrey asked for the same in every repo's GitHub
  description on Dec 2, 2026, when 106 descriptions were rewritten.
- Build "What I'm Building Now" from actual Git activity over the trailing 14
  days, using both default-branch commit count and the aggregate
  additions/deletions between the default branch's first-parent state at the
  window boundary and its current tip.
  Never rank that section by `pushedAt` or `updatedAt` alone. Show the raw
  activity totals in the README so readers can audit the ranking. The current
  implementation fetches current GitHub default branches, then measures one
  fixed time window through `scripts/recent_activity.py`; never measure
  potentially stale local refs. When measurement fails, the run still succeeds
  and keeps the old section, so check `~/.local/share/profile-stats/update.log`
  for "preserving the existing Building Now section" (it froze from Sep 10 to
  Sep 24, 2026 when too many recent repos were not cloned locally). The
  section's caption carries its window's end date, so a frozen table also
  shows its age on the page. The table ranks every busy original repo except
  this one and the package taps, including repos kept off the rest of the
  page, so give every repo in
  `scripts/profile_exclusions.json` that appears there an honest
  `RECENT_DESCRIPTION_OVERRIDES` entry; the refresh warns "Building Now shows
  withheld repo" until it has one. It also warns "Building Now shows a raw
  description" for any other repo there whose GitHub description runs past
  200 characters or matches `MATURITY_HEDGE`.
- List only projects and sites backed by a public GitHub repository. A live
  domain on Vercel or Cloudflare may still be unannounced; without a public
  repo, leave it off every section. Re-check sites already on the page too:
  smearedlife.com stayed listed with a private repo until Oct 12, 2026. Before
  calling a site repo-less, search the live page's title or a distinctive
  string with `gh search code --owner Dicklesworthstone` and check the hit's
  visibility (the search includes private repos): eidetic-engine.org is built
  from the public `eidetic-engine-website-project`, whose name matches no
  domain.
- Record every public repository you decide to leave off the profile in
  `scripts/profile_exclusions.json`, with a reason, plus a `revisit` date if it
  may mature. `scripts/profile_coverage.py` reports any public repository
  that is neither linked nor excluded, and the nightly job hands that list to
  Claude Code, so an unrecorded decision gets reconsidered every night.
  Exclude by repository name only: the file also matched two exact
  descriptions until Dec 2, 2026, when rewriting repo descriptions put nine
  dashboards back on that list, and the loader now rejects that key. A link
  inside a generated `AUTO-*` section does not count as listed: Building Now
  links every busy repo, which hid franken_mining's revisit date until Dec 1,
  2026.
- Give every listed site a header badge, a Live Demos card, a Products row and
  a link on its project's row. Products is the page's full list of sites, so
  `scripts/profile_coverage.py` reports any site missing from it that a listed
  repository names in its GitHub website field or that jeffreyemanuel.com
  lists; twelve had piled up unnoticed by Dec 26, 2026. Record a site you leave
  off under `sites` in `scripts/profile_exclusions.json`, by host. Before
  writing a card's line, use the demo it describes.
- Dates printed on the page follow New York's calendar, not UTC: use
  `PAGE_TIMEZONE` in `scripts/update_readme.py` or `page_date` in
  `scripts/star_history.py`.
- Verify every Live Demos preview with `curl -w '%{content_type}'`, not just
  the status code: a site that drops its OG image can still return 200 HTML.
  Each run of `scripts/update_readme.py` repeats that check for every card: it
  replaces a preview that no longer serves an image with the site's current
  same-site HTTPS `og:image` when that one does, and otherwise only logs
  "Live Demos preview ... does not serve an image", so still check new cards
  by hand before publishing.
- Keep the star-history main panel at 14 repositories unless the profile
  layout is deliberately redesigned. Select the leading series from both total
  stars and 90-day growth, then regenerate both light and dark SVGs. The
  "Rising fast" panel below it (added Oct 12, 2026) charts up to 6 repos outside
  those 14 that gained at least 20 stars and grew at least 25% over 28 days, on
  their own axes so small counts stay visible. The thresholds and their
  data-based justification live in `scripts/star_history.py`; re-check them
  against the current distribution before changing either.
- When Jeffrey supplies a new X follower count, update both the generated badge
  for the current run and the `X_FOLLOWERS_LABEL` fallback in
  `update-stats.sh`.
- Never stamp a number from one source onto a claim about another. The
  jeffreyemanuel.com row said "Portfolio for N open-source projects" with N
  from the GitHub repo count (226) while the site's portfolio listed 102;
  it carries no count since Dec 1, 2026. `flywheel_diagram.webp` bakes in
  star counts, which went stale for months as exact figures; since Dec 1,
  2026 they are floors with a plus ("2,200+", "1,700+"), which stay true as
  stars grow. Raise a floor only when the repo has passed the next one.
- Keep the `&nbsp;` padding around the Stars and Lang column headers. GitHub
  styles images `max-width: 100%`, so a narrow table column shrinks its
  badges until the star counts are unreadable; the padded header gives the
  column a minimum width. A new badge column needs the same padding, and the
  tests fail on a Markdown table without it. Size it to the widest badge the
  column can hold: Building Now's generated Lang header needs seven a side
  for an 87px TypeScript badge. In an HTML table, set a badge
  column's `width` to at least its widest badge: the Nvidia quotes use 170
  for badges up to 163px wide.
- Treat `.ee/`, `.wrangler/`, build output, caches, and unrelated worktree
  changes as out of scope. Never stage or alter them as part of a profile
  update.

## Refresh and verification

Every night at 05:00, the LaunchAgent `com.jemanuel.profile-stats` runs
`ops/profile-stats-update.sh` on mac-studio, through the launcher
`ops/profile-stats-launcher.sh`, which is installed as
`~/.local/bin/profile-stats-update.sh` and runs a snapshot of the script
(install steps are in its header). mac-mini-max runs an older, stats-only
copy of that LaunchAgent at 05:40 as a backup, so most days get two stats
commits. GitHub Actions is only a manual fallback. Stage 1 runs
`bash update-stats.sh`, then commits and pushes the generated files. Stage 2
starts headless Claude Code with `scripts/nightly_curation_prompt.md`, but
only when there is work: a repository or site from
`scripts/profile_coverage.py`, a failed stage 1, or a problem stage 1 logged
(a stale Building Now section, a failed star chart, a broken Live Demos
preview, or a Building Now row without a needed override). The log is
`~/.local/share/profile-stats/update.log`; Claude's transcripts are
`curation-YYYY-MM-DD.log` beside it.

A run that never ends blocks every later one, and the backup's daily stats
commits hide that: the Dec 3, 2026 run sat in a bash here-string for six days
while the commit log looked normal, and Building Now froze at Dec 2. The
wrapper now stops stage 1 after `STAGE1_TIMEOUT` (an hour) and logs "ran past
... and was stopped", which hands the failure to stage 2. If the log's last
entry is still a "run start" with no "run end", look for an old
`bash update-stats.sh` with `ps`. Stop the wrapper and the script together
only when README.md and the SVGs are committed: the wrapper's EXIT trap runs
on SIGTERM and restores the generated files from HEAD. `update-stats.sh` now
feeds its loops from process substitution instead of here-strings, and sets
`BASH_COMPAT=50` only around its four SVG here-documents so they use
temporary files rather than a pipe the shell must drain itself. Do not widen
that setting to the whole script: levels 51 and below expand associative-array
subscripts twice in arithmetic, which breaks the language totals.

Run `bash update-stats.sh` from the repository root. Before publishing, run:

```bash
for script in update-stats.sh ops/*.sh; do bash -n "$script"; done
python3 -m py_compile scripts/update_readme.py scripts/recent_activity.py scripts/star_history.py scripts/profile_coverage.py
python3 -m unittest tests.test_profile_generators
xmllint --noout stats.svg stats-light.svg languages.svg languages-light.svg star_history.svg star_history-light.svg
git diff --check
```

Inspect the rendered Markdown tables and both star-history themes after every
regeneration. Stage only the intended profile sources and generated assets.
