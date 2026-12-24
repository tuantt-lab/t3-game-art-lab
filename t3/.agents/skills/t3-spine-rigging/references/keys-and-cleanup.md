# Keys and cleanup

A timeline is easy to change when each key has a reason and sits where the artist expects it.

## While animating

- Start with the main poses on whole frames. Set the first and last key of a loop to the same value before adding anything between them.
- Move parts that follow a few frames later than the part that drives them, joint by joint. Offset the existing keys and add keys only if the path is wrong.
- Shape the speed in the Graph view before adding a key in the middle. A hold needs two equal keys and a flat curve between them.
- Put travel on one bone, turning on another, and squash on a third when they need different timing.
- Use Spine's **Ghosting** view with motion vectors to see whether an arc is smooth. [Ghosting](https://esotericsoftware.com/spine-ghosting)

## Cleaning a crowded timeline

1. Save a copy, and keep it for the comparison in step 5.
2. Run `t3lab run rig-check/rig FILE.json`. `key-off-grid` counts keys between frames, and `key-flat` counts keys in the middle of a hold.
3. In Spine, select the animation in the tree and use **Clean Up**. It deletes keys that change nothing. Spine's guide warns that it can remove keys you need in some cases, for example when animations are applied on top of each other. Those clips need a manual look. [Keys](https://esotericsoftware.com/spine-keys)
4. Off-grid keys usually come from scaling a selection. Move each one to the nearest frame, unless it is there on purpose, such as an exact hit time.
5. Export to a new file and run `t3lab run review-loop/loop compare OLD.json NEW.json`. Without a marks file it reports every visible difference, and a cleanup should have none.

## Baked keys

Keys on every frame come from recorded or simulated motion. Do not delete every second key. Find the extremes, key those, fit the curves between them, and compare the result with the baked clip.
