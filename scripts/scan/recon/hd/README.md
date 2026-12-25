# HD master (no size limit)

Runs after the steps in `../README.md`, from a folder named `hd` inside the scan work folder:
`full.py` (undistorted 4000x3000 originals) -> `vol.py` (0.57 mm voxels) -> `hdmesh.py` (Blender, 1.44 M triangles)
-> `bake.py hd.npz albedo.png 4096` (fine detail from the best photo of each patch) -> `post.py` (gloss, fine normals
estimated from the photos' shading) -> `assemble.py -- build` (Blender) -> `models/hd/<slug>-hd.glb` and `.blend`.
`models/hd/` is not in git (about 150 MB) .

The menu model is derived from it: `node scripts/derive-from-hd.mjs <slug>` -> `models/<slug>.glb` (about 4 MB).
