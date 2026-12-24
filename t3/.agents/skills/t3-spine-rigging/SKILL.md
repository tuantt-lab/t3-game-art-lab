---
name: t3-spine-rigging
description: Plan, review and clean up a Spine 4.2 rig - bones, meshes, weights, draw order, keys an artist can still edit, and the JSON export with its images. Use for a new or existing rig, a gap at a joint, a mesh that folds or tears, a crowded timeline, or a check before export. For the look of a clip use t3-review-loop, and for playback in Unity use t3-spine-unity-runtime.
---

# Spine rigging

Ask for the JSON export and the images folder. The checks read those two. They do not open `.spine` files, so an assistant without the Spine Editor changes the JSON or tells the artist what to change in the editor. Commands run from the repository that contains `t3lab` (`.\t3lab` on Windows, `./t3lab.sh` elsewhere).

## 1. See what is there

```sh
t3lab run rig-check/rig FILE.json --images IMAGES_FOLDER --fps 30
```

It lists the size of the rig, images that are missing or unused, attachments that no skin holds, bones that move nothing, weights that do not add up, and keys that sit between frames or change nothing. Use the frame rate of the artist's timeline. On an existing rig, write down what must stay the same: bone names that game code uses, skins, events and approved clips.

## 2. Plan the parts from the motion

- List the poses the clips need. A part becomes its own image when it turns, slides or changes depth separately. A part that only follows stays with its parent.
- Put each bone origin on the real pivot: the joint, the hinge, the knot. Make the parent the thing that carries the part.
- Paint each piece past the joint, under its neighbour, so the largest planned turn does not open a gap. Test the two extreme poses before keying anything.
- Give the whole object one bone for travel and scale, and keep acting on the bones below it.
- Add a mesh only where a rigid image fails: bending, a soft tip, squash. [Meshes and weights](references/meshes-and-weights.md)

## 3. Order the drawing

Shadows and glows that belong behind the object sit below it in the draw order. Sparks and highlights sit above it. Decide for each effect whether it belongs behind, on or in front, and key the draw order only when an object really passes from one side to the other. Then check that it returns.

## 4. Leave keys an artist can edit

Key the poses that matter and let curves connect them. A key on every frame, or a deform key where a weight would do, makes the next change slow. [Keys and cleanup](references/keys-and-cleanup.md)

## 5. Export and check again

1. The editor version and the runtime version must agree in `major.minor`. [Spine versioning](https://esotericsoftware.com/spine-versioning)
2. Export to a new file beside the old one. Keep the `.spine` project as the source.
3. Run `rig-check` again, then `review-loop/loop check` on every clip that uses the changed parts.
4. If approved clips existed, prove they did not move: `review-loop/loop compare OLD.json NEW.json`.
5. Report what the tools printed as `NOT CHECKED`, and that the rig has not been played in the game until someone does it.

Done when both checks have no error, each warning is fixed or explained, and the extreme poses show no gap.
