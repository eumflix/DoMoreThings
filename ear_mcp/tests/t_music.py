"""답을 아는 음악으로 시험: 빠르기·박, 조성, 격한 순간, 음 나누기, 연주 비교."""
import sys,pathlib,tempfile,numpy as np,soundfile as sf,librosa
from concurrent.futures import ThreadPoolExecutor
R=pathlib.Path(__file__).parents[1]; sys.path.insert(0,str(R))
from ear import music as M
sr=22050; D=pathlib.Path(tempfile.mkdtemp()); rng=np.random.default_rng(0)
def n(m,d,a=1.,dec=2.5):
    t=np.arange(int(d*sr))/sr; f=librosa.midi_to_hz(m); return a*sum(h*np.sin(2*np.pi*f*(i+1)*t) for i,h in enumerate((1,.5,.3,.15)))*np.exp(-dec*t)*np.minimum(1,np.minimum(t/.005,(d-t)/.01))
MEL=[64,64,65,67,67,65,64,62,60,60,62,64,64,62,62,64]*3; CH=[(48,55),(43,50),(48,52),(43,47)]
def piece(spb,vol=lambda b:1.,k=0):
    st=np.r_[0,np.cumsum([spb(b) for b in range(len(MEL))])]; y=np.zeros(int((st[-1]+.5)*sr))
    for b,m in enumerate(MEL):
        for q in (m+k,)+tuple(c+k for c in CH[b//4%4]):
            z=n(q,spb(b),.2*vol(b)); i=int(st[b]*sr); y[i:i+len(z)]+=z
    return y+rng.normal(0,.0005,len(y)),st
def w(nm,y): p=D/f"{nm}.wav"; sf.write(p,y.astype("f4"),sr); return p
R_=[]
def ck(nm,ok,msg): R_.append(ok); print("통과" if ok else "실패",nm,"|",msg)
for bpm,k,kn in((100,0,"C 장조"),(132,2,"D 장조"),(76,5,"F 장조")):
    y,st=piece(lambda b:60/bpm,k=k); p=w(f"b{bpm}",y); o=M.overview(p); _,B,_,c=M.beats(M.load(p,sr))
    e=[min(abs(st[:-1]-t)) for t in B]; ck(f"빠르기 {bpm}",abs(o["bpm"]-bpm)<bpm*.04,f"{o['bpm']:.1f} ({c}), 박 오차 중앙 {np.median(e):.3f}s"); ck(f"조성 {kn}",o["key"]==kn,f"{o['key']} / 2순위 {o['key2']} ({o['key_conf']})")
y,st=piece(lambda b:.6,vol=lambda b:.15 if b<16 else 1. if b<32 else .3); mm=M.moments(w("m",y)); print("   ",mm)
ck("커지는 순간 9.6s",any(abs(t-9.6)<.5 and "커짐" in k for t,k,_ in mm),""); ck("잦아드는 순간 19.2s",any(abs(t-19.2)<.6 and "잦아" in k for t,k,_ in mm),"")
def prog(ch,mel,k):
    y=np.zeros(int((len(mel)*.5+.5)*sr))
    for b,m in enumerate(mel):
        for q in (m+k,)+tuple(c+k for c in ch[b//4%len(ch)]):
            z=n(q,.5,.2,1.5); i=int(b*.5*sr); y[i:i+len(z)]+=z
    return y+rng.normal(0,.0005,len(y))
T=[("장조 I-IV-V-I",[(48,52,55),(41,57,60),(43,55,59),(48,52,55)],[67,64,60,64,65,69,72,69,67,71,74,71,72,67,64,60]*2,"장조"),
   ("단조 i-iv-V-i",[(45,52,60),(50,57,65),(40,56,59),(45,52,60)],[69,72,76,72,74,77,74,69,71,68,64,68,69,76,72,69]*2,"단조")]
for nm,ch,mel,q in T:
    g=0
    for k in range(-5,7,2):
        root=((0 if q=="장조" else 9)+k)%12; got=M.key(prog(ch,mel,k)); g+=got[0]==f"{M.EN[root]} {q}"
    ck(nm,g==6,f"6개 조 중 {g}개 맞음, 마지막 {got}")
S=[60,62,64,64,67,72,69,65]; y=np.concatenate([np.r_[n(m,.5,.3,.5),np.zeros(int(.06*sr))] for m in S]); r=M.pitch(w("p",y)); ck("음 나누기(같은 음 반복 포함)",[z["midi"] for z in r["notes"]]==S,str([z["name"] for z in r["notes"]]))
a,_=piece(lambda b:.6); b,_=piece(lambda b:.6 if b<24 else .42); c=M.compare(w("A",a),w("B",b)); f=np.median(c["ratio"][(c["t"]>3)&(c["t"]<11)]); g=np.median(c["ratio"][(c["t"]>18)&(c["t"]<26)])
ck("연주 비교(뒤 절반 1.43배 빠름)",abs(f-1)<.07 and abs(g-1.43)<.12,f"앞 {f:.2f}배, 뒤 {g:.2f}배, 거리 {c['cost']:.3f}")
z,_=piece(lambda b:.6,k=6); rr=rng.permutation(len(z)//sr); z=np.concatenate([z[i*sr:(i+1)*sr] for i in rr]); print("    다른 음악 거리",round(M.compare(D/"A.wav",w("Z",z))["cost"],3))
print(sum(R_),"/",len(R_))
