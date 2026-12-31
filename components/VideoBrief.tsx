"use client";

import {useEffect, useMemo, useRef, useState} from "react";
import type {Article} from "../lib/api";
import {lengthOf, storyboard} from "../lib/video";
import {drawFrame} from "../lib/videoFrames";
import {naturalVoice, playNatural, speechParts, type Playback} from "../lib/narrator";
import ReadAloud, {localVoices} from "./ReadAloud";
import Ink from "./Ink";
import {safeLink} from "./ArticlePreview";

type Props = {article: Article; text: string; sample: boolean; onAsk: (excerpt:string)=>void};

export default function VideoBrief({article,text,sample,onAsk}:Props) {
  const scenes = useMemo(()=>storyboard(article),[article]);
  const dialog = useRef<HTMLDialogElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const progress = useRef(0);
  const [listening,setListening] = useState(false);
  const [open,setOpen] = useState(false);
  const [playing,setPlaying] = useState(false);
  const [index,setIndex] = useState(0);
  const [rate,setRate] = useState(1);
  const [voice,setVoice] = useState(false);
  const [available,setAvailable] = useState(false);
  const [natural,setNatural] = useState(false);
  const [recording,setRecording] = useState(false);
  const recorder = useRef<MediaRecorder|null>(null);
  const [file,setFile] = useState<{url:string;ext:string}|null>(null);
  const [error,setError] = useState("");
  const [finished,setFinished] = useState(false);
  const scene = scenes[index];
  const link = !sample && safeLink(article.url);

  function stopCapture(discard:boolean) {
    const media = recorder.current;
    if (!media) return;
    if (discard) {
      media.onstop = media.onerror = media.ondataavailable = null;
      recorder.current = null;
    }
    if (media.state !== "inactive") media.stop();
    media.stream.getTracks().forEach(t=>t.stop());
  }

  useEffect(()=>()=>stopCapture(true),[]);
  useEffect(()=>{
    let mounted=true;
    void naturalVoice().then(found=>{if(mounted) setNatural(found);});
    return ()=>{mounted=false;};
  },[]);
  useEffect(()=>()=>{if(file) URL.revokeObjectURL(file.url);},[file]);
  useEffect(()=>{
    if(!open || !window.speechSynthesis) return;
    const update = ()=>setAvailable(natural || localVoices().length>0);
    speechSynthesis.addEventListener("voiceschanged",update);
    return ()=>speechSynthesis.removeEventListener("voiceschanged",update);
  },[open,natural]);

  useEffect(()=>{
    if (!open || !scene) return;
    const c = canvas.current?.getContext("2d");
    if (!c) return;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const paint = ()=>drawFrame(c,article,scenes,index,progress.current,sample,still);
    paint();
    if (!playing) return;
    let active = true;
    let frame = 0;
    let last = -Infinity;
    const duration = scene.seconds * 1000 / rate;
    const start = performance.now() - progress.current * duration;
    const narrated = voice && !recording && scene.label!=="Source";
    const narrator = narrated && !natural && localVoices()[0];
    let narration: Playback|undefined;
    let speaking = false;
    function advance() {
      if (!active) return;
      active = false;
      progress.current = 1;
      paint();
      if(index+1 < scenes.length) {
        progress.current = 0;
        setIndex(index+1);
      } else {
        setPlaying(false);
        setFinished(true);
        if(recording) stopCapture(false);
      }
    }
    function tick(now:number) {
      if(!active) return;
      if(now-last>=1000/30-1) {
        last=now;
        progress.current=Math.min(1,Math.max(0,(now-start)/duration));
        paint();
        if(progress.current>=1 && (!speaking || now-start>duration*2+(narration?9000:2500))) return advance();
      }
      frame=requestAnimationFrame(tick);
    }
    if(narrated && natural){
      speaking=true;
      narration=playNatural(speechParts(scene.text),{rate:()=>rate,
        onEnd:()=>{speaking=false;},
        onFail:()=>{speaking=false;if(active) setNatural(false);}});
    } else if(narrator){
      const speech = new SpeechSynthesisUtterance(scene.text);
      speech.voice=narrator;
      speech.lang=narrator.lang;
      speech.rate=rate;
      speech.onend=()=>{speaking=false;};
      speech.onerror=()=>{if(active){speaking=false;setVoice(false);}};
      speaking=true;
      window.speechSynthesis.speak(speech);
    }
    frame=requestAnimationFrame(tick);
    return ()=>{
      active=false;
      cancelAnimationFrame(frame);
      narration?.stop();
      if(speaking && !narration) window.speechSynthesis.cancel();
    };
  },[open,playing,index,article,scene,scenes,rate,voice,natural,sample,recording]);

  function jump(i:number) {
    progress.current=0;
    setIndex(i);
    setFinished(false);
    setPlaying(true);
  }
  function close(){
    stopCapture(true);
    setRecording(false);
    setFile(null);
    setPlaying(false);
    setOpen(false);
  }

  function record(){
    const node=canvas.current;
    if(!node) return;
    let stream:MediaStream|undefined;
    try {
      const mimeType=["video/mp4","video/webm;codecs=vp8","video/webm"].find(t=>MediaRecorder.isTypeSupported(t));
      if(!mimeType) throw new Error();
      stream=node.captureStream(24);
      const media=new MediaRecorder(stream,{mimeType});
      recorder.current=media;
      const chunks:Blob[]=[];
      media.ondataavailable=e=>{if(e.data.size) chunks.push(e.data);};
      media.onstop=()=>{
        recorder.current=null;
        setRecording(false);
        if(!chunks.length) return setError("Empty recording. Please try another browser.");
        const url=URL.createObjectURL(new Blob(chunks,{type:mimeType}));
        setFile({url,ext:mimeType.includes("mp4")?"mp4":"webm"});
      };
      media.onerror=()=>{
        stopCapture(true);
        setRecording(false);
        setError("Could not export this clip.");
      };
      setError("");
      setVoice(false);
      setRate(1);
      setRecording(true);
      jump(0);
      // Wait until the first scene has replaced the current one.
      requestAnimationFrame(()=>{
        if(recorder.current!==media) return;
        try{media.start();}catch{stopCapture(true);setRecording(false);setError("Recording unavailable.");}
      });
    } catch {
      stream?.getTracks().forEach(t=>t.stop());
      stopCapture(true);
      setError("Video export is unavailable in this browser.");
    }
  }

  return <>
    {scene && <>
      <button type="button" className="secondary-button icon-action watch-brief" disabled={listening}
        aria-label={`Watch · ${lengthOf(scenes)}s video briefing`} title={`Watch the ${lengthOf(scenes)}s video briefing`} onClick={()=>{
        const local=natural || (!!window.SpeechSynthesisUtterance && localVoices().length>0);
        setAvailable(local);
        setVoice(local);
        setRate(1);
        setError("");
        jump(0);
        setOpen(true);
        dialog.current?.showModal();
      }}><Ink name="video" size={19} /></button>
      <dialog ref={dialog} className="video-brief" onClose={close} aria-label="Video briefing">
        <header><strong>Synaptix / Video briefing</strong><button type="button" aria-label="Close video" onClick={()=>dialog.current?.close()}>✕</button></header>
        <canvas width="960" height="800" ref={canvas} role="img" aria-label={scene.label+" — "+scene.text}/>
        <div className="video-tools">
          {recording ? <>
            <span>Recording silent clip · Keep tab visible</span>
            <button onClick={()=>{stopCapture(true);setRecording(false);}}>Cancel export</button>
          </> : <>
            <button disabled={!index} aria-label="Previous scene" onClick={()=>jump(index-1)}>←</button>
            <button className="video-play" onClick={()=>{
              if(finished) jump(0);
              else {if(!playing && voice) progress.current=0;setPlaying(!playing);}
            }}>{finished?"Replay":playing?"Pause":"Play"}</button>
            <button disabled={index===scenes.length-1} aria-label="Next scene" onClick={()=>jump(index+1)}>→</button>
            <button disabled={!available} aria-pressed={voice} onClick={()=>{progress.current=0;setVoice(!voice);}}>{!available?"Captions only":voice?"Voice on":"Voice off"}</button>
            <select aria-label="Video speed" value={rate} onChange={e=>{if(voice) progress.current=0;setRate(Number(e.target.value));}}>
              {[1,1.25,1.5].map(x=><option key={x} value={x}>{x}×</option>)}
            </select>
          </>}
        </div>
        {!recording && <footer>
          <button onClick={()=>{dialog.current?.close();close();onAsk(scene.label==="Source"?"":scene.text);}}>Ask about this {scene.label==="Source"?"story":"scene"} ↗</button>
          {link && <a href={link} target="_blank" rel="noopener noreferrer" onClick={()=>setPlaying(false)}>Source ↗</a>}
          {file?<a download={"synaptix-"+article.id+"."+file.ext} href={file.url}>Save silent video</a>:
            <button onClick={record}>Export silent video</button>}
        </footer>}
        {error && <p role="status">{error}</p>}
      </dialog>
    </>}
    <ReadAloud text={text} onPlayback={setListening}/>
  </>;
}
