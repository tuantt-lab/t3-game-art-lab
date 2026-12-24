# Meshes and weights

For Spine 4.2. The CPU computes every vertex each frame, and each extra bone on a vertex adds work, so start small. [Meshes](https://esotericsoftware.com/spine-meshes) · [Weights](https://esotericsoftware.com/spine-weights)

## Build the mesh

1. Trace the outline with some margin around soft edges. Put more vertices on curved sides and few on straight ones.
2. Put rows of vertices across the direction of bending: one row on each joint and one on either side of it. A bend needs somewhere to happen.
3. Keep triangles even in size. Long thin triangles across a joint are the usual cause of torn or stretched texture.
4. Finish the mesh before setting weights. Resetting or regenerating a mesh removes its weights and the deform keys.

## Set the weights

1. Bind only the bones that should move the mesh. Use **Auto** as a first pass.
2. Bend each joint to its planned limit and look at the texture there. Correct the vertices near the joint first.
3. Use **Smooth** where the change between two bones is abrupt, then **Prune** to remove the tiny weights that smoothing leaves.
4. A rigid area, such as a face, a logo or a handle, belongs to one bone at full weight.
5. Prefer weights to deform keys. A deform key moves vertices in straight lines, so a turn made from deform keys shrinks halfway.

## When something looks wrong

| You see | Likely cause | Change |
| --- | --- | --- |
| The joint pinches or becomes thin | One row of vertices, weights split evenly | Add a row on each side of the joint and give each side to its own bone |
| Texture folds on itself (`mesh-fold`) | Neighbouring vertices follow bones that cross over | Reduce the turn, or give both vertices the same main bone |
| A corner stays behind | A vertex still follows the root or an unbound bone | Select that vertex and correct its bones |
| A straight edge turns wavy | Weights alternate along the edge | Give the whole edge one smooth change |
| A gap opens between two images | The art ends at the joint | Extend the painted area under the neighbour. Weights cannot create missing paint |
