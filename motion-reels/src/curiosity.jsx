import React from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame,staticFile,interpolate} from 'remotion';
import {Audio} from '@remotion/media';
import data from './curiosity-timeline.json';
import './style.css';
function Demo(){
 const f=useCurrentFrame(), s=data.scenes.find(x=>x.start<=f&&f<x.end)||data.scenes[0], c=s.captions.find(x=>x.start<=f&&f<x.end)||s.captions[0];
 const phase=data.scenes.indexOf(s), t=f-c.start, a=interpolate(t,[0,12],[0,1],{extrapolateRight:'clamp',extrapolateLeft:'clamp'});
 const words=c.text.split(' '), active=Math.min(words.length-1,Math.floor(Math.max(0,t)*words.length/Math.max(1,c.end-c.start)));
 return <AbsoluteFill style={{background:'radial-gradient(ellipse at 50% 45%,#152b50,#070a12 70%)',color:'white',fontFamily:'Noto Sans Devanagari, sans-serif',padding:70}}>
 <div style={{fontSize:40,color:'#64eaff',fontWeight:800}}>KV · KATARIA VERSE</div><div style={{fontSize:32,marginTop:35,color:'#b7c7ef'}}>SPACE & UNIVERSE · {phase+1}/6</div>
 <h1 style={{fontSize:76,lineHeight:1.2,marginTop:45}}>{data.title.replace(' #Shorts','')}</h1>
 <svg viewBox="0 0 940 900" style={{width:'100%',height:850,opacity:.7+.3*a}}>
 <defs><radialGradient id="halo"><stop stopColor="#000"/><stop offset=".48" stopColor="#000"/><stop offset=".58" stopColor="#ffba62"/><stop offset=".75" stopColor="#bd5d28" stopOpacity=".45"/><stop offset="1" stopColor="#0b1225" stopOpacity="0"/></radialGradient></defs>
 {Array.from({length:65},(_,i)=><circle key={i} cx={(i*137.51)%940} cy={(i*93.7)%900} r={1+i%3} fill="#b6d9ff" opacity={.3+.3*Math.sin(f/35+i)}/>)}
 <circle cx="470" cy="450" r={280+12*Math.sin(f/45)} fill="url(#halo)"/>
 <g transform={`translate(470 450) rotate(${-22+5*Math.sin(f/90)})`}>{Array.from({length:9},(_,i)=><ellipse key={i} rx={185+i*22} ry={42+i*9} fill="none" stroke={i%2?'#ffae58':'#fbd6a0'} strokeWidth="3" opacity={.35+.35*Math.sin(f/20+i)}/>)}<circle r="135" fill="#020309"/></g>
 {phase>=2&&phase<=4&&<g><path d="M 80 180 Q 450 180 470 450" fill="none" stroke="#64eaff" strokeWidth="5" strokeDasharray="15 12" strokeDashoffset={-f*2}/><text x="75" y="145" fill="#64eaff" fontSize="34">Light path · schematic</text></g>}
 </svg>
 <div style={{fontSize:30,color:'#a6b8d4',textAlign:'center'}}>Concept illustration · not to scale</div>
 <div style={{marginTop:45,padding:35,border:'2px solid #367caa',borderRadius:28,background:'#101b30',fontSize:52,lineHeight:1.4,fontWeight:700}}>{words.map((w,i)=><span key={i} style={{color:i===active?'#64eaff':'white'}}>{w} </span>)}</div>
 <div style={{position:'absolute',bottom:50,left:70,right:70,height:8,background:'#23334b'}}><div style={{width:(100*f/data.scenes.at(-1).end)+'%',height:8,background:'#64eaff'}}/></div><Audio src={staticFile('voice.wav')}/>
 </AbsoluteFill>
}
registerRoot(()=> <Composition id="CuriosityDemo" component={Demo} width={1080} height={1920} fps={30} durationInFrames={data.scenes.at(-1).end}/>);
