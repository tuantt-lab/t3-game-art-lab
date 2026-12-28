# Game Art Lab

[![CI](https://github.com/tuantt-lab/t3-game-art-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/tuantt-lab/t3-game-art-lab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg?logo=python&logoColor=white)](docs/getting-started.md)

**English** · [Tiếng Việt](README.vi.md)

**Skills and checking tools that help Claude Code or Codex with 2D game art: Spine rigs and animation, VFX, Photoshop, After Effects and Unity.**

It is for artists, animators and VFX artists on 2D games. You do not need to write code: the assistant reads the guides and runs commands on files you export, and you look at the picture and decide.

The Python tools check Spine 4.2 exports and rendered PNGs, [inspect PSD and PSB layers](lab/tools/psd-check/README.md), and [pack, split and preview PNG sprite sheets](lab/tools/sprite-sheet/README.md). For Unity, [inspect particle settings and asset references in text prefabs](lab/tools/unity-particle-check/README.md) before opening the Editor. [Current limits](#current-limits)

## Try it in a minute

You need Git and Python 3.11 or later, nothing else. This checks a sample Spine clip:

```sh
git clone https://github.com/tuantt-lab/t3-game-art-lab.git
cd t3-game-art-lab
python scripts/t3lab.py run review-loop/loop check examples/lantern/lantern-v1.json --clip gust --loop
```

It finds the four deliberate faults and exits with code 1:

```text
ERROR mesh-fold              frames 32-35, tassel: 1 triangle(s) turn over, so the texture folds on itself
ERROR loop-seam              frame 96, tassel: last frame is 14.0 units away from the first
WARN  order-effect-over-body frames 20-32, glow: looks like a back effect by name but is drawn over hook, cord, tassel, lantern
WARN  pop                    frames 50-51, tassel: moves much further in this frame than in the frames around it
check: 2 error(s), 2 warning(s)
```

Now confirm that version 3 changed only what was marked:

```sh
python scripts/t3lab.py run review-loop/loop compare examples/lantern/lantern-v2.json examples/lantern/lantern-v3.json examples/lantern/lantern-v2-marks.json
```

```text
CHANGED  tassel: frames 35-95 (marked)
compare: only the marked parts and frames changed
```

There are samples for the other checks too: a clean rig, an effect sequence with three deliberate faults, and separated image parts with one spot to look at. The last two exit with code 1.

```sh
python scripts/t3lab.py run rig-check/rig examples/lantern/lantern-v3.json --images examples/lantern/images
python scripts/t3lab.py run png-check/sequence examples/glow-sequence/faults --fps 24 --loop
python scripts/t3lab.py run png-check/cutout examples/lantern/images
```

On macOS and Linux, use `python3` if `python` is not available.

## What it helps with

| Everyday job | Give the assistant | You get |
| --- | --- | --- |
| Revise a clip without touching approved parts | The JSON exported from Spine and your notes | A new version, compared with the old one frame by frame |
| Check a rig before delivery | The JSON and the images folder | Missing images, idle bones, wrong weights, keys between frames |
| Check an effect rendered from After Effects | The folder with the PNG sequence | Missing frames, flashes, clipped edges, an open loop |
| Check parts just cut out in Photoshop | The separated PNG files | A page that shows every edge on three backgrounds, and likely background leftovers |
| Paint missing art, build an effect, plan a new clip | Pictures from the game and your request | The assistant follows the written steps, and you approve |

**To let an assistant look at this repository:** send it the link and ask it to read [docs/ai-start.md](docs/ai-start.md) first. That page lists which skill fits which job, commands to verify the tools, and the limits.

## A loop for Spine clips

The largest part of the repository is a loop for making and revising Spine clips: numeric checks run first, a person marks the exact frames to change, and the assistant edits only those.

![Three versions of a lantern clip: four faults found, the tassel marked, a revision that changes only the tassel](docs/assets/review-loop.webp)

*The sample in this repository, at real speed. Version 1 has four deliberate faults, version 2 is clean and has one mark, version 3 changes only the tassel.*

Ask an assistant to fix "the tassel is too stiff" and you often get back a clip where parts you had approved have moved too. This loop holds to three rules:

- **A person decides the look.** The assistant never approves its own work. Handoff requires an approval file made for the exact version being delivered.
- **Only marked areas change.** A mark is a frame range, a part and a note. `compare` checks every frame and reports anything else that moved. A mark covers motion only: a different image, blend mode, size or mesh on the marked part is reported too.
- **Checks run before anyone looks.** Mesh folds, loop seams, single-frame jumps and draw order are tested by number first.

| Step | Who | Result |
| --- | --- | --- |
| 1. Short brief | Person and assistant | Five lines, each one checkable |
| 2. Build or edit | Assistant or artist | A new JSON file; old versions stay |
| 3. `check` | Tool | Faults listed by frame |
| 4. `preview` and `page` | Reviewer | 1× video and a list of changes |
| 5. `brief`, then edit | Assistant | Keys changed inside the marks only |
| 6. `compare` | Tool | Confirmation that the rest did not move |
| 7. `handoff` | Reviewer approves, tool packs | Files with SHA-256 and a list of what is unchecked |

### Preview, mark and hand off

These steps also need a Spine runtime (you download it; it has its own license), Chrome or Edge, and FFmpeg. The `npm` command comes with Node.js. [How to get them](lab/tools/spine-preview/README.md)

```sh
npm install --prefix spine-runtime "@esotericsoftware/spine-webgl@~4.2.0"
python scripts/t3lab.py run spine-preview/preview examples/lantern/lantern-v3.json --output review-v3 --runtime spine-runtime/node_modules/@esotericsoftware/spine-webgl/dist/iife/spine-webgl.js
python scripts/t3lab.py run review-loop/loop page examples/lantern/lantern-v3.json --clip gust --loop --preview review-v3 --lang en
```

Open `review-v3/review.html`. Stop on a frame, drag a box around a part, write a note and download the list of changes, or press Approve to download `lantern-v3-approval.json`. Copy that file to the repository root, then:

```sh
python scripts/t3lab.py run review-loop/loop handoff examples/lantern/lantern-v3.json --clip gust --loop --approval lantern-v3-approval.json --images examples/lantern/images --preview review-v3 --output handoff-v3
```

![The review page in a browser with an orange box around the tassel](docs/assets/review-page.png)

## Current limits

- It reads Spine 4.2 JSON. For clips with IK, transform, path or physics constraints, or linked meshes, the tools print what they did not check. `compare` with marks does not solve constraints either. It follows what each one reads, and fails when a change such as a moved IK target can reach an unmarked part, naming the part, the frames and the constraint. It cannot say how far that part moved, or whether you would see it. Differences no larger than export rounding are left out, and a `ROUNDED` line says so.
- The PNG sequence check needs an alpha channel. For an effect rendered on black it reports the missing alpha, then skips brightness, edges and the loop.
- `check` does not report a part that shows for exactly one frame, because a hit can flash on purpose. A part that drops out for one frame is reported only when it looks like an effect.
- The checks do not judge whether motion looks good. The tools do not cut or paint images, and they do not read `.spine`, `.psd` or `.aep` files.
- Nothing here drives Spine, Photoshop, After Effects or Unity. Someone still has to play the clip in the game.
- The samples are small: a lantern with nine bones and a glow. There is no character sample yet, and clip preview has only been tried on Windows.
- The approval file is not a signature. Anyone can create one, so the loop relies on the reviewer pressing Approve.

## Install

Two ways to install. Pick one, or the same skills appear twice. You can also skip installing and let the assistant read the skill files in this repository.

### As plugins

Works in Claude Code and Codex. Choose only the areas you need:

| Plugin | Skills for |
| --- | --- |
| `game-art-spine` | Spine clips and rigs, planning and timing motion |
| `game-art-2d` | Art style, sprites and atlases, Photoshop, handoff between apps, Git LFS |
| `game-art-vfx` | Layered effects, After Effects |
| `game-art-unity` | Animation, Spine runtime, particles and shaders, mobile textures, asset organization |

Claude Code, in a terminal:

```sh
claude plugin marketplace add tuantt-lab/t3-game-art-lab
claude plugin install game-art-spine@t3-game-art-lab
```

Codex:

```sh
codex plugin marketplace add tuantt-lab/t3-game-art-lab
codex plugin add game-art-spine@t3-game-art-lab
```

Each plugin carries its own copy of this repository (about 4 MB), so the checking tools come along; they need Python 3.11 or later. To update in Claude Code, run `claude plugin update game-art-spine@t3-game-art-lab`. To remove, run `claude plugin uninstall game-art-spine@t3-game-art-lab`.

### With the installer

Registers all 17 skills from your clone; the plugins leave out `t3-help`, which explains this installer. Windows, for Codex and Claude Code:

```powershell
.\setup.ps1          # preview, writes nothing
.\setup.ps1 -Apply   # install
.\t3lab doctor       # verify
```

macOS, for Claude Code:

```sh
./setup.sh
./setup.sh --apply
./t3lab.sh doctor
```

The installer adds the skills and one marked block to the assistant's global instruction file (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`), and keeps what you wrote there. To try the installer in a separate folder, add `-TargetHome <folder>` (Windows) or `--home <folder>` (macOS). Updating, uninstalling, Linux and common errors are covered in the [installation guide](docs/getting-started.md) (in Vietnamese).

### Then ask as usual

Start a new assistant session to see the skills. The [`t3-review-loop`](t3/.agents/skills/t3-review-loop/SKILL.md) skill walks the assistant through the seven steps above:

> Revise the `gust` clip in `lantern-v2.json` using `lantern-v2-marks.json`. Keep everything that is not marked.

## Other skills

The repository also has 16 short skills that the assistant loads when a task calls for them. [Full catalog](t3/README.md)

| Area | Covers |
| --- | --- |
| Spine rigs | Splitting parts, meshes, weights, draw order, key cleanup, checks before export. [Skill](t3/.agents/skills/t3-spine-rigging/SKILL.md) |
| Effects | Core, edge, glow, particle and smoke layers, their depth and timing. [Skill](t3/.agents/skills/t3-vfx-layers/SKILL.md) |
| Art style | Making new art fit the existing art, checked at display size. [Skill](t3/.agents/skills/t3-art-direction/SKILL.md) |
| Spine in Unity | Choosing a runtime and renderer, importing skeletons, checking mixes, events and skins. [Skill](t3/.agents/skills/t3-spine-unity-runtime/SKILL.md) |
| Unity | [Animation](t3/.agents/skills/t3-unity-animation/SKILL.md), [VFX and shaders](t3/.agents/skills/t3-unity-vfx-shaders/SKILL.md), [mobile textures](t3/.agents/skills/t3-unity-mobile-textures/SKILL.md), [asset organization](t3/.agents/skills/t3-unity-asset-organization/SKILL.md) |
| 2D art and Photoshop | Splitting text, logos and parts, layer naming, sprite cropping, color and alpha checks, batch export. [2D art](t3/.agents/skills/t3-2d-art-prep/SKILL.md) · [Photoshop](t3/.agents/skills/t3-photoshop-assets/SKILL.md) |
| After Effects | Expressions, Render Queue, PNG sequences with alpha. [Basics](t3/.agents/skills/t3-after-effects-basics/SKILL.md) · [Scripting](t3/.agents/skills/t3-after-effects-scripting/SKILL.md) |
| Foundations and handoff | [Planning, timing and easing](t3/.agents/skills/t3-animation-fundamentals/SKILL.md), [Git LFS](t3/.agents/skills/t3-git-lfs-assets/SKILL.md), [cross-app handoff](t3/.agents/skills/t3-cross-app-handoff/SKILL.md), [help](t3/.agents/skills/t3-help/SKILL.md) |

Other Python tools: [`rig-check`](lab/tools/rig-check/README.md) checks a Spine rig, [`png-check`](lab/tools/png-check/README.md) checks PNG sequences and separated parts, [`motion-study`](lab/tools/motion-study/README.md) summarizes the key rhythm of a clip, [`animation-authoring`](lab/tools/animation-authoring/README.md) helps write Spine 4.2 keys as numbers, and [`refs`](lab/refs/README.md) verifies a reference library with SHA-256.

Skills, this page and the [start page for AI assistants](docs/ai-start.md) are in English. The other documentation and some command messages are in Vietnamese.

## Documentation

- [Start page for AI assistants](docs/ai-start.md)
- [Documentation index](docs/README.md)
- [Install and update](docs/getting-started.md)
- [Roadmap](ROADMAP.md)
- [Architecture](docs/architecture.md)
- [Token efficiency for agents](docs/token-efficiency.md)
- [Changelog](CHANGELOG.md)

## Contributing

Bug reports, proposals and pull requests are welcome, in English or Vietnamese. The tools and tests need no Spine, Photoshop or Unity. Pick something from the [roadmap](ROADMAP.md), then see the [contribution guide](CONTRIBUTING.en.md), the [code of conduct](CODE_OF_CONDUCT.md) and [how to report a security problem](SECURITY.md).

## License

[MIT](LICENSE). Spine, Photoshop, After Effects and Unity belong to their respective owners, are licensed separately, and are not included in this repository.
