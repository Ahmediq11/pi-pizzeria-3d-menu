// Derive the menu model of a scanned dish from its HD master (see scripts/scan/recon/hd):
//   models/hd/<slug>-hd.glb  ->  models/<slug>.glb
// usage: node scripts/derive-from-hd.mjs <slug> [triangles=140000] [colorSize=3072] [colorQuality=80]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, quantize, simplifyPrimitive, textureCompress, weld } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import sharp from 'sharp';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const [slug, tris = 140000, colorSize = 3072, colorQuality = 80] = process.argv.slice(2);
if (!slug) throw new Error('usage: node scripts/derive-from-hd.mjs <slug> [triangles] [colorSize] [colorQuality]');
await MeshoptEncoder.ready;
await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(path.join(ROOT, 'models', 'hd', `${slug}-hd.glb`));
const prims = () => doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives());
const count = (list = prims()) => list.reduce((n, p) => n + p.getIndices().getCount() / 3, 0);
const before = count();
const size = (n) => [Number(n), Number(n)];
await doc.transform(
  prune(),
  dedup(),
  weld(),
  // only the scanned food: simplifying the smooth, reflective tray would leave visible facets
  () => {
    const scan = prims().filter((p) => count([p]) > 100000);
    for (const p of scan) simplifyPrimitive(p, { simplifier: MeshoptSimplifier, ratio: Number(tris) / count(scan), error: 0.01 });
  },
  prune(),
  quantize({ quantizePosition: 14, quantizeNormal: 10, quantizeTexcoord: 14 }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^baseColorTexture$/, quality: Number(colorQuality), resize: size(colorSize) }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^normalTexture$/, quality: 88, resize: size(2048) }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^metallicRoughnessTexture$/, quality: 85, resize: size(1024) }),
  meshopt({ encoder: MeshoptEncoder, level: 'medium' }),
);
const out = path.join(ROOT, 'models', `${slug}.glb`);
await io.write(out, doc);
console.log(`${slug}: ${before} -> ${count()} triangles, ${(fs.statSync(out).size / 1048576).toFixed(2)} MB`);
for (const t of doc.getRoot().listTextures()) console.log(' ', t.getName(), t.getSize()?.join('x'), `${(t.getImage().byteLength / 1024).toFixed(0)} KB`);
