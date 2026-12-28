# AI assistants: read this first

**English** · [Tiếng Việt](ai-start.vi.md)

**Skills** are Markdown guides for each kind of work. **Tools** are Python commands that check Spine exports and PNGs, inspect Photoshop layers and Unity particle prefabs, and pack, split or preview PNG sprite sheets. Answer people in their own language.

## Verify the tools

You need Git and Python 3.11 or later. There are no packages to install, and none of these commands changes a file. Run them from the repository root. Use `python3` if `python` is not available.

| Command, after `python scripts/t3lab.py run` | Last line | Exit code |
| --- | --- | --- |
| `review-loop/loop check examples/lantern/lantern-v1.json --clip gust --loop` | `check: 2 error(s), 2 warning(s)` | 1 |
| `review-loop/loop compare examples/lantern/lantern-v2.json examples/lantern/lantern-v3.json examples/lantern/lantern-v2-marks.json` | `compare: only the marked parts and frames changed` | 0 |
| `rig-check/rig examples/lantern/lantern-v3.json --images examples/lantern/images` | `rig: 0 error(s), 0 warning(s)` | 0 |
| `png-check/sequence examples/glow-sequence/faults --fps 24 --loop` | `sequence: 1 error(s), 2 warning(s)` | 1 |
| `png-check/cutout examples/lantern/images` | `cutout: 5 piece(s), 1 warning(s)` | 1 |

Code 1 is correct here: the samples have deliberate faults, or a spot that needs a look. Code 2 means the command could not read the file. Check the repository structure with `python scripts/t3lab.py check`, and run every test with `python scripts/run_tests.py all` (a few minutes).

## Which skill for which job

If the skills are not installed, open the file in the middle column and follow it.

| The person wants to | Skill | Tool that goes with it |
| --- | --- | --- |
| Revise a Spine clip from notes and keep the approved parts | [t3-review-loop](../t3/.agents/skills/t3-review-loop/SKILL.md) | `review-loop/loop`, `spine-preview/preview` |
| Split parts, place bones, build meshes and weights, clean keys, check before export | [t3-spine-rigging](../t3/.agents/skills/t3-spine-rigging/SKILL.md) | `rig-check/rig` |
| Plan a new clip, find where a clip is weak, choose timing for UI | [t3-animation-fundamentals](../t3/.agents/skills/t3-animation-fundamentals/SKILL.md) | `motion-study/study` reads the key rhythm |
| Paint more art, or change art, so it fits the game | [t3-art-direction](../t3/.agents/skills/t3-art-direction/SKILL.md) | None, a person has to look |
| Build an effect in layers, find a flash or a clipped edge | [t3-vfx-layers](../t3/.agents/skills/t3-vfx-layers/SKILL.md) | `png-check/sequence` |
| Split text, logos or parts out of existing art, export Photoshop layers | [t3-photoshop-assets](../t3/.agents/skills/t3-photoshop-assets/SKILL.md) | [`psd-check/psd`](../lab/tools/psd-check/README.md), `png-check/cutout` |
| Name layers, pack atlases, check color and alpha | [t3-2d-art-prep](../t3/.agents/skills/t3-2d-art-prep/SKILL.md) | [`sprite-sheet/sheet`](../lab/tools/sprite-sheet/README.md) |
| Expressions, Render Queue, PNG sequences from After Effects | [t3-after-effects-basics](../t3/.agents/skills/t3-after-effects-basics/SKILL.md) | `png-check/sequence` |
| Write After Effects scripts | [t3-after-effects-scripting](../t3/.agents/skills/t3-after-effects-scripting/SKILL.md) | |
| Animator, Timeline and UI tweens in Unity | [t3-unity-animation](../t3/.agents/skills/t3-unity-animation/SKILL.md) | |
| Import and play Spine in Unity | [t3-spine-unity-runtime](../t3/.agents/skills/t3-spine-unity-runtime/SKILL.md) | |
| Particles, materials, shaders and performance in Unity | [t3-unity-vfx-shaders](../t3/.agents/skills/t3-unity-vfx-shaders/SKILL.md) | [`unity-particle-check/particles`](../lab/tools/unity-particle-check/README.md) reads text prefabs, and the bundled collector makes an inventory in the Editor |
| Mobile textures, organizing Unity assets | [t3-unity-mobile-textures](../t3/.agents/skills/t3-unity-mobile-textures/SKILL.md), [t3-unity-asset-organization](../t3/.agents/skills/t3-unity-asset-organization/SKILL.md) | |
| Move assets through several apps | [t3-cross-app-handoff](../t3/.agents/skills/t3-cross-app-handoff/SKILL.md) | |
| Large files in Git | [t3-git-lfs-assets](../t3/.agents/skills/t3-git-lfs-assets/SKILL.md) | |
| Ask how to install and use the repository | [t3-help](../t3/.agents/skills/t3-help/SKILL.md) | `doctor` |

## Where to start

| The person mostly works in | Try first | Use with |
| --- | --- | --- |
| Spine | `t3-review-loop` on a real clip | `t3-spine-rigging`, `t3-animation-fundamentals` |
| Photoshop | `t3-photoshop-assets` on a few separated PNG parts | `t3-2d-art-prep`, `t3-art-direction` |
| After Effects | `t3-after-effects-basics` on a rendered PNG sequence | `t3-vfx-layers`, `t3-after-effects-scripting` |
| Unity | `t3-unity-vfx-shaders` or `t3-unity-animation` | `t3-spine-unity-runtime`, `t3-unity-mobile-textures` |

Nothing has to be installed for a trial: open a skill file and follow it. To install, choose one way:

- **Plugins** for Claude Code or Codex, one per area: `game-art-spine`, `game-art-2d`, `game-art-vfx`, `game-art-unity`. [Commands](../README.md#as-plugins)
- **The installer** registers all 17 skills, two routing skills (`t3-lab`, `t3-work-assistant`) and one marked block in the assistant's global instruction file. If the machine already has skills with the same names from somewhere else, the installer stops and overwrites nothing: read the files in the repository instead. [Commands](../README.md#with-the-installer)

The assistant loads only the skill that matches the current job.

## Real limits

The tools do not open or control Spine, Photoshop, After Effects or Unity.

| App | Can | Cannot |
| --- | --- | --- |
| Spine | Read and check 4.2 JSON, compare two versions, make a 1× video when a Spine runtime and FFmpeg are present | Read `.spine` or `.skel`. Evaluate IK, transform, path, physics or linked meshes: `check` prints `NOT CHECKED`, `compare` prints `NOT PLAYED` or `NOT COMPARED`, and with marks lists the parts a changed constraint can move |
| Photoshop | Inspect PSD and PSB layer structure, explain splitting and export, check exported PNG files | Decode Photoshop pixels, cut images apart, paint what was hidden |
| After Effects | Explain expressions, scripts and rendering, check a rendered PNG sequence | Read `.aep` files, preview a composition |
| Unity | Inspect locally serialized particles in text prefabs, explain setup and checks, review an Editor inventory | Resolve inherited prefab settings, run the game or measure performance |

- Rigs with IK or other constraints: `rig-check` still checks images, bones, weights, and bone and slot keys. `review-loop` still runs, but bones moved by a constraint may be in the wrong place, so a person has to look at that part. `compare` with marks follows what each constraint reads. `OUTSIDE ... may have moved` means a changed input can reach an unmarked part: undo it, or have a person look at those frames. It is not proof that the part moved. `MAYBE` is the same for a marked part. `ROUNDED` means differences no larger than export rounding were left out; have a person look if a nearly straight IK limb is involved.
- Rigs with several skins: `rig-check` checks the meshes of every skin. `review-loop/loop check` checks one skin at a time and prints the names of the others; run it again with `--skin NAME`. `brief` and `compare` have no such option: `compare` finds unmarked changes in every skin, but prints `MISSED` for a marked change that only shows in another skin.
- `png-check/sequence` needs an alpha channel. Without one it stops after the canvas and frame number checks.
- Spine 4.3 is not supported yet; the command names the version it found.
- The tools find faults that can be measured. They do not judge beauty, and no reported fault does not mean the clip is good.
- The samples made for this repository include a [treasure chest](../examples/chest/README.md), a [lantern](../examples/lantern/README.md) and a [glow sequence](../examples/glow-sequence/README.md).
- CI runs the tests on Windows, macOS and Linux. The installer covers Windows and macOS. Clip preview has only been tried on Windows.
- The skills are based on official documentation and common practice. Menus can differ between app versions, so check in the person's own app.

## During real work

1. Ask for the source file, the app version and where the result will be used, if the person has not said.
2. Write results to a new file beside the old one.
3. Report what was checked and what was not. The person approves the look.

To change this repository itself, read the [contribution guide](../CONTRIBUTING.en.md).
