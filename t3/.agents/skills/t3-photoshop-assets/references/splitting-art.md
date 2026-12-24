# Splitting existing art into parts

Use this to take text, a logo or movable parts out of finished art.

## First look for the source

Ask for the PSD or PSB. Check that the parts you need are on separate layers and are painted behind their neighbours, then export them instead of cutting the flat picture. If only a flat PNG exists, everything hidden behind a part is missing and has to be painted. Say so before starting, because that is most of the work.

## Plan the cut

- List what will move, and cut only that. Parts that never move separately stay together.
- Decide who owns each edge. An outline that belongs to the front part leaves with it.
- Text that will change in another language becomes live text over a clean background.
- Give every part a stable name, and note its position on the original canvas and its pivot.

## Cut and repaint

1. Work on a copy. Keep the original size and never enlarge the part you cut.
2. Mask with a clean edge. Use **Select and Mask** for soft edges, and turn on **Decontaminate Colors** there to remove the old background color from half-transparent pixels. It changes pixels, so output to a new layer. [Select and Mask](https://helpx.adobe.com/photoshop/using/select-mask.html)
3. Paint the area that was hidden, past the neighbour's edge, far enough for the largest planned movement. **Content-Aware Fill** suits plain texture. Shapes, lettering and shading that carry the style need an artist or an image model that is given the original art as reference. [Content-Aware Fill](https://helpx.adobe.com/photoshop/desktop/repair-retouch/remove-objects-fill-space/remove-objects-with-content-aware-fill.html)
4. Export every part with transparency, and keep the mapping from layer to file.

## Check

```sh
t3lab run png-check/cutout PARTS_FOLDER --page parts-review.html
```

It reports parts without transparency, a drawing that ends in a straight line, loose specks and leftover background color. The page shows every part enlarged on dark, light and green. Open it and follow each edge, because a warning can be harmless and a bad patch can pass.

Then put the parts back in their original positions and compare with the original picture. At rest no difference should be visible. Move each part to its largest planned offset and look for gaps, doubled outlines and visible patches.
