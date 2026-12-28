import * as T from 'three';
import {hangar,footprint,lamp} from './environment.js';

const requests=new Map();
window.snowlineMesh=(id,meta,data)=>requests.get(id)?.resolve({meta,data});
async function geometry(id){
  let request=requests.get(id);
  if(!request){
    const tag=document.createElement('script');
    tag.src='viewer/models/'+encodeURIComponent(id)+'.js';
    request={};
    request.promise=new Promise((resolve,reject)=>{
      request.resolve=resolve;
      tag.onerror=()=>reject(new Error('Missing preview '+id));
      tag.onload=()=>reject(new Error('Invalid preview '+id));
    }).finally(()=>{tag.remove();requests.delete(id)});
    requests.set(id,request);document.head.append(tag);
  }
  const {meta,data}=await request.promise;
  const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(data):Uint8Array.from(atob(data),ch=>ch.charCodeAt(0));
  const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'));
  const raw=await new Response(stream).arrayBuffer();
  const group=new T.Group(), textures=[];
  const paint=meta.paint?await new T.TextureLoader().loadAsync(meta.paint):null;
  if(paint){
    paint.wrapS=paint.wrapT=T.RepeatWrapping;
    paint.anisotropy=4;
    group.userData.paint=paint;
  }
  const scale=10/Math.max(...meta.span);
  const point=([x,y,z])=>new T.Vector3(x-meta.origin[0],z-meta.origin[2],meta.origin[1]-y).multiplyScalar(scale);
  let offset=0;
  const read=(Type,count)=>{
    const size=count*Type.BYTES_PER_ELEMENT;
    const result=offset%Type.BYTES_PER_ELEMENT?new Type(raw.slice(offset,offset+size)):new Type(raw,offset,count);
    offset+=size;return result;
  };
  for(const part of meta.parts){
    const count=part.count*3;
    const v=read(Int16Array,count),normals=read(Int8Array,count);
    const p=new Float32Array(count),n=new Int8Array(count);
    for(let i=0;i<count;i+=3){
      p[i]=v[i]*meta.unit*scale;p[i+1]=v[i+2]*meta.unit*scale;p[i+2]=-v[i+1]*meta.unit*scale;
      n[i]=normals[i]; n[i+1]=normals[i+2]; n[i+2]=-normals[i+1];
    }
    const geo=new T.BufferGeometry();
    geo.setAttribute('position',new T.BufferAttribute(p,3));
    geo.setAttribute('normal',new T.BufferAttribute(n,3,true));
    const mat=new T.MeshStandardMaterial({
      color:new T.Color(...part.color),roughness:part.rough,metalness:part.metal,
      emissive:new T.Color(...part.light),side:T.DoubleSide
    });
    if(paint&&/Slate Armor|Gunmetal|Rescue Orange|ski gear|titanium|rotor hardware|mullions/i.test(part.name)){
      mat.onBeforeCompile=shader=>{
        shader.uniforms.coat={value:paint};
        shader.vertexShader='varying vec3 localP, localN;\n'+shader.vertexShader.replace('#include <begin_vertex>',
          '#include <begin_vertex>\nlocalP=position; localN=normal;');
        shader.fragmentShader='varying vec3 localP, localN;\nuniform sampler2D coat;\n'+shader.fragmentShader.replace('#include <color_fragment>',`
          #include <color_fragment>
          vec3 w=pow(abs(normalize(localN)),vec3(4.));w/=dot(w,vec3(1.));
          vec3 st=localP*.55;
          float paintValue=dot(w,vec3(texture2D(coat,st.zy).r,texture2D(coat,st.xz).r,texture2D(coat,st.xy).r));
          float fleck=texture2D(coat,st.xz*4.9+st.y*.73).r;
          float wear=clamp((paintValue-.44)*2.0+(fleck-.44)*.53,-.41,.47);
          diffuseColor.rgb*=.89+wear;
        `).replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor=clamp(roughnessFactor+wear*.31,.19,.82);');
      };
    }
    if(part.tex){
      const uv=read(Int16Array,part.count*2);
      geo.setAttribute('uv',new T.BufferAttribute(Float32Array.from(uv,a=>a/16384),2));
      textures.push(new T.TextureLoader().loadAsync(part.tex).then(tex=>{
        tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=4;tex.wrapS=tex.wrapT=T.RepeatWrapping;
        mat.map=tex;mat.needsUpdate=true;
      }));
    }
    const mesh=new T.Mesh(geo,mat);mesh.name=part.name;mesh.castShadow=mesh.receiveShadow=true;group.add(mesh);
  }
  await Promise.all(textures);
  return {group,point,half:meta.span[2]*scale*.5};
}
function dispose(group){
  group?.traverse(obj=>{
    obj.userData.paint?.dispose();
    if(obj.isMesh)obj.geometry.dispose();
    obj.material?.map?.dispose();obj.material?.dispose();
  });
}
const clamp=T.MathUtils.clamp;
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
class SnowlineStage {
  constructor(host,report){
    this.host=host;this.report=report;this.ticket=0;
    const renderer=this.renderer=new T.WebGLRenderer({alpha:false,antialias:true,powerPreference:'high-performance'});
    renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
    renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.07;
    const el=renderer.domElement;
    el.setAttribute('aria-label','拖动旋转模型，滚轮或双指缩放，双击复位');el.tabIndex=0;
    this.camera=new T.PerspectiveCamera(29,1,.06,95);
    this.scene=new T.Scene();
    this.set=hangar(this.scene,renderer);this.set.light(true);
    this.target=new T.Vector3();this.center=new T.Vector3();
    this.yaw=0;this.pitch=.29;this.zoom=1;
    this.aim={yaw:0,pitch:.29,zoom:1};
    host.prepend(el);
    this.points=[];
    this.resize=new ResizeObserver(()=>this.measure());
    this.resize.observe(host);
    const fingers=new Map();
    const distance=()=>{const [a,b]=[...fingers.values()];return Math.hypot(a.x-b.x,a.y-b.y)};
    const stop=()=>{if(this.auto)this.toggle('auto',false)};
    el.onpointerdown=e=>{
      if(e.button!==0)return;
      stop();el.setPointerCapture(e.pointerId);fingers.set(e.pointerId,e);
      el.classList.add('drag');
    };
    el.onlostpointercapture=el.onpointercancel=el.onpointerup=e=>{
      fingers.delete(e.pointerId);if(!fingers.size)el.classList.remove('drag');
    };
    el.onpointermove=e=>{
      const prev=fingers.get(e.pointerId);if(!prev)return;
      const old=fingers.size===2?distance():0;
      fingers.set(e.pointerId,e);
      if(fingers.size===2&&old>2)this.magnify(distance()/old);
      else if(fingers.size===1)this.turn((e.x-prev.x)*4.2/this.w,(e.y-prev.y)*2.3/this.h);
    };
    el.addEventListener('wheel',e=>{
      e.preventDefault();stop();this.magnify(Math.exp(-clamp(e.deltaY*(e.deltaMode?16:1),-220,220)*.00145));
    },{passive:false});
    el.ondblclick=()=>this.home();
    el.addEventListener('webglcontextlost',e=>{e.preventDefault();this.pause();this.report('lost')});
    this.measure();
  }
  measure(){
    const {clientWidth:w,clientHeight:h}=this.host;
    if(!w||!h)return;
    this.w=w;this.h=h;
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio,1.7,Math.sqrt(2400000/w/h)));
    this.renderer.setSize(w,h,false);
    this.camera.aspect=w/h;
    this.camera.updateProjectionMatrix();this.wake();
  }
  turn(dx,dy){
    this.aim.yaw+=dx;this.aim.pitch=clamp(this.aim.pitch+dy,.035,1.46);this.wake();
  }
  magnify(f){this.aim.zoom=clamp(this.aim.zoom*f,.81,3.6);this.wake()}
  async load(model){
    const ticket=++this.ticket;
    this.active=false;this.auto=false;
    const {group,point,half}=await geometry(model.id);
    if(ticket!==this.ticket){dispose(group);return false}
    if(this.rig){this.scene.remove(this.rig);dispose(this.rig)}
    this.points.forEach(p=>p.button.remove());this.points=[];
    this.model=model;
    const rig=this.rig=new T.Group();this.scene.add(rig);
    this.body=group;rig.add(group);
    const floorY=-half-(model.hover??.69);
    this.set.floor(floorY);
    const shadow=footprint(group,model.hover!==0);
    shadow.position.y=floorY+.009;rig.add(shadow);
    if(model.id==='atlas'){
      for(const side of [-1,1]){
        const glow=lamp(0xaff1ff,1.82);
        glow.position.copy(point([8.32,side*.66,-1.345]));
        rig.add(glow);
        const light=lamp(side===1?0xff4325:0x3dffc0,.68);
        light.position.copy(point([-1.04,side*13.76,2.32]));rig.add(light);
      }
    }
    for(const pin of model.pins||[]){
      const b=document.createElement('button');b.type='button';b.className='hotspot';
      b.title=pin.name;b.setAttribute('aria-label','聚焦'+pin.name);
      const label=document.createElement('span');label.textContent=pin.name;b.append(label);
      b.onclick=()=>this.focus(pin);
      this.host.append(b);
      this.points.push({pin,pos:point(pin.at),button:b});
    }
    this.active=true;this.lastShadow=null;
    this.toggle('wire',false);
    this.home();
    this.pitch=this.aim.pitch+.036;this.yaw=this.aim.yaw-.115;this.zoom=.92;
    this.center.set(0,0,0);
    this.measure();this.draw(performance.now());
    return true;
  }
  toggle(name,on=!this[name]){
    this[name]=on;
    if(name==='wire'&&this.body)this.body.children.forEach(o=>{o.material.wireframe=on;o.receiveShadow=!on;});
    if(name==='night')this.set.light(!on);
    this.report(name,on);this.wake();
  }
  pause(){this.active=false;this.ticket++;this.toggle('auto',false)}
  home(){
    this.toggle('auto',false);
    if(!this.model)return;
    this.aim={yaw:this.model.yaw,pitch:this.model.pitch,zoom:1};
    this.yaw-=Math.round((this.yaw-this.aim.yaw)/(2*Math.PI))*2*Math.PI;
    this.target.set(0,0,0);this.detail=null;this.report('detail',null);this.wake();
  }
  focus(pin){
    this.toggle('auto',false);
    this.detail=pin;
    this.aim={yaw:pin.yaw,pitch:pin.pitch,zoom:pin.zoom};
    this.yaw-=Math.round((this.yaw-pin.yaw)/(2*Math.PI))*2*Math.PI;
    this.target.copy(this.points.find(p=>p.pin===pin).pos);
    this.report('detail',pin);this.wake();
  }
  wake(){
    if(this.active&&!this.frame)this.frame=requestAnimationFrame(t=>{this.frame=null;this.draw(t)});
  }
  draw(time){
    if(!this.active||!this.w||!this.h)return;
    const dt=Math.max(.001,Math.min(.065,(time-(this.last||time-16))/1000));this.last=time;
    if(this.auto)this.aim.yaw+=dt*.205;
    const mix=reduced.matches?1:1-Math.exp(-dt*10);
    const delta=Math.abs(this.aim.yaw-this.yaw)+Math.abs(this.aim.pitch-this.pitch)+Math.abs(this.zoom-this.aim.zoom)+this.target.distanceTo(this.center);
    for(const k of ['yaw','pitch','zoom'])this[k]+=(this.aim[k]-this[k])*mix;
    this.center.lerp(this.target,mix);
    const aspect=this.w/this.h,compact=this.w<800;
    const width=Math.max((this.model.width||14)*(compact?.91:1),aspect*(this.model.height||7.1));
    const fov=compact?2*Math.atan(Math.tan(.23)/aspect)*180/Math.PI:29;
    this.camera.fov=Math.min(67,fov);
    const distance=width/(2*Math.tan(this.camera.fov*Math.PI/360)*aspect)/this.zoom;
    const aim=this.center.clone().applyAxisAngle(new T.Vector3(0,1,0),this.yaw);
    this.rig.rotation.y=this.yaw;
    this.camera.position.set(0,distance*Math.sin(this.pitch),distance*Math.cos(this.pitch)).add(aim);
    this.camera.lookAt(aim);
    const ox=compact?0:Math.min(.068,110/this.w);
    const oy=compact?.026:-.055;
    this.camera.setViewOffset(this.w,this.h,-this.w*ox,-this.h*oy,this.w,this.h);
    this.renderer.shadowMap.needsUpdate=this.lastShadow!==this.yaw;
    this.renderer.shadowMap.autoUpdate=false;this.lastShadow=this.yaw;
    this.renderer.render(this.scene,this.camera);
    for(const {pos,button} of this.points){
      const q=pos.clone().applyMatrix4(this.rig.matrixWorld).project(this.camera);
      button.hidden=!!this.detail||this.auto||Math.abs(q.x)>.91||Math.abs(q.y)>.8||q.z>1;
      if(!button.hidden)button.style.transform='translate('+Math.round((q.x*.5+.5)*this.w)+'px,'+Math.round((.5-q.y*.5)*this.h)+'px) translate(-50%,-50%)';
    }
    if(this.auto||delta>.0004)this.wake();
  }
}
window.SnowlineStage=SnowlineStage;
