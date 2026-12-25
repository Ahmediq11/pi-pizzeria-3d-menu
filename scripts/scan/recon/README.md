# Full 3D reconstruction of a scanned dish

Used for the pepperoni pizza: 12 phone photos -> one mesh with real 3D toppings and the photos' own colours.
These are the working scripts of that run, kept for reference: paths point at the scan work folder and at
the folder the scripts sit in, so copy them to a scratch folder and adjust before reusing them.

1. `mono.py`   detailed relative depth of every photo (Depth Anything V2 Large, CPU)
2. `match.py`  DISK + LightGlue between the photos flattened onto the tray plane (starts from the COLMAP poses)
3. `ba.py`     bundle adjustment: camera poses, focal length, k1 (median error 1.2 px at 3200 px)
4. `ws.py`     undistorted COLMAP workspace; then `patch_match_stereo` + `stereo_fusion` (GPU, ~5 min)
5. `align.py`, `relax.py`  bend each detailed depth map onto the measured points, then onto its neighbours
6. `tsdf.py`, `sdf.py -0.2`  volumetric fusion, silhouette carving, solid dough, flat base
7. `mesh.py -- 56000` (Blender)  surface, decimation, UVs
8. `bake.py lo.npz albedo.jpg 2048`  project the photos (visibility tested) onto the UVs
9. `finish.py <slug>`  metres, gloss map, tray -> `assets/textures/<slug>/`

`npm run models -- <slug>` then builds the GLB (`build_scan` in `blender/build_models.py`).
`match.py` and the first `ba.py` run used a `frame.py` that read the original COLMAP model; the version
here reads the corrected `cam.npz` written by `ws.py`.
