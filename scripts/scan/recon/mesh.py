# blender -b --factory-startup -P mesh.py -- tris : tsdf.npz -> hi.npz/lo.npz + scan.blend
import bpy,bmesh,openvdb as vdb,numpy as np,sys,os,math
SP=os.path.dirname(os.path.abspath(__file__)); TR=int(sys.argv[sys.argv.index("--")+1])
q=np.load(SP+"/sdf.npz"); T=q["S"]; x0=q["x0"]; vx=float(q["vx"])
g=vdb.FloatGrid(1.0); g.copyFromArray(T.astype(np.float32))
p,t,qd=g.convertToPolygons(isovalue=0.0,adaptivity=0.0)
f=np.vstack([qd[:,[0,1,2]],qd[:,[0,2,3]]]) if len(qd) else np.zeros((0,3),int)
f=np.vstack([f,t]) if len(t) else f
p=p*vx+x0
# largest component by union find on edges
import collections
lab=np.arange(len(p))
for _ in range(400):
    m=lab[f].min(1); n=lab.copy()
    for k in range(3): np.minimum.at(n,f[:,k],m)
    n=n[n]; n=n[n]
    if (n==lab).all(): break
    lab=n
big=collections.Counter(lab[f[:,0]].tolist()).most_common(3); print("components",big)
f=f[lab[f[:,0]]==big[0][0]]; u,i=np.unique(f,return_inverse=True); p=p[u]; f=i.reshape(-1,3)
c=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]); vol=(p[f[:,0]]*c).sum()/6
if vol<0: f=f[:,::-1]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def mk(n,p,f):
    me=bpy.data.meshes.new(n); me.from_pydata(p.tolist(),[],f.tolist()); me.shade_smooth(); o=bpy.data.objects.new(n,me); bpy.context.scene.collection.objects.link(o); return o
hi=mk("hi",p,f); print("hi",len(p),len(f))
s=hi.modifiers.new("s","SMOOTH"); s.factor=.5; s.iterations=3
lo=hi.copy(); lo.data=hi.data.copy(); lo.name="lo"; bpy.context.scene.collection.objects.link(lo)
d=lo.modifiers.new("d","DECIMATE"); d.ratio=TR/len(f)
bpy.context.view_layer.objects.active=lo; bpy.ops.object.select_all(action="DESELECT"); lo.select_set(True)
for m in list(lo.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(80),island_margin=0.0,area_weight=0.3,scale_to_bounds=False)
bpy.ops.uv.select_all(action="SELECT")
bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM",rotate=True,scale=True,margin_method="FRACTION",margin=0.001,shape_method="CONCAVE")
bpy.ops.object.mode_set(mode="OBJECT"); lo.data.shade_smooth()
me=lo.data; n=len(me.loops); assert n==3*len(me.polygons)
g2=lambda c,a,k,t="f4":(lambda b:(c.foreach_get(a,b),b.reshape(-1,k))[1])(np.empty(len(c)*k,t))
np.savez(SP+"/lo.npz",v=g2(me.vertices,"co",3),f=g2(me.loops,"vertex_index",3 and 1,"i4").reshape(-1,3),uv=g2(me.uv_layers[0].data,"uv",2).reshape(-1,3,2),vn=g2(me.corner_normals,"vector",3).reshape(-1,3,3))
bpy.ops.wm.save_as_mainfile(filepath=SP+"/scan.blend"); print("lo",len(me.vertices),len(me.polygons))
