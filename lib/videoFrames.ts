import type {Article} from "./api";
import type {Scene} from "./video";

type Pen = CanvasRenderingContext2D;
const tau = Math.PI * 2;
const ink = "#10131b", paper = "#fffaf0";

// Original vector motion graphics. No external images, network calls or cross-origin pixels.
function diagram(c: Pen, article: Article, t: number, phase: string) {
  function circle(x:number,y:number,r:number,color:string|CanvasGradient,outline=false) {
    c.beginPath(); c.arc(x,y,r,0,tau);
    if(outline){c.strokeStyle=color;c.stroke();} else {c.fillStyle=color;c.fill();}
  }
  function box(x:number,y:number,w:number,h:number,r:number,color:string) {
    c.fillStyle=color; c.beginPath(); c.roundRect(x,y,w,h,r); c.fill();
  }
  const topic = article.title + " " + article.category;
  const solar = /solar storm|solar flare|space weather/i.test(article.title);
  const chip = /processor|memory bandwidth|near.memory/i.test(article.title);
  const phone = /phone|on.device|mobile/i.test(topic);
  const key = /passkey|sign.in/i.test(topic);
  const code = /editor|programming|compiler|software/i.test(topic);
  const accent = solar ? "#ffac4a" : key ? "#ff899d" : chip ? "#77e3c2" : code ? "#ffdb64" : "#b3c2ff";
  c.save();
  c.beginPath();c.rect(0,0,960,438);c.clip();
  const g=c.createRadialGradient(420,265,30,480,250,570);
  g.addColorStop(0,solar?"#542522":"#253356");g.addColorStop(1,ink);
  c.fillStyle=g;c.fillRect(0,0,960,440);
  for(let n=0;n<200;n++) circle((n*137.24+t*3)%960,70+(n*n*21.56)%385,1+n%3*.45,"#ffffff38");
  c.lineWidth=3;
  c.textAlign="center";c.font="bold 24px sans-serif";
  function label(name:string,x:number,y:number) {c.fillStyle=paper;c.fillText(name,x,y,305);}
  if(solar){
    const glow=c.createRadialGradient(50,240,136,50,240,277);
    glow.addColorStop(0,"#ffcf65");glow.addColorStop(.21,"#ef5a18");glow.addColorStop(1,"#e3330000");
    circle(50,240,278,glow);
    for(let i=0;i<34;i++) circle(55+Math.sin(i+t)*10,240,115+i*1.35,"#fff4a637",true);
    for(let i=0;i<110;i++){
      const p=(i*.373+t*.15)%1;
      circle(200+540*p,240+Math.sin(i*37+p*3)*(22+85*p),2+i%4,accent);
    }
    for(let i=1;i<=3;i++)circle(785,240,80+i*18+5*Math.sin(t*3),"#8dd9ff62",true);
    circle(785,240,76,"#537eef");
    c.save();c.beginPath();c.arc(785,240,76,0,tau);c.clip();
    for(let j=0;j<20;j++)circle(705+(j*57+t*5)%170,178+(j*j*39)%148,9+j%14,"#7ad7b6");
    c.restore(); label("Sun",108,406);label("Earth",785,406);
  } else if(chip){
    const gap=phase==="Headline"?140:130-95*(.5-.5*Math.cos(t*1.5));
    for(let i=0;i<9;i++){
      box(360-gap,160+i*21,240+gap*2,3,1,"#7291ac");
      circle(360-gap+(240+gap*2)*((t*.8+i*.3)%1),161+i*21,5,accent);
    }
    for(const dir of [-1,1]){
      const x=480+dir*(150+gap);
      box(x-110,132,220,220,18,accent);box(x-103,139,206,206,14,ink);
      for(let j=0;j<16;j++)box(x-87+j%4*45,155+Math.floor(j/4)*45,39,39,4,(Math.floor(t*5)+j)%6===0?accent:"#294451");
      label(dir===-1?"Memory":"Processor",x,403);
    }
  } else if(key||phone){
    box(365,82,230,336,38,accent);box(373,90,214,320,31,ink);box(436,100,88,10,5,accent);
    if(key){
      c.strokeStyle=accent;c.lineWidth=12;c.beginPath();c.arc(480,224,40,Math.PI,tau);c.stroke();
      box(417,216,126,97,15,accent);circle(480,255,12,ink);box(475,255,10,36,4,ink);
      for(let i=0;i<3;i++)circle(480,250,100+(i*47+t*35)%150,"#ff899d45",true);
    }else{
      for(let j=0;j<3;j++)box(398,156+j*64,122+Math.sin(t*2+j)*16,39,16,j===1?paper:accent);
      for(const d of [1,-1])for(let i=0;i<32;i++){
        const a=i/32*tau+t*.3;
        circle(480+d*(220+Math.cos(a)*76),248+Math.sin(a)*114,4+i%4,accent);
      }
    }
  }else if(code){
    box(202,108,556,287,19,accent);box(209,152,542,236,14,ink);
    for(let n=0;n<3;n++)circle(230+n*21,131,6,ink);
    for(let n=0;n<6;n++)box(246+(n%3)*26,181+n*33,(154+(n*63)%200)*Math.min(1,(t*.8+6-n*.09)%2*4),12,5,n%3?paper:accent);
    label(">_",680,344);
  }else{
    for(let i=0;i<12;i++){
      c.beginPath();c.ellipse(480,247,247,77,Math.sin(t*.43+i*.15)*.64,0,tau);
      c.strokeStyle="#99b7ff80";c.stroke();
      const a=t*.8+i*.55;
      circle(480+245*Math.cos(a),247+116*Math.sin(a),6+i%4,accent);
    }
    circle(480,247,59+5*Math.sin(t*2),accent);
  }
  c.restore();
  return accent;
}

export function drawFrame(c:Pen, article:Article, scenes:Scene[], index:number, progress:number, sample:boolean, still:boolean) {
  const scene=scenes[index];
  const elapsed=scenes.slice(0,index).reduce((s,x)=>s+x.seconds,0)+progress*scene.seconds;
  c.fillStyle=ink;c.fillRect(0,0,960,800);
  const accent=diagram(c,article,still?0:elapsed,scene.label);
  c.textAlign="left";c.fillStyle=paper;c.font="bold 33px sans-serif";c.fillText("Synaptix",42,52);
  c.textAlign="right";c.font="bold 21px sans-serif";c.fillText(sample?"SAMPLE EDITION":"AI BRIEFING",916,49);
  c.fillStyle=paper;c.fillRect(0,438,960,362);
  c.fillStyle=accent;c.fillRect(0,433,960,6);
  c.fillStyle="#434963";c.textAlign="left";c.font="bold 24px sans-serif";
  c.fillText(scene.label.toUpperCase(),42,488);
  c.textAlign="right";c.fillText((index+1)+" / "+scenes.length,916,488);
  c.fillStyle=ink;c.textAlign="left";
  let size=scene.label==="Headline"?62:49;
  let lines:string[];
  do {
    c.font=(scene.label==="Headline"?"bold ":"")+size+"px Georgia, serif";
    lines=[""];
    for(const word of scene.text.split(" ")){
      const n=lines.length-1;
      const next=(lines[n]+" "+word).trim();
      if(lines[n] && c.measureText(next).width>868)lines.push(word);
      else lines[n]=next;
    }
    if(lines.length*size*1.15<=229 || size<=24)break;
    size-=2;
  }while(true);
  lines.forEach((line,i)=>c.fillText(line,42,512+size*(.92+i*1.15),870));
  c.fillStyle="#444859";c.font="21px sans-serif";
  c.fillText(article.source,42,770,565);c.textAlign="right";c.fillText(article.category||"Technology",916,770,280);
  const width=960/scenes.length;
  for(let i=0;i<scenes.length;i++){
    c.fillStyle="#d6d6d8";c.fillRect(i*width,791,width-4,9);
    c.fillStyle="#3255de";c.fillRect(i*width,791,(width-4)*(i<index?1:i===index?progress:0),9);
  }
}
