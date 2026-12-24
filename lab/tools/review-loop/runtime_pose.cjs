// node runtime_pose.cjs RUNTIME.js SKELETON.json CLIP FPS
// Prints world vertices, color and draw order per frame from the official runtime, for the runtime tests.
const fs = require("fs"), vm = require("vm");
const [runtime, file, clip, fps] = process.argv.slice(2);
vm.runInThisContext(fs.readFileSync(runtime, "utf8") + "\nglobalThis.spine = spine;");
const json = JSON.parse(fs.readFileSync(file, "utf8"));
// One fake full-size region per image: only geometry is read here.
const pages = Object.values(json.skins[0].attachments).flatMap(items => Object.entries(items)).filter(([, item]) => item.width)
  .map(([name, item]) => `${name}.png\nsize: ${item.width}, ${item.height}\n${name}\nbounds: 0, 0, ${item.width}, ${item.height}\n`);
const atlas = new spine.TextureAtlas(pages.join("\n"));
const data = new spine.SkeletonJson(new spine.AtlasAttachmentLoader(atlas)).readSkeletonData(json);
const animation = data.findAnimation(clip), out = [];
// One skeleton for the whole clip, because physics carries over from frame to frame.
const skeleton = new spine.Skeleton(data);
let last = -1;
for (let i = 0, n = Math.round(animation.duration * fps); i <= n; i++) {
  const time = i / fps + 1e-4;
  skeleton.setToSetupPose();
  animation.apply(skeleton, last, time, false, [], 1, spine.MixBlend.setup, spine.MixDirection.mixIn);
  skeleton.update(i ? time - last : 0);
  skeleton.updateWorldTransform(i ? spine.Physics.update : spine.Physics.reset);
  last = time;
  const frame = {};
  skeleton.drawOrder.forEach((slot, rank) => {
    const item = slot.getAttachment(), points = [];
    if (item instanceof spine.RegionAttachment) item.computeWorldVertices(slot, points, 0, 2);
    else if (item instanceof spine.MeshAttachment) item.computeWorldVertices(slot, 0, item.worldVerticesLength, points, 0, 2);
    frame[slot.data.name] = { rank, points, color: [slot.color.r, slot.color.g, slot.color.b, slot.color.a] };
  });
  out.push(frame);
}
process.stdout.write(JSON.stringify(out));
