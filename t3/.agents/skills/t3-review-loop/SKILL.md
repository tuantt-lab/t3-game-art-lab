---
name: t3-review-loop
description: Make or revise a Spine 4.2 clip with a person approving the look - short brief, numeric checks, 1x video, marks on exact frames, an edit limited to those marks, proof that the rest did not move, handoff. Use for a new clip, a note such as "the tail is too stiff here", or a revision that must keep approved parts.
---

# Review loop for a Spine clip

The person decides how the clip looks. You prepare it, run the checks and change what they marked. You never write an approval, and you never widen a note into a redesign.

Commands run from the repository that contains `t3lab` (`.\t3lab` on Windows, `./t3lab.sh` elsewhere). `CLIP` is the clip name. Add `--loop` when it repeats. The [lantern example](https://github.com/tuantt-lab/t3-game-art-lab/tree/main/examples/lantern) runs the whole loop on a sample.

## 1. Brief

Write five lines before touching a key: what the viewer must read, where it plays and how large, length and whether it loops, what must not change (game events, hit times, approved clips), and what counts as done. Ask only when an answer would change the result. A clear small note needs no brief: go to step 5.

Done when each line can be checked by looking at the clip or the file.

## 2. Build or edit

Work on a new file beside the original and keep every earlier version. Block the main poses first, then timing, then the parts that follow. For editing keys as numbers, use the helpers in `lab/tools/animation-authoring`.

## 3. Show a direction demo, then check the agreed clip

If the direction is still open, render the draft at 1x using step 4. Watch it once to check that the intended clip plays and the main poses and timing are readable. Share the video for direction feedback. Run the checks below after the person agrees on the direction, before making the review page.

```sh
t3lab run review-loop/loop check FILE.json --clip CLIP --loop
```

- `error` (mesh fold, weight sum, loop seam): fix it.
- `warn` (effect over the body, pop, flash, order flicker, loop speed): look at the frame. Fix it, or keep it and say why. A fast accent can be a correct `pop`.
- `NOT CHECKED`: the file uses features the sampler does not evaluate, or has other skins. Run the check again with `--skin NAME` for each skin the clip uses, and tell the person what is left.

Done when no error is left and every warning has a reason.

## 4. Show it at real speed

```sh
t3lab run spine-preview/preview FILE.json --anim CLIP --output REVIEW_FOLDER
t3lab run review-loop/loop page FILE.json --clip CLIP --loop --preview REVIEW_FOLDER --lang en
```

For a direction demo, use the first command and share the 1x MP4. For frame notes and approval, use both commands. The page is in Vietnamese without `--lang en`. Watch the video yourself first. Then give the person `REVIEW_FOLDER/review.html`. They stop on a frame, draw a box, write a note and download `FILE-marks.json`, or press Approve and download `FILE-approval.json`. If the preview tools are missing, say so. A still image does not show timing.

## 5. Change only what was marked

```sh
t3lab run review-loop/loop brief FILE.json FILE-marks.json
```

Read the note next to the frame, then use [notes to edits](references/notes-to-edits.md) to find the cause. Edit the listed bones inside the listed frames and save a new file. A bone that also moves an unmarked part stays as it is. When the note cannot be met inside the marks, stop and ask for a wider mark.

A note belongs to the version the person watched. Before editing from visual feedback, find that version and confirm your reading in one line with the clip, frames and part, what will change and what stays. Wait for the person's confirmation before editing. A frame number read from a video counts at the video's frame rate, so convert it when the clip uses another one.

## 6. Prove the rest did not move

```sh
t3lab run review-loop/loop compare OLD.json NEW.json OLD-marks.json
```

`OUTSIDE` means something the marks do not allow has changed: an unmarked part or frame, or the image, blend mode, size, mesh, weights or setup pose of a marked part. Undo it. If the note cannot be met without it, show the person that line and ask. `MISSED` means a mark had no effect, or its change only shows in a skin other than the default. `OUTSIDE ... may have moved ..., pulled by ...` names an unmarked part that a constraint can move because something it reads has changed, such as an IK target. The command does not solve constraints, so it cannot say how far. Undo the change, or key around it so the input is the same outside the marks. If the note needs it, show the person both versions at those frames and ask. When the reason is `its setup changed`, the edit changed the rig: put the constraint back. `MAYBE` says the same about a marked part and is not a fault. `ROUNDED` means differences no larger than export rounding were left out. After `NOT COMPARED`, look at the features it names yourself. Without a marks file at all, check that each listed line belongs to the agreed change. Repeat steps 3 and 4 on the new file. When two edits have missed the same note, stop adjusting that spot: the cause is probably elsewhere, such as the pose, the mesh or the idea of the move. Say what you tried, ask what the person sees, and propose to rebuild that part from its key poses.

## 7. Hand off

```sh
t3lab run review-loop/loop handoff NEW.json --clip CLIP --loop --approval NEW-approval.json --images IMAGES --preview REVIEW_FOLDER --output HANDOFF_FOLDER
```

It refuses an approval made for another version. Report what changed, what was checked, and what nobody has checked yet. The receiving game is always on that last list until someone plays the clip there.
