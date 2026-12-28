import * as T from 'three';

function paint(w,h,draw) {
  const canvas = document.createElement('canvas');
  canvas.width=w; canvas.height=h;
  draw(canvas.getContext('2d'),w,h);
  const texture=new T.CanvasTexture(canvas);
  texture.colorSpace=T.SRGBColorSpace;
  texture.anisotropy=4;
  return texture;
}
const tau=Math.PI*2;
function fade(g,x,y,r,c) {
  const a=g.createRadialGradient(x,y,0,x,y,r);
  a.addColorStop(0,c);a.addColorStop(1,'transparent');
  g.fillStyle=a;g.fillRect(x-r,y-r,r*2,r*2);
}
const basic=(map,extra={})=>new T.MeshBasicMaterial({map,toneMapped:false,...extra});
function backdrop(){
  return paint(4096,1024,(g,w,h)=>{
    const grad=g.createLinearGradient(0,0,0,h);
    for(const [stop,c] of [[0,'#0b1019'],[.32,'#14212f'],[.73,'#465e70'],[.9,'#7b93a2'],[1,'#3d5365']])grad.addColorStop(stop,c);
    g.fillStyle=grad;g.fillRect(0,0,w,h);
    for(let k=-1;k<=8;k++){
      const x=k*512;
      g.fillStyle='#0d1a2480';g.fillRect(x-35,0,70,h);
      g.fillStyle='#0a15205e';g.fillRect(x-21,0,42,h);
      for(let y=60;y<h;y+=100) {
        g.fillStyle='#0c162039';g.fillRect(x+34,y,444,6);
        g.fillStyle='#aecada18';g.fillRect(x+34,y+6,444,2);
      }
      g.strokeStyle='#0e1e2999';g.lineWidth=11;g.beginPath();
      g.moveTo(x+30,900);g.lineTo(x+30,590);g.lineTo(x+128,440);
      g.lineTo(x+384,440);g.lineTo(x+482,590);g.lineTo(x+482,900);g.stroke();
      for(let j=0;j<6;j++){
        const sx=x+79+j*61;
        g.fillStyle='#8daeba25';g.fillRect(sx,576,55,254);
        g.fillStyle='#cfefff5c';g.fillRect(sx,591,55,20);
        g.fillStyle='#b8daf037';g.fillRect(sx,621,55,20);
      }
      g.shadowBlur=35;g.shadowColor='#cce8ff';g.fillStyle='#abe2ff';
      g.fillRect(x+134,464,244,5);
      g.fillRect(x-6,624,5,175);g.fillRect(x+5,624,4,175);
      g.shadowBlur=0;
      fade(g,x+256,485,300,'#b8dfff44');
      fade(g,x+256,830,365,'#cbe9ff40');
      g.fillStyle='#192c3b78';g.fillRect(x,881,512,157);
      for(let j=0;j<10;j++){
        g.fillStyle='#c3d5df50';g.fillRect(x+55*j,895,2,30);
      }
      g.fillRect(x,895,512,2);
      g.fillStyle='#ffa567';g.fillRect(x-8,856,16,6);
      fade(g,x,858,46,'#ff9c5080');
    }
    g.fillStyle='#0b152145';g.fillRect(0,0,w,h);
    g.filter='blur(5px)'; g.drawImage(g.canvas,0,0);g.filter='none';
  });
}
function deck(){
  return paint(3072,3072,(g,w,h)=>{
    g.translate(w/2,h/2);
    const grad=g.createRadialGradient(0,0,0,0,0,w/2);
    for(const [p,c] of [[0,'#425767'],[.145,'#304250'],[.18,'#22313e'],[.245,'#273844'],[.38,'#3c515e'],[.62,'#627785'],[1,'#627785']])grad.addColorStop(p,c);
    g.fillStyle=grad;g.fillRect(-w/2,-h/2,w,h);
    for(let i=-1400;i<=1400;i+=105){
      g.fillStyle='#0b1a273f';g.fillRect(-1500,i,3000,1.3);g.fillRect(i,-1500,1.3,3000);
      g.fillStyle='#bddeec20';g.fillRect(-1500,i+2,3000,.8);g.fillRect(i+2,-1500,.8,3000);
    }
    function ring(r,width,color,from=0,to=tau){
      g.beginPath();g.arc(0,0,r,from,to);g.lineWidth=width;g.strokeStyle=color;g.stroke();
    }
    for(const r of [150,207,236,276,294,352,356,411,603])ring(r,2,'#07121eac');
    ring(267,20,'#0d202e85');ring(277,1,'#d4e6ed82');ring(282,3,'#14212a');
    ring(238,1,'#b1cfe0a0');
    for(let i=0;i<180;i++){
      g.rotate(tau/180);
      g.fillStyle=i%5===0?'#c7dae085':'#91aeb85e';g.fillRect(0,260,1.2,i%5===0?12:5);
      if(i%15===0){
        g.fillStyle='#152536';g.fillRect(0,296,1.6,57);
        ring(285,5,'#07121c',.025,.50);
        ring(285,2,'#d0f4ff',.05,.47);
        g.shadowBlur=11;g.shadowColor='#80dcff';ring(285,2,'#98dcff',.05,.47);
        g.shadowBlur=0;
        g.fillStyle='#ffa257';for(let j=0;j<3;j++)g.fillRect(j*4-6,278,2.7,14);
        g.fillStyle='#7490a4';g.fillRect(-1,354,2,41);
        ring(352,2,'#ff974f',.02,.099);
      }
    }
    for(let i=0;i<8;i++){
      g.rotate(tau/8);g.fillStyle='#9ed9ff0d';g.fillRect(-10,380,20,620);
      g.fillStyle='#a1c2cf82';g.fillRect(-2,408,3,60);
      g.fillStyle='#8cb1c580';g.font='bold 12px monospace';g.textAlign='center';g.fillText(String(i*45).padStart(3,'0'),0,317);
    }
    // Subtle grain stops broad gradients banding on the deck.
    const pixels=g.getImageData(0,0,w,h);let seed=8912;
    for(let i=0;i<pixels.data.length;i+=4){
      seed=(1664525*seed+1013904223)>>>0;
      const n=(seed>>>28)-7;
      for(let j=0;j<3;j++)pixels.data[i+j]+=n;
    }
    g.putImageData(pixels,0,0);
  });
}
export function hangar(scene,renderer){
  const group=new T.Group();
  const wall=new T.Mesh(new T.CylinderGeometry(24,24,19,100,1,true),basic(backdrop(),{side:T.BackSide}));
  wall.rotation.y=Math.PI/8;wall.scale.y=.57;wall.position.y=3.16;group.add(wall);
  const floor=new T.Mesh(new T.PlaneGeometry(62,62),basic(deck()));
  floor.rotation.x=-Math.PI/2;group.add(floor);
  const sky=new T.Mesh(new T.SphereGeometry(48,24,12),new T.MeshBasicMaterial({color:0x182331,side:T.BackSide}));group.add(sky);
  scene.add(group);
  const env=paint(1024,512,(g,w,h)=>{
    g.fillStyle='#152132';g.fillRect(0,0,w,h);
    g.fillStyle='#b9d4e2';g.fillRect(0,55,1024,82);
    g.fillStyle='#7b96ad';g.fillRect(0,215,w,49);
    g.fillStyle='#354655';g.fillRect(0,265,w,260);
    g.fillStyle='#fff';for(let i=0;i<10;i++)g.fillRect(102*i,168,70,23);
    g.fillStyle='#a1b4ca';g.fillRect(250,270,256,24);
  });
  env.mapping=T.EquirectangularReflectionMapping;
  const pmrem=new T.PMREMGenerator(renderer);
  const target=pmrem.fromEquirectangular(env);scene.environment=target.texture;
  pmrem.dispose();env.dispose();
  const lights=[];
  function sun(x,y,z,c,p){
    const s=new T.DirectionalLight(c,p);s.position.set(x,y,z);scene.add(s);lights.push([s,p]);return s;
  }
  const key=sun(-6,12,6,0xfff5e8,2.45);
  key.castShadow=true;
  Object.assign(key.shadow.camera,{left:-7,right:7,top:7,bottom:-7,near:1,far:29});
  key.shadow.camera.updateProjectionMatrix();key.shadow.mapSize.set(1536,1536);
  key.shadow.normalBias=.016;key.shadow.bias=-.0002;
  sun(2,2,-4,0x9edcff,4.6);
  sun(6,1,1,0xffae7a,1.65);
  sun(-4,-2,3,0xaad2ff,.47);
  const fill=new T.HemisphereLight(0xd3edff,0x7e94b0,.56);scene.add(fill);
  const dots=new T.BufferGeometry();const xyz=[];
  for(let i=0;i<1300;i++)xyz.push(40*Math.random()-20,Math.random()*12,20*Math.random()-13);
  dots.setAttribute('position',new T.Float32BufferAttribute(xyz,3));
  const dust=new T.Points(dots,new T.PointsMaterial({size:.025,color:0xd7eafa,transparent:true,opacity:.45,depthWrite:false}));
  group.add(dust);
  return {
    floor(y){group.position.y=y;},
    light(active){
      wall.material.color.setScalar(active?1:.21);
      floor.material.color.setScalar(active?1:.32);
      lights.forEach(([l,p],i)=>l.intensity=p*(active?1:i===1?.66:.18));
      scene.environmentIntensity=active?.71:.22;fill.intensity=active?.54:.13;
    }
  };
}
// Project the actual silhouette into a soft deck shadow, updated with the model's rotation.
export function footprint(part,hover) {
  const map=paint(512,512,g=>{
    g.fillStyle='#020811';
    for(const mesh of part.children){
      const p=mesh.geometry.attributes.position.array;
      for(let i=0;i<p.length;i+=6)g.fillRect(256+36*p[i],256+36*p[i+2],2.5,2.5);
    }
    const mask=document.createElement('canvas');mask.width=mask.height=512;
    const ctx=mask.getContext('2d');ctx.drawImage(g.canvas,0,0);g.clearRect(0,0,512,512);
    for(const [spread,opacity] of hover?[[20,.65],[39,.74]]:[[3,.72],[11,.7],[28,.62]]){
      g.filter='blur('+spread+'px)';g.globalAlpha=opacity;g.drawImage(mask,0,0);
    }
  });
  const m=new T.Mesh(new T.PlaneGeometry(512/36,512/36),basic(map,{transparent:true,depthWrite:false}));
  m.rotation.x=-Math.PI/2;return m;
}
export function lamp(color,diameter){
  const map=paint(128,128,(g)=>{
    const grad=g.createRadialGradient(64,64,0,64,64,64);
    for(const [p,a] of [[0,1],[.1,.8],[.23,.31],[.52,.091],[1,0]])grad.addColorStop(p,'rgba(255,255,255,'+a+')');
    g.fillStyle=grad;g.fillRect(0,0,128,128);
  });
  const s=new T.Sprite(new T.SpriteMaterial({color,map,blending:T.AdditiveBlending,transparent:true,depthWrite:false,toneMapped:false}));
  s.scale.setScalar(diameter);return s;
}
