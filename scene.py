import bpy,bmesh,math,random,sys,os
from mathutils import Vector,Matrix
random.seed(5)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; col=sc.collection; M={}; G={}
def mat(c,r=.55,me=0,em=0,wear=False,haze=True):
    k=(c,r,me,em,wear)
    if k in M: return M[k]
    m=bpy.data.materials.new(c); m.use_nodes=True; nt=m.node_tree; N=nt.nodes.new; L=nt.links.new
    b=nt.nodes['Principled BSDF']; v=tuple((int(c[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
    b.inputs['Base Color'].default_value=v; b.inputs['Roughness'].default_value=r; b.inputs['Metallic'].default_value=me
    if em: b.inputs['Emission Color'].default_value=v; b.inputs['Emission Strength'].default_value=em
    if not wear and not em and r>.1:
        nz=N('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=2.2; nz.inputs['Detail'].default_value=6
        tc_=N('ShaderNodeNewGeometry'); L(tc_.outputs['Position'],nz.inputs['Vector'])
        rr=N('ShaderNodeMapRange'); rr.inputs['To Min'].default_value=max(0,r-.18); rr.inputs['To Max'].default_value=min(1,r+.18); L(nz.outputs['Fac'],rr.inputs['Value']); L(rr.outputs[0],b.inputs['Roughness'])
        bp=N('ShaderNodeBump'); bp.inputs['Strength'].default_value=.25; bp.inputs['Distance'].default_value=.08; L(nz.outputs['Fac'],bp.inputs['Height']); L(bp.outputs[0],b.inputs['Normal'])
    if wear:
        geo=N('ShaderNodeNewGeometry'); bv=N('ShaderNodeBevel'); bv.inputs['Radius'].default_value=.22; bv.samples=4
        dot=N('ShaderNodeVectorMath'); dot.operation='DOT_PRODUCT'; L(bv.outputs[0],dot.inputs[0]); L(geo.outputs['Normal'],dot.inputs[1])
        def rng(src,a,b_):
            mr=N('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=a; mr.inputs['From Max'].default_value=b_; L(src,mr.inputs['Value']); return mr.outputs[0]
        def noise(sc_,det,stretch=(1,1,1)):
            mp=N('ShaderNodeMapping'); mp.inputs['Scale'].default_value=stretch; L(geo.outputs['Position'],mp.inputs[0])
            n=N('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=sc_; n.inputs['Detail'].default_value=det; L(mp.outputs[0],n.inputs['Vector']); return n.outputs['Fac']
        def math_(op,a,b_):
            x=N('ShaderNodeMath'); x.operation=op
            for i,s in enumerate((a,b_)):
                if isinstance(s,float): x.inputs[i].default_value=s
                else: L(s,x.inputs[i])
            return x.outputs[0]
        def mix(f,a,col_):
            x=N('ShaderNodeMix'); x.data_type='RGBA'; L(f,x.inputs[0]); x.inputs[6].default_value=v if a is None else v
            if a is not None: L(a,x.inputs[6])
            x.inputs[7].default_value=col_; return x.outputs[2]
        edge=math_('MULTIPLY',rng(dot.outputs['Value'],.985,.93),rng(noise(1.6,6),.42,.55))
        rust=rng(noise(.33,8),.57,.66); scr=rng(noise(2.5,2,(6,6,.3)),.66,.72)
        c1=mix(rust,None,(.16,.045,.012,1)); c2=mix(scr,c1,(.55,.5,.45,1)); c3=mix(edge,c2,(.62,.55,.47,1))
        L(c3,b.inputs['Base Color']); L(math_('MAXIMUM',edge,scr),b.inputs['Metallic'])
        L(math_('ADD',math_('MULTIPLY',rust,.35),r),b.inputs['Roughness'])
    if haze:
        cd=N('ShaderNodeCameraData'); mr=N('ShaderNodeMapRange'); e=N('ShaderNodeEmission'); mx=N('ShaderNodeMixShader')
        mr.inputs['From Min'].default_value=110; mr.inputs['From Max'].default_value=520; mr.inputs['To Max'].default_value=.6
        e.inputs['Color'].default_value=(.8,.42,.26,1)
        L(cd.outputs['View Z Depth'],mr.inputs['Value']); L(mr.outputs[0],mx.inputs[0]); L(b.outputs[0],mx.inputs[1]); L(e.outputs[0],mx.inputs[2])
        L(mx.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    M[k]=m; return m
def add(me,p=(0,0,0),s=(1,1,1),rot=(0,0,0)):
    o=bpy.data.objects.new('o',me); col.objects.link(o); o.location=p; o.scale=s; o.rotation_euler=rot; return o
def mesh(kind,m,arg=None):
    k=(kind,m.name_full,arg)
    if k not in G:
        bm=bmesh.new()
        if kind=='box':
            bmesh.ops.create_cube(bm,size=1); s,bv=arg
            bmesh.ops.scale(bm,vec=s,verts=bm.verts)
            if bv: bmesh.ops.bevel(bm,geom=bm.edges[:],offset=min(bv,min(s)*.45),segments=4,affect='EDGES',profile=.5,clamp_overlap=True)
        elif kind in('cyl','cone'): bmesh.ops.create_cone(bm,cap_ends=True,segments=arg or 32,radius1=1,radius2=1 if kind=='cyl' else 0,depth=1)
        else: bmesh.ops.create_icosphere(bm,subdivisions=3,radius=1)
        me=bpy.data.meshes.new(kind); bm.to_mesh(me); bm.free(); me.materials.append(m)
        for p in me.polygons: p.use_smooth=kind=='ball' or (kind=='cyl' and len(p.vertices)==4) or (kind=='box' and arg[1]>0)
        if kind=='box' and arg[1]>0 and hasattr(me,'use_auto_smooth'): me.use_auto_smooth=True; me.auto_smooth_angle=math.radians(35)
        G[k]=me
    return G[k]
def box(p,s,m,bv=0,rot=(0,0,0)): return add(mesh('box',m,(tuple(round(a,3) for a in s),bv)),p,rot=rot)
def cyl(p,r,h,m,rot=(0,0,0),n=32): return add(mesh('cyl',m,n),p,(r,r,h),rot)
def cone(p,r,h,m,n=16,rot=(0,0,0)): return add(mesh('cone',m,n),p,(r,r,h),rot)
def ball(p,r,m,s=(1,1,1)): return add(mesh('ball',m),p,(r*s[0],r*s[1],r*s[2]))
def aim(a,b): return (Vector(b)-Vector(a)).to_track_quat('Z','Y').to_euler()
def beam(a,b,w,d,m,bv): a,b=Vector(a),Vector(b); return box((a+b)/2,(w,d,(b-a).length),m,bv,aim(a,b))
def rod(a,b,r,m): a,b=Vector(a),Vector(b); return cyl((a+b)/2,r,(b-a).length,m,aim(a,b),12)
def text(t,p,sz,m):
    c=bpy.data.curves.new('t','FONT'); c.body=t; c.size=sz; c.align_x=c.align_y='CENTER'; c.extrude=.05; c.offset=sz*.02; c.materials.append(m)
    o=bpy.data.objects.new('t',c); col.objects.link(o); o.location=p; o.rotation_euler=(math.pi/2,0,0)
def cut(o,cutters):
    o.data=o.data.copy()
    for c in cutters:
        md=o.modifiers.new('cut','BOOLEAN'); md.object=c; md.operation='DIFFERENCE'; md.solver='EXACT'
        c.hide_render=True; c.hide_viewport=False
# ---------- ground, roads, blocks
asphalt=mat('3b3a42',.85); pave=mat('c9b8a2',.8); grass=mat('5f8f35',.9); white=mat('efeae0',.6); dark=mat('25232b',.45,.6)
box((0,100,-1),(900,900,2),asphalt)
def block(x,y,w,d,m): box((x,y,.15),(w,d,.3),m,.1)
xs=range(-6,7); P=26
for i in xs:
    for j in range(-4,11):
        cx,cy=i*P,j*P
        if abs(i)<=1 and -1<=j<=1: continue
        block(cx,cy,20,20,pave)
for i in range(-7,8):
    for k in range(-30,70):
        box((i*P-13,k*4.4,.02),(.22,2,.04),white); 
        if k%2==0: box((k*4.4,(i+3)*P-13,.02),(2,.22,.04),white)
# plaza
block(0,0,72,72,pave)
for r,m in ((34,dark),(24,white),(15,mat('a8432f'))):
    n=int(r*7)
    for i in range(n):
        a=i/n*math.tau; box((r*math.cos(a),r*math.sin(a),.31),(.8,math.tau*r/n*1.02,.05),m,0,(0,0,a))
for i in range(-35,36,3):
    box((i,0,.305),(.07,72,.02),mat('a99a88')); box((0,i,.306),(72,.07,.02),mat('a99a88'))
# ---------- skyscrapers
glass=[mat(c,.07,.85) for c in ('5d86ad','6f9fb4','4a6590','b08b66','7b8fa8')]
stone=[mat(c,.7) for c in ('e8dcc6','d9a98a','c7ced8','efe6d2','b9755a')]
lit=mat('ffcc7a',.5,0,2.5)
def tier(x,y,z,w,d,h,g,s):
    box((x,y,z+h/2),(w,d,h),g,.12)
    f=z+1.6
    while f<z+h: box((x,y,f),(w+.18,d+.18,.22),s); f+=1.6
    for k in range(int(w/1.9)+1):
        X=x-w/2+k*(w/int(w/1.9))
        for Y in (y-d/2,y+d/2): box((X,Y,z+h/2),(.2,.3,h),s)
    for k in range(int(d/1.9)+1):
        Y=y-d/2+k*(d/int(d/1.9))
        for X in (x-w/2,x+w/2): box((X,Y,z+h/2),(.3,.2,h),s)
    for _ in range(int(h/3)):
        box((x-w/2+(random.randrange(int(w/1.9))+.5)*(w/int(w/1.9)),y-d/2-.02,z+1.6*random.randrange(max(1,int(h/1.6)))+.8),(1.4,.06,1.1),lit)
    box((x,y,z+h+.3),(w+.6,d+.6,.6),s,.18)
def tower(x,y,h,w):
    g=random.choice(glass); s=random.choice(stone)
    tier(x,y,.3,w,w,h*.68,g,s); tier(x,y,.3+h*.68+.6,w*.7,w*.7,h*.32,g,s); top=h+1.5
    for _ in range(4): box((x+random.uniform(-.25,.25)*w,y+random.uniform(-.25,.25)*w,top+.45),(1.3,1,.9),stone[2],.15)
    if random.random()<.5: rod((x,y,top),(x,y,top+5),.14,dark); ball((x,y,top+5.1),.35,mat('ff3b30',.4,0,6))
    else:
        cyl((x+1,y+1,top+2),1,1.8,mat('8a5a3a',.8)); cone((x+1,y+1,top+3.3),1.15,.8,dark)
        for a in (-.6,.6):
            for b_ in (-.6,.6): rod((x+1+a,y+1+b_,top),(x+1+a,y+1+b_,top+1.2),.08,dark)
leaf=[mat(c,.85) for c in ('4f8a2c','6aa336','3d7a34','86a83a')]
def tree(x,y,s):
    cyl((x,y,1.1*s),.25*s,2.2*s,mat('6b4630',.9))
    m=random.choice(leaf)
    for dx,dy,dz,r in ((0,0,3,1.35),(.9,0,2.5,.9),(-.8,.4,2.6,.95),(0,-.8,2.4,.85),(.2,.3,4,.85)): ball((x+dx*s,y+dy*s,dz*s),r*s,m)
for i in xs:
    for j in range(-4,11):
        cx,cy=i*P,j*P
        if abs(i)<=1 and -1<=j<=1: continue
        d=math.hypot(i,j-.5)
        if i==0 and j<-1: block(cx,cy+.01,20,20,pave); continue
        if j<-1 or (abs(i)<=1 and j<3):
            if j<-1 and random.random()<.5:
                block(cx,cy+.01,19,19,grass)
                for _ in range(12): tree(cx+random.uniform(-8,8),cy+random.uniform(-8,8),random.uniform(.8,1.2))
            else:
                for a in (-5,5):
                    for b_ in (-5,5):
                        h=random.uniform(4,8); wall=random.choice(stone); box((cx+a,cy+b_,h/2),(8,8,h),wall,.2)
                        cone((cx+a,cy+b_,h+1.4),6.2,2.8,mat('b4533c',.7),4,(0,0,math.pi/4))
                        for z in range(2,int(h),2):
                            for t in (-2.4,0,2.4): box((cx+a+t,cy+b_-4.03,z),(1.2,.08,1.1),lit if random.random()<.3 else glass[0],0)
        else:
            tower(cx+random.uniform(-2,2),cy+random.uniform(-2,2),random.uniform(12,24)+min(d,7)*random.uniform(1,4),random.uniform(10,14))
        for k in (-8,0,8): tree(cx+k,cy-11.2,.55)
for _ in range(170):
    x=random.randrange(-5,6)*P+13+random.choice([-2.4,2.4]); y=random.uniform(-90,240)
    if abs(x)<37 and abs(y)<37: continue
    c=mat(random.choice(['d23b30','f2b62c','2f6fc4','efeae0','2c2c34','3f9b6f']),.25,.3)
    box((x,y,.8),(1.7,3.6,.9),c,.3); box((x,y+.2,1.5),(1.5,1.9,.8),glass[0],.3)
    for a in (-.85,.85):
        for b_ in (-1.1,1.1): cyl((x+a,y+b_,.45),.42,.3,dark,(0,math.pi/2,0),12)
# plaza furniture, stage, crowd
for i in range(36):
    a=i/36*math.tau
    if not (math.sin(a)<-.6 and abs(math.cos(a))<.55): tree(31*math.cos(a),31*math.sin(a),random.uniform(.9,1.1))
cyl((0,-25,.8),7,1,mat('9c2f2f',.5),n=64); cyl((0,-25,1.4),6.6,.2,mat('e7b04a',.2,.6),n=64)
for i in range(36):
    a=i/36*math.tau; ball((6.8*math.cos(a),-25+6.8*math.sin(a),1.4),.2,mat('ffe2a0',.4,0,7))
for x in (-9,9): box((x,-16,3.6),(1,1,6.8),white,.2); ball((x,-16,7.5),.7,lit)
box((0,-16,6),(17,.4,2),mat('c22f28',.5),.12); text("DANCE TO POWER THE CITY",(0,-16.26,6),1.12,white)
def mini(x,y):
    m=mat(random.choice(['d23b30','f2b62c','2f6fc4','efeae0','7a3fa0','3f9b6f','e8772a']),.6); s=mat(random.choice(['f0b98a','c98a5c','8d5a3c']),.6)
    for a in (-.2,.2): box((x+a,y,.7),(.34,.34,.8),dark,.06)
    box((x,y,1.55),(.9,.5,1),m,.1)
    up=random.choice([0,0,1])
    for a in (-.62,.62): box((x+a,y,1.55+up*.8),(.3,.34,.95),m,.07)
    box((x,y,2.45),(.68,.62,.68),s,.16); box((x,y,2.85),(.74,.68,.24),mat(random.choice(['3b2314','1c1a1f','c8892f']),.6),.1)
n=0
while n<330:
    x=random.uniform(-24,24); y=random.uniform(-38,-9)
    if math.hypot(x,y+25)<8.2 or (abs(x)<3 and y<-31): continue
    mini(x,y); n+=1
V=Vector; FPS=30
def rig(name,bones):
    a=bpy.data.armatures.new(name); o=bpy.data.objects.new(name,a); col.objects.link(o)
    bpy.context.view_layer.objects.active=o; bpy.ops.object.mode_set(mode='EDIT')
    for n,h,t,p in bones:
        b=a.edit_bones.new(n); b.head=h; b.tail=t
        if p: b.parent=a.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT'); o.hide_render=True; return o
class on:
    def __init__(s,arm,bone): s.a,s.b=arm,bone
    def __enter__(s): s.n=set(col.objects)
    def __exit__(s,*e):
        b=s.a.data.bones[s.b]; inv=(b.matrix_local@Matrix.Translation((0,b.length,0))).inverted()
        for o in set(col.objects)-s.n:
            o.parent=s.a; o.parent_type='BONE'; o.parent_bone=s.b; o.matrix_parent_inverse=inv
def empty(n,p):
    e=bpy.data.objects.new(n,None); col.objects.link(e); e.location=p; return e
def ik(arm,bone,target):
    c=arm.pose.bones[bone].constraints.new('IK'); c.target=target; c.chain_count=2; c.use_stretch=False
def follow(arm,bone,target):
    c=arm.pose.bones[bone].constraints.new('COPY_LOCATION'); c.target=target
# ===== ROBOT =====
org=mat('e06a1c',.42,.25,wear=True); cre=mat('ded3bd',.45,.2,wear=True); gun=mat('3a3d47',.38,.8,wear=True); steel=mat('b9bcc4',.22,1); hz=mat('f2b62c',.45,.2,wear=True)
glow=mat('4fe0ff',.4,0,8); amber=mat('ffb340',.4,0,6)
RB={'hip':V((3.2,0,17)),'knee':V((5,-1.4,9.6)),'ank':V((5.8,0,2.8)),'sh':V((8.6,0,28.5)),'el':V((11,1.2,22)),'wr':V((11.8,-.8,15.8))}
S=lambda v,s:V((v.x*s,v.y,v.z))
bl=[('root',(0,0,0),(0,0,3),None),('hips',(0,0,17),(0,0,20),'root'),('spine',(0,0,20),(0,0,31),'hips'),('head',(0,0,32),(0,0,39),'spine'),('ant',(0,0,39),(0,0,42),'head')]
for k,s in (('L',-1),('R',1)):
    g=lambda n:S(RB[n],s)
    bl+=[('uarm'+k,g('sh'),g('el'),'spine'),('farm'+k,g('el'),g('wr'),'uarm'+k),('hand'+k,g('wr'),g('wr')+V((0,0,-2.5)),'farm'+k),
         ('thigh'+k,g('hip'),g('knee'),'hips'),('shin'+k,g('knee'),g('ank'),'thigh'+k),('foot'+k,g('ank'),g('ank')+V((0,-3,0)),'root')]
R=rig('robot',bl)
def joint(p,r,w):
    cyl(p,r,w,gun,(0,math.pi/2,0),48)
    for s in (-1,1):
        cyl((p[0]+s*w*.52,p[1],p[2]),r*.62,.3,org,(0,math.pi/2,0)); cyl((p[0]+s*w*.56,p[1],p[2]),r*.22,.35,steel,(0,math.pi/2,0))
def carve(o,cutters):
    for c in cutters:
        md=o.modifiers.new('cut','BOOLEAN'); md.object=c; md.operation='DIFFERENCE'
    me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear(); o.data=me
    for c in cutters: bpy.data.objects.remove(c)
def vents(plate,cx,y,cz,n,w,gap):
    carve(plate,[box((cx,y,cz+(k-(n-1)/2)*gap),(w,1.6,gap*.45),dark,.1) for k in range(n)]); box((cx,y+1,cz),(w*.95,.2,n*gap),amber)
for k,s in (('L',-1),('R',1)):
    g=lambda n:S(RB[n],s); hip,knee,ank,sh,el,wr=(g(n) for n in ('hip','knee','ank','sh','el','wr'))
    with on(R,'thigh'+k):
        joint(hip,1.7,2.6); beam(hip,knee,2.1,2.1,gun,.4); beam(hip+V((0,-1,-1)),knee+V((0,-.9,1.2)),3.3,1.5,org,.55)
        rod(hip+V((s*1.2,1.3,-1)),knee+V((s*1.2,1.3,0)),.45,dark)
    with on(R,'shin'+k):
        joint(knee,1.8,3); beam(knee,ank,2.4,2.4,gun,.4)
        p=beam(knee+V((0,-.8,-.9)),ank+V((0,-1.1,.6)),4.2,2.6,cre,.8); m=(knee+ank)/2; vents(p,m.x,m.y-2,m.z,4,2.4,.55)
        for dx in (-1.7,1.7): rod(knee+V((dx,1.4,0)),ank+V((dx,1.6,0)),.32,steel)
    with on(R,'foot'+k):
        box((ank.x,-.6,1.5),(5.6,7.6,2.4),org,.8); box((ank.x,-.6,.55),(6,8,.7),gun,.25)
        for dx in (-1.6,0,1.6): box((ank.x+dx,-4.5,1.4),(1.1,.5,1.1),gun,.2)
    with on(R,'spine'):
        joint(sh,2.2,2.8); box((s*9.6,0,30.8),(5,6,3),org,1.3); box((s*9.6,0,32.5),(3.4,4.4,.6),cre,.25)
        for i in range(3): box((s*9.6+(i-1)*1.1,-3.05,30.6),(.55,.15,1.8),hz,.05,(0,.5,0))
    with on(R,'uarm'+k):
        beam(sh,el,2,2,gun,.4); beam(sh.lerp(el,.25),sh.lerp(el,.75),2.9,2.9,cre,.7)
    with on(R,'farm'+k):
        joint(el,1.6,2.6); beam(el.lerp(wr,.18),el.lerp(wr,.9),3.8,3.8,org,1); beam(el.lerp(wr,.72),el.lerp(wr,.8),4.1,4.1,gun,.3)
    with on(R,'hand'+k):
        box(wr+V((0,0,-1.2)),(3,3.2,2.8),gun,.9)
        for i in (-1,0,1): box(wr+V((i*1,-.5,-3)),(.85,1.1,1.5),steel,.3)
        box(wr+V((-s*1.8,-.6,-1.4)),(.9,1,1.7),steel,.3)
with on(R,'hips'):
    box((0,0,17.6),(7,5,2.6),gun,.8); box((0,-2.7,17.3),(3.4,.8,3),org,.4)
with on(R,'spine'):
    for i in range(4): cyl((0,0,19.3+i*.7),3-i*.12,.45,dark)
    chest=box((0,0,26.5),(14,8.6,10),org,2.0); carve(chest,[cyl((0,-4.3,27),3.5,2.4,dark,(math.pi/2,0,0),64)])
    cyl((0,-3.2,27),3.3,.4,gun,(math.pi/2,0,0),64); core=ball((0,-3.5,27),2.1,glow,(1,.45,1))
    for r_,m in ((3.55,steel),(2.5,gun)):
        bpy.ops.mesh.primitive_torus_add(major_radius=r_,minor_radius=.32,major_segments=64,location=(0,-4.35 if r_>3 else -4.0,27),rotation=(math.pi/2,0,0)); bpy.context.object.data.materials.append(m)
    for s in (-1,1):
        p=box((s*5.1,-4.45,27),(2.8,.8,6.4),cre,.3); vents(p,s*5.1,-4.6,26.2,5,1.8,.65)
        for x in (4.2,6):
            for z in (24.4,29.6): ball((s*x,-4.95,z),.17,steel)
        box((s*4.2,-4.35,22.6),(4,.5,1.2),hz,.15)
        cyl((s*4.4,3.6,33),1,5,gun); cyl((s*4.4,3.6,35.7),1.3,.6,org)
    box((0,-4.5,31),(8.4,.7,1.9),cre,.3); text("TITAN  04",(0,-4.9,31),1.25,dark); box((0,0,22),(10,6.6,1.4),gun,.4)
with on(R,'head'):
    cyl((0,0,32.2),2.2,1.6,dark); h_=box((0,0,36),(7,5.6,5.2),cre,1.6); carve(h_,[box((0,-3,36.4),(5.4,2,1.7),dark,.5)])
    box((0,-2.1,36.4),(5.4,.3,1.7),dark)
    for x in (-1.3,1.3): box((x,-2.35,36.4),(1.5,.25,.8),glow,.3)
    box((0,-.2,39),(5,4.4,1.2),org,.5); box((0,-2.9,34.4),(3.6,.6,1.2),gun,.2)
    for s in (-1,1): cyl((s*3.8,0,36),1.3,1,org,(0,math.pi/2,0))
with on(R,'ant'):
    for s in (-1,1): rod((s*1.5,0,39),(s*2.4,0,43),.13,dark); ball((s*2.4,0,43),.36,amber)
# ===== CHARACTER =====
O=V((0,-29.5,1.5))
C0={'hip':V((.5,0,2.1)),'knee':V((.5,-.12,1.15)),'ank':V((.5,0,.25)),'sh':V((1.3,0,3.75)),'el':V((1.42,.14,2.75)),'wr':V((1.5,-.05,1.8))}
W=lambda v:O+V(v)
bl=[('hips',W((0,0,2.1)),W((0,0,2.4)),None),('spine',W((0,0,2.4)),W((0,0,3.95)),'hips'),('head',W((0,0,4.0)),W((0,0,5.6)),'spine'),('hair',W((0,0,5.2)),W((0,0,6)),'head')]
for k,s in (('L',-1),('R',1)):
    g=lambda n:W(S(C0[n],s))
    bl+=[('uarm'+k,g('sh'),g('el'),'spine'),('farm'+k,g('el'),g('wr'),'uarm'+k),('thigh'+k,g('hip'),g('knee'),'hips'),('shin'+k,g('knee'),g('ank'),'thigh'+k),('foot'+k,g('ank'),g('ank')+V((0,-.6,0)),None)]
C=rig('hero',bl)
def sss(m):
    b_=m.node_tree.nodes['Principled BSDF']
    if 'Subsurface Weight' in b_.inputs: b_.inputs['Subsurface Weight'].default_value=.35; b_.inputs['Subsurface Scale'].default_value=.12
    return m
sk=sss(mat('f4bd86',.55,haze=False)); jk=mat('2458b8',.7,haze=False); rib=mat('1a3f86',.7,haze=False); tee=mat('f5f2ea',.75,haze=False); jean=mat('39567f',.8,haze=False)
hair=mat('4a2a18',.42,haze=False); blk=mat('1a1416',.3,haze=False); wh=mat('f7f5f0',.45,haze=False); red=mat('d8352c',.45,haze=False); gold=mat('f2b62c',.3,.6,haze=False)
b=lambda v,s,m,bv=.07,rot=(0,0,0): box(W(v),s,m,bv,rot)
for k,s in (('L',-1),('R',1)):
    g=lambda n:W(S(C0[n],s)); hip,knee,ank,sh,el,wr=(g(n) for n in ('hip','knee','ank','sh','el','wr'))
    with on(C,'thigh'+k): beam(hip+V((0,0,.1)),knee+V((0,0,-.08)),.95,.96,jean,.14)
    with on(C,'shin'+k): beam(knee+V((0,0,.08)),ank,.93,.94,jean,.12); box(ank+V((0,0,.12)),(1,1.02,.24),mat('6d88ad',.8,haze=False),.06)
    with on(C,'foot'+k):
        x=s*.5; b((x,-.14,.27),(1.02,1.3,.46),red,.18); b((x,-.18,.07),(1.06,1.4,.16),wh,.06); b((x,-.68,.25),(.86,.24,.3),wh,.1)
        for i in range(3): b((x,-.77+i*.02,.34+i*.07),(.4,.04,.035),wh,.01)
    with on(C,'uarm'+k): beam(sh+V((0,0,.15)),el+V((0,0,-.05)),.9,.94,jk,.18); box(sh+V((s*.02,0,-.2)),(.96,1,.1),wh,.03)
    with on(C,'farm'+k):
        d=(wr-el).normalized(); beam(el+d*(-.05),el+d*.72,.88,.92,jk,.16); beam(el+d*.66,el+d*.86,.93,.97,rib,.05); beam(el+d*.84,el+d*1.42,.78,.8,sk,.2)
        if s<0: beam(el+d*.9,el+d*1.02,.84,.86,blk,.03)
with on(C,'hips'): b((0,0,2.14),(1.9,1.0,.34),blk,.08); b((0,-.51,2.14),(.28,.06,.2),gold,.03)
with on(C,'spine'):
    b((0,0,3.12),(1.86,1.0,1.72),jk,.2); b((0,-.49,3.12),(.8,.07,1.66),tee,.03)
    for s in (-1,1):
        b((s*.45,-.53,3.12),(.09,.07,1.66),mat('cfd3da',.3,1,haze=False),.02); b((s*.6,-.53,3.82),(.34,.12,.55),jk,.05,(0,s*.5,0))
        b((s*.7,-.52,2.6),(.42,.06,.3),rib,.04); beam(W((s*.2,-.57,3.9)),W((s*.27,-.58,3.15)),.07,.05,wh,.02)
    b((.68,-.54,3.45),(.3,.06,.3),gold,.08); b((0,.62,3.15),(1.3,.42,1.35),red,.2); b((0,.86,2.85),(.9,.14,.55),mat('a3231d',.6,haze=False),.08)
eyes=[]; 
with on(C,'head'):
    b((0,0,4.68),(1.42,1.32,1.34),sk,.42)
    for s in (-1,1):
        eyes.append(ball(W((s*.3,-.66,4.68)),.125,blk,(1,.35,1.45))); ball(W((s*.265,-.71,4.77)),.04,wh)
        b((s*.3,-.67,4.99),(.34,.05,.08),hair,.03,(0,s*.1,0)); ball(W((s*.5,-.62,4.42)),.1,sss(mat('e8837a',.6,haze=False)),(1,.25,.55))
    for i in range(-7,8):
        t_=i/7; ball(W((t_*.27,-.668,4.3+t_*t_*.11)),.03+.008*(1-t_*t_),blk)
with on(C,'hair'):
    bm=bmesh.new()
    def clump(c,r,sc_):
        bmesh.ops.create_icosphere(bm,subdivisions=3,radius=r,matrix=Matrix.Translation(V(c))@Matrix.Diagonal((*sc_,1)))
    for x in (-.45,0,.45):
        for y in (-.25,.2,.55): clump((x,y,5.32),.45,(1,1,.75))
    for x in (-.5,-.15,.2,.52): clump((x,.6,4.95),.34,(1,.7,1.5))
    for s in (-1,1): clump((s*.68,.15,5.08),.3,(.6,1.5,1.2)); clump((s*.66,-.28,4.94),.17,(.6,1,1.6))
    for x,z in ((-.56,5.28),(-.3,5.42),(0,5.52),(.3,5.55),(.55,5.45)):
        for i in range(9):
            f=i/8; clump((x-.42*f,-.35-.38*math.sin(f*2.2),z+.2*math.sin(f*3)-.3*f*f),.24*(1-f*.7),(1.1,1,.85))
    me=bpy.data.meshes.new('hairm'); bm.to_mesh(me); bm.free(); me.materials.append(hair)
    o=add(me,O); md=o.modifiers.new('r','REMESH'); md.mode='VOXEL'; md.voxel_size=.04; md.use_smooth_shade=True
    md=o.modifiers.new('s','SMOOTH'); md.iterations=5; md.factor=.6
# ===== uneven dance floor, power button, orb, confetti =====
rt=random.Random(9); TH={}
for i in range(-5,6):
    for j in range(-5,6):
        x,y=i*1.15,j*1.15
        if math.hypot(x,y)<5.9:
            h=rt.choice([0,.06,.12,.2]) if (abs(i)+abs(j))>0 else .05; TH[i,j]=h
            box((O.x+x,O.y+y,O.z+h/2-.03),(1.1,1.1,h+.06),mat(rt.choice(['e7b04a','d99a3a','f0c465']),.12,.6),.05)
def ground(x,y): return O.z+TH.get((round((x-O.x)/1.15),round((y-O.y)/1.15)),0)
BTN=W((2.35,-.9,2.3))
cyl((BTN.x,BTN.y,O.z+1.0),.22,2.0,gun); btn=cyl((BTN.x,BTN.y,BTN.z-.2),.5,.3,mat('ff2d20',.3,0,2))
orb=ball((0,0,0),.28,mat('7fffe0',.3,0,9))
conf=[]
for i in range(220):
    p=(rt.uniform(-14,14),rt.uniform(-44,-8),rt.uniform(0,22))
    conf.append((box(p,(.14,.03,.09),mat(rt.choice(['d23b30','f2b62c','2f6fc4','efeae0','3f9b6f']),.3,.4)),V(p),rt.random()*6))
# ===== MOTION: beat tables copied from the reference timing =====
def spline(keys,t):
    ts=[k[0] for k in keys]
    if t<=ts[0]: return keys[0][1]
    if t>=ts[-1]: return keys[-1][1]
    i=max(i for i in range(len(ts)) if ts[i]<=t); a,bb=keys[i][1],keys[i+1][1]
    u=(t-ts[i])/(ts[i+1]-ts[i]); e=u*u*(3-2*u)
    ant=-.16*math.sin(math.pi*u/.3) if u<.3 else 0          # anticipation: wind up backwards
    over=.09*math.sin(math.pi*(u-.7)/.3) if u>.7 else 0     # follow-through
    return tuple(p+(q-p)*(e+ant+over) for p,q in zip(a,bb))
# robot: hip(x,z) lean, head tilt, handL, handR (x,y,z), footL, footR (x,y,z)
dL,dR=(-11.8,-.8,15.8),(11.8,-.8,15.8); fL,fR=(-5.8,0,2.8),(5.8,0,2.8)
def rk(t,hx=0,hz=17,ln=0,ht=0,l=dL,r=dR,a=fL,bb=fR): return (t,(hx,hz,ln,ht,*l,*r,*a,*bb))
face=(-5,-6,34); chestL=(-2.5,-7,26); chestR=(2.5,-7,26); upL=(-12,-3,36); upR=(12,-3,36); outL=(-15,-2,21); outR=(15,-2,21)
RK=[rk(0),rk(.75,-.8,16.4,-.08,-.25,face),rk(1.25,.8,16.8,.06,.2,face),rk(1.75,-.8,16.2,-.1,-.15,(-4,-7,29)),rk(2.25,1.2,16,.14,-.3,outL,(12,-4,18)),
    rk(2.5,0,17,0,0,(-4,-7,31),(4,-7,31)),rk(2.75,0,15.4,0,.3,outL,outR),rk(3.25,1.6,15.8,.18,.3,chestR),rk(3.75,-1.2,16.6,-.1,.15,chestR),rk(4.0,1.6,15.4,.16,.25,chestR),
    rk(4.25,-.6,16,-.06,-.1,(-1,-8,23),(1,-8,23)),rk(4.5,.6,16.6,.08,.15,(-1,-8,27),(1,-8,27)),rk(4.75,-.8,16,-.08,-.1,upL),rk(5.25,.8,16.6,.1,.1,upL,(10,-4,24)),
    rk(5.75,-.8,15.8,-.1,-.15,(-10,-4,24),upR),rk(6.25,0,17.2,0,0,upL,upR),rk(6.6,-1.6,17,-.08,.1,chestL,chestR,fL,(2,-2,8.5)),
    rk(7.0,-1.8,16.4,-.04,-.12,(-3,-7,21),(3,-7,21),fL,(0,-3,9)),rk(7.5,-1.6,17.2,-.1,.1,(-1,-8,27),(1,-8,27),fL,(1,-3,8.5)),rk(8.2,-1.8,16.6,-.05,-.1,chestL,chestR,fL,(1.5,-2.5,9))]
# hero: hip(x,y,z) yaw lean head handL handR footL footR  (local to stage)
hL,hR=(-1.55,-.1,1.85),(1.55,-.1,1.85); gL,gR=(-.6,0,.25),(.6,0,.25)
def ck(t,x=0,z=2.05,yaw=0,ln=0,ht=0,l=hL,r=hR,a=gL,bb=gR,y=0): return (t,(x,y,z,yaw,ln,ht,*l,*r,*a,*bb))
press=(2.35,-.9,2.42); kR=(.9,-1.1,1.25); kL=(-.9,-1.1,1.25); sR=((.3,-1.1,3.2),(2.7,-.5,3.5)); sL=((-2.7,-.5,3.5),(-.3,-1.1,3.2))
HK=[ck(28.5),ck(28.8,.3,2.0,0,.05,0,hL,(1.9,-.8,3.6)),ck(29.02,.45,1.9,0,.18,0,hL,press),ck(29.22,0,1.55,0,0,.1,(-2,.3,2.3),(2,.3,2.3)),
    ck(29.55,0,3.6,2.2,0,-.1,(-1.9,-.3,5.2),(1.9,-.3,5.2),(-.6,-.4,1.6),(.6,.2,1.2)),ck(29.95,0,1.75,6.283,0,.1,*sL)]
t_=29.95; i=0
while t_<32.0:
    t_+=.42; i+=1; side=i%2
    HK.append(ck(t_,.45 if side else -.45,1.95 if i%4 else 2.25,6.283+(.35 if side else -.35),-.14 if side else .14,.15 if side else -.15,*(sR if side else sL),gL if side else kL,kR if side else gR))
HK+=[ck(32.5,0,2.2,9.42,0,0,(-2.6,-.2,3.6),(2.6,-.2,3.6),gL,kR),ck(33.0,0,1.9,12.566,.1,0,*sL,kL,gR)]
t_=33.0; i=0
while t_<35.4:
    t_+=.45; i+=1; side=i%2; x=1.6 if side else -1.6
    HK.append(ck(t_,x,1.9,12.566+(.6 if side else -.6),-.2 if side else .2,.1 if side else -.1,*[(p[0]+x*.6,p[1],p[2]) for p in (sR if side else sL)],(x-.6,0,.25) if side else (x-.9,-.9,1.2),(x+.9,-.9,1.2) if side else (x+.6,0,.25),-.6))
tg={}
for arm,pre in ((R,'r'),(C,'c')):
    for k in 'LR':
        tg[pre+'H'+k]=empty(pre+'H'+k,(0,0,0)); tg[pre+'F'+k]=empty(pre+'F'+k,(0,0,0))
        ik(arm,'farm'+k,tg[pre+'H'+k]); ik(arm,'shin'+k,tg[pre+'F'+k]); follow(arm,'foot'+k,tg[pre+'F'+k])
for pb in list(R.pose.bones)+list(C.pose.bones): pb.rotation_mode='XYZ'
def rot_world(arm,bone,ax,ang,f):
    pb=arm.pose.bones[bone]; q=arm.data.bones[bone].matrix_local.to_3x3()
    m=Matrix.Identity(3)
    for a_,v in zip(ax,ang): m=Matrix.Rotation(v,3,a_)@m
    pb.rotation_euler=(q.inverted()@m@q).to_euler(); pb.keyframe_insert('rotation_euler',frame=f)
def loc_world(arm,bone,d,f):
    pb=arm.pose.bones[bone]; pb.location=arm.data.bones[bone].matrix_local.to_3x3().inverted()@V(d); pb.keyframe_insert('location',frame=f)
def key(o,f,path='location'): o.keyframe_insert(path,frame=f)
spr={}
def spring(n,x,dt=1/30,k=130,c=9):               # secondary motion: loose parts arrive late
    p,v=spr.get(n,(x,0)); v+=(k*(x-p)-c*v)*dt; p+=v*dt; spr[n]=(p,v); return p-x
def anim_robot(t,f):
    k=spline(RK,min(t,8.2)) if t<20 else spline(RK,(t%7.45)+.75)
    hx,hz,ln,ht=k[:4]; l,r,a,bb=(V(k[4+i*3:7+i*3]) for i in range(4))
    loc_world(R,'hips',(hx,0,hz-17),f); rot_world(R,'spine','Y',(ln,),f); rot_world(R,'head','Y',(ht,),f)
    rot_world(R,'ant','Y',(spring('ant',hx+ln*8)*.25+ht*.3,),f)
    for n,p in (('rHL',l),('rHR',r),('rFL',a),('rFR',bb)): tg[n].location=p; key(tg[n],f)
def anim_hero(t,f):
    k=spline(HK,t); x,y,z,yaw,ln,ht=k[:6]; l,r,a,bb=(V(k[6+i*3:9+i*3]) for i in range(4))
    M_=Matrix.Rotation(yaw,3,'Z'); tw=lambda p:O+M_@(V(p)-V((x,y,0)))+V((x,y,0))
    for n,p in (('cFL',a),('cFR',bb)):
        q=tw(p); lift=p.z-.25; q.z=ground(q.x,q.y)+.25+max(0,lift); tg[n].location=q; key(tg[n],f)   # feet adjust to terrain
    for n,p in (('cHL',l),('cHR',r)):
        tg[n].location=BTN+V((0,0,.12)) if (n=='cHR' and abs(t-29.02)<.05) else tw(p); key(tg[n],f)
    loc_world(C,'hips',(x,y,z-2.1),f); rot_world(C,'hips','Z',(yaw,),f); rot_world(C,'spine','Y',(ln,),f)
    orb.location=O+V((math.cos(t*1.7)*3.6,1.2+math.sin(t*1.7)*.7,5.4+math.sin(t*3)*.5)); key(orb,f)
    d=orb.location-(O+V((x,y,4.6))); look=max(-.6,min(.6,math.atan2(d.x,-d.y)-((yaw+math.pi)%math.tau-math.pi)))
    weight=1 if t<29.2 else .35                                                      # head turns to nearby object
    rot_world(C,'head','ZY',(look*weight,ht),f); rot_world(C,'hair','Y',(spring('hair',x+ln*3)*.5,),f)
    blink=.12 if (t%2.3)<.1 else 1
    for e in eyes: e.scale.z=.125*1.45*blink; key(e,f,'scale')
    btn.location.z=BTN.z-.2-(.14 if 29.0<=t<29.6 else 0); key(btn,f)
# ===== cameras =====
cam=bpy.data.cameras.new('cam'); co=bpy.data.objects.new('cam',cam); col.objects.link(co); sc.camera=co; cam.dof.use_dof=False
def lerp(a,b_,u): u=max(0,min(1,u)); u=u*u*(3-2*u); return V(a).lerp(V(b_),u)
def shot(t):
    if t<.73: u=t/.73; return 'A',lerp((8,-205,112),(3,-165,82),u),V((0,0,16)),46
    if t<8.2: u=(t-.73)/7.47; return 'B',lerp((-4,-122,7),(3,-108,8.5),u),V((0,0,19.5)),58
    if t<20: u=(t-8.2)/.5; return 'C',lerp((20,-7,2.4),(17,-6,3),u),lerp((5,0,6),(4,0,17),u),34
    if t<29.2: u=(t-28.5)/.7; return 'D',lerp(O+V((4.6,-10,4.2)),O+V((3.8,-9,4)),u),O+V((.8,0,3.3)),50
    u=(t-29.2)/6.3; return 'E',lerp(O+V((0,-18,3.4)),O+V((0,-16,5)),u),O+V((0,0,3.3)),48
def anim_cam(t,f):
    n,p,look,lens=shot(t); shake=V((math.sin(t*7.1),0,math.sin(t*9.3)))*(.05 if n=='B' else .015)
    co.location=p+shake; co.rotation_euler=(look-p).to_track_quat('-Z','Y').to_euler(); cam.lens=lens
    key(co,f); key(co,f,'rotation_euler'); cam.keyframe_insert('lens',frame=f)
# ===== golden hour that follows the story, HDRI, clouds, volume =====
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; N=nt.nodes.new; L=nt.links.new
tc=N('ShaderNodeTexCoord'); sp=N('ShaderNodeSeparateXYZ'); rp=N('ShaderNodeValToRGB'); L(tc.outputs['Generated'],sp.inputs[0]); L(sp.outputs['Z'],rp.inputs[0])
el=rp.color_ramp.elements; el[0].position=0; el[0].color=(1,.55,.2,1); el[1].position=.6; el[1].color=(.03,.14,.48,1)
for pos,c_ in ((.08,(1,.56,.34,1)),(.2,(.55,.42,.55,1)),(.34,(.16,.3,.66,1))): e=el.new(pos); e.color=c_
mp=N('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1,1,3.5); L(tc.outputs['Generated'],mp.inputs[0])
nz=N('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=3.2; nz.inputs['Detail'].default_value=9; L(mp.outputs[0],nz.inputs['Vector'])
mr=N('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=.5; mr.inputs['From Max'].default_value=.64; L(nz.outputs['Fac'],mr.inputs['Value'])
mx=N('ShaderNodeMix'); mx.data_type='RGBA'; L(mr.outputs[0],mx.inputs[0]); L(rp.outputs[0],mx.inputs[6]); mx.inputs[7].default_value=(1,.66,.48,1)
bg=nt.nodes['Background']; L(mx.outputs[2],bg.inputs[0]); bg.inputs[1].default_value=.75
if os.path.exists('hdri.hdr'):
    env=N('ShaderNodeTexEnvironment'); env.image=bpy.data.images.load(os.path.abspath('hdri.hdr'))
    bg2=N('ShaderNodeBackground'); L(env.outputs[0],bg2.inputs[0]); bg2.inputs[1].default_value=.55
    lp=N('ShaderNodeLightPath'); ms=N('ShaderNodeMixShader'); L(lp.outputs['Is Camera Ray'],ms.inputs[0]); L(bg2.outputs[0],ms.inputs[1]); L(bg.outputs[0],ms.inputs[2]); L(ms.outputs[0],nt.nodes['World Output'].inputs[0])
def sun(en,c_,rx,rz,ang):
    l=bpy.data.lights.new('s','SUN'); l.energy=en; l.color=c_; l.angle=ang
    o=bpy.data.objects.new('s',l); col.objects.link(o); o.rotation_euler=(math.radians(rx),0,math.radians(rz)); return l
key_=sun(5.2,(1,.56,.22),68,-48,.06); sun(.6,(.35,.5,1),45,55,.1); sun(2.4,(1,.5,.2),-68,28,.05)
STORY=[(0,(1,.56,.22,5.2)),(48,(1,.56,.22,5.2)),(54,(1,.22,.08,4.2)),(79,(1,.18,.06,3.8)),(82,(1,.82,.66,5.5))]
def anim_light(t,f):
    v=spline(STORY,t); key_.color=v[:3]; key_.energy=v[3]; key_.keyframe_insert('color',frame=f); key_.keyframe_insert('energy',frame=f)
def anim_conf(t,f):
    for o,p,ph in conf:
        o.location=(p.x+math.sin(t*2+ph),p.y,(p.z-t*2.2)%22); o.rotation_euler=(t*4+ph,t*3,ph); key(o,f); key(o,f,'rotation_euler')
# ===== render =====
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
def opt(n,d): return type(d)(args[args.index(n)+1]) if n in args else d
TEST=list(range(0,255))+list(range(855,1065))
job,jobs,width,smp=opt('--job',0),opt('--jobs',1),opt('--width',720),opt('--samples',40)
frames=[int(x) for x in opt('--frames','').split(',') if x] or TEST[job::jobs]
for f in sorted(set(x+d for x in TEST+frames for d in (-1,0,1))):
    t=max(0,f)/FPS
    anim_robot(t,f); anim_hero(t,f); anim_cam(t,f); anim_light(t,f); anim_conf(t,f)
for f in (21,245,875):   # hard cuts: no blur smearing across shots
    for fc in co.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            if int(kp.co.x)==f: kp.interpolation='CONSTANT'
if '--novol' not in args:
    vm=bpy.data.materials.new('vol'); vm.use_nodes=True; vn=vm.node_tree
    vs=vn.nodes.new('ShaderNodeVolumePrincipled'); vs.inputs['Density'].default_value=.0012; vs.inputs['Color'].default_value=(1,.8,.6,1); vs.inputs['Anisotropy'].default_value=.45
    vn.nodes.remove(vn.nodes['Principled BSDF']); vn.links.new(vs.outputs[0],vn.nodes['Material Output'].inputs['Volume'])
    box((0,20,30),(200,200,60),vm)
r=sc.render; r.engine='CYCLES'; c=sc.cycles; c.samples=smp; c.use_adaptive_sampling=True; c.adaptive_threshold=.025; c.sample_clamp_indirect=3; c.max_bounces=5; c.volume_bounces=0; c.volume_step_rate=4
c.use_denoising=True
try: c.denoiser='OPENIMAGEDENOISE'
except Exception: c.use_denoising=False
if '--nodenoise' in args: c.use_denoising=False
r.use_motion_blur='--noblur' not in args; r.motion_blur_shutter=.5
r.resolution_x=width; r.resolution_y=width*16//9; r.use_persistent_data=True
sc.view_settings.view_transform='Filmic'; sc.view_settings.look='Medium High Contrast'; sc.view_settings.exposure=.2
for f in frames:
    sc.frame_set(f); r.filepath=os.path.abspath(f'out/f_{f:05d}.png'); bpy.ops.render.render(write_still=True)
