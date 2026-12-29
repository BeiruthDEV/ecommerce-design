import sys,os,math,time,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
from mathutils import Euler
WARM=(1,.46,.16); COOL=(.80,1,.95)
def rad(*a): return tuple(math.radians(x) for x in a)
def studio(tone,back=70,y0=0):
    """ciclorama contínuo: chão + curva + parede"""
    c={'dark':(.010,.034,.030),'porc':(.78,.81,.775)}[tone]; m=mat('cyc'+tone,c,0,.46 if tone=='dark' else .62,spec=.5 if tone=='dark' else .3)
    pts=[(-400,0)]+[(back-0,0)]; R=45
    prof=[(-500,0)]+[(back+R*math.sin(math.radians(a)),R-R*math.cos(math.radians(a))) for a in range(0,91,5)]+[(back+R,400)]
    bm=bmesh.new(); L=[bm.verts.new((-600,y,z)) for y,z in prof]; Q=[bm.verts.new((600,y,z)) for y,z in prof]
    for i in range(len(prof)-1): bm.faces.new((L[i],Q[i],Q[i+1],L[i+1]))
    me=bpy.data.meshes.new('cyc'); bm.to_mesh(me); bm.free(); smooth(me); return link(bpy.data.objects.new('cyc',me),None,m)
def notebook(mm):
    studio('dark',62); o=laptop(mm,112); o.rotation_euler=rad(0,0,22); o.location=(-1,0,0)
    world((.35,.6,.55),.07); area('key',(-70,-30,95),(0,0,8),55,30000,COOL); area('rim',(95,40,30),(0,0,6),16,90000,WARM,50); area('kick',(-90,10,16),(0,0,4),12,30000,COOL,60)
    area('wall',(20,40,60),(10,110,30),50,16000,COOL); area('card',(60,190,95),(0,0,4),120,90000,COOL); area('fr',(10,-90,40),(0,-10,0),40,9000,COOL)
    camera((-30,-150,46),(1.5,2,9.2),lens=94)
def smartphone(mm):
    studio('porc',60)
    a=phone(mm); a.location=(-3.1,-5.5,9.3); b=phone(mm); b.location=(3.5,1.6,10.3)
    a.rotation_euler=rad(83,0,200); b.rotation_euler=rad(84,0,18)
    world((.85,.95,.92),.5); area('key',(-55,-50,80),(0,0,9),50,40000,(1,1,1)); area('rim',(70,20,30),(0,0,9),16,34000,WARM,46); area('front',(10,-90,30),(0,0,9),40,8000,COOL)
    camera((-6,-74,14.5),(0,0,9.0),lens=118)
def teclado(mm):
    studio('dark',70); o=keyboard(mm); o.rotation_euler=rad(0,0,-28)
    world((.35,.6,.55),.07); area('key',(-60,10,60),(0,0,1),40,20000,COOL); area('rim',(60,60,16),(0,0,1),14,46000,WARM,60); area('top',(20,-20,70),(6,0,1),26,6000,(1,.8,.6))
    f=Vector((7.6,-3.5,3)); cam=Vector((-7,-44,23)); camera(cam,(1.8,-1.2,1.2),lens=70,dof=(f-cam).length,f=1.7)
def headset_s(mm):
    studio('porc',60); o=headset(mm); o.rotation_euler=rad(0,0,33); o.location=(0,0,.15)
    world((.85,.95,.92),.42); area('key',(-60,-45,80),(0,0,9),46,44000,(1,1,1)); area('rim',(70,30,24),(0,0,9),14,40000,WARM,50); area('front',(20,-80,20),(0,0,9),30,5000,COOL)
    camera((-14,-84,21),(-.4,0,8.9),lens=104)
def monitor_s(mm):
    studio('dark',60); o=monitor(mm); o.rotation_euler=rad(0,0,-20)
    world((.35,.6,.55),.05); area('key',(-90,-60,120),(0,0,25),70,42000,COOL); area('rim',(-120,40,50),(0,0,25),16,90000,WARM,70); area('b',(110,20,30),(0,0,20),12,30000,COOL,60)
    area('wall',(-20,20,70),(-10,110,40),60,42000,COOL); area('fr',(20,-120,60),(0,-10,0),50,16000,COOL); camera((26,-205,38),(0,0,23.6),lens=84)
KF=[(-42,9,88,(0,0,8.7)),(-72,6,50,(-7.6,-5.2,4.0)),(-30,7,46,(5.4,0,5.8)),(0,4,84,(0,0,8.4))]
def film(mm,u=None):
    'u em [0,1]: 4 paradas com respiro em cada uma'
    u=float(os.environ.get('U','0')) if u is None else u; o=headset(mm)
    world((.45,.62,.58),.10); area('key',(-70,-50,80),(0,0,8),46,34000,COOL); area('rim',(70,40,26),(0,0,8),14,62000,WARM,55); area('rim2',(-80,50,20),(0,0,8),10,22000,COOL,55); area('front',(10,-90,10),(0,0,6),40,15000,(1,.92,.84)); filmcam(u)
def filmcam(u):
    x=min(max(u,0),1)*3; i=min(int(x),2); t=x-i; t=t*t*t*(t*(6*t-15)+10); a,b=KF[i],KF[i+1]; q=[a[k]+(b[k]-a[k])*t for k in range(3)]; T=Vector(a[3]).lerp(Vector(b[3]),t)
    th,ph=math.radians(q[0]),math.radians(q[1]); c=T+Vector((math.sin(th)*math.cos(ph),-math.cos(th)*math.cos(ph),math.sin(ph)))*q[2]
    old=bpy.context.scene.camera
    if old: bpy.data.objects.remove(old)
    camera(c,T,lens=92)
SC={'film':(film,(1280,800)),'notebook':(notebook,(1800,1200)),'smartphone':(smartphone,(1200,1500)),'teclado':(teclado,(2200,944)),'headset':(headset_s,(1200,1500)),'monitor':(monitor_s,(1800,1200))}
if __name__=='__main__':
    n,out,scale,smp,th=sys.argv[1],sys.argv[2],float(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5]); t=time.time()
    reset(); f,(w,h)=SC[n]; f(mats()); render(out,int(w*scale),int(h*scale),smp,alpha=n=='film',threads=th,exposure=.35 if n in('smartphone','headset') else .15); print('OK',n,round(time.time()-t,1))
