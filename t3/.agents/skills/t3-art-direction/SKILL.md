---
name: t3-art-direction
description: Make new or changed 2D game art fit the art a game already has - a missing part, icon, button, prop, effect or restyle - and check that it reads at display size. Use for "make it match our style", painting a missing piece from references, or judging why something looks foreign on the screen. Not for export settings (t3-2d-art-prep) or motion (t3-animation-fundamentals).
---

# Art that fits the game

The game's own art is the reference. A general style word such as "casual" or "cartoon" is not. Never judge a picture you have not opened.

## 1. Collect the neighbours

Get three to five finished pieces that will sit beside the new one, one screenshot of the real screen, and the size in pixels at which the piece is shown. Ask which piece the team likes best. If there is no such art, say so, propose two directions as short descriptions or rough images, and let the owner choose.

## 2. Write down what you see

Fill in the [style sheet](references/style-sheet.md) from the pictures: outline, light, value steps, color, shape, material and detail. Measure colors and line widths where you can. Mark what the references do not agree on, and ask about that only.

## 3. Make the smallest piece that proves the style

- State the job, the size, the background and what must stay the same.
- When an image model paints it, attach the references themselves, name what to take from each one, and ask for a plain background or transparency. Do not build a painted object from code shapes.
- For one missing part of an existing asset, keep the canvas, pivot and layer name of the old part. Paint under the neighbours. Then place it back in the asset, because a part that looks right alone often fails in place.
- Make one piece, compare it, and only then make the rest of the set.

## 4. Compare in place

Put the new piece beside its neighbours at the same scale, on the real background. Look in this order:

1. **At display size:** is it recognised at once, and does it take more attention than it should?
2. **In grayscale:** does it separate from the background, with the same number of value steps as its neighbours?
3. **Enlarged:** do outline width, edge softness, light direction and detail match?

Name each difference as a thing that can be changed: "outline is 2 px, neighbours have 4 px". "Not polished enough" is not a finding.

## 5. Let the owner decide

Show the new piece in the screen, next to the current art. State what still differs and what you could not check, such as the look on a phone. The owner decides whether it fits. After two corrections of the same point without success, stop adjusting and go back to the references or offer another approach.

Done when the owner has seen the piece at display size on its real background and accepted it.
