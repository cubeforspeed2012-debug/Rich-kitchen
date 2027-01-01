import * as THREE from 'three';
import {SVGLoader} from 'three/examples/jsm/loaders/SVGLoader.js';
import {toCreasedNormals} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {EffectComposer} from 'three/examples/jsm/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/examples/jsm/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import {ShaderPass} from 'three/examples/jsm/postprocessing/ShaderPass.js';
import {OutputPass} from 'three/examples/jsm/postprocessing/OutputPass.js';
import LETTERS from '../letters.json';

const PRM=new URLSearchParams(location.search),LANG=PRM.get('lang')||'ru',LAYER=PRM.get('layer'); // layer: base — фон без надписей, text — только надписи
const W=1080,H=1920,Q=+(PRM.get('q')||1); // Q=2 — открытка в двойном размере
// ---------- время ----------
const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
const lerp=(a,b,k)=>a+(b-a)*k;
const seg=(t,a,b)=>cl((t-a)/(b-a));
const out3=x=>1-Math.pow(1-x,3), out5=x=>1-Math.pow(1-x,5), io=x=>x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2, in3=x=>x*x*x;
const back=x=>{const c=1.4;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
const swing=(t,t0,amp,f=.55,d=.55,ph=0)=>t<t0?amp*Math.cos(ph):amp*Math.exp(-(t-t0)*d)*Math.cos((t-t0)*f*6.283+ph);
let seed=7;const rnd=()=>{seed=(seed*16807)%2147483647;return seed/2147483647};
const px=(x,y,z=0)=>new THREE.Vector3((x-W/2)/100,(H/2-y)/100,z);

const renderer=new THREE.WebGLRenderer({antialias:false,preserveDrawingBuffer:true,powerPreference:'high-performance'});
renderer.setSize(W*Q,H*Q,false);renderer.toneMapping=THREE.NeutralToneMapping;renderer.toneMappingExposure=1.0;
document.getElementById('stage').prepend(renderer.domElement);
const scene=new THREE.Scene();
const FOV=30,D=9.6/Math.tan(FOV/2*Math.PI/180);
const cam=new THREE.PerspectiveCamera(FOV,W/H,1,120);cam.position.z=D;

// ---------- окружение для отражений ----------
{
  const e=new THREE.Scene();
  const add=(c,i,w,h,p)=>{const m=new THREE.Mesh(new THREE.PlaneGeometry(w,h),new THREE.MeshBasicMaterial({color:new THREE.Color(c).multiplyScalar(i),side:THREE.DoubleSide}));m.position.set(...p);m.lookAt(0,0,0);e.add(m)};
  const sky=new THREE.Mesh(new THREE.SphereGeometry(40,32,16),new THREE.ShaderMaterial({side:THREE.BackSide,vertexShader:'varying vec3 p;void main(){p=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
   fragmentShader:'varying vec3 p;void main(){vec3 a=vec3(.02,.05,.14),b=vec3(.16,.28,.6);vec3 c=mix(a,b,smoothstep(-.6,.9,p.y));c+=vec3(1.,.8,.52)*.62*smoothstep(.55,1.,p.z)*(.62+.38*p.y);gl_FragColor=vec4(c,1.);}'}));
  e.add(sky);
  add('#ffe3b8',9,10,5,[-9,14,14]);add('#fff4e0',7,3,14,[15,4,12]);add('#8fb4ff',4,4,18,[-18,0,4]);add('#ffd9a0',5,16,2,[0,-13,14]);add('#fff0cf',9,1.4,11,[7,0,17]);add('#fff0cf',6,1.0,10,[-10,0,15]);
  for(let i=0;i<46;i++){const a=rnd()*6.28,y=rnd()*2-1,r=Math.sqrt(1-y*y);const m=new THREE.Mesh(new THREE.SphereGeometry(.28,8,6),new THREE.MeshBasicMaterial({color:new THREE.Color(rnd()<.7?'#ffc873':'#bcd2ff').multiplyScalar(26)}));m.position.set(Math.cos(a)*r*20,y*20,Math.sin(a)*r*20);e.add(m)}
  const g=new THREE.PMREMGenerator(renderer);scene.environment=g.fromScene(e,.012).texture;
}
const key=new THREE.DirectionalLight('#ffe2b5',2.2);key.position.set(-6,12,16);scene.add(key);
const rim=new THREE.DirectionalLight('#7fa8ff',1.6);rim.position.set(10,2,-6);scene.add(rim);

// ---------- фон ----------
const bg=new THREE.Mesh(new THREE.PlaneGeometry(1,1),new THREE.ShaderMaterial({depthWrite:false,uniforms:{glow:{value:0},flash:{value:0},cy:{value:.58},warm:{value:0}},
 vertexShader:'varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 fragmentShader:`varying vec2 u;uniform float glow,flash,cy,warm;
 void main(){vec2 p=(u-vec2(.5,cy))*vec2(1.,1.78);float r=length(p);
 vec3 c=mix(vec3(.004,.011,.040),vec3(.010,.026,.082),smoothstep(0.,1.,u.y));
 c+=vec3(.022,.068,.205)*exp(-r*r*5.5)*(.55+.6*glow);
 c+=vec3(.046,.034,.030)*exp(-pow(length((u-vec2(.5,-.06))*vec2(.8,1.5)),2.)*6.)*warm;
 c+=vec3(1.,.50,.14)*flash*exp(-r*r*9.);
 gl_FragColor=vec4(c,1.);}`}));
bg.position.z=-40;{const h=2*(D+40)*Math.tan(FOV/2*Math.PI/180);bg.scale.set(h*W/H*1.15,h*1.15,1)}scene.add(bg);

// ---------- точки (боке, снег, искры, салют) ----------
function points(n,{soft=.5,tex=0}={}){
  const g=new THREE.BufferGeometry();const P=new Float32Array(n*3),C=new Float32Array(n*4),S=new Float32Array(n);
  g.setAttribute('position',new THREE.BufferAttribute(P,3));g.setAttribute('c',new THREE.BufferAttribute(C,4));g.setAttribute('s',new THREE.BufferAttribute(S,1));
  const m=new THREE.ShaderMaterial({transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,uniforms:{soft:{value:soft},k:{value:D*100*Q}},
   vertexShader:'attribute vec4 c;attribute float s;varying vec4 v;uniform float k;void main(){v=c;vec4 q=modelViewMatrix*vec4(position,1.);gl_PointSize=s*k/-q.z;gl_Position=projectionMatrix*q;}',
   fragmentShader:tex?'varying vec4 v;void main(){float r=length(gl_PointCoord-.5)*2.;float a=smoothstep(1.,.9,r)*(.55+.45*smoothstep(.55,.95,r));gl_FragColor=vec4(v.rgb*v.a*a,1.);}'
     :'varying vec4 v;uniform float soft;void main(){float r=length(gl_PointCoord-.5)*2.;float a=pow(max(0.,1.-r),soft);gl_FragColor=vec4(v.rgb*v.a*a,1.);}'});
  const o=new THREE.Points(g,m);o.frustumCulled=false;scene.add(o);
  return {o,P,C,S,n,set(i,x,y,z,s,r,gg,b,a){P[i*3]=x;P[i*3+1]=y;P[i*3+2]=z;S[i]=s;C[i*4]=r;C[i*4+1]=gg;C[i*4+2]=b;C[i*4+3]=a},up(){for(const k of['position','c','s'])g.attributes[k].needsUpdate=true}};
}
const bokeh=points(70,{tex:1}),bokehD=[...Array(70)].map((_,i)=>({x:(rnd()<.5?-1:1)*(3.2+rnd()*10.5),y:(rnd()-.5)*42,z:-24-rnd()*8,s:.7+rnd()*1.9,w:rnd()<.68,ph:rnd()*6.28,f:.3+rnd()*.6,on:rnd()}));
const snow=points(520,{soft:1.1}),snowD=[...Array(520)].map((_,i)=>{const near=i<18,mid=i<180;const z=near?10+rnd()*8:mid?-2+rnd()*12:-26+rnd()*22;return{x:rnd(),y:rnd(),z,v:.55+rnd()*.5,s:near?.32+rnd()*.3:mid?.07+rnd()*.07:.07+rnd()*.07,ph:rnd()*6.28,a:near?.07:mid?.7:.42,am:.15+rnd()*.35}});

// ---------- металл лого ----------
const gold=new THREE.MeshPhysicalMaterial({color:'#f6c56c',metalness:1,roughness:.2,envMapIntensity:1.6,clearcoat:.4,clearcoatRoughness:.15});
const goldL=new THREE.MeshPhysicalMaterial({color:'#ffedd0',metalness:.45,roughness:.34,envMapIntensity:1.35,emissive:'#ffe2b4',emissiveIntensity:.20,clearcoat:.5,clearcoatRoughness:.2});
const OC=[243.92,249.29,239.67],IC=[235.08,228.98,215.6,212.5];
const X=x=>(x-OC[0])/100,Y=y=>(OC[1]-y)/100;
const EX={depth:.13,bevelEnabled:true,bevelThickness:.022,bevelSize:.012,bevelOffset:-.006,bevelSegments:3,curveSegments:24};
const logo=new THREE.Group();const logoIn=new THREE.Group();logo.add(logoIn);scene.add(logo);
const ringU={rev:{value:0}};
{
  const s=new THREE.Shape(),N=220;const oy1=OC[1]-214,oy2=OC[1]-376;
  const a1=Math.asin(oy1/OC[2]),a2=2*Math.PI+Math.asin(oy2/OC[2]);
  const b1=Math.asin((IC[1]-214)/IC[3]),b2=2*Math.PI+Math.asin((IC[1]-376)/IC[3]);
  for(let i=0;i<=N;i++){const a=lerp(a1,a2,i/N);const x=Math.cos(a)*OC[2]/100,y=Math.sin(a)*OC[2]/100;i?s.lineTo(x,y):s.moveTo(x,y)}
  for(let i=N;i>=0;i--){const a=lerp(b1,b2,i/N);s.lineTo(X(IC[0]+Math.cos(a)*IC[2]),Y(IC[1]-Math.sin(a)*IC[3]))}
  s.closePath();
  const g=toCreasedNormals(new THREE.ExtrudeGeometry(s,{...EX,bevelSize:.01,bevelOffset:-.008}),.6);
  const m=gold.clone();m.side=THREE.DoubleSide;
  m.onBeforeCompile=sh=>{sh.uniforms.rev=ringU.rev;
    sh.vertexShader=sh.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 lp;').replace('#include <begin_vertex>','#include <begin_vertex>\nlp=position;');
    sh.fragmentShader=sh.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 lp;uniform float rev;').replace('void main() {','void main() {\nfloat an=atan(lp.y,lp.x);if(an<0.)an+=6.2831853;if(an<.05)an+=0.;if(an>rev)discard;');};
  const r=new THREE.Mesh(g,m);logoIn.add(r);
}
const A1=Math.asin((OC[1]-214)/OC[2]),A2=2*Math.PI+Math.asin((OC[1]-376)/OC[2]);
const barGeo=(x0,y0,x1,y1)=>{const s=new THREE.Shape();const a=X(x0),b=X(x1),c=Y(y1),d=Y(y0);s.moveTo(a,c);s.lineTo(b,c);s.lineTo(b,d);s.lineTo(a,d);s.closePath();return new THREE.ExtrudeGeometry(s,{...EX,curveSegments:1})};
const bars=[0,1,2].map(()=>{const m=new THREE.Mesh(new THREE.BufferGeometry(),gold);logoIn.add(m);return m});
const setBar=(m,x0,y0,x1,y1)=>{m.visible=Math.abs(x1-x0)>1.5&&Math.abs(y1-y0)>1.5;if(!m.visible)return;m.geometry.dispose();m.geometry=barGeo(x0,y0,x1,y1)};
// буквы
const letters=[];
for(const k in LETTERS){
  const p=new SVGLoader().parse(`<svg xmlns="http://www.w3.org/2000/svg"><path fill-rule="evenodd" d="${LETTERS[k]}"/></svg>`);
  const sh=p.paths.flatMap(q=>SVGLoader.createShapes(q));
  let g=new THREE.ExtrudeGeometry(sh,{depth:39,bevelEnabled:true,bevelThickness:6,bevelSize:3,bevelOffset:-2,bevelSegments:3,curveSegments:14});
  g.scale(1/300,-1/300,1/300);
  const P=g.attributes.position;for(let i=0;i<P.count;i+=3){for(let c=0;c<3;c++){const a=P.array[(i+1)*3+c];P.array[(i+1)*3+c]=P.array[(i+2)*3+c];P.array[(i+2)*3+c]=a}}
  g=toCreasedNormals(g,.6);g.translate(X(85),Y(200),0);g.computeBoundingBox();const c=g.boundingBox.getCenter(new THREE.Vector3());g.translate(-c.x,-c.y,-c.z);
  const m=new THREE.Mesh(g,goldL.clone());m.material.transparent=true;m.userData.c=c;logoIn.add(m);letters.push(m);
}
// деления часов и стрелки
const ticks=[...Array(12)].map((_,i)=>{const q=i%3===0;const m=new THREE.Mesh(new THREE.BoxGeometry(q?.085:.05,q?.30:.17,.09),gold);logoIn.add(m);return m});
const handH=new THREE.Mesh(new THREE.BoxGeometry(.13,1,.1),gold),handM=new THREE.Group();logoIn.add(handH);
const handMm=new THREE.Mesh(new THREE.BoxGeometry(.09,1,.1),goldL);handM.add(handMm);logoIn.add(handM);
const hub=new THREE.Mesh(new THREE.CylinderGeometry(.13,.13,.2,32).rotateX(Math.PI/2),gold);logoIn.add(hub);

// колпачок игрушки и нить
function makeCap(r){const g=new THREE.Group();
  const c=new THREE.Mesh(new THREE.CylinderGeometry(r*.92,r,r*1.05,40,1),gold);c.position.y=r*.45;g.add(c);
  for(let i=0;i<14;i++){const a=i/14*6.283;const b=new THREE.Mesh(new THREE.CylinderGeometry(r*.09,r*.09,r*1.02,6),gold);b.position.set(Math.cos(a)*r*.97,r*.45,Math.sin(a)*r*.97);g.add(b)}
  const l=new THREE.Mesh(new THREE.TorusGeometry(r*.42,r*.085,10,32),gold);l.position.y=r*1.32;g.add(l);
  const s=new THREE.Mesh(new THREE.CylinderGeometry(.012,.012,30,6),new THREE.MeshBasicMaterial({color:'#d9b680'}));s.position.y=r*1.7+15;g.add(s);return g}
const logoCap=makeCap(.2);logoCap.position.set(0,2.42,.065);logoIn.add(logoCap);

// ---------- шары ----------
const TL=new THREE.TextureLoader();const loads=[];
const tex=f=>{const t=TL.load(f);loads.push(new Promise(r=>{const w=()=>t.image&&t.image.complete?r():setTimeout(w,20);w()}));t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;return t};
function photoBall(f,r,dim=1){
  const g=new THREE.Group();const T=tex(f);
  const m=new THREE.MeshPhysicalMaterial({color:'#050a18',metalness:0,roughness:.06,envMapIntensity:.95,clearcoat:1,clearcoatRoughness:.03,ior:1.5});
  m.onBeforeCompile=s=>{s.uniforms.ph={value:T};s.uniforms.dim={value:dim};
    s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nuniform sampler2D ph;uniform float dim;')
    .replace('#include <emissivemap_fragment>',`#include <emissivemap_fragment>
      {vec3 vn=normalize(vNormal);vec3 vd=normalize(vViewPosition);vec3 ux=normalize(cross(vec3(0.,1.,0.),vd));vec3 uy=cross(vd,ux);vec2 q=vec2(dot(vn,ux),dot(vn,uy));float R=length(q);
       vec2 uvp=.5+q*(.40+.10*R*R*R);vec3 c=texture2D(ph,uvp).rgb;float edge=smoothstep(1.,.70,R);
       c=pow(c,vec3(1.12))*1.25;totalEmissiveRadiance+=c*edge*dim*vec3(1.05,1.,.93)+vec3(.10,.17,.38)*(1.-edge)*pow(R,3.);}`)};
  const s=new THREE.Mesh(new THREE.SphereGeometry(r,96,64),m);s.position.y=-r;g.add(s);
  const c=makeCap(r*.17);c.position.y=-r*.03;g.add(c);scene.add(g);return g;
}
function ball(col,r,rough=.18){const g=new THREE.Group();const s=new THREE.Mesh(new THREE.SphereGeometry(r,64,48),new THREE.MeshPhysicalMaterial({color:col,metalness:.9,roughness:rough,envMapIntensity:1.3,clearcoat:1,clearcoatRoughness:.05}));s.position.y=-r;g.add(s);const c=makeCap(r*.19);c.position.y=-r*.03;g.add(c);scene.add(g);return g}
const B=[
 {g:photoBall('k1.jpg',2.75),x:462,y:392,z:1.2,t0:8.3,amp:.10,ph:0},
 {g:photoBall('k2.jpg',1.75),x:800,y:900,z:2.6,t0:7.98,amp:-.13,ph:.3},
 {g:photoBall('k3.jpg',1.3),x:240,y:985,z:2.2,t0:8.12,amp:.16,ph:-.3},
 {g:ball('#2c56a6',.72),x:985,y:520,z:-2,t0:8.45,amp:.12,ph:.6},
 {g:ball('#e9b969',.46,.12),x:540,y:1030,z:.5,t0:8.6,amp:-.2,ph:0},
];
// финал: маленькие шары у веток
const F=[
 {g:photoBall('k1.jpg',.94),x:948,y:770,z:.6,t0:12.5,amp:.10},
 {g:ball('#2c56a6',.56),x:92,y:800,z:.3,t0:12.4,amp:-.12},
 {g:ball('#e9b969',.40,.12),x:742,y:420,z:-.4,t0:12.65,amp:.16},
 {g:ball('#dfe8f7',.27,.2),x:862,y:345,z:-.6,t0:12.7,amp:-.16},
];

// ---------- еловые ветки ----------
const fir=new THREE.Group();scene.add(fir);const bulbs=[];
{
  const mats=[],cols=[],wood=[];const dummy=new THREE.Object3D(),up=new THREE.Vector3(0,1,0),V=THREE.Vector3;
  const needle=(p,dir,len,snowy)=>{dummy.position.copy(p).addScaledVector(dir,len/2);dummy.quaternion.setFromUnitVectors(up,dir);dummy.scale.set(1,len,1);dummy.updateMatrix();mats.push(dummy.matrix.clone());
    const c=new THREE.Color().setHSL(.39+rnd()*.05,.48+rnd()*.18,.055+rnd()*.085);const w=cl(dir.y*.75-.05+rnd()*.35)*snowy;c.lerp(new THREE.Color('#cfe0f5'),w*.62);cols.push(c)};
  const twig=(p,dir,len,snowy)=>{const n=Math.floor(len*58);const side=new V().crossVectors(dir,new V(0,0,1)).normalize(),o=new V().crossVectors(dir,side).normalize();
    wood.push([p.clone(),p.clone().addScaledVector(dir,len),.028]);
    for(let i=0;i<n;i++){const k=i/n,a=rnd()*6.283,q=p.clone().addScaledVector(dir,k*len);const rad=side.clone().multiplyScalar(Math.cos(a)).addScaledVector(o,Math.sin(a)*.8);
      const d=dir.clone().multiplyScalar(.75+rnd()*.35).addScaledVector(rad,1).normalize();needle(q,d,(.42+rnd()*.16)*(1-.45*k*k),snowy)}};
  const branch=(pts,lenK=1,snowy=1)=>{const c=new THREE.CatmullRomCurve3(pts),L=c.getLength();const n=Math.floor(L*2.5);
    for(let i=0;i<=n;i++){const k=i/n,p=c.getPoint(k),d=c.getTangent(k);const l=(1-.72*k)*2.1*lenK+.35;
      if(i<n)wood.push([p.clone(),c.getPoint((i+1)/n),.07*(1-.6*k)]);
      const s=i%2?1:-1;const a=s*(.78+rnd()*.25);const td=new V(d.x*Math.cos(a)-d.y*Math.sin(a),d.x*Math.sin(a)+d.y*Math.cos(a)-.12,(rnd()-.5)*.7).normalize();
      twig(p,td,l*(.8+rnd()*.35),snowy);twig(p,d.clone().add(new V((rnd()-.5)*.3,(rnd()-.5)*.3,.35*(rnd()-.3))).normalize(),.55,snowy);
      if(i%2===0&&k<.97)bulbs.push({p:p.clone().addScaledVector(td,l*(.35+rnd()*.5)).add(new V(0,-.12,.45)),ph:rnd()*6.28,f:.5+rnd()*.7});
    }};
  branch([px(-160,-60,-1),px(120,95,-.4),px(330,190,0),px(520,215,.2)],1.0);
  branch([px(1250,-90,-1.2),px(960,60,-.6),px(760,150,0),px(600,150,.1)],1.0);
  branch([px(-180,150,.4),px(-40,260,.8),px(40,360,1),px(85,455,1)],.62);
  branch([px(1260,110,.4),px(1120,240,.8),px(1040,340,1),px(1000,430,1)],.62);
  branch([px(420,-120,-1.5),px(500,-20,-1.2),px(560,70,-1),px(575,130,-1)],1.2,.6);
  const im=new THREE.InstancedMesh(new THREE.CylinderGeometry(.006,.021,1,5,1),new THREE.MeshStandardMaterial({roughness:.62,envMapIntensity:1.0}),mats.length);
  mats.forEach((m,i)=>{im.setMatrixAt(i,m);im.setColorAt(i,cols[i])});im.frustumCulled=false;fir.add(im);window.needles=mats.length;
  const wm=new THREE.MeshStandardMaterial({color:'#3a2a20',roughness:.9});
  const wi=new THREE.InstancedMesh(new THREE.CylinderGeometry(1,1,1,6),wm,wood.length);wood.forEach(([a,b,r],i)=>{const d=b.clone().sub(a),l=d.length();dummy.position.copy(a).addScaledVector(d,.5);dummy.quaternion.setFromUnitVectors(up,d.normalize());dummy.scale.set(r,l,r);dummy.updateMatrix();wi.setMatrixAt(i,dummy.matrix)});wi.frustumCulled=false;fir.add(wi);
  const bm=new THREE.InstancedMesh(new THREE.SphereGeometry(.075,12,10),new THREE.MeshBasicMaterial({color:new THREE.Color('#ffcf85').multiplyScalar(3.2)}),bulbs.length);bulbs.forEach((b,i)=>{bm.setMatrixAt(i,new THREE.Matrix4().makeTranslation(b.p.x,b.p.y,b.p.z))});bm.frustumCulled=false;fir.add(bm);
}
const bulbGlow=points(80,{soft:2.6});
const fl=[px(200,250,2.5),px(860,220,2.5),px(540,160,2.5)].map(p=>{const l=new THREE.PointLight('#ffb65c',14,9,1.7);l.position.copy(p);fir.add(l);return l});

// ---------- искры, взрыв, салют ----------
const spark=points(420,{soft:1.8}),sparkD=[...Array(420)].map(()=>({k:rnd(),a:rnd()*6.283,v:.25+rnd()*1.1,l:.5+rnd()*.9,s:.05+rnd()*.09,g:rnd()}));
const NB=300,TR=7,burst=points(NB*TR,{soft:1.5}),burstD=[...Array(NB)].map(()=>{const y=rnd()*2-1,a=rnd()*6.283,r=Math.sqrt(1-y*y);return{d:[Math.cos(a)*r,y,Math.sin(a)*r*.7],v:3+rnd()*9.5,l:1.1+rnd()*1.7,s:.05+rnd()*.08,w:rnd()}});
const FW=[[4.35,190,420,1.0,0],[4.8,880,330,1.15,1],[5.5,330,250,.8,2],[6.1,800,560,.95,0],[6.7,170,640,.8,1],[7.15,620,260,1.1,2]];
const NF=84,TF=9,fw=points(FW.length*NF*TF,{soft:1.4}),fwD=FW.map(()=>[...Array(NF)].map((_,i)=>{const y=1-2*(i+.5)/NF,a=i*2.39996,r=Math.sqrt(1-y*y);return{d:[Math.cos(a)*r,y,Math.sin(a)*r],v:.86+rnd()*.24,ph:rnd()*6.28}}));
const FC=[[1,.55,.16],[.38,.6,1],[1,.78,.45]];
const head=points(3,{soft:2.4});
const shock=new THREE.Mesh(new THREE.PlaneGeometry(2,2),new THREE.ShaderMaterial({transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,uniforms:{k:{value:0},a:{value:0}},vertexShader:'varying vec2 u;void main(){u=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec2 u;uniform float k,a;void main(){float r=length(u);float w=.012+.035*k;float b=exp(-pow((r-k*.95)/w,2.));gl_FragColor=vec4(vec3(1.,.52,.18)*b*a,1.);}'}));
shock.scale.setScalar(13);shock.position.z=-1;scene.add(shock);

// ---------- пост ----------
const rt=new THREE.WebGLRenderTarget(W*Q,H*Q,{type:THREE.HalfFloatType,samples:4});
const comp=new EffectComposer(renderer,rt);comp.addPass(new RenderPass(scene,cam));
// NaN/Inf в одном пикселе размытие свечения превращает в цветной блок: заменяем такие пиксели соседями и ограничиваем яркость
comp.addPass(new ShaderPass({uniforms:{tDiffuse:{value:null}},vertexShader:'varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 fragmentShader:`varying vec2 u;uniform sampler2D tDiffuse;
 bool bad(vec3 c){return any(isnan(c))||any(isinf(c));}
 void main(){ivec2 p=ivec2(gl_FragCoord.xy),m=textureSize(tDiffuse,0)-1;vec3 c=texelFetch(tDiffuse,p,0).rgb;
 if(bad(c)){vec3 s=vec3(0.);float n=0.;for(int y=-2;y<=2;y++)for(int x=-2;x<=2;x++){vec3 q=texelFetch(tDiffuse,clamp(p+ivec2(x,y),ivec2(0),m),0).rgb;if(!bad(q)){s+=min(q,vec3(6.));n+=1.;}}c=n>0.?s/n:vec3(0.);}
 gl_FragColor=vec4(clamp(c,vec3(0.),vec3(6.)),1.);}`}));
const bloom=new UnrealBloomPass(new THREE.Vector2(W/2,H/2),.42,.7,.92);comp.addPass(bloom);bloom.setSize(W,H);comp.addPass(new OutputPass());
const fin=new ShaderPass({uniforms:{tDiffuse:{value:null},t:{value:0},fade:{value:1}},vertexShader:'varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 fragmentShader:'varying vec2 u;uniform sampler2D tDiffuse;uniform float t,fade;float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+t*3.7)*43758.5453);}void main(){vec3 c=texture2D(tDiffuse,u).rgb;vec2 q=(u-.5);c*=1.-.42*smoothstep(.30,.78,length(q*vec2(.9,1.)));c=c*fade+(h(gl_FragCoord.xy)+h(gl_FragCoord.xy+17.)-1.)*.011;gl_FragColor=vec4(c,1.);}'});
comp.addPass(fin);

// ---------- текст ----------
const $=id=>document.getElementById(id);
function split(el){const words=el.innerHTML.split(/(<br>)/);el.innerHTML='';const cs=[];words.forEach(w=>{if(w==='<br>'){el.append(document.createElement('br'));return}
  w.split(' ').forEach((x,j,A)=>{const s=document.createElement('span');s.className='w';[...x].forEach(ch=>{const c=document.createElement('span');c.className='c';c.textContent=ch;s.append(c);cs.push(c)});el.append(s);if(j<A.length-1)el.append(' ')})});return cs}
// надписи: ru берётся из index.html, остальные отсюда
const TXT={
  en:{a1:'wishes you a',a2:'Happy<br>New Year!',b1:'May your home be warm<br>and your kitchen<br>full of flavor',c1:'Here’s to a<br>great 2027!'},
  uz:{a1:'sizni tabriklaydi',a2:'Yangi yil<br>muborak!',b1:'Uyingizda iliqlik,<br>oshxonangizda<br>toʻkinlik boʻlsin',c1:'2027-yil baxt<br>keltirsin!'}};
document.documentElement.lang=LANG;for(const k in TXT[LANG]||{})$(k).innerHTML=TXT[LANG][k];
if(LAYER==='text'){document.body.style.background='transparent';renderer.domElement.style.visibility='hidden';$('year').style.display='none'}
if(LAYER==='base')document.querySelectorAll('.t').forEach(e=>e.style.display='none');
const TX={};document.querySelectorAll('[data-in]').forEach(e=>{TX[e.id]={cs:split(e),a:+e.dataset.in,b:+e.dataset.out,st:+(e.dataset.st||.03),e}});
function text(t){for(const k in TX){const {cs,a,b,st,e}=TX[k];const o=1-seg(t,b,b+.35);e.style.visibility=t>=a&&o>0?'visible':'hidden';if(t<a||o<=0)continue;e.style.opacity=o;e.style.transform=`translateY(${-in3(1-o)*30}px)`;
  cs.forEach((c,i)=>{const q=out5(seg(t,a+i*st,a+i*st+.75));c.style.opacity=seg(t,a+i*st,a+i*st+.35);c.style.transform=`translateY(${(1-q)*.55}em)`;c.style.filter=q<.97?`blur(${(1-q)*8}px)`:'none'})}
  const y=$('year'),yo=out3(seg(t,.9,1.7))*(1-seg(t,4.72,5.02));y.style.opacity=yo;y.style.transform=`translateY(${(1-out3(seg(t,.9,1.7)))*40}px) scale(${1+.10*Math.sin(Math.PI*seg(t,4,4.5))})`;
  const r=t<4?0:back(seg(t,4,4.42));$('roll').style.transform=`translateY(${-r}em)`;y.style.color=t<4?'rgba(214,226,248,.88)':'#fff3dc'}

// ---------- кадр ----------
const MIN=[[0,-60],[1.0,-60],[2.0,-24]]; // градусы минутной стрелки
function minute(t){ // разбег, затем три шага: тик, тик, тик, полночь
  if(t<1.95)return lerp(-150,-24,io(seg(t,.75,1.95)));
  const st=[[2.5,-18],[3.0,-12],[3.5,-6],[4.0,0]];let v=-24;for(const [a,x] of st){v=lerp(v,x,back(seg(t,a-.06,a+.12)))}return v}
window.renderAt=async(t,card)=>{
  if(LAYER==='text'){text(t);return}
  const ph=t; // камера еле заметно дышит
  cam.position.set(Math.sin(t*.35)*.55,Math.sin(t*.27+1)*.4,D-lerp(0,1.2,io(seg(t,0,4)))+1.2*io(seg(t,4,4.8)));cam.lookAt(0,0,0);
  scene.environmentRotation.set(Math.sin(t*.4)*.12,t<10?-.42+.06*t+.42*io(seg(t,5.6,7.2)):.12+.26*Math.sin((t-13.2)*.8),0);
  const mid=seg(t,4,4.08)*(1-out3(seg(t,4.08,5.2)));
  bg.material.uniforms.glow.value=seg(t,4,4.6)+.25*out3(seg(t,0,1.5));bg.material.uniforms.flash.value=mid*.85;
  bg.material.uniforms.warm.value=.25+.75*out3(seg(t,8,9.5));
  // кольцо
  ringU.rev.value=lerp(0,A2+.05,io(seg(t,.15,1.75)));
  const s0=.0,toLogo=io(seg(t,4.25,5.1)),up=in3(seg(t,7.85,8.55)),dn=out5(seg(t,11.92,13.05)),D2=t>=10;
  let sx,x,y,rot;
  if(!D2){sx=lerp(1.56,1.22,toLogo);x=lerp(540,540-(370.5-243.9)*1.22,toLogo);y=lerp(800,770,toLogo)-up*1500;rot=0}
  else{sx=1.02;x=540-(370.5-243.9)*1.02;y=lerp(-700,592,dn);rot=swing(t,12.35,.075,.42,.55)}
  logo.visible=t<8.7||t>11.8;
  logo.position.copy(px(x,y,.4));logo.scale.setScalar(sx);
  // качание вокруг точки подвеса
  const hang=D2?1:0;const sw=t<8.7?swing(t,7.45,.0):rot;logoIn.position.set(Math.sin(sw)*6*hang,(1-Math.cos(sw))*6*hang,0);logoIn.rotation.set(0,Math.sin(t*.9)*.10+(1-out3(seg(t,4.2,5.8)))*(t>4.2?.5*Math.sin(Math.PI*seg(t,4.2,5.8)):0),sw);
  // стрелки
  const C=[IC[0],IC[1]];const mo=io(seg(t,4.3,4.95));const handOn=out3(seg(t,.7,1.3));
  const am=-minute(t)*Math.PI/180,ah=am/12*1.0;
  hub.visible=t<4.6;hub.position.set(X(C[0]),Y(C[1]),.12);hub.scale.setScalar(handOn*(1-seg(t,4.25,4.55))+.001);
  handM.visible=t<4.3;handM.position.set(X(C[0]),Y(C[1]),.14);handM.rotation.z=am;handMm.scale.set(1,1.92*handOn+.001,1);handMm.position.y=.96*handOn-.22*handOn;
  handH.visible=t<4.6;{const L=1.15*handOn*(1-seg(t,4.3,4.6))+.001;handH.scale.y=L;handH.rotation.z=ah;handH.position.set(X(C[0])-Math.sin(ah)*L/2,Y(C[1])+Math.cos(ah)*L/2,.09)}
  // вертикаль «ступеньки» = бывшая минутная стрелка
  if(t>=4.3){const w=lerp(4.5,6,mo),cx=lerp(C[0],341,mo);setBar(bars[0],cx-w,lerp(C[1]-170,229,mo),cx+w,lerp(C[1]+22,357,mo));
    const h=io(seg(t,4.8,5.4));setBar(bars[1],lerp(341,97,h),345,347,357);setBar(bars[2],335,229,lerp(341,710,h),241)}else bars.forEach(b=>b.visible=false);
  letters.forEach((m,i)=>{const k=seg(t,5.0+i*.055,5.0+i*.055+.6),q=back(k);m.visible=k>0;m.material.opacity=seg(k,0,.35);const c=m.userData.c;m.position.set(c.x,c.y-(1-q)*.35,c.z+(1-out3(k))*1.6);m.rotation.x=(1-out3(k))*1.1});
  ticks.forEach((m,i)=>{const a=i/12*6.283,k=back(seg(t,.55+i*.07,.95+i*.07)),o=out3(seg(t,4,4.7));const r=(1.80+(i%3?.06:0))*(1+o*1.5);m.visible=t>.55+i*.07&&o<1;m.position.set(X(C[0])+Math.sin(a)*r,Y(C[1])+Math.cos(a)*r,.07);m.rotation.z=-a;m.scale.setScalar(Math.max(.001,k*(1-o)))});
  logoCap.visible=t>7.0;logoCap.position.y=2.42+(t<8.7?(1-out5(seg(t,7.0,7.6)))*14:0);
  // ведущая искра у кольца
  logo.updateMatrixWorld(true);
  {const a=Math.min(ringU.rev.value,A2),on=t<2?seg(t,.1,.3)*(1-seg(t,1.7,1.95)):0;const wp=new THREE.Vector3(Math.cos(a)*2.33,Math.sin(a)*2.33,.2).applyMatrix4(logoIn.matrixWorld);
   head.set(0,wp.x,wp.y,wp.z,2.4,1,.74,.38,.9*on);head.set(1,wp.x,wp.y,wp.z,.6,1,.95,.85,2.2*on);
   const g=seg(t,4,4.05)*(1-out3(seg(t,4.05,4.7)));const c0=new THREE.Vector3(X(C[0]),Y(C[1]),.3).applyMatrix4(logoIn.matrixWorld);head.set(2,c0.x,c0.y,c0.z,15,1,.60,.22,.75*g);head.up();
   for(let i=0;i<spark.n;i++){const d=sparkD[i],born=.15+1.6*d.k,age=t-born;if(age<0||age>d.l){spark.set(i,0,0,-90,0,0,0,0,0);continue}
     const an=lerp(0,A2+.05,io(seg(born,.15,1.75)));const p=new THREE.Vector3(Math.cos(an)*2.33+Math.cos(d.a)*d.v*age*.6,Math.sin(an)*2.33+Math.sin(d.a)*d.v*age*.6-.55*age*age,.2).applyMatrix4(logoIn.matrixWorld);const f=1-age/d.l;spark.set(i,p.x,p.y,p.z,d.s*(1+f),1,.58+.2*d.g,.18+.3*d.g,f*1.5*(.6+.4*Math.sin(t*30+d.a*9)))}spark.up();
   shock.position.set(c0.x,c0.y,-1);const sk=seg(t,4,5.1);shock.visible=sk>0&&sk<1;shock.material.uniforms.k.value=out3(sk);shock.material.uniforms.a.value=Math.pow(1-sk,2.5)*.42;
   for(let i=0;i<NB;i++){const d=burstD[i];for(let j=0;j<TR;j++){const a=t-4-j*.022,I=i*TR+j;if(a<0||a>d.l){burst.set(I,0,0,-90,0,0,0,0,0);continue}
     const e=(1-Math.exp(-a*2.6))/2.6*d.v,f=Math.pow(1-a/d.l,1.3);const tw=a>.5?.55+.45*Math.sin(t*26+i*3.1):1;burst.set(I,c0.x+d.d[0]*e,c0.y+d.d[1]*e-.9*a*a,c0.z+d.d[2]*e,d.s*(1-j*.09)*(.7+.6*f),1,.56+.26*d.w,.15+.42*d.w,f*tw*(1-j/TR)*1.5)}}burst.up();}
  FW.forEach(([t0,fx,fy,R,ci],b)=>{const c=px(fx,fy,-14);c.multiplyScalar(1);c.x*=1.38;c.y*=1.38;const col=FC[ci];for(let i=0;i<NF;i++){const d=fwD[b][i];for(let j=0;j<TF;j++){const a=t-t0-j*.03,I=(b*NF+i)*TF+j;if(a<0||a>2.1||t>8.6){fw.set(I,0,0,-90,0,0,0,0,0);continue}
     const e=(1-Math.exp(-a*3.2))*3.5*R*d.v,f=Math.pow(1-a/2.1,1.5),tw=a>.8?.5+.5*Math.sin(t*24+d.ph*5):1,w=.7*Math.exp(-a*5);fw.set(I,c.x+d.d[0]*e,c.y+d.d[1]*e-.75*a*a,-14+d.d[2]*e,(j?.085:.15)*(1-j*.05),lerp(col[0],1,w),lerp(col[1],.95,w),lerp(col[2],.85,w),f*tw*(1-j/TF)*.95)}}});fw.up();
  // шары с кухнями
  const g2=in3(seg(t,11.4,11.95));
  B.forEach((b,i)=>{const k=out5(seg(t,b.t0,b.t0+1.15));b.g.visible=t>b.t0&&t<12.2;const L=12;const a=swing(t,b.t0+.35,b.amp,.36+i*.03,.42,b.ph)*.55;const yy=lerp(-900,b.y,k)-g2*1500;const p=px(b.x,yy,b.z);b.g.position.set(p.x+Math.sin(a)*L,p.y+(1-Math.cos(a))*L,p.z);b.g.rotation.z=a});
  F.forEach((b,i)=>{const k=out5(seg(t,b.t0,b.t0+1.2));b.g.visible=t>b.t0;const L=8;const a=swing(t,b.t0+.35,b.amp,.4+i*.05,.4)*.5;const p=px(b.x,lerp(-500,b.y,k)-0,b.z);b.g.position.set(p.x+Math.sin(a)*L,p.y+(1-Math.cos(a))*L,p.z);b.g.rotation.z=a});
  // ветки
  const fk=out5(seg(t,8.0,9.5));fir.visible=t>8;fir.position.y=lerp(9,D2?0:0,fk)+Math.sin(t*.8)*.04;fir.rotation.z=Math.sin(t*.7)*.006;fir.position.z=-.6;
  fl.forEach((l,i)=>l.intensity=fk*(13+3*Math.sin(t*2+i*2)));
  bulbs.forEach((b,i)=>{if(i>=80)return;const a=fir.visible?.5+.5*Math.pow(.5+.5*Math.sin(t*b.f*3+b.ph),1):0;bulbGlow.set(i,b.p.x,b.p.y+fir.position.y,b.p.z+fir.position.z+.1,1.5,1,.62,.24,a*.5)});for(let i=bulbs.length;i<80;i++)bulbGlow.set(i,0,0,-90,0,0,0,0,0);bulbGlow.up();
  bokehD.forEach((d,i)=>{const on=seg(t,4+d.on*.9,4.5+d.on*.9),pre=.10*seg(t,.2,1.5);const a=(pre+on*.9)*(.45+.55*(.5+.5*Math.sin(t*d.f*2+d.ph)))*.15;bokeh.set(i,d.x+Math.sin(t*.12+d.ph)*.3,d.y,d.z,d.s,d.w?1:.30,d.w?.50:.52,d.w?.13:1,a)});bokeh.up();
  snowD.forEach((d,i)=>{const hh=2*(D-d.z)*.268*1.12,ww=hh*W/H*1.2;let yy=((d.y-(t*d.v*1.5)/hh)%1+1)%1;snow.set(i,(d.x-.5)*ww+Math.sin(t*.9+d.ph)*d.am,(yy-.5)*hh,d.z,d.s,.86,.93,1,d.a*seg(t,0,.5))});snow.up();
  fin.uniforms.t.value=t%1;fin.uniforms.fade.value=out3(seg(t,0,.35));
  if(card)card(t);else text(t);comp.render();renderer.getContext().finish();
};
// ---------- открытка ----------
function yearBall(col,r){
  const c=document.createElement('canvas');c.width=c.height=1024;const x=c.getContext('2d');x.font='700 330px Madefor';x.textAlign='center';x.textBaseline='middle';x.fillStyle='#fff';x.letterSpacing='-10px';x.fillText('2027',512,530);
  x.lineWidth=9;x.strokeStyle='#fff';for(const y of[300,744]){x.beginPath();x.moveTo(0,y);x.lineTo(1024,y);x.stroke()}
  const T=new THREE.CanvasTexture(c);T.anisotropy=8;const g=ball(col,r,.2),m=g.children[0].material;
  m.onBeforeCompile=s=>{s.uniforms.yr={value:T};s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nuniform sampler2D yr;float ym;').replace('#include <color_fragment>',`#include <color_fragment>
    {vec3 vn=normalize(vNormal),vd=normalize(vViewPosition),ux=normalize(cross(vec3(0.,1.,0.),vd)),uy=cross(vd,ux);vec2 q=vec2(dot(vn,ux),dot(vn,uy));vec2 a=asin(clamp(q,-1.,1.))/1.5708;ym=texture2D(yr,.5+a*.72).a;diffuseColor.rgb=mix(diffuseColor.rgb,vec3(1.,.72,.30),ym);}`)
    .replace('#include <emissivemap_fragment>','#include <emissivemap_fragment>\ntotalEmissiveRadiance+=vec3(1.,.66,.26)*.42*ym;')};
  return g}
let CB;
const CARDS={post:{logo:[1.03,462],balls:[[118,806,.94],[952,778,1.0],[782,292,.34],[862,226,.24]]},
             story:{logo:[1.03,650],balls:[[124,1010,.98],[950,975,1.04],[782,470,.36],[866,380,.26]]}};
window.renderCard=async kind=>{const K=CARDS[kind];
  document.getElementById('stage').className='card '+kind;document.querySelectorAll('.t').forEach(e=>e.style.visibility='hidden');$('year').style.display='none';
  CB??=[yearBall('#1f4696',1),photoBall('k1.jpg',1),ball('#e9b969',1,.12),ball('#dfe8f7',1,.2)];
  letters.forEach(m=>{m.material.color.set('#fff8ec');m.material.emissive.set('#fff0da');m.material.emissiveIntensity=.17});
  await Promise.all(loads);
  await renderAt(15.05,()=>{F.concat(B).forEach(b=>b.g.visible=false);const [k,y]=K.logo;logo.position.copy(px(540-(370.5-243.9)*k,y,.4));logo.scale.setScalar(k);logoIn.rotation.set(0,.05,0);logoIn.position.set(0,0,0);
    K.balls.forEach(([x,y,r],i)=>{CB[i].position.copy(px(x,y-r*100,[.8,1.1,-.4,-.6][i]));CB[i].scale.setScalar(r)})});
};
window.ready=Promise.all([document.fonts.ready,...loads]).then(async()=>{await document.fonts.load('500 40px Madefor','Новый');await renderAt(9);await renderAt(14);return true});
