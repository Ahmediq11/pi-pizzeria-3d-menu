"""blender: sdf.npy -> hi surface; low cage carries the UVs, is subdivided and snapped onto hi -> hd.npz"""
import bpy,openvdb as vdb,numpy as np,os,math,time
from mathutils.bvhtree import BVHTree
SP=os.path.dirname(os.path.abspath(__file__)); q=np.load(SP+"/sdf_meta.npz"); vx=float(q["vx"]); t0=time.time()
g=vdb.FloatGrid(1.0); g.copyFromArray(np.load(SP+"/sdf.npy")); p,t,qd=g.convertToPolygons(isovalue=0.0,adaptivity=0.0); del g
f=np.vstack([qd[:,[0,1,2]],qd[:,[0,2,3]]]).astype(np.int64); p=(p*vx+q["x0"]).astype("f4")
lab=np.arange(len(p))
for _ in range(400):
    m=lab[f].min(1); n=lab.copy()
    for k in range(3): np.minimum.at(n,f[:,k],m)
    n=n[n]; n=n[n]
    if (n==lab).all(): break
    lab=n
r=lab[f[:,0]]; u,c=np.unique(r,return_counts=True); print("components",sorted(c)[::-1][:4]); f=f[r==u[c.argmax()]]; u,i=np.unique(f,return_inverse=True); p=p[u]; f=i.reshape(-1,3)
c=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])
if (p[f[:,0]]*c).sum()<0: f=f[:,::-1]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def mk(n,p,f):
    me=bpy.data.meshes.new(n); me.vertices.add(len(p)); me.vertices.foreach_set("co",p.ravel()); me.loops.add(f.size); me.loops.foreach_set("vertex_index",f.astype("i4").ravel()); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start",np.arange(0,f.size,3,dtype="i4")); me.update(calc_edges=True); me.shade_smooth(); o=bpy.data.objects.new(n,me); bpy.context.scene.collection.objects.link(o); return o
def app(o):
    bpy.context.view_layer.objects.active=o; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True)
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
hi=mk("hi",p,f); s=hi.modifiers.new("s","SMOOTH"); s.factor=.5; s.iterations=3; app(hi); print("hi",len(p),len(f),time.time()-t0,flush=True)
lo=hi.copy(); lo.data=hi.data.copy(); lo.name="lo"; bpy.context.scene.collection.objects.link(lo); s=lo.modifiers.new("s","SMOOTH"); s.factor=.5; s.iterations=6; d=lo.modifiers.new("d","DECIMATE"); d.ratio=60000/len(f); app(lo)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(80),island_margin=0.0,area_weight=0.3,scale_to_bounds=False); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM",rotate=True,scale=True,margin_method="FRACTION",margin=0.0008,shape_method="CONCAVE"); bpy.ops.object.mode_set(mode="OBJECT"); print("uv",time.time()-t0,flush=True)
s=lo.modifiers.new("sub","SUBSURF"); s.subdivision_type="SIMPLE"; s.levels=2
w=lo.modifiers.new("w","SHRINKWRAP"); w.target=hi; w.wrap_method="NEAREST_SURFACEPOINT"
s=lo.modifiers.new("r","SMOOTH"); s.factor=.3; s.iterations=1
lo.modifiers.new("t","TRIANGULATE"); app(lo); me=lo.data; me.shade_smooth(); print("sub",time.time()-t0,flush=True)
g2=lambda c,a,k,t="f4":(lambda b:(c.foreach_get(a,b),b.reshape(-1,k))[1])(np.empty(len(c)*k,t))
np.savez(SP+"/hd.npz",v=g2(me.vertices,"co",3),f=g2(me.loops,"vertex_index",3,"i4") if 0 else g2(me.loops,"vertex_index",1,"i4").reshape(-1,3),uv=g2(me.uv_layers[0].data,"uv",2).reshape(-1,3,2),vn=g2(me.corner_normals,"vector",3).reshape(-1,3,3))
print("hd",len(me.vertices),len(me.polygons),time.time()-t0)
