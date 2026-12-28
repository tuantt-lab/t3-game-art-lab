# Treasure chest

Original casual 2D prop with separate image parts, an opening clip and two kinds of effects. The chest parts, treasure pile, inner light and illustrated burst frames were created with an image generation model for this sample, then cropped, cleaned and assembled. The star texture is cut from the first generated burst frame.

| File | What to open |
| --- | --- |
| [chest.psd](chest.psd), [chest-faults.psd](chest-faults.psd) | Layered RGB documents with groups for the closed chest, treasure and open pose. The second PSD adds three deliberate layer faults. |
| [images](images) | Transparent source parts named after their PSD layers. The body includes the opening and back lip. The two lid images show the outside and inside. |
| [chest.json](chest.json) | Spine 4.2 skeleton and `open`, an 89-frame one-shot at 30 fps. The body pivots at the floor and the lid at the rear hinge. Twelve flying pieces reuse five treasure sprites. |
| [chest-before.json](chest-before.json), [chest-marks.json](chest-marks.json) | Earlier version of the clip and a sample review mark covering the tilted coin's first bounce. |
| [images/burst](images/burst), [burst-sheet](burst-sheet) | Sixteen drawn frames and the packed PNG/JSON pair. |
| [unity](unity) | Hand-authored Built-In Render Pipeline prefab, gold star texture and optional particle material. |

Run commands from the repository root with Python 3.11 or later. Use `python3` if your system has no `python` command. The inspection, packing and comparison commands use only Python's standard library.

## Marked Spine revision

```sh
python scripts/t3lab.py run review-loop/loop compare examples/chest/chest-before.json examples/chest/chest.json examples/chest/chest-marks.json
```

The marked part `coin-tilted` changed on frames 56–62. The browser review page needs Node.js to install the [Spine 4.2 runtime, plus a browser and FFmpeg](../../lab/tools/spine-preview/README.md#cần-chuẩn-bị).

```sh
npm install --prefix spine-runtime "@esotericsoftware/spine-webgl@~4.2.0"
python scripts/t3lab.py run spine-preview/preview examples/chest/chest-before.json --anim open --output review-chest --runtime spine-runtime/node_modules/@esotericsoftware/spine-webgl/dist/iife/spine-webgl.js
python scripts/t3lab.py run review-loop/loop page examples/chest/chest-before.json --clip open --preview review-chest --lang en
python scripts/t3lab.py run review-loop/loop brief examples/chest/chest-before.json examples/chest/chest-marks.json
```

Open `review-chest/review.html` and stop on frame 58 to mark the coin. The [lantern walkthrough](../lantern/README.md) includes the approval and handoff steps.

## Spine rig

```sh
python scripts/t3lab.py run rig-check/rig examples/chest/chest.json --images examples/chest/images
python scripts/t3lab.py run review-loop/loop check examples/chest/chest.json --clip open
```

The rig has 18 bones, 26 slots and one skin. The clip check can flag fast movement around the opening as the chest springs up and the reflected light comes into view. Review those beats in the video. Playback was tested with Spine WebGL 4.2. The front-page WebP adds a brief fade back to the closed pose after the open hold.

## Photoshop layers

```sh
python scripts/t3lab.py run psd-check/psd examples/chest/chest.psd
python scripts/t3lab.py run psd-check/psd examples/chest/chest-faults.psd
```

The clean PSD reports zero warnings. The second reports `duplicate-name`, `empty-layer` and `spine-blend` and exits with code 1. The check reads layer structure. The separated PNGs are included for use without Photoshop, and the [splitting guide](../../t3/.agents/skills/t3-photoshop-assets/references/splitting-art.md) walks through making the pieces. The two PSDs were reopened with a PSD reader.

## Burst and sprite sheet

```sh
python scripts/t3lab.py run png-check/sequence examples/chest/images/burst --fps 30
python scripts/t3lab.py run sprite-sheet/sheet preview examples/chest/burst-sheet/sheet.png examples/chest/burst-sheet/sheet.json chest-burst-preview.html
```

Open `chest-burst-preview.html` to see the same frames on dark, light and checkerboard backgrounds. The sequence check flags the two fast size increases before the peak. It exits with code 1 for these warnings. To rebuild the sheet into a new directory and extract its frames again:

```sh
python scripts/t3lab.py run sprite-sheet/sheet pack examples/chest/images/burst chest-burst-new --fps 30 --padding 2 --max-size 1024
python scripts/t3lab.py run sprite-sheet/sheet split chest-burst-new/sheet.png chest-burst-new/sheet.json chest-burst-frames
```

## Unity particles

```sh
python scripts/t3lab.py run unity-particle-check/particles examples/chest/unity/gold-dust.prefab --one-shot
```

The one-shot emits a single burst of gold star dust. The prefab deliberately leaves the billboard renderer's material slot empty, so the command reports `empty-material` and exits with code 1. For a Built-In Render Pipeline scene, place the Unity assets and their `.meta` files together under `Assets`, then assign `gold-star.mat` to the renderer. Unity 6000.0 was used to verify the import and particle count in batch mode. Check rendering in your scene.

## Cutout edges

```sh
python scripts/t3lab.py run png-check/cutout examples/chest/images --page chest-parts-review.html
```

Open `chest-parts-review.html` to inspect the eleven loose parts enlarged on dark, light and green. The checker may flag the dark painted bevels on the lock, coins and treasure pile. Review those edges on each background.
