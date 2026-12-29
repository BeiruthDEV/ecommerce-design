# Modelagem original dos cinco produtos. Unidade: 1 = 1 cm
import bpy, bmesh, math, os
from mathutils import Vector, Matrix
HERE=os.path.dirname(os.path.abspath(__file__)); M={}
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); M.clear()
def mat(name,color,metal=0,rough=.5,coat=0,emit=None,estr=0,bump=None,spec=.5,ani=0):
    if name in M: return M[name]
    m=bpy.data.materials.new(name)
    try: m.use_nodes=True
    except Exception: pass
    nt=m.node_tree; b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); I=b.inputs
    I['Base Color'].default_value=(*color,1); I['Metallic'].default_value=metal; I['Roughness'].default_value=rough
    I['Coat Weight'].default_value=coat; I['Coat Roughness'].default_value=.08; I['Specular IOR Level'].default_value=spec
    I['Anisotropic'].default_value=ani
    if emit: I['Emission Color'].default_value=(*emit,1); I['Emission Strength'].default_value=estr
    if bump:
        scale,strength,kind=bump
        tc=nt.nodes.new('ShaderNodeTexCoord'); bp=nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=strength; bp.inputs['Distance'].default_value=.02
        if kind=='noise': t=nt.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale; t.inputs['Detail'].default_value=3; out=t.outputs[0]
        else: t=nt.nodes.new('ShaderNodeTexVoronoi'); t.inputs['Scale'].default_value=scale; out=t.outputs['Distance']
        nt.links.new(tc.outputs['Object'],t.inputs['Vector']); nt.links.new(out,bp.inputs['Height']); nt.links.new(bp.outputs['Normal'],I['Normal'])
    M[name]=m; return m
def screen(name,img,strength=1.0):
    if name in M: return M[name]
    m=bpy.data.materials.new(name)
    try: m.use_nodes=True
    except Exception: pass
    nt=m.node_tree; b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    t=nt.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(os.path.join(HERE,img)); t.extension='EXTEND'
    b.inputs['Base Color'].default_value=(.004,.004,.004,1); b.inputs['Roughness'].default_value=.12; b.inputs['Specular IOR Level'].default_value=.35
    nt.links.new(t.outputs['Color'],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=strength
    M[name]=m; return m
def mats():
    return dict(
     dark=mat('dark',(.105,.130,.120),1,.40,bump=(38,.05,'noise')),
     deep=mat('deep',(.010,.020,.018),0,.42,coat=.15,bump=(30,.04,'noise')),
     ti=mat('ti',(.50,.50,.46),1,.30,bump=(38,.05,'noise')),
     steel=mat('steel',(.72,.72,.69),1,.16),
     porc=mat('porc',(.66,.69,.65),0,.42,coat=.1),
     petrol=mat('petrol',(.012,.045,.039),0,.44,coat=.1),
     amber=mat('amber',(1,.30,.045),0,.4,emit=(1,.27,.03),estr=.14),
     glow=mat('glow',(1,.3,.04),0,.5,emit=(1,.30,.045),estr=5),
     black=mat('black',(.004,.005,.005),0,.35),
     glass=mat('glass',(.006,.012,.011),0,.05,coat=1),
     back=mat('back',(.020,.055,.049),.25,.22,coat=.7),
     fabric=mat('fabric',(.020,.026,.024),0,.92,bump=(9,.9,'vor'),spec=.2),
     leather=mat('leather',(.016,.020,.019),0,.58,bump=(6,.35,'noise')),
     rubber=mat('rubber',(.008,.010,.010),0,.7),
     inkL=mat('inkL',(.02,.05,.045),0,.6), inkD=mat('inkD',(.55,.58,.54),0,.6,emit=(1,.55,.25),estr=.12))
def link(o,parent=None,m=None):
    bpy.context.scene.collection.objects.link(o)
    if parent: o.parent=parent
    if m: o.data.materials.append(m)
    return o
def empty(name,parent=None):
    e=bpy.data.objects.new(name,None); bpy.context.scene.collection.objects.link(e)
    if parent: e.parent=parent
    return e
def rrect(w,h,r,seg=14,n=2.35):
    pts=[]; r=min(r,w/2-1e-4,h/2-1e-4)
    for cx,cy,a0 in((w/2-r,h/2-r,0),(-w/2+r,h/2-r,90),(-w/2+r,-h/2+r,180),(w/2-r,-h/2+r,270)):
        for i in range(seg+1):
            a=math.radians(a0+90*i/seg); c,s=math.cos(a),math.sin(a)
            pts.append((cx+r*math.copysign(abs(c)**(2/n),c),cy+r*math.copysign(abs(s)**(2/n),s)))
    return pts
def smooth(me,on=True):
    me.polygons.foreach_set('use_smooth',[on]*len(me.polygons))
def prism(name,pts,h,bev=.1,seg=4,m=None,parent=None,top=None,z=0,loc=(0,0,0),rot=(0,0,0)):
    """extrusão de contorno; top = contorno superior opcional (afunilado)"""
    bm=bmesh.new(); top=top or pts
    a=[bm.verts.new((x,y,z)) for x,y in pts]; b=[bm.verts.new((x,y,z+h)) for x,y in top]
    bm.faces.new(list(reversed(a))); bm.faces.new(b); N=len(pts)
    for i in range(N): bm.faces.new((a[i],a[(i+1)%N],b[(i+1)%N],b[i]))
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); smooth(me)
    o=link(bpy.data.objects.new(name,me),parent,m); o.location=loc; o.rotation_euler=rot
    if bev:
        d=o.modifiers.new('b','BEVEL'); d.width=bev; d.segments=seg; d.limit_method='ANGLE'; d.angle_limit=math.radians(35); d.profile=.6
    o.modifiers.new('n','WEIGHTED_NORMAL'); return o
def slab(name,w,d,h,r,bev=.1,m=None,parent=None,loc=(0,0,0),rot=(0,0,0),seg=4): return prism(name,rrect(w,d,r),h,bev,seg,m,parent,loc=loc,rot=rot)
def cyl(name,r,h,m=None,parent=None,loc=(0,0,0),rot=(0,0,0),bev=.03,n=64):
    return prism(name,[(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n)) for i in range(n)],h,bev,3,m,parent,loc=loc,rot=rot)
def quad(name,w,h,m,parent=None,loc=(0,0,0),rot=(0,0,0),r=.2):
    pts=rrect(w,h,r,10); bm=bmesh.new(); f=bm.faces.new([bm.verts.new((x,y,0)) for x,y in pts]); uv=bm.loops.layers.uv.new('UVMap')
    for l in f.loops: l[uv].uv=(l.vert.co.x/w+.5,l.vert.co.y/h+.5)
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o=link(bpy.data.objects.new(name,me),parent,m); o.location=loc; o.rotation_euler=rot; return o
def tube(name,pts,r,m=None,parent=None,cyclic=False,prof=None,tilt=0,res=10,kind='BEZIER'):
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='3D'; c.resolution_u=res; c.bevel_resolution=8; c.use_fill_caps=True
    if prof:
        p=bpy.data.curves.new(name+'p','CURVE'); p.dimensions='2D'; s=p.splines.new('POLY'); q=rrect(prof[0],prof[1],prof[2],8); s.points.add(len(q)-1); s.use_cyclic_u=True
        for i,(x,y) in enumerate(q): s.points[i].co=(x,y,0,1)
        po=bpy.data.objects.new(name+'p',p); bpy.context.scene.collection.objects.link(po); po.hide_render=True; c.bevel_mode='OBJECT'; c.bevel_object=po
    else: c.bevel_depth=r
    s=c.splines.new('BEZIER'); s.bezier_points.add(len(pts)-1); s.use_cyclic_u=cyclic
    for b,p in zip(s.bezier_points,pts): b.co=p; b.handle_left_type=b.handle_right_type='AUTO'; b.tilt=tilt
    o=link(bpy.data.objects.new(name,c),parent,m); return o
# ---------- teclas ABNT2
def keys():
    K=[]; y=0
    def row(y,x,items):
        for it in items:
            if isinstance(it,(int,float)): x+=it; continue
            lab,w,*k=it; K.append((x,y,w,lab,k[0] if k else 'm')); x+=w
    A=lambda s:[(c,1,'a') for c in s]
    row(0,0,[('esc',1,'x'),1]+[(f'F{i}',1,'m') for i in range(1,5)]+[.5]+[(f'F{i}',1,'a') for i in range(5,9)]+[.5]+[(f'F{i}',1,'m') for i in range(9,13)]+[.25,('prt',1),('scr',1),('pse',1)])
    row(1.25,0,A("'1234567890-=")+[('back',2),.25,('ins',1),('hom',1),('pgu',1)])
    row(2.25,0,[('tab',1.5)]+A('QWERTYUIOP´[')+[1.5,.25,('del',1),('end',1),('pgd',1)])
    row(3.25,0,[('caps',1.75)]+A('ASDFGHJKLÇ~]'))
    row(4.25,0,[('shift',1.25)]+A('\\ZXCVBNM,.;/')+[('shift',1.75),1.25,('↑',1)])
    row(5.25,0,[('ctrl',1.25),('win',1.25),('alt',1.25),('',6.25,'a'),('altgr',1.25),('fn',1.25),('menu',1.25),('ctrl',1.25),.25,('←',1),('↓',1),('→',1)])
    return K
FONT=None
def label(txt,size,m,parent,loc):
    global FONT
    c=bpy.data.curves.new('t','FONT'); c.body=txt; c.size=size; c.align_x='LEFT'; c.align_y='TOP'
    for f in('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',):
        if os.path.exists(f): c.font=bpy.data.fonts.load(f,check_existing=True)
    o=link(bpy.data.objects.new('t',c),parent,m); o.location=loc; return o
def keyfield(parent,pitch,cap_h,mm,z,main_only=False,legends=True,colors=None,gap=.16,taper=.20,bev=.09,center=(0,0)):
    col=colors or {'a':(mm['porc'],mm['inkL']),'m':(mm['petrol'],mm['inkD']),'x':(mm['amber'],mm['inkL'])}
    W=15 if main_only else 18.25; H=6.25; cache={}
    def place(x,y,w,lab,kind,outline=None):
        ma,ink=col[kind]; g=gap/2
        px=(x+w/2-W/2)*pitch+center[0]; py=(H/2-(y+.5))*pitch+center[1]
        key=(round(w,2),kind)
        if key in cache:
            o=link(bpy.data.objects.new('k',cache[key].data),parent)
            for md in cache[key].modifiers:
                n=o.modifiers.new(md.name,md.type)
                if md.type=='BEVEL': n.width=md.width; n.segments=md.segments; n.limit_method='ANGLE'; n.angle_limit=md.angle_limit; n.profile=md.profile
        else:
            bw,bh=w*pitch-gap,pitch-gap
            o=prism('k',rrect(bw,bh,.14*pitch/1.9,4),cap_h,bev,3,ma,parent,top=rrect(bw-taper*2,bh-taper*2,.20*pitch/1.9,4)); cache[key]=o
        o.location=(px,py,z)
        if legends and lab:
            s=.62 if len(lab)==1 else .34; s*=pitch/1.9
            label(lab,s,ink,parent,(px-w*pitch/2+gap/2+taper+.12*pitch/1.9,py+pitch/2-gap/2-taper-.12*pitch/1.9,z+cap_h+.004))
    KK=keys()
    if main_only: KK=[k for k in KK if k[1]>0 and k[0]<15]+[(i,.25,1,l,'m') for i,l in enumerate(['esc']+[f'F{j}' for j in range(1,13)]+['del','on'])]
    for x,y,w,lab,k in KK:
        place(x,y,w,lab,k)
    # Enter ISO em L (ABNT2)
    g=gap/2; X0,X1=13.5,15; Y0,Y1=2.25,4.25
    def P(x,y): return ((x-W/2)*pitch+center[0],(H/2-y)*pitch+center[1])
    def L(i):
        x0,y0=P(X0,Y0); x1,_=P(X1,Y0); xm,ym=P(13.75,3.25); _,y1=P(X1,Y1)
        return [(x0+i,y0-i),(x0+i,ym+i),(xm+i,ym+i),(xm+i,y1+i),(x1-i,y1+i),(x1-i,y0-i)]
    prism('enter',L(g),cap_h,bev,3,col['x'][0],parent,top=L(g+taper),loc=(0,0,z))
    if legends:
        x0,y0=L(g+taper)[0]; label('enter',.34*pitch/1.9,col['x'][1],parent,(x0+.12,y0-.12,z+cap_h+.004))
# ---------- produtos (origem: centro da base)
def keyboard(mm,cable=True):
    r=empty('keyboard'); p=1.9; W,D=18.25*p+1.5,6.25*p+1.5
    slab('case',W,D,1.5,1.1,.28,mm['ti'],r,seg=6); slab('well',W-1.05,D-1.05,.3,.5,.04,mm['black'],r,loc=(0,0,1.36))
    q=quad('bl',W-1.4,D-1.4,mat('kbglow',(.004,.012,.010),emit=(1,.30,.05),estr=.045),r,loc=(0,0,1.68)); 
    keyfield(r,p,.92,mm,1.80,taper=.15,bev=.11)
    def blk(x0,x1,y0,y1):
        a,b=((x0+x1)/2-9.125)*p,(3.125-(y0+y1)/2)*p; slab('bz',(x1-x0)*p-.06,(y1-y0)*p-.06,.62,.12,.06,mm['dark'],r,loc=(a,b,1.4))
    for q in((15.02,15.23,0,6.25),(15.27,18.25,3.27,4.23),(15.27,16.23,4.27,5.23),(17.27,18.25,4.27,5.23),(1.02,1.98,0,1),(6.02,6.48,0,1),(10.52,10.98,0,1),(0,15,1.02,1.23),(15.27,18.25,1.02,1.23)): blk(*q)
    if cable:
        slab('plug',1.15,1.9,.72,.3,.12,mm['dark'],r,loc=(-9,D/2+1.0,.42)); cyl('ring',.42,.28,mm['amber'],r,loc=(-9,D/2+2.1,.78),rot=(-math.pi/2,0,0))
        tube('cable',[(-9,D/2+2.2,.78),(-9,D/2+6,.6),(-5,D/2+11,.3),(6,D/2+11.5,.3),(17,D/2+9,.3),(34,D/2+14,.3)],.26,mm['rubber'],r)
    return r
def phone(mm,face='back'):
    r=empty('phone'); w,h,t=7.4,15.8,.8
    slab('frame',w,h,t,1.35,.16,mm['ti'],r,seg=6)
    slab('bk',w-.16,h-.16,.06,1.28,.03,mm['back'],r,loc=(0,0,t-.03)); quad('scr',w-.42,h-.42,screen('sTall','wall-tall.png',1.15),r,loc=(0,0,-.012),rot=(0,math.pi,0),r=1.15)
    slab('gl',w-.16,h-.16,.05,1.28,.02,mm['glass'],r,loc=(0,0,-.006))
    slab('cam',2.45,6.5,.24,1.22,.10,mm['ti'],r,loc=(-w/2+1.85,h/2-3.95,t+.01),seg=6)
    for i in range(3):
        c=(-w/2+1.85,h/2-1.92-2.02*i); cyl('l0',.88,.16,mm['dark'],r,loc=(*c,t+.22),bev=.05); cyl('l1',.72,.10,mm['black'],r,loc=(*c,t+.31)); cyl('l2',.60,.035,mm['glass'],r,loc=(*c,t+.40)); cyl('l3',.24,.006,mat('lens',(.02,.05,.09),.6,.08,coat=1),r,loc=(*c,t+.437),bev=0)
    cyl('fl',.27,.05,mat('flash',(.9,.8,.6),0,.3),r,loc=(-w/2+4.1,h/2-1.5,t+.02)); slab('btn',.12,1.9,.32,.05,.02,mm['amber'],r,loc=(w/2+.03,h/2-5.2,.24))
    return r
def laptop(mm,angle=108,open_=True):
    r=empty('laptop'); W,D,t=35.8,24.8,1.55
    slab('base',W,D,t,1.15,.22,mm['dark'],r,seg=6)
    for sx in(-1,1):
        for i in range(9): slab('v',.55,.34,.1,.12,0,mm['black'],r,loc=(sx*(8.5+i*.82),D/2+.0,.72),rot=(math.pi/2,0,0))
    if open_:
        slab('deck',W-3.4,11.6,.06,.5,.02,mm['black'],r,loc=(0,3.6,t-.035)); quad('bl',W-4,11.2,mat('lbglow',(0,0,0),emit=(1,.3,.05),estr=.35),r,loc=(0,3.6,t+.027))
        cc={'a':(mm['deep'],mm['inkD']),'m':(mm['deep'],mm['inkD']),'x':(mm['deep'],mm['inkD'])}
        e=empty('kf',r); e.location=(0,3.6,0); keyfield(e,2.08*.98,.16,mm,t+.05,main_only=True,colors=cc,gap=.30,taper=.03,bev=.03); e.scale=(1.05,.88,1)
        slab('pad',12.4,7.0,.04,.5,.02,mat('pad',(.022,.030,.028),.8,.28),r,loc=(0,-7.2,t-.02)); slab('padl',12.55,7.15,.02,.55,0,mm['black'],r,loc=(0,-7.2,t-.012))
    lid=empty('lid',r); lid.location=(0,D/2-.35,t+.12); H=24.0
    slab('lidb',W,H,.55,1.15,.16,mm['dark'],lid,loc=(0,-H/2,0),seg=6)
    slab('bez',W-.3,H-.3,.04,1.05,.01,mm['glass'],lid,loc=(0,-H/2,-.03)); quad('scr',W-1.3,H-2.4,screen('sWide','wall-wide.png',1.25),lid,loc=(0,-H/2-.35,-.045),rot=(math.pi,0,0),r=.35)
    cyl('hg',.42,W-7,mm['black'],r,loc=(-(W-7)/2,D/2-.25,t+.02),rot=(0,math.pi/2,0))
    slab('mark',.32,3.4,.03,.15,.01,mm['amber'],lid,loc=(W/2-3.2,-H+3.4,.545))
    lid.rotation_euler=(-math.radians(angle),0,0) if open_ else (0,0,0); return r
def monitor(mm,lying=False,height=0):
    r=empty('monitor'); W,H=61.4,36.2; p=empty('panel',r)
    slab('pb',W,H,1.15,.9,.22,mm['dark'],p,seg=6); slab('hump',26,17,1.6,2.2,.7,mm['dark'],p,loc=(0,-1,-1.45),seg=6)
    slab('fg',W-.2,H-.2,.05,.8,.02,mm['glass'],p,loc=(0,0,1.13)); quad('scr',W-1.3,H-1.6,screen('sWide','wall-wide.png',1.25),p,loc=(0,.12,1.195),r=.25)
    s=empty('stand',r)
    slab('foot',25,20,.75,2.6,.2,mm['ti'],s,seg=6)
    if lying: # o próprio suporte vira o pé da mesa
        slab('col',5.2,2.2,15.5,.9,.12,mm['ti'],s,loc=(0,0,.7)); slab('col2',5.9,2.9,2.0,1.1,.12,mm['dark'],s,loc=(0,0,9.2)); slab('mk',5.94,2.94,.22,1.1,.02,mm['amber'],s,loc=(0,0,9.05)); p.location=(0,0,17.6)
    else:
        slab('col',5.2,1.5,43,.7,.12,mm['ti'],s,loc=(0,4.2,.6)); z=31+height
        slab('col2',6.4,2.5,6.5,1.0,.14,mm['dark'],s,loc=(0,4.2,z-3.2)); slab('mk',6.44,2.54,.25,1.0,.02,mm['amber'],s,loc=(0,4.2,z-3.6)); p.rotation_euler=(math.pi/2-.06,0,0); p.location=(0,1.6,z)
    return r
def headset(mm):
    r=empty('headset'); cz=5.6
    def side(sx):
        e=empty('cup',r); e.location=(sx*7.1,0,cz); e.rotation_euler=(0,math.radians(sx*7),0)
        a=empty('ax',e); a.rotation_euler=(math.pi/2,0,sx*math.pi/2) # contorno no plano YZ, extrusão p/ fora
        slab('shell',7.4,9.4,2.7,3.6,.95,mm['ti'],a,loc=(0,0,.5),seg=10)
        slab('ringd',5.5,7.4,.10,2.72,.03,mm['black'],a,loc=(0,0,3.14)); slab('plate',5.2,7.1,.22,2.6,.09,mm['dark'],a,loc=(0,0,3.12)); cyl('dot',.24,.06,mm['amber'],a,loc=(0,-2.55,3.32))
        slab('seat',7.0,9.0,.7,3.45,.1,mm['black'],a,loc=(0,0,-.1))
        o=rrect(5.0,7.0,2.45,6); tube('pad',[(x,y,-.85) for x,y in o[::3]],1.12,mm['leather'],a,cyclic=True); slab('mesh',4.8,6.8,.1,2.3,0,mm['fabric'],a,loc=(0,0,-.35))
        # garfo
        f=[(-4.35,0,1.75),(-4.4,2.2,1.75),(-3.3,4.75,1.75),(0,6.15,1.75),(3.3,4.75,1.75),(4.4,2.2,1.75),(4.35,0,1.75)]
        tube('fork',f,.27,mm['steel'],a)
        for s in(-1,1): cyl('pin',.55,.5,mm['dark'],a,loc=(s*4.45-(.0 if s>0 else .0),0,1.75),rot=(0,s*math.pi/2,0))
        return e
    side(-1); side(1)
    R=8.05; top=14.2
    arc=lambda R,zz,n=9,a0=8:[(R*math.cos(math.radians(a0+(180-2*a0)*i/(n-1))),0,zz+R*1.0*math.sin(math.radians(a0+(180-2*a0)*i/(n-1)))) for i in range(n)]
    tube('band',arc(8.15,11.2,a0=2),0,mm['ti'],r,prof=(3.0,.42,.2)); tube('cush',arc(7.40,11.0,a0=24),0,mm['fabric'],r,prof=(2.6,1.05,.5))
    for sx in(-1,1):
        cyl('slide',.34,3.0,mm['steel'],r,loc=(sx*8.05,0,10.6),rot=(0,sx*.05,0)); slab('joint',1.05,1.9,1.5,.45,.12,mm['dark'],r,loc=(sx*8.12,0,10.5))
    # microfone removível, conexão marcada em âmbar
    base=Vector((-8.9,-3.55,3.3)); cyl('mj',.52,.8,mm['dark'],r,loc=base,rot=(math.radians(68),0,math.radians(-14))); cyl('mr',.545,.16,mm['amber'],r,loc=base+Vector((-.10,-.62,.20)),rot=(math.radians(68),0,math.radians(-14)))
    tube('boom',[base+Vector((-.1,-.7,.2)),base+Vector((-.1,-3.4,-.6)),base+Vector((1.6,-6.4,-2.0)),base+Vector((4.4,-7.7,-2.6))],.17,mm['rubber'],r)
    c=bpy.data.meshes.new('foam'); bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=40,v_segments=24,radius=1); bm.to_mesh(c); bm.free(); smooth(c)
    o=link(bpy.data.objects.new('foam',c),r,mm['fabric']); o.location=base+Vector((5.1,-7.95,-2.7)); o.scale=(1.05,.62,.62); o.rotation_euler=(0,.15,-.25); return r
# ---------- cena
def area(name,loc,target,size,power,color=(1,1,1),sy=None,spread=None):
    l=bpy.data.lights.new(name,'AREA'); l.energy=power; l.color=color; l.shape='RECTANGLE'; l.size=size; l.size_y=sy or size
    if spread: l.spread=math.radians(spread)
    o=bpy.data.objects.new(name,l); bpy.context.scene.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); o.visible_camera=False; return o
def card(d,p,z=0):
    'softbox espelhado em relação à câmera: dá brilho às faces de cima'
    v=Vector((60,110,75)).normalized()*230; return area('card',v+Vector((0,0,z)),(0,0,z),d,p,(.82,1,.95))
def world(c,s):
    w=bpy.data.worlds.new('w'); bpy.context.scene.world=w
    try: w.use_nodes=True
    except Exception: pass
    bg=next((n for n in w.node_tree.nodes if n.type=='BACKGROUND'),None); bg.inputs[0].default_value=(*c,1); bg.inputs[1].default_value=s
def camera(loc,target,lens=85,ortho=None,shift=(0,0),dof=None,f=4):
    c=bpy.data.cameras.new('c'); o=bpy.data.objects.new('c',c); bpy.context.scene.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); c.lens=lens; c.clip_end=5000; c.shift_x,c.shift_y=shift
    if ortho: c.type='ORTHO'; c.ortho_scale=ortho
    if dof: c.dof.use_dof=True; c.dof.focus_distance=dof; c.dof.aperture_fstop=f
    bpy.context.scene.camera=o; return o
def render(path,w,h,samples=96,alpha=False,threads=0,exposure=0):
    s=bpy.context.scene; s.render.engine='CYCLES'; cy=s.cycles; cy.samples=samples; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.03
    cy.max_bounces=8; cy.sample_clamp_indirect=6; s.render.resolution_x=w; s.render.resolution_y=h; s.render.resolution_percentage=100; s.render.film_transparent=alpha
    if threads: s.render.threads_mode='FIXED'; s.render.threads=threads
    s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'; s.view_settings.exposure=exposure
    s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGBA' if alpha else 'RGB'; s.render.filepath=path; bpy.ops.render.render(write_still=True)
