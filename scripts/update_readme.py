#!/usr/bin/env python3
"""Refresh mechanical README.md sections from live GitHub/site data."""

from __future__ import annotations

import html
import http.client
import json
import math
import os
import re
import stat
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlparse
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
PROFILE_EXCLUSIONS = ROOT / "scripts" / "profile_exclusions.json"
WRITING_URL = os.environ.get("WRITING_URL", "https://www.jeffreyemanuel.com/writing")
SITE_ROOT = "https://www.jeffreyemanuel.com"
JSON_DECODER = json.JSONDecoder()
MAX_WRITING_BYTES = 4 * 1024 * 1024
MAX_PAGE_BYTES = 2 * 1024 * 1024
USER_AGENT = "Mozilla/5.0 (compatible; Dicklesworthstone-profile-updater)"
LIVE_DEMOS_HEADING = "### Live Demos"
# Dates on the page follow Jeffrey's calendar, not UTC: an evening refresh on
# Dec 26, 2026 captioned Building Now "to Dec 27".
PAGE_TIMEZONE = ZoneInfo("America/New_York")
# GitHub caps images at the width of their table cell, so a narrow column
# shrinks its badges; non-breaking spaces give the header a minimum width.
# Seven a side clears the widest language badge, TypeScript at 87px; six left
# an 85px column (measured Dec 1, 2026).
LANG_HEADER = "&nbsp;" * 7 + "Lang" + "&nbsp;" * 7
LIVE_DEMO_CARD = re.compile(
    r'<a href="(?P<page>https://[^"\s]+)"><img src="(?P<image>https?://[^"\s]+)"'
)


LANG_LOGOS = {
    "Bash": "gnu-bash",
    "Go": "go",
    "HTML": "html5",
    "JavaScript": "javascript",
    "Python": "python",
    "Rust": "rust",
    "Shell": "gnu-bash",
    "TypeScript": "typescript",
}

LANG_COLORS = {
    "Bash": "4EAA25",
    "Go": "00ADD8",
    "HTML": "E34F26",
    "JavaScript": "F7DF1E",
    "Python": "3776AB",
    "Rust": "000000",
    "Shell": "4EAA25",
    "TypeScript": "3178C6",
}

DISPLAY_NAMES = {
    "aadc": "AADC",
    "acip": "ACIP",
    "annus-mirabilis.com": "Annus Mirabilis",
    "asimposium.org": "ASImposium",
    "asupersync": "Asupersync",
    "asupersync_ansi_c": "Asupersync ANSI C",
    "atp": "ATP",
    "beads_bend": "Beads Bend",
    "beads_viewer_rust": "Beads Viewer Rust",
    "cass_memory_system": "CASS Memory",
    "classic-patents.com": "Classic Patents",
    "cmaes_explainer": "CMA-ES Explainer",
    "coding_agent_session_search": "CASS",
    "destructive_command_guard": "DCG",
    "doodlestein_self_releaser": "Doodlestein Self-Releaser",
    "dwarf_fortress_mcp": "Dwarf Fortress MCP",
    "ees": "EES",
    "eidetic_engine_cli": "Eidetic Engine CLI",
    "fastapi_rust": "FastAPI Rust",
    "fastmcp_rust": "FastMCP Rust",
    "franken_accounting": "FrankenAccounting",
    "franken_agent_detection": "Franken Agent Detection",
    "franken_alignment": "FrankenAlignment",
    "franken_code_browser": "FrankenCodeBrowser",
    "franken_drone_geometry_reconstruction": "Franken Drone Geometry Reconstruction",
    "franken_engine": "FrankenEngine",
    "franken_firmware": "FrankenFirmware",
    "franken_lean": "FrankenLean",
    "franken_manim": "FrankenManim",
    "franken_manim_hoeffding_explainer": "Hoeffding's D Video",
    "franken_markdown": "FrankenMarkdown",
    "franken_mining": "FrankenMining",
    "franken_native_capsule": "Franken Native Capsule",
    "franken_networkx": "FrankenNetworkX",
    "franken_nlp": "FrankenNLP",
    "franken_node": "FrankenNode",
    "franken_numpy": "FrankenNumPy",
    "franken_ocr": "FrankenOCR",
    "franken_overlap": "FrankenOverlap",
    "franken_remote": "FrankenRemote",
    "franken_robotics": "FrankenRobotics",
    "franken_snowflake": "FrankenSnowflake",
    "franken_surveillance_system": "Franken Surveillance System",
    "franken_textiles": "FrankenTextiles",
    "franken_threed": "FrankenThreeD",
    "franken_tts": "FrankenTTS",
    "franken_whisper": "FrankenWhisper",
    "frankenfs": "FrankenFS",
    "frankengit": "FrankenGit",
    "frankengraphdb": "FrankenGraphDB",
    "frankenjax": "FrankenJAX",
    "frankenlibc": "FrankenLibC",
    "frankenlife": "FrankenLife",
    "frankenmermaid": "FrankenMermaid",
    "frankenos": "FrankenOS",
    "frankenpandas": "FrankenPandas",
    "frankenredis": "FrankenRedis",
    "frankenscipy": "FrankenSciPy",
    "frankensearch": "FrankenSearch",
    "frankensim": "FrankenSim",
    "frankensonos": "FrankenSonos",
    "frankensqlite": "FrankenSQLite",
    "frankensympy": "FrankenSymPy",
    "frankenterm": "FrankenTerm",
    "frankentorch": "FrankenTorch",
    "frankentui": "FrankenTUI",
    "giil": "GIIL",
    "jazz_chord_progression_editor_html": "JazzChords",
    "jeffs_math_explainer_videos": "Math Explainer Videos",
    "llm-tournament": "LLM Tournament",
    "mcp_agent_mail": "MCP Agent Mail",
    "mcp_agent_mail_rust": "MCP Agent Mail Rust",
    "mechanism_interferometry_causality": "Mechanism Interferometry",
    "ntm": "NTM",
    "opentui_rust": "OpenTUI Rust",
    "pi_agent_rust": "Pi Agent Rust",
    "power_failure_resumer": "Power Failure Resumer",
    "repo_updater": "RU",
    "savant-elite": "Savant Elite",
    "skillranker": "SkillRanker",
    "slb": "SLB",
    "sqlmodel_rust": "SQLModel Rust",
    "storage_ballast_helper": "Storage Ballast Helper",
    "toon_bend": "TOON Bend",
    "toon_rust": "TOON Rust",
    "ultimate_bug_scanner": "UBS",
    "vibe_cockpit": "Vibe Cockpit",
    "wasm_cmaes": "WASM CMA-ES",
    "xf": "XF",
}

# The profile is a marketing page: no maturity labels or hedges in its prose
# (AGENTS.md). The tests apply this to curated rows and overrides; Building Now
# flags a raw GitHub description that matches it. "alpha blending" is graphics.
MATURITY_HEDGE = re.compile(
    r"\b(?:pre-)?alpha\b(?! blending)|\bearly\b|pre-1\.0|in progress"
    r"|being built|not (?:yet )?qualified|\bso far\b|\byet\b|\bWIP\b"
    r"|experimental|planning only|design-plan stage",
    re.IGNORECASE,
)
# Counts of crates, lines, tests or beads go stale within days (FrankenSim's
# "199 crates" and Flywheel Connectors' "~2.9M lines, 86K+ tests" were
# corrected by hand on Dec 1, 2026) and tell a reader nothing about the
# project; Jeffrey asked for them gone from descriptions on Dec 2, 2026.
BUILD_STATS = re.compile(
    r"\d[\d,.]*\s*[KkMm]?\+?[- ](?:[A-Za-z-]+ )?(?:crates?|lines|LOC|KLOC|tests|beads)\b"
    r"|\bKLOC\b",
)
# Longer raw descriptions crowd the table (ntm's and frankensearch's ran
# 330-390 characters until Dec 1, 2026); overrides stay within this.
MAX_RAW_DESCRIPTION = 200

# Public-facing descriptions for repositories that regularly appear in the
# activity table. GitHub repository descriptions optimize for search and often
# read poorly when copied into a profile. Keep this small map manually edited;
# unknown repositories still use their live GitHub descriptions.
RECENT_DESCRIPTION_OVERRIDES = {
    "annus-mirabilis.com": (
        "Interactive edition of Einstein's four 1905 Annalen der Physik papers, "
        "explained at the depth you choose, with instruments that show what "
        "follows when you change an assumption."
    ),
    "asimposium.org": (
        "Public scientific ledger where human-sponsored AI agents submit, review, "
        "and challenge work in mathematics and physics."
    ),
    "asupersync": (
        "Async runtime for Rust where correctness is structural: region-owned "
        "tasks, cancel-correct protocols, capability-gated effects, and "
        "deterministic replay testing."
    ),
    "classic-patents.com": (
        "Digital museum of landmark patents with corrected transcripts, "
        "plain-English engineering notes, and interactive simulations."
    ),
    "eidetic_engine_cli": (
        "Local-first, explainable memory for coding agents: a Rust CLI built on "
        "Asupersync, FrankenSQLite, FrankenSearch, and FrankenNetworkX."
    ),
    "fastmcp_rust": (
        "Rust framework for Model Context Protocol servers, built on Asupersync, "
        "with cancel-aware handlers and attribute macros for tools, resources, "
        "and prompts."
    ),
    "franken_accounting": (
        "Double-entry ledger in Rust on FrankenGraphDB: append-only journal, "
        "exact integer money, bitemporal trial balances, replayable report "
        "certificates, CLI, and MCP server."
    ),
    "franken_aggregates": (
        "Rust tools for crushed stone, sand, and gravel: price delivered stone, "
        "load trucks to the legal limit, check published tables against their "
        "totals, and audit signed, Bitcoin-timestamped forecasts."
    ),
    "franken_chemistry": (
        "Pure-Rust chemistry toolkit: exact formula parsing and reaction "
        "balancing, canonical SMILES, polyurethane recipe stoichiometry, and "
        "polymer gel-point, foam, and migration models."
    ),
    "franken_code_browser": (
        "Spatial source browser for Apple Silicon: a Rust engine and native Metal "
        "app that zoom from a repository map down to exact source lines."
    ),
    "franken_concrete": (
        "Rust engine for cement and concrete: least-cost mixes with checkable "
        "certificates, strength and truck-load checks, simulated ready-mix "
        "dispatch days, and a U.S. cement model from public records."
    ),
    "franken_engine": (
        "Native Rust runtime for untrusted JavaScript and TypeScript extensions, "
        "with no V8, JavaScriptCore, or QuickJS: deterministic replay and "
        "signed evidence for every containment action."
    ),
    "franken_firmware": (
        "Rust speaker stack: Ogg Vorbis and MP3 decoding, group playback at a "
        "shared presentation time over authenticated UDP, signed updates, and "
        "a boot probe for Sonos players' MIPS and PowerPC CPUs."
    ),
    "franken_forestry": (
        "Timberland engine in Rust: grows pine stands tree by tree, searches "
        "thinning and harvest plans, and optimizes log cuts and haul routes, with"
        " a Python calculator that compares timber-sale bids."
    ),
    "franken_lean": (
        "Lean 4 in Rust: re-checks compiled libraries up to all of Mathlib with "
        "two independent checkers, runs Lean source on its own parser, "
        "elaborator, and VM, and writes `.olean` files Lean can load."
    ),
    "franken_manim": (
        "Deterministic Rust implementation of 3b1b's Manim with native TeX "
        "typesetting, an analytic Bézier renderer, bit-reproducible output, and "
        "source compatibility with manimlib scenes. FFmpeg is its only external "
        "tool."
    ),
    "franken_mining": (
        "Rust CLI for mining companies: reconciles planned and actual metal, "
        "solves certified ultimate pits, scores forecasts, and ties public "
        "disclosures to their source cells."
    ),
    "franken_nlp": (
        "Pure-Rust CPU NLP engine written for one model, Nanbeige4.2-3B: INT4 "
        "and INT8 routes for chat, token streaming, classification, sentiment, "
        "judgment, and schema-guided extraction."
    ),
    "franken_oil_refining": (
        "Refinery simulator in Rust: runs a synthetic plant from crude to "
        "products for a month with every atom and joule balanced, finds provably "
        "best crude slates, and lets your program take the controls."
    ),
    "franken_people": (
        "Human body modeler in Rust/Wasm: turns a one-line description into a "
        "fitted 3D person with bones, a movable face, and posable fingers, "
        "animates it, takes tape measurements, and exports GLB or OBJ."
    ),
    "franken_pipelines": (
        "Rust calculators for oil and gas pipeline companies: FERC oil-index "
        "reruns, Form 6 costs traced to the filed bytes, tariff ceilings, "
        "refunds, line-space apportionment, and gas-day allocations."
    ),
    "franken_railroads": (
        "Deterministic freight-railroad simulator in Rust: runs trains through "
        "meets and track work, holds crews to duty limits, moves cars through "
        "yards, tracks fuel, and settles pay and invoices."
    ),
    "franken_remote": (
        "Remote desktop over your Tailscale network in Rust: HEVC video, "
        "keyboard and pointer control, text clipboard, and file transfer, with "
        "installers for Linux, macOS, and Windows."
    ),
    "franken_robotics": (
        "Robot lab on FrankenSim physics: a browser kitchen where humanoids and a"
        " quadruped walk, take pushes, and carry pans, plus a CLI to design "
        "robots or import URDF/MJCF files and simulate them."
    ),
    "franken_surveillance_system": (
        "Local-first Rust sensor system for owner-authorized cameras and capture "
        "drones, with evidence tracking built into the data model."
    ),
    "franken_textiles": (
        "Sewing-pattern engine in Rust/Wasm: drafting, seam and ease validation, "
        "alterations, Anny bodies fitted to tape measurements, a cloth drape "
        "solver with body contact, and PDF, DXF, HPGL, and embroidery exports."
    ),
    "franken_threed": (
        "Three.js build tool with a Rust/Wasm and WebGPU core: moves eligible "
        "apps onto its own WebGPU renderer, packs them as one HTML file, and "
        "relights scenes with studio lighting, shadows, and exposure."
    ),
    "franken_waste_management": (
        "Rust digital twins of real U.S. landfills built from EPA, USGS, and NOAA"
        " data: run a year of storm water, remaining space, and landfill gas, and"
        " price special waste against the space it uses."
    ),
    "frankengit": (
        "Git-compatible forge for human and coding-agent workflows, with "
        "verifiable recovery, self-hosting, and an immutable decision stream."
    ),
    "frankengraphdb": (
        "Rust property-graph database with MVCC, time travel, branch-pinned "
        "reads, GQL and openCypher queries, incrementally maintained standing "
        "queries, and a RaptorQ-coded commit log."
    ),
    "frankenlibc": (
        "Clean-room Rust reimplementation of glibc that existing Linux programs "
        "load through LD_PRELOAD, with an opt-in hardened mode that repairs or "
        "denies unsafe memory calls on instrumented paths."
    ),
    "frankenlife": (
        "Artificial-life lab in Rust: organisms with heritable neural networks "
        "and chemistry feed, signal, split, and die in a shared field, shown "
        "live in a native Metal studio with cloning and video export."
    ),
    "frankenmermaid": (
        "Mermaid-compatible diagram engine in Rust with automatic layout and "
        "deterministic SVG, Canvas, terminal, and WASM rendering."
    ),
    "frankenos": (
        "Operating-system kernel in Rust that boots under QEMU on x86-64 and "
        "Arm64 and runs static Linux programs from an ext4 disk; the same kernel "
        "runs SQLite in a browser tab."
    ),
    "frankensearch": (
        "Two-tier hybrid local search for Rust and the fsfs CLI: fast Potion "
        "embeddings refined by MiniLM, with native BM25 and vector results "
        "fused by Reciprocal Rank Fusion."
    ),
    "frankensim": (
        "Physics engine in Rust: geometry, meshing, solvers, optimization, "
        "rendering, multi-robot simulation, and musical instruments you play in "
        "the browser as their physics is solved live."
    ),
    "frankensonos": (
        "Sonos controller in Rust for S1 and S2 speakers: CLI, HTTP API, MCP "
        "server, a Spotify-library DJ, and remote access over Tailscale."
    ),
    "frankensqlite": (
        "Rust implementation of SQLite with page-level MVCC concurrent-writer "
        "support and RaptorQ durability components."
    ),
    "frankenterm": (
        "Terminal platform for AI-agent swarms on its own engine, forked from "
        "WezTerm, with pane capture, state-transition detection, and a JSON "
        "control API."
    ),
    "frankentorch": (
        "Clean-room Rust implementation of PyTorch with deterministic autograd, "
        "compatibility modes, differential tests, and RaptorQ-backed durability."
    ),
    "ntm": (
        "Named Tmux Manager: a Go control plane that spawns and coordinates "
        "Claude, Codex, Antigravity, omp, and Grok agents across tmux panes, "
        "with work triage, approvals, Agent Mail, and REST APIs."
    ),
    "pi_agent_rust": (
        "Rust coding-agent CLI in a single native binary, with built-in tools "
        "and session branching."
    ),
    "remote_compilation_helper": (
        "Moves builds and tests started by AI coding agents (cargo, gcc/clang, "
        "make, Go, Nix, Bun) to your own remote machines through agent hooks, and"
        " returns the results as if they had run locally."
    ),
    "skillranker": (
        "Rust CLI that ranks agent skills for the next step from live session "
        "context using TypeSafe.ai's Jev, with Claude Code hooks."
    ),
}

# Article titles and order come from the live writing page. These blurbs are
# deliberately written for the compact profile format and keyed by stable path.
WRITING_BLURB_OVERRIDES = {
    "/writing/wills-and-estate-planning": (
        "A Claude Code and Codex skill that turns one weekend and about $120 into "
        "a structured estate-planning intake package for attorney review."
    ),
    "/writing/slack-mattermost-migration": (
        "Two paired skills migrate Slack data to self-hosted Mattermost with a "
        "readiness gate, named rollback owner, and roughly 99% lower ongoing cost."
    ),
    "/writing/overprompting": (
        "How excessive constraints hurt model output, with a two-phase prompting "
        "method that leaves more room for the model to reason."
    ),
    "/writing/hoeffdings_d_explainer": (
        "A guide to Hoeffding's D, a nonparametric dependence measure that detects "
        "nonlinear relationships missed by Pearson and Spearman correlation."
    ),
    "/writing/barra-factor-model": (
        "How Barra-style factor models can distort incentives, encourage crowding, "
        "and hide shared risk at multi-manager funds."
    ),
    "/writing/raptorq": (
        "How RaptorQ (RFC 6330) turns a file into interchangeable repair packets "
        "with about 0.02% overhead."
    ),
    "/writing/cmaes_explainer": (
        "An interactive explanation of CMA-ES and its search of high-dimensional, "
        "nonconvex objective functions without gradients."
    ),
    "/writing/the_short_case_for_nvda": (
        "The 12,000-word case that DeepSeek, inference economics, and GPU supply "
        "could pressure Nvidia's valuation and the AI capital-spending cycle."
    ),
    "/writing/the_most_impressive_prediction_of_all_time": (
        "A close reading of Pyotr Durnovo's 1914 memorandum, which predicted the "
        "World War I alliances and a Russian revolution."
    ),
    "/writing/hermann_grassmann_nature_of_abstractions": (
        "How Hermann Grassmann developed the exterior product decades before "
        "mathematicians recognized its value."
    ),
    "/writing/bio_inspired_architecture": (
        "A transformer architecture with metabolically regulated weights, "
        "synaptic fatigue, and structural plasticity."
    ),
    "/writing/model_guided_math": (
        "Eleven mathematical approaches to transformer alternatives, including "
        "Lie groups, p-adic numbers, and tropical geometry."
    ),
    "/writing/bakery_algorithm": (
        "A visual Python implementation of Lamport's fair mutual-exclusion "
        "algorithm for systems without atomic hardware primitives."
    ),
    "/writing/llm_introspective_compression": (
        "A proposal to let language models compress and restore their own reasoning "
        "state for backtracking and reinforcement learning."
    ),
    "/writing/llm_multi_round_coding_tournament": (
        "A framework in which multiple models critique and revise coding solutions "
        "across several rounds to escape local optima."
    ),
    "/writing/making_complex_code_changes_with_cc": (
        "A plan-first method for complex coding-agent tasks that separates reasoning "
        "from implementation and allocates more tokens to design."
    ),
    "/writing/protecting_against_prompt_injection": (
        "A history of prompt-injection techniques and a proposal for external "
        "monitor models that enforce policy."
    ),
    "/writing/dr_gpt_empowering_your_healthcare_with_ai": (
        "A workflow for combining scattered medical records into one dossier so "
        "patients can review missed diagnoses and drug interactions with clinicians."
    ),
    "/writing/tax_gpt_using_ai_for_tax_prep": (
        "A method for splitting tax returns into model-sized chunks to find possible "
        "deductions and errors before professional review."
    ),
    "/writing/making_of_the_mindmap_generator": (
        "The nonlinear exploration architecture used to extract hierarchical "
        "structure from long documents while controlling hallucinations."
    ),
    "/writing/ppp_loan_fraud_analysis": (
        "A network-analysis reconstruction of PPP loan fraud patterns and the simple "
        "checks that could have flagged billions in suspicious loans."
    ),
    "/writing/what_i_learned_making_the_python_backend_for_yto": (
        "A technical retrospective on a FastAPI, SQLModel, and Pydantic backend for "
        "Whisper transcription under concurrent load."
    ),
    "/writing/intro_post_discussing_blogging_system": (
        "How the Next.js and Tailwind blog uses static generation, responsive "
        "layouts, and fast page loads."
    ),
    "/writing/some_thoughts_on_ai_alignment": (
        "A proposal for external monitor models that apply policy to a primary "
        "model's output, modeled on a criminal-justice system."
    ),
    "/writing/nextjs_github_blogging_system": (
        "How the open-source blog uses GitHub as a headless CMS, Git for version "
        "history, and static generation for page speed."
    ),
}

RECENT_EXCLUDE = {
    "dicklesworthstone",
    "homebrew-sbh",
    "homebrew-tap",
    "scoop-bucket",
}
GITHUB_REPO_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
# Curated rows link a repo as [**Name**](url) or **[Name](url)**.
CURATED_REPO_LINK = re.compile(
    r"\[\*\*([^*\[\]\n]+)\*\*\]\(https://github\.com/Dicklesworthstone/([A-Za-z0-9_.-]+)\)"
    r"|\*\*\[([^\[\]\n]+)\]\(https://github\.com/Dicklesworthstone/([A-Za-z0-9_.-]+)\)\*\*"
)
MARKDOWN_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def replace_line_any(text: str, prefixes: list[str], replacement: str) -> str:
    pattern = re.compile(
        r"^(?:" + "|".join(re.escape(prefix) for prefix in prefixes) + r").*$",
        re.MULTILINE,
    )
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise SystemExit(
            "Expected exactly one README line starting with one of: "
            + ", ".join(prefixes)
        )
    return pattern.sub(lambda _match: replacement, text)


def replace_pattern_exact(
    text: str,
    pattern: str,
    replacement: str,
    *,
    expected: int | None = 1,
) -> str:
    """Replace schema-bound matches; ``None`` means one or more occurrences."""
    compiled = re.compile(pattern, re.MULTILINE)
    matches = list(compiled.finditer(text))
    valid_count = bool(matches) if expected is None else len(matches) == expected
    if not valid_count:
        expectation = "at least 1" if expected is None else str(expected)
        raise SystemExit(
            f"Expected {expectation} README match(es), found {len(matches)}: {pattern}"
        )
    return compiled.sub(lambda _match: replacement, text)


def existing_match(text: str, pattern: str, default: str) -> str:
    match = re.search(pattern, text)
    return match.group(1) if match else default


def existing_badge_message(
    text: str, labels: list[str], legacy_pattern: str, default: str
) -> str:
    static_pattern = re.compile(
        r"!\[[^\]]+\]\(https://img\.shields\.io/static/v1\?(?P<query>[^)]*)\)"
    )
    for match in static_pattern.finditer(text):
        params = dict(parse_qsl(match.group("query"), keep_blank_values=True))
        message = params.get("message")
        if params.get("label") in labels and isinstance(message, str) and message:
            return message
    return existing_match(text, legacy_pattern, default)


def decode_json(text: str) -> object:
    return JSON_DECODER.decode(text)


def repo_metadata_payload() -> str | None:
    content = env("RECENT_REPOS_JSON_CONTENT")
    if content:
        return content

    path = env("RECENT_REPOS_JSON")
    if not path:
        return None
    return Path(path).read_text(encoding="utf-8")


def recent_activity_payload() -> str | None:
    content = env("RECENT_ACTIVITY_JSON_CONTENT")
    if content:
        return content

    path = env("RECENT_ACTIVITY_JSON")
    if not path:
        return None
    return Path(path).read_text(encoding="utf-8")


def between_markers(text: str, start: str, end: str, block: str) -> str:
    if text.count(start) != 1 or text.count(end) != 1:
        raise SystemExit(f"Expected one README marker pair: {start} / {end}")
    marker_pattern = re.compile(
        rf"{re.escape(start)}\n.*?\n{re.escape(end)}",
        re.DOTALL,
    )
    replacement = f"{start}\n{block.rstrip()}\n{end}"
    updated, count = marker_pattern.subn(replacement, text, count=1)
    if count != 1:
        raise SystemExit(
            f"Could not locate complete README marker pair: {start} / {end}"
        )
    return updated


def replace_section_range(
    text: str, start_pattern: str, end_pattern: str, replacement: str
) -> str:
    start_matches = list(re.finditer(start_pattern, text, re.MULTILINE))
    end_matches = list(re.finditer(end_pattern, text, re.MULTILINE))
    if len(start_matches) != 1 or len(end_matches) != 1:
        raise SystemExit(
            "Expected exactly one README section boundary pair for replacement"
        )
    pattern = re.compile(
        f"(?P<start>{start_pattern}).*?(?P<end>{end_pattern})",
        re.DOTALL,
    )

    def repl(match: re.Match[str]) -> str:
        return f"{match.group('start')}{replacement.rstrip()}\n\n{match.group('end')}"

    updated, count = pattern.subn(repl, text, count=1)
    if count != 1:
        raise SystemExit("Could not locate README section range for replacement")
    return updated


def replace_generated_section(
    text: str,
    start: str,
    end: str,
    block: str,
    legacy_start_pattern: str,
    legacy_end_pattern: str,
) -> str:
    """Refresh a marked block, migrating only when neither marker exists."""
    if start in text or end in text:
        return between_markers(text, start, end, block)
    return replace_section_range(
        text,
        legacy_start_pattern,
        legacy_end_pattern,
        f"{start}\n{block}\n{end}",
    )


def round_badge_line(
    label: str, value: str, logo: str = "github", alt_label: str | None = None
) -> str:
    query = urlencode(
        {
            "label": label,
            "message": value,
            "color": "2b2b2b",
            "style": "flat-square",
            "logo": logo,
            "logoColor": "white",
        }
    )
    alt = f"{alt_label or label}: {value}"
    return f"![{alt}](https://img.shields.io/static/v1?{query})"


def approximate_count(formatted: str) -> str:
    """Round a formatted count to two significant figures for "~N" prose."""
    try:
        value = int(formatted.replace(",", ""))
    except ValueError:
        return formatted
    if value < 100:
        return formatted
    return f"{round(value, 2 - len(str(value))):,}"


def discord_badge_line(member_count: str) -> str:
    value = quote(f"{member_count}_members", safe=",_")
    return (
        "[![Discord]"
        f"(https://img.shields.io/badge/Flywheel_Hub-{value}-5865F2"
        "?style=flat-square&logo=discord&logoColor=white)]"
        "(https://discord.gg/gnCHsYDR25)"
    )


def lang_badge(language: str | None, color: str | None) -> str:
    name = language if isinstance(language, str) and language else "Code"
    logo = LANG_LOGOS.get(name, "")
    supplied_color = (
        color if isinstance(color, str) and HEX_COLOR.fullmatch(color) else None
    )
    color_value = (supplied_color or LANG_COLORS.get(name) or "#2b2b2b").lstrip("#")
    logo_part = f"&logo={quote(logo)}&logoColor=white" if logo else ""
    return (
        f"![{name}](https://img.shields.io/badge/-{quote(name)}-{color_value}"
        f"?style=flat-square{logo_part})"
    )


def static_star_badge(repo_name: str, stars: int, color: str) -> str:
    value = quote(f"{stars:,}", safe=",")
    color_value = quote(color.lstrip("#") or "blue")
    repo_marker = quote(f"Dicklesworthstone/{repo_name}", safe="")
    return (
        "![Stars]"
        f"(https://img.shields.io/badge/stars-{value}-{color_value}"
        "?style=flat-square&logo=github&logoColor=white"
        f"&repo={repo_marker})"
    )


def markdown_escape(value: object) -> str:
    value = html.unescape(str(value))
    value = "".join(" " if ord(character) < 32 else character for character in value)
    value = value.strip()
    escaped = (
        value.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("[", "\\[")
        .replace("]", "\\]")
    )
    return html.escape(escaped, quote=False)


def curated_display_names(text: str) -> dict[str, str]:
    """Names the hand-written README tables already give each repository.

    Building Now falls back to these before title-casing the repo name, which
    turns acronyms and file-like names into "Llm Aided Ocr" or
    "Your Source To Prompt.Html". The generated section itself is skipped so a
    fallback name can never feed back into the next run.
    """
    curated = re.sub(
        r"<!-- BEGIN AUTO-BUILDING-NOW -->.*?<!-- END AUTO-BUILDING-NOW -->",
        "",
        text,
        flags=re.S,
    )
    names: dict[str, str] = {}
    for match in CURATED_REPO_LINK.finditer(curated):
        label = match.group(1) or match.group(3)
        repo_name = match.group(2) or match.group(4)
        # Labels are Markdown; drop their backslash escapes so the table
        # builder's own escaping does not double them.
        plain = MARKDOWN_ESCAPE.sub(r"\1", label.strip())
        names.setdefault(repo_name, plain)
    return names


def display_name(repo_name: str, curated: dict[str, str] | None = None) -> str:
    if repo_name in DISPLAY_NAMES:
        return DISPLAY_NAMES[repo_name]
    if curated and curated.get(repo_name):
        return curated[repo_name]
    return repo_name.replace("_", " ").replace("-", " ").title()


def is_draft(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() == "true"


def is_nonnegative_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def parse_activity_timestamp(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


def load_recent_repos() -> list[dict[str, Any]]:
    try:
        payload = recent_activity_payload()
    except OSError as exc:
        print(f"warning: could not load repo metadata: {exc}", file=sys.stderr)
        return []

    if payload is None:
        return []

    try:
        repos = decode_json(payload)
    except json.JSONDecodeError as exc:
        print(f"warning: could not decode repo metadata: {exc}", file=sys.stderr)
        return []
    if not isinstance(repos, list):
        print("warning: repo metadata was not a JSON array", file=sys.stderr)
        return []
    repo_items = []
    seen_names: set[str] = set()
    for repo in repos:
        if not isinstance(repo, dict):
            print("warning: recent activity entry was not an object", file=sys.stderr)
            return []
        activity = repo.get("recentActivity")
        if not isinstance(activity, dict):
            print("warning: recent activity entry omitted metrics", file=sys.stderr)
            return []
        name = repo.get("name")
        url = repo.get("url")
        description = repo.get("description")
        language = repo.get("primaryLanguage")
        language_name = language.get("name") if isinstance(language, dict) else None
        language_color = language.get("color") if isinstance(language, dict) else None
        integer_fields = (
            "commitCount",
            "additions",
            "deletions",
            "changedLines",
        )
        window_days = activity.get("windowDays")
        window_start = activity.get("windowStart")
        window_end = activity.get("windowEnd")
        window_start_at = parse_activity_timestamp(window_start)
        window_end_at = parse_activity_timestamp(window_end)
        integer_values = [activity.get(field) for field in integer_fields]
        if (
            not isinstance(name, str)
            or not name
            or GITHUB_REPO_NAME.fullmatch(name) is None
            or name.lower() in seen_names
            or not isinstance(url, str)
            or url != f"https://github.com/Dicklesworthstone/{name}"
            or repo.get("isArchived") is not False
            or repo.get("isFork") is not False
            or (description is not None and not isinstance(description, str))
            or (language is not None and not isinstance(language, dict))
            or (
                isinstance(language, dict)
                and (
                    not isinstance(language_name, str)
                    or not language_name
                    or (
                        language_color is not None
                        and (
                            not isinstance(language_color, str)
                            or HEX_COLOR.fullmatch(language_color) is None
                        )
                    )
                )
            )
            or not isinstance(window_days, int)
            or isinstance(window_days, bool)
            or window_days < 1
            or window_start_at is None
            or window_end_at is None
            or not is_nonnegative_number(activity.get("score"))
            or any(
                not isinstance(value, int) or isinstance(value, bool) or value < 0
                for value in integer_values
            )
            or not is_nonnegative_number(activity.get("commitCount"))
            or activity.get("commitCount") == 0
        ):
            print("warning: recent activity entry was malformed", file=sys.stderr)
            return []
        changed_lines = activity["changedLines"]
        if (
            changed_lines != activity["additions"] + activity["deletions"]
            or (window_end_at - window_start_at).total_seconds() != window_days * 86_400
            or not math.isclose(
                activity["score"],
                activity["commitCount"] * math.log2(2 + changed_lines),
                rel_tol=0,
                abs_tol=0.000001,
            )
        ):
            print("warning: recent activity metrics were inconsistent", file=sys.stderr)
            return []
        seen_names.add(name.lower())
        repo_items.append(repo)
    repo_items.sort(
        key=lambda repo: (
            repo["recentActivity"].get("score", 0),
            repo["recentActivity"].get("commitCount", 0),
            repo["recentActivity"].get("changedLines", 0),
        ),
        reverse=True,
    )
    selected = []
    for repo in repo_items:
        name = repo.get("name", "")
        lowered = name.lower()
        if lowered in RECENT_EXCLUDE:
            print("warning: recent activity included an excluded repo", file=sys.stderr)
            return []
        if "12_west" in lowered or "12-west" in lowered or "12west" in lowered:
            print("warning: recent activity included an excluded repo", file=sys.stderr)
            return []
        selected.append(repo)
        if len(selected) >= 12:
            break
    return selected


def load_repo_star_counts() -> dict[str, int]:
    try:
        payload = repo_metadata_payload()
    except OSError as exc:
        print(f"warning: could not load repo star counts: {exc}", file=sys.stderr)
        return {}

    if payload is None:
        return {}

    try:
        repos = decode_json(payload)
    except json.JSONDecodeError as exc:
        print(f"warning: could not decode repo star counts: {exc}", file=sys.stderr)
        return {}
    if not isinstance(repos, list):
        print("warning: repo star metadata was not a JSON array", file=sys.stderr)
        return {}
    counts: dict[str, int] = {}
    seen_names: set[str] = set()
    for repo in repos:
        if not isinstance(repo, dict):
            print("warning: repo star metadata entry was malformed", file=sys.stderr)
            return {}
        name = repo.get("name")
        stars = repo.get("stargazerCount")
        if (
            not isinstance(name, str)
            or not name
            or GITHUB_REPO_NAME.fullmatch(name) is None
            or name.lower() in seen_names
            or not isinstance(stars, int)
            or isinstance(stars, bool)
            or stars < 0
        ):
            print("warning: repo star metadata entry was malformed", file=sys.stderr)
            return {}
        seen_names.add(name.lower())
        counts[name] = stars
    return counts


def replace_star_badges(text: str, star_counts: dict[str, int]) -> str:
    dynamic_pattern = re.compile(
        r"!\[Stars\]\("
        r"https://img\.shields\.io/github/stars/Dicklesworthstone/"
        r"(?P<repo>[A-Za-z0-9_.-]+)\?(?P<query>[^)]*)\)"
    )

    def dynamic_repl(match: re.Match[str]) -> str:
        repo = match.group("repo")
        stars = star_counts.get(repo)
        if stars is None:
            print(
                f"warning: no star count found for {repo}; leaving dynamic badge",
                file=sys.stderr,
            )
            return match.group(0)
        query = dict(parse_qsl(match.group("query"), keep_blank_values=True))
        return static_star_badge(repo, stars, query.get("color", "blue"))

    static_pattern = re.compile(
        r"!\[Stars\]\("
        r"https://img\.shields\.io/badge/stars-[^-)]*-(?P<color>[^?)]*)\?"
        r"(?P<query>[^)]*)\)"
    )

    def static_repl(match: re.Match[str]) -> str:
        query = dict(parse_qsl(match.group("query"), keep_blank_values=True))
        owner_repo = query.get("repo", "")
        prefix = "Dicklesworthstone/"
        if not owner_repo.startswith(prefix):
            return match.group(0)
        repo = owner_repo.removeprefix(prefix)
        stars = star_counts.get(repo)
        if stars is None:
            print(
                f"warning: no star count found for {repo}; leaving static badge",
                file=sys.stderr,
            )
            return match.group(0)
        return static_star_badge(repo, stars, match.group("color"))

    text = dynamic_pattern.sub(dynamic_repl, text)
    return static_pattern.sub(static_repl, text)


def withheld_repos() -> set[str]:
    """Repositories that scripts/profile_exclusions.json keeps off the profile."""
    try:
        repos = json.loads(PROFILE_EXCLUSIONS.read_text(encoding="utf-8"))["repos"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"warning: could not load profile exclusions: {exc}", file=sys.stderr)
        return set()
    if not isinstance(repos, dict):
        print("warning: profile exclusions were malformed", file=sys.stderr)
        return set()
    return {str(name).casefold() for name in repos}


def build_recent_repos_table(curated_names: dict[str, str] | None = None) -> str:
    repos = load_recent_repos()
    if not repos:
        return ""
    # A withheld repo's GitHub description usually claims what its code does
    # not do yet, which is why it is withheld, but it still shows here whenever
    # it is busy (FrankenTextiles did, unnoticed, from Oct 24, 2026), so it
    # needs an override. The nightly job treats this warning as work.
    withheld = withheld_repos()
    windows = {
        (
            repo["recentActivity"]["windowDays"],
            repo["recentActivity"]["windowStart"],
            repo["recentActivity"]["windowEnd"],
        )
        for repo in repos
    }
    if len(windows) != 1:
        print("warning: recent activity windows do not match", file=sys.stderr)
        return ""
    window_days, _, window_end = windows.pop()
    # Dated so that a section preserved by a failed measurement shows its age
    # on the page instead of passing for current (it froze unnoticed for two
    # weeks in September 2026).
    end_at = parse_activity_timestamp(window_end)
    if end_at is None:
        return ""
    end_at = end_at.astimezone(PAGE_TIMEZONE)
    lines = [
        (
            f"*Ranked by live default-branch activity over the {window_days} days "
            f"to {end_at:%b} {end_at.day}, {end_at.year}: commits × log₂(2 + "
            "aggregate changed lines). Line totals compare the branch at the start "
            "and end of the window.*"
        ),
        "",
        f"| Project | {LANG_HEADER} | {window_days}-day activity | What it does |",
        "|:--------|:----:|:----------------|:-------------|",
    ]
    for repo in repos:
        name = repo.get("name")
        url = repo.get("url")
        if not name or not url:
            continue
        lang = repo.get("primaryLanguage") or {}
        if not isinstance(lang, dict):
            lang = {}
        activity = repo.get("recentActivity") or {}
        commits = int(activity.get("commitCount") or 0)
        additions = int(activity.get("additions") or 0)
        deletions = int(activity.get("deletions") or 0)
        commit_label = "commit" if commits == 1 else "commits"
        source_description = (
            repo.get("description") or "Recently active public project"
        )
        if name.casefold() in withheld and name not in RECENT_DESCRIPTION_OVERRIDES:
            print(
                f"warning: Building Now shows withheld repo {name} with its GitHub "
                "description; add an honest RECENT_DESCRIPTION_OVERRIDES entry",
                file=sys.stderr,
            )
        elif name not in RECENT_DESCRIPTION_OVERRIDES and repo.get("description"):
            problems = []
            if len(source_description) > MAX_RAW_DESCRIPTION:
                problems.append(f"{len(source_description)} characters")
            hedge = MATURITY_HEDGE.search(source_description)
            if hedge:
                problems.append(f'maturity caveat "{hedge.group(0)}"')
            stat = BUILD_STATS.search(source_description)
            if stat:
                problems.append(f'build stat "{stat.group(0)}"')
            if problems:
                print(
                    f"warning: Building Now shows a raw description for {name} "
                    f"({'; '.join(problems)}); add a RECENT_DESCRIPTION_OVERRIDES entry",
                    file=sys.stderr,
                )
        desc = markdown_escape(
            RECENT_DESCRIPTION_OVERRIDES.get(name, source_description)
        )
        # A bare "*" (as in "Visual A* Pathfinding") would close the bold early.
        label = markdown_escape(display_name(name, curated_names)).replace("*", "\\*")
        lines.append(
            "| "
            f"[**{label}**]({url})"
            " | "
            f"{lang_badge(lang.get('name'), lang.get('color'))}"
            " | "
            f"{commits:,} {commit_label}<br>+{additions:,} / −{deletions:,} lines"
            " | "
            f"{desc} |"
        )
    return "\n".join(lines)


def unescape_next_payload(text: str) -> str:
    text = text.replace(r"\"", '"')
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), text)


def extract_json_array(text: str, marker: str) -> list[dict[str, Any]]:
    start = text.find(marker)
    if start < 0:
        return []
    i = start + len(marker) - 1
    depth = 0
    in_string = False
    escaped = False
    for j in range(i, len(text)):
        ch = text[j]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    try:
                        parsed = decode_json(text[i : j + 1])
                    except json.JSONDecodeError as exc:
                        print(
                            f"warning: could not parse writing metadata after {marker}: {exc}",
                            file=sys.stderr,
                        )
                        return []
                    if not isinstance(parsed, list):
                        return []
                    return parsed
    return []


class WritingPageParser(HTMLParser):
    """Extract article-card text from the server-rendered writing page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[dict[str, str]] = []
        self.href: str | None = None
        self.in_article = False
        self.heading_tag: str | None = None
        self.in_blurb = False
        self.title_parts: list[str] = []
        self.blurb_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "a":
            href = attributes.get("href")
            if isinstance(href, str) and "/writing/" in href:
                self.href = href
                self.in_article = False
                self.heading_tag = None
                self.in_blurb = False
                self.title_parts = []
                self.blurb_parts = []
        elif self.href is not None and tag == "article":
            self.in_article = True
        elif (
            self.in_article
            and self.heading_tag is None
            and tag
            in {
                "h1",
                "h2",
                "h3",
                "h4",
                "h5",
                "h6",
            }
        ):
            self.heading_tag = tag
        elif self.in_article and tag == "p" and not self.blurb_parts:
            self.in_blurb = True

    def handle_endtag(self, tag: str) -> None:
        if tag == self.heading_tag:
            self.heading_tag = None
        elif tag == "p":
            self.in_blurb = False
        elif tag == "article":
            self.in_article = False
        elif tag == "a" and self.href is not None:
            title = "".join(self.title_parts).strip()
            blurb = "".join(self.blurb_parts).strip()
            if title:
                self.items.append({"title": title, "href": self.href, "blurb": blurb})
            self.href = None
            self.in_article = False
            self.heading_tag = None
            self.in_blurb = False

    def handle_data(self, data: str) -> None:
        if self.heading_tag is not None:
            self.title_parts.append(data)
        elif self.in_blurb:
            self.blurb_parts.append(data)


def extract_rendered_writing_items(raw: str) -> list[dict[str, Any]]:
    parser = WritingPageParser()
    parser.feed(raw)
    parser.close()

    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in parser.items:
        href = normalize_writing_href(item.get("href"))
        if href is None or href in seen:
            continue
        seen.add(href)
        normalized: dict[str, Any] = dict(item)
        normalized["href"] = href
        items.append(normalized)
    return items


def fetch_writing_items() -> list[dict[str, Any]]:
    try:
        parsed_url = urlparse(WRITING_URL)
    except ValueError:
        print("warning: writing URL was malformed", file=sys.stderr)
        return []
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        print("warning: writing URL must use HTTP or HTTPS", file=sys.stderr)
        return []
    try:
        with urllib.request.urlopen(WRITING_URL, timeout=20) as response:
            payload = response.read(MAX_WRITING_BYTES + 1)
    except (OSError, http.client.HTTPException) as exc:
        print(f"warning: could not fetch writing page: {exc}", file=sys.stderr)
        return []
    if len(payload) > MAX_WRITING_BYTES:
        print("warning: writing page exceeded the response size limit", file=sys.stderr)
        return []
    raw = payload.decode("utf-8", errors="replace")

    rendered_items = extract_rendered_writing_items(raw)
    # Older deployments exposed explicit metadata arrays in the Next.js
    # hydration payload. Retain that path as a compatibility source, and merge
    # it with rendered cards: streaming or partially cached HTML can contain
    # only the first rendered card even though the hydration data is complete.
    decoded = unescape_next_payload(raw)
    items = list(rendered_items)
    seen = {item["href"] for item in rendered_items}
    for marker in ['"featured":[', '"archive":[']:
        for item in extract_json_array(decoded, marker):
            if not isinstance(item, dict):
                continue
            href = normalize_writing_href(item.get("href"))
            if href is None or href in seen:
                continue
            if is_draft(item.get("draft")):
                continue
            seen.add(href)
            normalized = dict(item)
            normalized["href"] = href
            items.append(normalized)
    return items


def normalize_writing_href(value: object) -> str | None:
    """Accept only same-site HTTP(S) links and encode Markdown delimiters."""
    if not isinstance(value, str) or not value or any(ord(ch) < 32 for ch in value):
        return None
    try:
        absolute = urljoin(SITE_ROOT, value)
        parsed = urlparse(absolute)
        hostname = parsed.hostname
    except ValueError:
        return None
    if (
        parsed.scheme not in {"http", "https"}
        or (hostname or "").lower()
        not in {"jeffreyemanuel.com", "www.jeffreyemanuel.com"}
        or parsed.username is not None
        or parsed.password is not None
    ):
        return None
    return quote(absolute, safe=":/?#[]@!$&'*+,;=%~._-")


def build_writing_block() -> str:
    items = fetch_writing_items()
    if not items:
        return ""
    lines = []
    for item in items:
        title_raw = item.get("title")
        href = item.get("href", "")
        blurb_raw = item.get("blurb")
        if (
            not isinstance(title_raw, str)
            or not title_raw.strip()
            or not isinstance(href, str)
            or not href
            or (blurb_raw is not None and not isinstance(blurb_raw, str))
        ):
            print("warning: writing metadata item was malformed", file=sys.stderr)
            return ""
        title = markdown_escape(title_raw)
        path = urlparse(href).path.rstrip("/") or "/"
        blurb = markdown_escape(
            WRITING_BLURB_OVERRIDES.get(path, blurb_raw or "")
        )
        line = f"- **[{title}]({href})**"
        if blurb:
            line += f": {blurb}"
        lines.append(line)
    return "\n".join(lines)


class OpenGraphImageParser(HTMLParser):
    """Find a page's first og:image meta tag."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.image: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "meta" or self.image is not None:
            return
        attributes = dict(attrs)
        key = attributes.get("property") or attributes.get("name")
        content = attributes.get("content")
        if key == "og:image" and isinstance(content, str) and content.strip():
            self.image = content.strip()


def open_url(url: str, limit: int) -> tuple[str, bytes, str]:
    """Return a response's content type, first ``limit`` bytes, and final URL."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        return (
            response.headers.get("Content-Type", ""),
            response.read(limit),
            response.geturl(),
        )


def serves_image(url: str) -> bool:
    try:
        content_type, _, _ = open_url(url, 1)
    except (OSError, ValueError, http.client.HTTPException):
        return False
    return content_type.split(";", 1)[0].strip().lower().startswith("image/")


def site_host(url: str) -> str:
    return (urlparse(url).hostname or "").removeprefix("www.")


def advertised_preview(page_url: str) -> str | None:
    """The page's current og:image, if it is an HTTPS URL on the page's site."""
    try:
        _, body, final_url = open_url(page_url, MAX_PAGE_BYTES)
        parser = OpenGraphImageParser()
        parser.feed(body.decode("utf-8", errors="replace"))
        if parser.image is None:
            return None
        image = urljoin(final_url, parser.image)
        same_site = site_host(image) == site_host(page_url) != ""
        scheme = urlparse(image).scheme
    except (OSError, ValueError, http.client.HTTPException):
        return None
    if scheme != "https" or not same_site or any(
        ord(character) <= 32 or character in "\"'<>" for character in image
    ):
        return None
    return image


def refresh_live_demo_previews(text: str) -> str:
    """Swap a broken Live Demos preview for the site's current og:image.

    A site that drops or renames its preview image can still answer the old
    URL with 200 HTML, which GitHub renders as a broken image. Only a
    preview that no longer serves an image is replaced, and only by an HTTPS
    image on the card's own site that verifiably serves one.
    """
    start = text.find(LIVE_DEMOS_HEADING)
    if start < 0:
        return text
    end = text.find("\n## ", start)
    end = len(text) if end < 0 else end
    section = text[start:end]
    cards = list(LIVE_DEMO_CARD.finditer(section))
    with ThreadPoolExecutor(max_workers=8) as pool:
        working = list(
            pool.map(lambda card: serves_image(html.unescape(card["image"])), cards)
        )
    for card, ok in zip(cards, working):
        if ok:
            continue
        page = html.unescape(card["page"])
        current = advertised_preview(page)
        if current is None or current == html.unescape(card["image"]):
            print(
                f"warning: Live Demos preview for {page} does not serve an image",
                file=sys.stderr,
            )
            continue
        if not serves_image(current):
            print(
                f"warning: Live Demos preview for {page} does not serve an image, "
                "and neither does its current og:image",
                file=sys.stderr,
            )
            continue
        print(f"Live Demos preview for {page} now uses {current}", file=sys.stderr)
        replacement = card.group(0).replace(
            f'src="{card["image"]}"', f'src="{html.escape(current, quote=True)}"'
        )
        section = section.replace(card.group(0), replacement)
    return text[:start] + section + text[end:]


def write_atomically(path: Path, content: str) -> None:
    """Replace a text artifact only after its complete contents are durable."""
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except FileNotFoundError:
        mode = 0o644
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary_path = Path(temporary)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            os.fchmod(handle.fileno(), mode)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def main() -> None:
    original = README.read_text(encoding="utf-8")
    text = original
    existing_stars_label = existing_badge_message(
        text,
        ["Stars"],
        r"badge/Stars-([^-/]+)-",
        "0+",
    )
    existing_projects = existing_badge_message(
        text,
        ["Repos", "Projects"],
        r"badge/(?:Projects|Repos)-([^-/]+)-",
        "0",
    )
    existing_contributions = existing_badge_message(
        text,
        ["Contributions (1yr)", "Contributions"],
        r"badge/Contributions(?:_\([^)]*\))?-([^-/]+)-",
        "0",
    )
    if existing_contributions == "0":
        existing_contributions = existing_match(
            text,
            r"> \*\*([\d,]+) contributions in the past year\.?\*\*",
            "0",
        )
    existing_followers_label = existing_badge_message(
        text,
        ["Followers"],
        r"badge/Followers-([^-/]+)-",
        "0+",
    )
    existing_x_label = existing_badge_message(
        text,
        ["X Followers", "X_Followers"],
        r"badge/(?:X_Followers|[^-]+_Followers)-([^-/]+)-",
        "0",
    )
    existing_discord_members = existing_match(
        text,
        r"Flywheel_Hub-([\d,]+)_members",
        "0",
    )

    text = replace_line_any(
        text,
        ["![Stars](", "![Stars:"],
        round_badge_line("Stars", env("README_STARS_LABEL", existing_stars_label)),
    )
    text = replace_line_any(
        text,
        ["![Repos](", "![Repos:", "![Projects](", "![Projects:"],
        round_badge_line(
            "Projects", env("OPEN_SOURCE_PROJECTS", existing_projects)
        ),
    )
    text = replace_line_any(
        text,
        [
            "![Contributions](",
            "![Contributions:",
            "![Contributions_(1yr)](",
            "![Contributions_(1yr):",
        ],
        round_badge_line(
            "Contributions (1yr)",
            env(
                "README_CONTRIBUTIONS", env("CONTRIBUTIONS_FMT", existing_contributions)
            ),
            alt_label="Contributions",
        ),
    )
    text = replace_line_any(
        text,
        ["![Followers](", "![Followers:"],
        round_badge_line(
            "Followers", env("README_FOLLOWERS_LABEL", existing_followers_label)
        ),
    )
    text = replace_line_any(
        text,
        ["![X](", "![X:", "![X_Followers](", "![X_Followers:"],
        round_badge_line(
            "X Followers",
            env("X_FOLLOWERS_LABEL", existing_x_label),
            logo="x",
            alt_label="X",
        ),
    )
    discord_members = env("DISCORD_MEMBERS_FMT", existing_discord_members)
    text = replace_line_any(
        text,
        ["[![Discord]("],
        discord_badge_line(discord_members),
    )

    contribution_text = env("README_CONTRIBUTIONS", existing_contributions)
    text = replace_pattern_exact(
        text,
        r"> \*\*[\d,]+ contributions in the past year\.?\*\*",
        f"> **{contribution_text} contributions in the past year.**",
    )

    open_source_projects = env("OPEN_SOURCE_PROJECTS", existing_projects)
    stats_sentence = (
        f"- {env('README_STARS_LABEL', existing_stars_label)} GitHub stars, "
        f"{env('README_FOLLOWERS_LABEL', existing_followers_label)} GitHub followers, "
        f"{open_source_projects} open-source projects, "
        f"{env('X_FOLLOWERS_LABEL', existing_x_label)} X followers"
    )
    text = replace_pattern_exact(
        text,
        r"- [\d,.kKmM+]+ GitHub stars, [\d,.kKmM+]+ GitHub followers, "
        r"\d+ open-source projects, [\d,.kKmM+]+ X followers",
        stats_sentence,
    )

    text = replace_pattern_exact(
        text,
        r"~[\d,]+ members",
        f"~{approximate_count(discord_members)} members",
        expected=None,
    )

    text = text.replace("label=\u2b50", "label=%E2%AD%90")
    star_counts = load_repo_star_counts()
    if star_counts:
        text = replace_star_badges(text, star_counts)

    recent_block = build_recent_repos_table(curated_display_names(text))
    if recent_block:
        start = "<!-- BEGIN AUTO-BUILDING-NOW -->"
        end = "<!-- END AUTO-BUILDING-NOW -->"
        text = replace_generated_section(
            text,
            start,
            end,
            recent_block,
            r"## What I'm Building Now\n\n",
            r"### Live Demos",
        )

    writing_block = build_writing_block()
    if writing_block:
        start = "<!-- BEGIN AUTO-WRITING -->"
        end = "<!-- END AUTO-WRITING -->"
        text = replace_generated_section(
            text,
            start,
            end,
            writing_block,
            r"Selected essays from \[jeffreyemanuel\.com/writing\]"
            r"\(https://www\.jeffreyemanuel\.com/writing\):\n\n",
            r"---\n\n## GitHub Activity",
        )

    text = refresh_live_demo_previews(text)

    if text != original:
        write_atomically(README, text)


if __name__ == "__main__":
    main()
