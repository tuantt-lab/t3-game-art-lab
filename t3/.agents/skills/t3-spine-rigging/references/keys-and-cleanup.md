# Keys and cleanup

A timeline is easy to change when each key has a reason and sits where the artist expects it.

## While animating

- Start with the main poses on whole frames. Set the first and last key of a loop to the same value before adding anything between them.
- Move parts that follow a few frames later than the part that drives them, joint by joint. Offset the existing keys and add keys only if the path is wrong. In a loop, plain dragging opens the seam. Turn on **Offset** in the Dopesheet: it wraps keys past the end and adds the keys at the start and end. It needs equal first and last keys. [Keys](https://esotericsoftware.com/spine-keys)
- Shape the speed in the Graph view before adding a key in the middle. A hold needs two equal keys and a flat curve between them.
- Put travel on one bone, turning on another, and squash on a third when they need different timing.
- Use Spine's **Ghosting** view to see the arc of a part. Its motion vectors show how far each vertex travels, so uneven speed stands out. [Ghosting](https://esotericsoftware.com/spine-ghosting)

## Cleaning a crowded timeline

1. Save a copy, and keep it for the comparison in step 5.
2. Run `t3lab run rig-check/rig FILE.json`. `key-off-grid` counts keys between frames, and `key-flat` counts keys in the middle of a hold.
3. In Spine, select the animation in the tree and use **Clean Up**. It deletes keys that change nothing. For an animation that the game plays on a higher track, tick **Layered** on it first. Without that, Clean Up can delete a key that equals the setup pose but is needed to override the track below.
4. Off-grid keys usually come from scaling a selection. Move each one to the nearest frame, unless it is there on purpose, such as an exact hit time. This changes the picture a little, so do it after step 5 has confirmed the deletions.
5. Export to a new file and run `t3lab run review-loop/loop compare OLD.json NEW.json`. Without a marks file it lists every visible difference, and deleting keys that did nothing should leave none. Constraint, event and sequence keys are compared as data, so a removed one is listed even when it did nothing. Look at those yourself.

## Baked keys

Keys on every frame come from recorded or simulated motion. Do not delete every second key. Find the extremes, key those, fit the curves between them, and compare the result with the baked clip.
