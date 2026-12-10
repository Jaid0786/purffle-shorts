import React from 'react';
import {AbsoluteFill, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Audio} from '@remotion/media';
import './premium.css';

const limit={extrapolateLeft:'clamp',extrapolateRight:'clamp'};
const palettes=[['#0b1331','#122756','#75ffe1','#b0a0ff'],['#100d27','#37255b','#ffc4a3','#d3aeff'],['#071e22','#123f43','#b4f499','#82e4ff']];
function theme(topic){
 const seed=[...topic].reduce((sum,ch)=>(sum*31+ch.codePointAt(0))>>>0,0);
 return palettes[seed%palettes.length];
}
function Trace({progress}) {
 return <svg className="trace" width="900" height="780" viewBox="0 0 900 780" aria-hidden="true"><path d="M116 168 C655 144 589 398 727 416 S834 624 494 637" fill="none" stroke="var(--accent)" strokeWidth="4" strokeDasharray="1000" strokeDashoffset={1000*(1-progress)}/><circle cx="494" cy="637" r={progress>0.96?10:0} fill="var(--accent)"/></svg>;
}
function Document({guide=false,highlight=false}) {
 return <div className="doc">
  <div className="dock"><span>▤</span> {guide?'Event Guide.pdf':'SOURCE DOCUMENT'}</div>
  <div className="docbody"><div className="metainfo">EXAMPLE EVENT / 01</div><strong>Creator Meetup</strong><div className="docline medium"/><div className="docline"/><div className={'deadline '+(highlight?'deadlineOn':'')}>Registration closes<br/><b>Friday · 5:00 PM</b></div><div className="docline"/><div className="docline medium"/></div>
 </div>;
}
function Answer({hasCitation=true}) {
 return <div className="answer"><span className="metainfo">GEMINI NOTEBOOK / CHAT</span><p>Registration closes on <b>Friday at 5:00 PM.</b> {hasCitation&&<i>1</i>}</p></div>;
}
function Pointer({style}) {
 return <div className="pointer" style={style}>➤</div>;
}
function Visual({variant, local, ready, cue}) {
 const fade=(n,span=12)=>interpolate(local,[n,n+span],[0,1],limit);
 const range=interpolate(local,[cue,cue+45],[0,1],limit);
 switch (variant) {
 case 'question':return <div className="question">
  <div className="orbit orbitA"/><div className="orbit orbitB"/>
  <div className="floatingDoc" style={{transform:'rotate('+(-10+Math.sin(local/22)*2)+'deg) translateY('+(24*(1-ready))+'px)'}}><Document guide/></div>
  <div className="floatingAnswer" style={{opacity:ready}}><Answer hasCitation={false}/><div className="where">Source कहाँ है?</div></div>
  <div className="searchDot" style={{transform:'translateX('+interpolate(local,[0,65],[0,149],limit)+'px)'}}>?</div>
 </div>;
 case 'ingest':return <div className="ingest">
  <div className="uploadShell"><div className="browserChrome"><i/><i/><i/> Gemini Notebook</div><section><span>Sources</span><b className="add">+ Add sources</b></section><div className="bucket">＋<small>Upload a file</small></div></div>
  <div className="filechip" style={{transform:'translate('+interpolate(local,[15,cue+23],[-120,55],limit)+'px,'+interpolate(local,[15,cue+23],[84,-104],limit)+'px) rotate('+interpolate(local,[15,cue+23],[-14,0],limit)+'deg)'}}><i>PDF</i>Event Guide.pdf</div>
  <div className="confirmed" style={{opacity:fade(cue+24)}}>✓ Source added</div>
 </div>;
 case 'chat':return <div className="chat">
  <div className="speaker"><b>YOU</b><div>When does registration close?</div></div>
  <div className="reply" style={{opacity:fade(cue-7),transform:'translateY('+(38*(1-fade(cue-7)))+'px)'}}><Answer/></div>
  <span className="annotation">Example prompt</span>
 </div>;
 case 'inspect':return <div className="inspect">
   <Trace progress={range}/>
   <div className="inspectAnswer"><Answer/></div>
   <Pointer style={{right:133,top:194,opacity:1-fade(cue+42),transform:'translate('+(65*(1-range))+'px,'+(-30*range)+'px) rotate(-132deg)'}}/>
   <div className="revealDoc" style={{clipPath:'inset(0 '+(100* (1-fade(cue-6,27)))+'% 0 0 round 26px)',transform:'scale('+(0.88+0.12*range)+')'}}><Document guide highlight/></div>
   <span className="match" style={{opacity:fade(cue+24)}}>✓ Time verified in source</span>
 </div>;
 case 'recap':return <div className="recap">
  {['Add source','Ask','Check citation'].map((s,j)=><div key={s} className="recapItem" style={{opacity:fade(j*12),transform:'translateX('+(-65*(1-fade(j*12)))+'px)'}}><i>0{j+1}</i><strong>{s}</strong></div>)}
  <div className="premium-save" style={{opacity:fade(cue-10)}}>↗ अगली PDF के लिए सेव करो</div>
 </div>;
 default: return null;
 }
}
export function PremiumStory({timeline}) {
 const f=useCurrentFrame(), {fps}=useVideoConfig();
 const index=Math.max(0,timeline.scenes.findIndex(s=>f>=s.start&&f<s.end));
 const scene=timeline.scenes[index], local=f-scene.start;
 const cap=scene.captions.find(c=>f>=c.start&&f<c.end);
 const cue=(scene.captions[1]?.start??scene.start+35)-scene.start;
 const ready=spring({frame:local,fps,config:{damping:18,mass:0.8,stiffness:115}});
 const transition=interpolate(f,[scene.start,scene.start+7,scene.end-6,scene.end],[0,1,1,0],limit);
 const [base,light,accent,secondary]=theme(timeline.topic);
 return <AbsoluteFill className="premium" style={{'--base':base,'--light':light,'--accent':accent,'--secondary':secondary}}>
  <div className="premium-glow" style={{transform:'translate('+ (92*Math.sin(f/160))+'px,'+(65*Math.cos(f/130))+'px)'}}/>
  <div className="dots" style={{backgroundPosition:(f*.28)+'px '+(f*.45)+'px'}}/>
  <div className="branding"><b>KV</b><span>KATARIA VERSE</span><time>0{index+1} / 0{timeline.scenes.length}</time></div>
  <div className="chapter" style={{opacity:transition,transform:'translateY('+(22*(1-ready))+'px)'}}><div className="eyebrow">{scene.kicker}</div><h1>{scene.headline}</h1></div>
  <div className="stage" style={{opacity:transition,transform:'translateY('+(34*(1-ready))+'px) scale('+(0.985+0.015*ready)+')'}}><Visual variant={scene.visual} local={local} ready={ready} cue={cue}/></div>
  {cap&&<div className="subtitles" style={{opacity:interpolate(f,[cap.start,cap.start+4,Math.max(cap.start+5,cap.end-4),cap.end],[.3,1,1,.45],limit)}}>{cap.text.split('\n').map((line,j)=><span key={j}>{line}</span>)}</div>}
  <div className="premium-progress"><div style={{width:(100*f/timeline.scenes.at(-1).end)+'%'}}/></div>
  <Audio src={staticFile(timeline.audio||'voice.wav')} volume={0.86}/>
 </AbsoluteFill>;
}
