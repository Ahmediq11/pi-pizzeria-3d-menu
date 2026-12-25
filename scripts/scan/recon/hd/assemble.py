"""blender: out/ -> models/hd/pizza-pepperoni-hd.glb + .blend; then close-up renders of the HD and web models"""
import bpy,sys,os,numpy as np,time
SP=os.path.dirname(os.path.abspath(__file__)); R=os.getcwd(); D=SP+"/out/"; T=R+"/assets/textures/pizza-pepperoni/"; mode=sys.argv[sys.argv.index("--")+1]
g={"__name__":"bm","MENU_ROOT":R}; exec(open(R+"/blender/build_models.py",encoding="utf-8").read(),g)
H=R+"/models/hd"; os.makedirs(H,exist_ok=True)
if mode=="build":
    g["fresh_scene"]("pizza-pepperoni-hd"); d=np.load(D+"scan_mesh.npz"); f=d["f"]
    me=bpy.data.meshes.new("pizza"); me.vertices.add(len(d["v"])); me.vertices.foreach_set("co",d["v"].ravel()); me.loops.add(f.size); me.loops.foreach_set("vertex_index",f.astype("i4").ravel()); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start",np.arange(0,f.size,3,dtype="i4")); me.update(calc_edges=True)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv",d["uv"].astype("f4").ravel()); me.shade_smooth()
    m=g["material"]("pizza_hd",(230,170,90),D+"albedo.jpg",D+"normal.png"); g["roughness_map"](m,D+"rough.png"); me.materials.append(m); pz=g["link"](bpy.data.objects.new("pizza",me))
    Rt=2.92*.33/4.6; metal=g["material"]("tray",(204,200,198),T+"tray.jpg",rough=.34,metallic=1.0)
    prof=[(0,.0004),(.6*Rt,.0004),(.86*Rt,.0004),(.89*Rt,.0012),(.93*Rt,.0055),(.97*Rt,.0105),(.99*Rt,.0122),(Rt,.0126),(Rt+.0012,.0116),(Rt+.0006,.0102),(.97*Rt,.0088),(.93*Rt,.0038),(.88*Rt,-.0008),(0,-.0008)]
    g["finalize"]([g["lathe"]("tray",prof,[metal],segs=256),pz],center=False)
    bpy.ops.export_scene.gltf(filepath=H+"/pizza-pepperoni-hd.glb",export_format="GLB",use_active_scene=True,export_apply=True,export_yup=True,export_normals=True,export_tangents=False,export_image_format="AUTO",export_cameras=False,export_lights=False)
    print("glb MB",os.path.getsize(H+"/pizza-pepperoni-hd.glb")/1e6)
    for i in bpy.data.images:
        if i.filepath: i.pack()
    bpy.ops.wm.save_as_mainfile(filepath=H+"/pizza-pepperoni-hd.blend",compress=True)
else:
    src,tag=(H+"/pizza-pepperoni-hd.glb","hd") if mode=="hd" else (R+"/models/raw/pizza-pepperoni.glb","web")
    g["fresh_scene"]("s"); bpy.context.window.scene=g["_SCENE"]; bpy.ops.import_scene.gltf(filepath=src); 
    for n,el,az,k,t in (("full",42,90,1.5,None),("c1",38,90,.42,(-.03,.09,.03)),("c2",30,60,.36,(.0,.0,.035)),("c3",32,-90,.42,(.03,-.11,.02))):
        g["render_preview"](f"{SP}/r_{tag}_{n}.jpg",900,el,az,k,t)
    if mode=="hd": g["render_preview"](R+"/assets/posters/pizza-pepperoni.webp",768,42,90,1.5,None)
