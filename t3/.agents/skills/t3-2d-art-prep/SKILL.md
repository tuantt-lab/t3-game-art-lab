---
name: t3-2d-art-prep
description: Prepare layers, sprites, and atlases for 2D games. Check naming, crop bounds, texture sizes, color space, and transparency in the receiving application.
---

# 2D art preparation

1. Identify the editable source, the atlas packer or engine importer, and the renderer. Record output names, pixel dimensions, pivot and origin, color space, and alpha mode.
2. Give each exported layer or group a stable name. Test one asset with a mask or translucent edge through the [layer, crop, and atlas workflow](references/layers-and-atlases.md).
3. Check the packed pages for texture size restrictions, padding, and alignment. Observe the result with the receiver's filter and mipmap settings.
4. Compare the imported art on light and dark backgrounds. Use the [color and alpha reference](references/color-and-alpha.md) to check the export, texture importer, and material together.

Use `t3-photoshop-assets` for Photoshop export commands, actions and splitting art into parts. Use `t3-art-direction` when new art has to match the game's style. Use `t3-unity-mobile-textures` when evaluating texture formats, mipmaps, and memory on mobile.

Use `t3lab run sprite-sheet/sheet --help` from the Lab repository to pack, split or preview a PNG animation sheet with a shared crop.
