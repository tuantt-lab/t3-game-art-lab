# Game Art Lab

**English** · [Tiếng Việt](README.vi.md)

**Guides and offline checks for 2D game art, from Photoshop layers to Spine rigs and clips, rendered effects and Unity particle prefabs.**

<p align="center"><img src="docs/assets/chest-open.webp" alt="An original wooden treasure chest shakes, springs open in a gold flash, and scatters twelve gems and coins" width="900"></p>

<table>
  <tbody>
    <tr>
      <td width="33%"><a href="examples/chest/README.md#marked-spine-revision"><img src="docs/assets/chest-review.webp" width="320" alt="Review page with the tilted coin marked at frame 58"></a><br><a href="examples/chest/README.md#marked-spine-revision">Mark a Spine revision</a> and compare the edited frames.</td>
      <td width="33%"><a href="examples/chest/README.md#spine-rig"><img src="docs/assets/chest-rig.webp" width="320" alt="Open chest pose and its clean rig-check result"></a><br><a href="examples/chest/README.md#spine-rig">Check a Spine rig</a> for issues with images, bones, meshes and keys.</td>
      <td width="33%"><a href="examples/chest/README.md#photoshop-layers"><img src="docs/assets/chest-psd.webp" width="320" alt="Separated chest pieces and three findings from psd-check"></a><br><a href="examples/chest/README.md#photoshop-layers">Prepare split art and inspect PSD layers</a> before export.</td>
    </tr>
    <tr>
      <td><a href="examples/chest/README.md#burst-and-sprite-sheet"><img src="docs/assets/chest-burst.webp" width="320" alt="The packed burst playing on dark, light and checkerboard backgrounds"></a><br><a href="examples/chest/README.md#burst-and-sprite-sheet">Pack an effect into a sprite sheet</a> and preview it on three backgrounds.</td>
      <td><a href="examples/chest/README.md#unity-particles"><img src="docs/assets/chest-particles.webp" width="320" alt="Text prefab report showing one burst and an empty material slot"></a><br><a href="examples/chest/README.md#unity-particles">Inspect Unity particles</a> in a text prefab.</td>
      <td><a href="examples/chest/README.md#cutout-edges"><img src="docs/assets/chest-cutout.webp" width="320" alt="Isolated chest parts shown on dark, light and green by png-check"></a><br><a href="examples/chest/README.md#cutout-edges">Review cutout edges</a> for fringes and stray pixels.</td>
    </tr>
  </tbody>
</table>

## Try it in a minute

With Git and Python 3.11 or later, run:

```sh
git clone https://github.com/tuantt-lab/t3-game-art-lab.git
cd t3-game-art-lab
python scripts/t3lab.py run rig-check/rig examples/chest/chest.json --images examples/chest/images
```

The sample reports `rig: 0 error(s), 0 warning(s)`. Use `python3` if your system has no `python` command. [Run the rest of the chest sample](examples/chest/README.md) or try the [full Spine review loop](examples/lantern/README.en.md).

## Current limits

- The tools inspect Spine 4.2 JSON, Photoshop PSD/PSB layer structure, PNGs and particle settings written directly in Unity text prefabs.
- They do not read `.spine`, `.skel` or `.aep` files, decode PSD pixel data or open or control Spine, Photoshop, After Effects or Unity.
- A person reviews how the art and motion look. See the [limits for constraints, PNG alpha and prefab inheritance](docs/ai-start.md#real-limits).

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

Each plugin carries its own copy of this repository, so the checking tools come along; they need Python 3.11 or later. To update in Claude Code, run `claude plugin update game-art-spine@t3-game-art-lab`. To remove, run `claude plugin uninstall game-art-spine@t3-game-art-lab`.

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

See the [skill catalog](t3/README.md), the [usage guide for assistants](docs/ai-start.md) and [more samples](examples/README.md).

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
