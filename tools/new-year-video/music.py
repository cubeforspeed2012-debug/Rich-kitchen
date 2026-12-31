import mido,subprocess,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt,fftconvolve
SR=48000;DUR=17.5;TPB=480
N={'C':0,'D':2,'E':4,'F':5,'F#':6,'G':7,'A':9,'B':11}
n=lambda s:N[s[:-1]]+12*(int(s[-1])+1)
ev={}  # канал -> события
def note(ch,t,d,p,v): ev.setdefault(ch,[]).append((t,d,n(p) if isinstance(p,str) else p,v))
CEL,MBX,STR,HRP,PIZ,TUB,CHO,GLK,HRN=0,1,2,3,4,5,6,7,8
prog={CEL:8,MBX:10,STR:49,HRP:46,PIZ:45,TUB:14,CHO:52,GLK:9,HRN:60}
b=.5
# вступление
for p in('D3','A3','D4','G4'): note(STR,0.0,2.0,p,42)
for p in('D3','A3','C4','F#4'): note(STR,2.0,1.95,p,56)
for i,p in enumerate(['D5','G5','A5','B5','D6','G5','A5','D6']): note(CEL,.2+i*.2,.9,p,40+i*4)
for i,p in enumerate(['D3','F#3','A3','C4','D4','F#4','A4','C5','D5','F#5','A5','C6','D6','F#6']): note(HRP,3.3+i*.05,1.0,p,50+i*4)
# мелодия
M=[('B4',1),('D5',1),('G5',1.5),('A5',.5),  ('B5',1),('A5',1),('D5',2),
   ('E5',1),('G5',1),('B5',1.5),('A5',.5),  ('G5',1),('F#5',.5),('E5',.5),('D5',2),
   ('E5',1),('G5',1),('C6',1.5),('B5',.5),  ('A5',1),('B5',.5),('A5',.5),('F#5',1),('A5',1), ('G5',3)]
t=4.0
for p,d in M:
    note(CEL,t,d*b+.5,p,96);note(MBX,t,d*b+.4,n(p)+12,66);note(GLK,t,d*b,n(p)+12 if n(p)<82 else n(p),38);
    if t>=8: note(HRN,t,d*b*.97,n(p)-12,38)
    t+=d*b
H=[(4,'G2',['G3','B3','D4','G4']),(6,'D2',['F#3','A3','D4','F#4']),(8,'E2',['G3','B3','E4','G4']),(10,'C2',['G3','C4','E4','G4']),(12,'C2',['E3','G3','C4','E4']),(14,'D2',['F#3','A3','C4','F#4']),(16,'G2',['G3','B3','D4','G4'])]
for t0,bass,ch in H:
    last=t0==16;d=2.4 if last else 1.98
    for p in ch: note(STR,t0,d,p,58 if t0<8 else 66); 
    for p in ch[1:]: note(CHO,t0,d,p,46 if t0>=8 else 34)
    note(STR,t0,d,n(bass)+12,62);note(PIZ,t0,.5,n(bass)+12,92)
    if not last:
        note(PIZ,t0+1,.5,n(bass)+12,74);A=[n(x) for x in ch];seq=[A[0],A[1],A[2],A[3],A[2]+12,A[3],A[2],A[1]]
        for i,p in enumerate(seq): note(HRP,t0+i*.25,.6,p,54+(i%2==0)*8)
    else:
        for i,p in enumerate(['G3','B3','D4','G4','B4','D5','G5','B5','D6','G6']): note(HRP,16+i*.07,1.4,p,70)
        for i,p in enumerate(['D6','G6','B6','D7']): note(GLK,16.5+i*.16,1.2,p,44-i*5)
for p,v in(('G4',112),('D4',88),('G3',84)): note(TUB,4.0,3.2,p,v)
note(TUB,8.0,2,'E4',58);note(TUB,12.0,2,'G4',66);note(TUB,16.0,2,'G4',88);note(TUB,16.0,2,'D4',60)
def midi(chs,fn,drums=None):
    mf=mido.MidiFile(ticks_per_beat=TPB)
    E=[]
    for ch in chs:
        E.append((0,mido.Message('program_change',channel=ch,program=prog[ch])))
        for t,d,p,v in ev[ch]: E+= [(t,mido.Message('note_on',channel=ch,note=p,velocity=min(127,v))),(t+d,mido.Message('note_off',channel=ch,note=p))]
    for t,p,v in drums or []: E+=[(t,mido.Message('note_on',channel=9,note=p,velocity=v)),(t+.2,mido.Message('note_off',channel=9,note=p))]
    E.sort(key=lambda e:(e[0],e[1].type!='program_change',e[1].type!='note_off'));tr=mido.MidiTrack();mf.tracks.append(tr);tr.append(mido.MetaMessage('set_tempo',tempo=500000));last=0
    for t,m in E: k=round(t/b*TPB);m.time=k-last;last=k;tr.append(m)
    mf.save(fn)
def synth(fn,out,gain): 
    subprocess.run(['fluidsynth','-ni','-r',str(SR),'-g',str(gain),'-F',out,'/usr/share/sounds/sf2/FluidR3_GM.sf2',fn],check=True,capture_output=True)
    x=wavfile.read(out)[1].astype(float)/32768;L=int((DUR+1)*SR);x=x[:L];return np.vstack([x,np.zeros((L-len(x),2))])
drums=[(4+i*.25,83,[74,40,58,40][i%4]) for i in range(48)]+[(4,57,46),(16,81,60),(12,81,45),(16,83,80)]
midi([c for c in ev],'m.mid');midi([],'d.mid',drums)
mus=synth('m.mid','m.wav',.55);dr=synth('d.mid','d.wav',.5)
rng=np.random.default_rng(3);L=len(mus);T=np.arange(L)/SR
bp=lambda x,lo,hi:sosfilt(butter(2,[lo,hi],'band',fs=SR,output='sos'),x)
fx=np.zeros((L,2))
def put(t,x,g,pan=0):
    i=int(t*SR);x=x[:L-i];fx[i:i+len(x),0]+=x*g*np.cos((pan+1)*np.pi/4)*1.41;fx[i:i+len(x),1]+=x*g*np.sin((pan+1)*np.pi/4)*1.41
def tick(f):
    t=np.arange(int(.09*SR))/SR;return (np.sin(2*np.pi*f*t)*np.exp(-t*90)+.6*np.sin(2*np.pi*f*2.7*t)*np.exp(-t*160)+.5*bp(rng.normal(size=len(t)),2500,9000)*np.exp(-t*260))
for i,t in enumerate([1.0,1.5,2.0,2.5,3.0,3.5]): put(t,tick([1500,1150][i%2]),[.05,.06,.10,.16,.2,.25][i],[-.15,.15][i%2])
# воздух к полуночи и при смене сцен
def whoosh(d,lo,hi,pk):
    m=int(d*SR);k=np.arange(m)/m;e=np.where(k<pk,(k/pk)**2.2,np.exp(-(k-pk)*7));return bp(rng.normal(size=m),lo,hi)*e
put(2.9,whoosh(2.0,300,5000,.55),.13);put(7.7,whoosh(1.3,400,3500,.5),.06);put(11.5,whoosh(1.4,400,3500,.5),.06)
# мягкие залпы салюта
def boom(sz):
    m=int(1.9*SR);t=np.arange(m)/SR;low=np.sin(2*np.pi*(62*t-9*t*t))*np.exp(-t*5.5);nz=bp(rng.normal(size=m),70,700)*np.exp(-t*6);
    cr=np.zeros(m);idx=(rng.uniform(.25,1.5,int(70*sz))*SR).astype(int)
    for i in idx: w=int(.006*SR);cr[i:i+w]+=rng.normal(size=w)*np.exp(-np.arange(w)/w*4)*rng.uniform(.2,1)*np.exp(-i/SR*1.4)
    return low*.9+nz*.8+bp(cr,1800,9000)*.8
put(4.0,boom(1.3),.42)
for t,x,s in [(4.35,-.6,1),(4.8,.6,1.1),(5.5,-.3,.8),(6.1,.5,.9),(6.7,-.6,.8),(7.15,.1,1)]: put(t+.05,boom(s),.13,x)
# зал
m=int(2.4*SR);ir=np.stack([rng.normal(size=m)*np.exp(-np.arange(m)/SR*3.0) for _ in range(2)],1);ir=np.stack([bp(ir[:,c],250,7000) for c in(0,1)],1);ir/=np.sqrt((ir**2).sum(0))
q=slice(int(5*SR),int(15*SR));db=lambda a:round(20*np.log10(np.sqrt((a[q]**2).mean())),1);print('музыка',db(mus),'бубенцы',db(dr*.55),'эффекты',db(fx));dry=mus*1.0+dr*2.0+fx
wet=np.stack([fftconvolve(mus[:,c]*.9+dr[:,c]*.9+fx[:,c]*.5,ir[:,c])[:L] for c in(0,1)],1)
x=dry+wet*.30
auto=np.interp(T,[0,1,3.9,4.0,16,DUR+1],[.8,.8,1.05,1,1,1]);x*=auto[:,None]
x=x[:int(DUR*SR)];f=np.interp(np.arange(len(x))/SR,[0,.05,DUR-1.1,DUR-.02],[0,1,1,0]);x*=f[:,None]
x=np.tanh(x/np.abs(x).max()*1.35)/np.tanh(1.35)*.89
wavfile.write('raw.wav',SR,(x*32767).astype('int16'))
