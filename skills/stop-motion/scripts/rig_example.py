"""rig.py 실제 사용 예(라스트 카니발 토끼: 걷다가 멈춰 올려다보기 5초). 부품 좌표·배경 이름은 작품마다 바꾼다."""
import sys; from pathlib import Path
sys.path.insert(0,str(Path.home()/".claude/skills/stop-motion/scripts"))
from stopmotion import *
import cv2, rig
from chroma_cut import key_alpha, despill
R=Path(__file__).parent.parent
setup(root=R,bg="assets_raw",music=None,fps=8,fade_in=0,fade_out=0,fade_color=(246,236,226))
K=1600/768  # sheet preview units -> pixels
@lru_cache(None)
def parts():
    im=cv2.imread(str(R/"assets_raw/rabbit_parts_1.webp"))
    a=key_alpha(im,"green"); a=cv2.erode(a,np.ones((5,5),np.uint8)); a=np.clip((cv2.GaussianBlur(a,(0,0),.7)-.15)/.85,0,1)
    c=despill(im,a,"green").astype(int); mx=np.maximum(c[...,0],c[...,2]); band=cv2.erode((a>.9).astype(np.uint8),np.ones((15,15),np.uint8))==0; c[...,1]=np.where(c[...,1]>1.12*mx,mx,c[...,1]); c[...,1]=np.where(band,np.minimum(c[...,1],(c[...,0]+c[...,2])//2),c[...,1])
    S=Image.fromarray(np.dstack([c[...,::-1],a*255]).astype(np.uint8),"RGBA")
    return {n:S.crop([int(v*K) for v in b]) for n,b in dict(head=(8,40,200,194),torso=(222,154,372,350),arm=(428,170,492,312),leg=(608,258,698,414)).items()}
OFF=dict(head=(8,40),torso=(222,154),arm=(428,170),leg=(608,258))
def L(n,x,y): return ((x-OFF[n][0])*K,(y-OFF[n][1])*K)
SZ=(1000,1000); CX,GY=500,960      # hip x, ground y on the doll's own board
L1,L2,SOLE=45*K,50*K,20*K
def dark(im,q=.74): return tinted(im,(q,q*.97,q))
def doll(ph,A,hip,head,ear,lean,arm):
    P=parts(); b=Image.new("RGBA",SZ,(0,0,0,0)); hipy=GY-SOLE-hip
    def leg(phase,off,dk):
        x,l,fr_=rig.foot(phase,A*K,13*K)
        l*=min(1,A/20)
        th,sh=rig.ik(x,hip-l,L1,L2)
        J=[L("leg",645,290),L("leg",643,335),L("leg",643,385)]
        im=P["leg"] if not dk else dark(P["leg"])
        b.alpha_composite(rig.warp(im,lambda p:rig.chain(p,J,[th,sh,fr_],9*K)+(CX+off,hipy),SZ))
    def limb(phase,sx,dk):
        a=arm*math.cos(2*math.pi*phase)          # opposite to the leg on its side
        J=[L("arm",458,196),L("arm",459,245)]
        sh=body(np.array([sx,205*1.0]))
        im=P["arm"] if not dk else dark(P["arm"])
        b.alpha_composite(rig.warp(im,lambda p:rig.chain(p,J,[a+lean,a+lean-6-.35*arm*(1-math.cos(2*math.pi*phase-.5))*.5],14*K)+sh,SZ))
    def body(q):                                  # sheet point on torso -> board
        return rig.rot((np.asarray(q)-(298,300))*K+(CX,hipy),(CX,hipy),lean)
    leg(ph+.5,13*K,True); limb(ph+.5,322,True); leg(ph,-3*K,False)
    # head behind the collar
    piv=body((311,176)); hp=np.array(L("head",122,178)); ep=np.array(L("head",97,60))
    def hf(p):
        w=rig.smooth(((97-(p[...,0]/K+8))/26))[...,None]
        q=p*(1-w)+rig.rot(p,ep,ear)*w
        return rig.rot(q-hp,np.zeros(2),head+lean)+piv
    b.alpha_composite(rig.warp(P["head"],hf,SZ,16,14))
    b.alpha_composite(rig.warp(P["torso"],lambda p:body(p/K+OFF["torso"]),SZ,2,2))
    limb(ph,284,False)
    return b
CYC=1.7; A0=25; STOP=3.05
def state(t):
    ph=dist=0.; dt=1/120; A=A0; x=0
    while x<t-1e-9:
        A=A0*(1-ease((x-(STOP-.75))/.75)); sp=1 if x<STOP else 0
        ph+=dt/CYC*sp; dist+=4*A*dt/CYC*sp; x+=dt
    return ph,A,dist
H0=470; Z=1.3
@shot(5)
def walk(s,p,t):
    ph,A,dist=state(s); k=A/A0
    kk=H0/ (366*K)*K                     # screen px per sheet unit
    c=bg("bg04n_booths_night",t,zoom=Z,focus=(500+dist*kk/Z,425),blur=1.6,shake=.6)
    birdL=[(-60,190,330,-30,70),(-190,240,330,-34,60),(-300,160,330,-24,52)]
    if s>2.7: flyers(c,s-2.7,t,"birds",[1,2,3,2],birdL,light=(.9,.9,1))
    hip=(90+1.6*math.cos(4*math.pi*(ph-.25)))*k*K+93.5*K*(1-k)
    up=ease((s-3.25)/.95)
    lag=lambda d:ease((s-3.25-d)/.95)
    head=(-27*up)+2.2*math.sin(4*math.pi*ph+.6)*k
    ear=(24*lag(.18))-7*math.sin(4*math.pi*ph-.4)*k+ (5*math.sin((s-4.3)*7)*math.exp(-(s-4.3)*3) if s>4.3 else 0)
    b=doll(ph,A,hip,head,ear,1.5*k-3*up,20*k)
    q=H0/(366*K); w=int(SZ[0]*q); im=b.resize((w,w),Image.LANCZOS)
    gx,gy=560,655
    sh=new(); d=ImageDraw.Draw(sh); d.ellipse([gx-62-14*k,gy-12,gx+84+10*k,gy+12],fill=(35,25,32,120)); c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    l=new(); l.paste(im,(int(gx-w/2+jit(t,3,.6)),int(gy-GY*q+4))); c.alpha_composite(tinted(l,(1,.92,.86)))
    drift(c,s,"petals",range(1,13),n=8,seed=21,vx=-190,vy=16,size=(16,30),y=(380,780))
    return c
if __name__=="__main__":
    if sys.argv[1]=="chk":
        ts=[i/12 for i in range(0,20,2)]+[2.5,2.8,3.0,3.3,3.6,3.8,4.0,4.3,4.6,4.75]
        ims=[frame(max(.4,t) if t<.1 else t).resize((472,266)) for t in ts]
        o=Image.new("RGB",(1888,1330))
        for i,m in enumerate(ims): o.paste(m,(i%4*472,i//4*266))
        o.save(R/"out/demo.jpg")
    else: render(R/"out"/"스톱모션_예시_5초.mp4",size=(W,H),crf=17)
