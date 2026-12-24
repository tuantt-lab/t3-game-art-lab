# Layer plan

One row per layer, before making any image. Frames are counted from the event frame 0.

| Layer | Depth | Blend | In | Strongest | Out | Moves how |
| --- | --- | --- | --- | --- | --- | --- |
| glow | behind | additive | 0 | 3 | 18 | grows a little, fades |
| core | on | additive | 0 | 1 | 5 | shrinks to a line |
| ring | in front | normal | 1 | 4 | 12 | opens, gets thinner |
| sparks | in front | additive | 1 | 3 | 16 | outward, slow down, fall |
| smoke | behind | normal | 4 | 10 | 30 | rises, breaks up |

The numbers are an example at 30 fps. Take yours from the action and from effects that already work in the game.

## Questions for the plan

- Which layer is seen first? It should be the core.
- Do two layers have the same shape, size and timing? Remove one.
- Is something always bright? Additive layers add up: several half-bright layers become plain white and lose their color. Test on a light background, where additive light nearly disappears.
- Does a layer cross from behind to in front? Write down the frame at which it crosses.
- What remains at the end? A one-shot effect ends empty. A loop in a Spine clip ends on the same pose it starts with. A looping PNG sequence ends one frame before that, because a repeated first frame shows as a small stop.

## From symptom to change

| You see | Likely cause | Change |
| --- | --- | --- |
| Muddy, no shape | Glow and smoke are as strong as the edge | Lower them, give the edge a hard side |
| Weak hit | Everything eases in | Put the core at full strength on the event frame |
| Looks pasted on | No layer behind the object, or light that does not touch it | Add a low glow behind, or a short tint on the object |
| Flickers | A layer switches on or off in one frame, or two copies sort differently | Find the frame with the check, and fix the visibility key or the order |
| A straight edge in the glow | The effect reaches the end of its canvas | Enlarge the canvas and render again. Scaling the image does not bring the lost part back |
| Dark or light rim around particles | Alpha saved one way and read another | Check straight or premultiplied alpha with `t3-2d-art-prep` |
