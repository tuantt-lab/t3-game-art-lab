---
name: t3-vfx-layers
description: Design or review a 2D game effect as layers with jobs - core, edge, glow, particles, smoke - each with a place in depth and its own timing, in Spine, After Effects or Unity. Use for a new impact, glow, aura, magic, coin or win effect, a weak or muddy effect, a glow that covers the character, or a flash that lasts one frame. Not for shader or particle performance (t3-unity-vfx-shaders).
---

# Layered 2D effects

An effect tells the player what happened, where, and how strong it was. Decide that sentence first. Every layer has to help say it.

## 1. Set the frame

Write down the event frame the effect must hit, the size on screen, the background, the length, whether it loops, and what the player has to see right after it. An effect that covers the next thing to read is too long or too large.

## 2. Give each layer one job

| Layer | Job | Usual shape and time |
| --- | --- | --- |
| Core | Says where and when | Small, brightest, hard-edged, first to appear and first to leave |
| Edge | Gives the effect its shape: ring, slash, flame tongue | Clear silhouette, carries the main color |
| Glow | Ties it to the scene | Large, soft, low contrast, never brighter than the core |
| Particles | Show direction and force | Few sizes, spread in time, slow down as they fade |
| Smoke or residue | Shows that it is over | Darkest and slowest, stays out of the way |

Draw the core and the edge first. If the effect does not read with those two in one flat color, a glow will not save it. Leave out layers that have no job.

## 3. Place each layer in depth

For every layer choose **behind** the object, **on** its surface or **in front**, and write it in the [layer plan](references/layer-plan.md). A glow or aura belongs behind unless there is a reason. Whatever is in front must leave the face, the number or the hit point readable. In Spine, a layer that passes around an object needs two slots or a keyed draw order.

## 4. Time the layers against each other

- Start the core on the event frame. Let the edge grow out of it over the next frames, and let particles and residue follow. Layers that all start and stop together read as one flat picture.
- Grow fast and leave slowly. Fade by shape as well as by opacity: thin the ring, break up the smoke.
- A one-frame flash on the hit is a choice. A one-frame flash anywhere else is a fault.
- For a loop, give layers different periods that all fit the loop length, so the repeat does not show.

## 5. Check by number, then by eye

Commands run from the repository that contains `t3lab` (`.\t3lab` on Windows, `./t3lab.sh` elsewhere). For a PNG sequence:

```sh
t3lab run png-check/sequence FOLDER --fps 24 --loop
```

It finds missing frames, a different canvas size, no transparency, light or size that jumps for one frame, and an effect cut off by the canvas. For an effect in a Spine clip, `review-loop/loop check` reports `flash` and `order-effect-over-body`. Fix the errors, and look at each warning at its frame. Neither tool reports a layer that appears from nothing for a single frame, because a hit may do that on purpose. Step through the frames for those.

Then play it at real speed on the lightest and the darkest background of the game, and once with several copies at the same time. The tools do not judge whether the effect looks good, and they do not open After Effects or Unity files. Report what nobody has looked at yet.

Done when the event is understood on one viewing at game size, no layer hides what comes next, and every warning is fixed or explained.
