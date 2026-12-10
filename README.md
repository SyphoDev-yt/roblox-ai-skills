<div align="center">

<img src="assets/syphodev-logo.png" alt="SyphoDev" width="420">

# Roblox AI Skills

**Claude Code skills and agents that take a Roblox game from idea to launch.**

Pick an idea that can work, build it, launch it with real analytics, and keep your AI's memory between sessions.

[![GitHub stars](https://img.shields.io/github/stars/SyphoDev-yt/roblox-ai-skills?style=flat&logo=github&label=Stars&color=ff4b3a)](https://github.com/SyphoDev-yt/roblox-ai-skills/stargazers)
[![Skills](https://img.shields.io/badge/skills-18-1a1a24)](#the-skills)
[![Built for Claude Code](https://img.shields.io/badge/built%20for-Claude%20Code-d97757)](https://claude.com/claude-code)
[![Free licence](https://img.shields.io/badge/licence-free-2ea44f)](LICENSE.txt)

[![YouTube](https://img.shields.io/badge/YouTube-@SyphoDev-ff0000?logo=youtube&logoColor=white)](https://www.youtube.com/@SyphoDev)
[![Discord](https://img.shields.io/badge/Discord-Join%20the%20server-5865F2?logo=discord&logoColor=white)](https://discord.gg/Q3QAdegewT)
[![Course](https://img.shields.io/badge/Course-AI%20for%20Roblox%20dev-ff4b3a)](https://payhip.com/b/S9gWL)

[Quick start](#quick-start) · [The skills](#the-skills) · [What's new](#whats-new-in-the-300-star-update) · [Requirements](#requirements) · [More from SyphoDev](#more-from-syphodev)

</div>

---

> **Thank you for 300 stars.** These skills went free when the channel hit 1,000 subscribers. This update
> adds seven new skills and reworks every existing one.

## Quick start

1. Install [Claude Code](https://claude.com/claude-code) and Roblox Studio.
2. Install all 18 skills with one command (needs [Node.js](https://nodejs.org)):

   ```
   npx skills add SyphoDev-yt/roblox-ai-skills -g --skill "*" --agent claude-code -y
   ```

   Drop `--agent claude-code` to choose other agents (Codex, Cursor, Gemini CLI and more).

   **Or use the installer**, which also adds the seven helper agents that `roblox-build-orchestrator`
   runs in parallel. Download this repo (**Code > Download ZIP**), unzip it anywhere, then:
   - **Windows:** right-click `install.ps1` > **Run with PowerShell**
   - **macOS / Linux:** `bash install.sh`
   - Or copy `skills/*` into `~/.claude/skills/` and `agents/*` into `~/.claude/agents/` yourself.
3. Restart Claude Code and type:

   ```
   /roblox-skills-setup
   ```

The setup skill checks what you have installed, tells you what each missing tool is for, and writes a
`LOCAL.md` inside each skill with your own folders and tool paths. You never edit a skill by hand. Run it
again whenever you move things or install something new.

Then start building:

```
/roblox-game-ideas
/create-roblox-game make me a tycoon game
use roblox-ui to make a shop screen
```

## How it fits together

```mermaid
flowchart LR
    A["Pick the idea<br/>game-ideas · feasibility · market-research"] --> B["Build it<br/>code · UI · maps · models · VFX · SFX · animation · cutscenes"]
    B --> C["Launch it<br/>liveops: funnels, pacing, shop gate"]
    C --> D["Grow it<br/>game-health: retention, payers, fixes"]
    D -. "what to change next" .-> B
    M[("obsidian-brain<br/>memory")] -.- A
    M -.- B
    M -.- C
    M -.- D
```

`create-roblox-game` is the front door: it drives the build skills stage by stage, and
`roblox-build-orchestrator` hands the asset stages to agents that run in parallel.

## The skills

### Pick the idea

| Skill | What it does |
|---|---|
| `roblox-game-ideas` | Scans the live Roblox charts and trends for games breaking out, then designs ideas for the niches still early enough to enter |
| `game-feasibility` | A brutally honest score out of 100 for a game idea, with the fatal flaws and what would fix them |
| `roblox-market-research` | Has it been done? Who are the real competitors? Live numbers from Roblox's own APIs |

### Build it

| Skill | What it does |
|---|---|
| `create-roblox-game` | The front door. One design file to a playable game, stage by stage |
| `roblox-build-orchestrator` | Runs the asset stages in parallel with agents and logs the build |
| `roblox-code` | Scaffolds a Rojo + Knit project and proves the code with no-Studio gates: build, tests, types, lint |
| `roblox-ui` | Builds GUI from a JSON spec: a PNG mockup, a Rojo model file and a Luau builder from one source |
| `roblox-map` | Lays out maps from a spec and proves they are playable: reach, falls, sightlines |
| `roblox-3d-model` | Builds game-ready MeshParts in headless Blender: creatures from a reference picture, props from their real parts, plants and foliage, all painted and inside Roblox's budget |
| `roblox-texture-gen` | Textures and materials for your meshes and parts |
| `roblox-vfx` | Builds VFX in a browser simulator of Roblox's particles, with generated textures and Blender meshes, then exports a Studio kit. Also harvests effects from packs you own |
| `roblox-sfx` | Finds, checks and wires sound effects from the Creator Store |
| `roblox-animation` | Authors R15 and R6 animations headlessly in Blender from a pose spec |
| `roblox-cutscene` | Storyboard first, then in-engine cutscenes with real film grammar and anime impact |

### Launch and grow it

| Skill | What it does |
|---|---|
| `roblox-liveops` | Funnels, a pacing simulator, tutorials, a shop gate and a feedback box, so your launch is measured |
| `roblox-game-health` | How is my game doing? Retention, session length, payers and funnels against benchmarks, with what to fix |

### Remember it

| Skill | What it does |
|---|---|
| `obsidian-brain` | Memory between sessions. Your AI loads what it needs at the start and saves decisions as it goes, in a plain-Markdown vault (Obsidian optional) |

### Setup

| Skill | What it does |
|---|---|
| `roblox-skills-setup` | Sets everything up on your machine. Run this first |

Plus **7 agents** in `agents/` that the orchestrator hands work to.

## What's new in the 300-star update

- **New: `obsidian-brain`.** Persistent memory for your AI, with a starter vault.
- **New: `roblox-cutscene`.** Storyboarded, film-style in-engine cutscenes.
- **New: the idea-to-launch set.** `roblox-game-ideas`, `game-feasibility`, `roblox-market-research`,
  `roblox-liveops` and `roblox-game-health`.
- **Every existing skill reworked.** More checks that catch the AI's mistakes before you see them, and a
  lot of fixes:
  - **UI:** console and gamepad support, a settings page, translation and native Roblox styling.
  - **Maps:** closed-shell meshes and stronger playability proofs.
  - **Code:** type checking, plus references for datastores, purchases, physics and performance.
  - **3D models:** every model is now built in Blender, including a new creature route that builds from a reference picture.
  - **Textures:** rebuilt.
  - **Orchestrator:** hands work to agents by default.

## Requirements

You don't need everything for everything. The setup skill only asks about the parts you want.

| For | You need |
|---|---|
| Everything | Claude Code, Roblox Studio with its official MCP enabled, Python 3.11+ |
| Code | Rojo, Wally, Lune, Selene, StyLua (all free) |
| 3D models and animation | Blender 4.x (a free Hugging Face account only if you want the optional generated-mesh route) |
| Permanent uploads (optional) | A free Roblox Open Cloud API key |
| Game health (optional) | An Open Cloud API key with analytics read access for your own game |
| Memory | Nothing extra. Obsidian is optional, for browsing the vault yourself |

## Good to know

- **Your keys stay yours.** Skills read API keys from environment variables. Nothing in this pack asks
  you to paste a key into a file or a chat.
- **VFX builds its library on your machine.** `roblox-vfx` generates its own textures (2,000+) and
  meshes locally, so they are not in the download. Follow "First run" at the top of its `SKILL.md` (needs
  Python with numpy, scipy and Pillow, plus Blender). Its harvester ships empty: you take free VFX packs
  into your own Roblox account and it builds your library from them. Check each pack's terms before
  publishing a game with its effects.
- **Model licences matter.** Read `skills/roblox-3d-model/references/licences.md` before generating
  models. Some AI model licences exclude some regions or uses.
- **`LOCAL.md` is personal.** If you share your own version of a skill, leave it out.

<details>
<summary><strong>Kaggle is off (since 2026-10-19)</strong></summary>

<br>

Earlier versions ran the 3D mesh step (and an icon test) on free Kaggle GPUs. **Don't.** Kaggle's Terms
of Use only allow "internal, personal, non-commercial use", and its Acceptable Use Policy
(kaggle.com/aup) bans using its resources for "server farming" or "activity unrelated to ML data
science". Running this pipeline there got my account banned for "resource abuse".

The Kaggle scripts now stop with a message instead of running. If you set Kaggle up already, stop using
it for your game, and don't make a second Kaggle account (the Terms ban that too). Every model is now
built in Blender on your own machine; the optional generated-mesh route uses a Hugging Face Space, one at a
time. Details are at the top of `skills/roblox-3d-model/SKILL.md`.

</details>

## More from SyphoDev

These skills are the tools. If you want to see how they are used, or learn to build and improve your own:

| | |
|---|---|
| **[YouTube](https://www.youtube.com/@SyphoDev)** | Roblox dev and AI videos: full game builds, tutorials and devlogs |
| **[Discord](https://discord.gg/Q3QAdegewT)** | The community: help with these skills, sharing what you're making, and free resources |
| **[The course](https://payhip.com/b/S9gWL)** | My course on using AI for Roblox development: how I build, test and improve skills like these, and how to make them your own |
| **[The membership](https://payhip.com/b/azTLv)** | Resources made for your AI: a monthly drop of Roblox assets your AI can read and use, the skill that made them, and a licence to use them in your games |

## Licence

Free to use, including in commercial Roblox games. See [`LICENSE.txt`](LICENSE.txt) for the full terms.
