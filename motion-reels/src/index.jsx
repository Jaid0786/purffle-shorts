import {PremiumStory} from './PremiumStory';
import React from 'react';
import {AbsoluteFill, Composition, Easing, Img, interpolate, registerRoot, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Audio} from '@remotion/media';
import data from './timeline.json';
import './style.css';

const fps = 30;
const ease = Easing.bezier(.2,.8,.2,1);
const clamp = {extrapolateLeft:'clamp', extrapolateRight:'clamp'};
const files = ['DOCX', 'PDF', 'PPTX'];

function Mark({children, tone = 'mint'}) {
  return <span className={'mark '+tone}>{children === "MD" ? <Img src={staticFile("markdown-mark.svg")} style={{width:66}}/> : children}</span>;
}

function Backdrop({frame}) {
  return <AbsoluteFill className="backdrop">
    <div className="glow" style={{transform:`translate(${Math.sin(frame/92)*125}px,${Math.cos(frame/120)*100}px)`}}/>
    <div className="grid"/>
    <div className="ribbon" style={{transform:`rotateX(${54+Math.sin(frame/100)*10}deg) rotateZ(${-28+Math.cos(frame/150)*12}deg)`}}/>
    {[0,1,2,3,4].map((n)=><div key={n} className={'orb orb-'+n} style={{transform:`translate(${Math.sin(frame/(42+n*12)+n)*48}px,${Math.cos(frame/(58+n*11)+n)*58}px)`}}/>)}
  </AbsoluteFill>;
}

function Panel({children, label, className=''}) {
  return <div className={'panel '+className}><div className="bar"><span className="lights"><i/><i/><i/></span><span>{label}</span></div><div className="panel-body">{children}</div></div>;
}

function CaptionStudio({scene, local, reveal, cue}) {
  const waveform = <div className="studio-wave">{Array.from({length:42}, (_,i) => {
    const height = 12 + 68 * Math.abs(Math.sin(i * 1.31) * Math.cos(i * .36));
    return <i key={i} style={{height,opacity:i<local/4?1:.34}}/>;
  })}</div>;
  const panel = (label, children) => <Panel label={label} className="studio-panel">{children}</Panel>;
  switch (scene.demo) {
    case 'wave':
      return panel('AUDIO TRACK  /  CLIP.MP3', <>{waveform}<div className="studio-scale"><span>00:00</span><span>00:05</span><span>00:10</span></div><div className="studio-note" style={reveal(cue(1))}>Hindi recording</div></>);
    case 'pipeline':
      return panel('LOCAL TRANSCRIPTION', <div className="studio-stack"><div>01　clip.mp3</div><div style={reveal(cue(1))}>02　Text + timestamps</div></div>);
    case 'cli':
      return panel('TERMINAL', <><div className="studio-code">whisper clip.mp3 --model small --language Hindi --output_format srt --fp16 False</div><div className="studio-note" style={reveal(cue(1))}>Hindi　・　SRT</div></>);
    case 'srt':
      return panel('CLIP.SRT  /  EXAMPLE', <><div className="studio-code">1<br/>00:00:00,000 --&gt; 00:00:02,500</div><div className="studio-note" style={reveal(cue(1))}>आज की मीटिंग तीन बजे है।</div></>);
    case 'review':
      return panel('CAPTION EDITOR  /  EXAMPLE', <><div className="studio-stack"><div><del>तीन बढे</del></div><div>तीन बजे ✓</div></div><div className="studio-note" style={reveal(cue(1))}>Local model · No API key</div></>);
    case 'export':
      return panel('EXPORT', <div className="studio-stack"><div>clip.mp3 → clip.srt</div><div>Ready to import</div></div>);
  }
}

function TrimStage({scene, local, reveal, cue}) {
  const shot = (name, caption) => <div className="trim-shot"><Img src={staticFile("ffmpeg-demo/"+name+".png")}/><span>{caption}</span></div>;
  const rangeCue = scene.demo === 'source' ? scene.captions[1] : scene.captions[0];
  const rangeStart = rangeCue.start - scene.start;
  const rangeEnd = rangeCue.end - scene.start;
  const position = interpolate(local,[rangeStart,rangeEnd],[25,62.5],clamp);
  const rail = <div className="trim-rail"><div className="trim-range"/><div className="trim-playhead" style={{left:`${position}%`}}/><div className="trim-scale"><span>0s</span><span>2s</span><span>5s</span><span>8s</span></div></div>;

  switch (scene.demo) {
    case 'source':
    case 'plan':
      return <Panel label="SOURCE.MP4  /  REAL INPUT" className="trim-panel">
        <div className="trim-shots">{shot('source-start','In · 2 seconds')}{shot('source-end','Near out · 5 seconds')}</div>
        <div style={reveal(scene.demo==='source'?cue(1):0)}>{rail}</div>
      </Panel>;
    case 'terminal':
      return <Panel label="REAL FFMPEG RUN" className="trim-panel">
        <div className="trim-terminal"><Img src={staticFile('ffmpeg-demo/terminal.png')}/></div>
        <div className="trim-chips" style={reveal(cue(1))}><span>-ss 2　Start</span><span>-t 3　Duration</span></div>
      </Panel>;
    case 'result':
      return <Panel label="TRIM.MP4  /  REAL OUTPUT" className="trim-panel">
        {shot('trim-preview','Source timestamp burned into the test clip')}
        <div className="trim-chips"><span>ffprobe　3.000000 s</span></div>
      </Panel>;
    case 'files':
    case 'export':
      return <Panel label="LOCAL FILES" className="trim-panel"><div className="trim-files"><div>source.mp4 <span>8s · original</span></div><div>trim.mp4 <span>3s · export</span></div></div></Panel>;
  }
}

function Visual({scene, local}) {
  const cue = (i, fallback = 0) => (scene.captions[i]?.start ?? scene.start + fallback) - scene.start;
  const reveal = (n) => {
    const t=interpolate(local,[n,n+20],[0,1],{...clamp,easing:ease});
    return {opacity:t,transform:`translateY(${(1-t)*36}px) scale(${.96+.04*t})`};
  };
  switch (scene.kind) {
    case 'trim-demo':
      return <TrimStage scene={scene} local={local} reveal={reveal} cue={cue}/>;
    case 'caption-demo':
      return <CaptionStudio scene={scene} local={local} reveal={reveal} cue={cue}/>;
    case 'hook':
      return <div className="visual flow">
        <div className="visual-example" style={reveal(cue(0))}>
          <Panel label="WORD  ·  MEETING.DOCX">
            <div className="document-preview">
              <strong>Project check-in</strong>
              <ul><li>Send updated deck</li><li>Confirm delivery date</li></ul>
            </div>
          </Panel>
        </div>
        <div className="tile input" style={reveal(5)}><Mark tone="violet">DOC</Mark><strong>meeting.docx</strong><div className="skeleton"><i/><i/><i/></div></div>
        <div className="beam" style={reveal(28)}>↓</div>
        <div className="tile output" style={reveal(39)}><Mark>MD</Mark><strong>meeting.md</strong><span className="dim">Headings · Lists · Text</span></div>
      </div>;
    case 'tool':
      return <div className="visual"><Panel label="SUPPORTED INPUTS">
        <div className="file-grid">{files.map((name,i)=><div className="file" key={name} style={reveal(10+i*13)}><Mark tone={['cyan','violet','gold'][i]}>{name}</Mark></div>)}</div>
        <div className="rail" style={reveal(47)}><span/><b>↓</b><span/></div>
        <div className="destination" style={reveal(58)}><Mark>MD</Mark><div><strong>Markdown</strong><br/><span className="dim">Readable, structured text</span></div></div>
      </Panel></div>;
    case 'command': {
      const install = scene.captions[0].start - scene.start;
      const convert = scene.captions[1].start - scene.start;
      const result = (scene.captions[2]?.start ?? scene.captions[1].end) - scene.start;
      return <div className="visual"><Panel label="LOCAL TERMINAL" className="terminal">
        <div className="terminal-line" style={reveal(install)}><b>$</b> pip install "markitdown[docx]"</div>
        <div className="terminal-line" style={reveal(convert)}><b>$</b> markitdown meeting.docx{local >= result
          ? <span> &gt; meeting.md</span>
          : <span className="cursor" style={{opacity:Math.sin(local/4)>0?1:0}}/>}</div>
      </Panel></div>;
    }
    case 'result':
      return <div className="visual"><Panel label="MEETING.MD">
        <div className="code-result">
          <div style={reveal(5)}><em>#</em> Project check-in</div>
          <div style={reveal(28)}><em>*</em> Send updated deck</div>
          <div style={reveal(41)}><em>*</em> Confirm delivery date</div>
        </div>
        <div className="select-text example-prompt" style={reveal(cue(1, 70))}>
          <span>AI CHAT PROMPT</span>Turn these two tasks into a checklist.
        </div>
        <div className="checklist-example" style={reveal(cue(1, 70)+19)}>
          <div>☐ Send updated deck</div>
          <div>☐ Confirm delivery date</div>
        </div>
      </Panel></div>;
    case 'caution':
      return <div className="visual two-tiles">
        <div className="tile callout" style={reveal(4)}><Mark tone="gold">OCR</Mark><div><strong>Scanned page?</strong><br/><span className="dim">Check if the text extracted.</span></div></div>
        <div className="tile callout" style={reveal(cue(1, 65))}><Mark tone="violet">•••</Mark><div><strong>Private details?</strong><br/><span className="dim">Remove them before pasting.</span></div></div>
      </div>;
    case 'steps':
      return <div className="visual"><Panel label={scene.panelLabel}>
        <div className="step-list">{scene.cards.map((card,i)=><div className="destination" key={i} style={reveal(cue(i, i*18))}>
          <Mark tone={['cyan','violet','gold'][i%3]}>{card.icon}</Mark>
          <div><strong>{card.title}</strong><br/><span className="dim">{card.detail}</span></div>
        </div>)}</div>
      </Panel></div>;
    case 'cta':
      if (scene.action) return <div className="visual flow"><div className="save" style={reveal(18)}>{scene.action}</div></div>;
      return <div className="visual flow">
        <div className="tile chain" style={reveal(14)}><Mark tone="violet">DOC</Mark><b>→</b><Mark>MD</Mark><b>→</b><Mark tone="cyan">AI</Mark></div>
        <div className="save" style={reveal(54)}>↓ SAVE THE COMMAND</div>
      </div>;
  }
}

function Captions({scene,frame}) {
  const caption=scene.captions.find(c=>c.start<=frame&&frame<c.end);
  if (!caption) return null;
  const fade = interpolate(frame-caption.start,[0,4],[.72,1],clamp);
  const parts = caption.text.split(/(\b(?:API|AI|OCR|PDF|Markdown|MarkItDown|meeting\.md)\b)/g);
  return <div className="caption" style={{opacity:fade}}><div key={caption.start}>{parts.map((part,i)=>
    <span key={i} className={i%2?'active':''}>{part}</span>)}</div></div>;
}

function Reel({reel}) {
  return reel.presentation === 'premium-story' ? <PremiumStory timeline={reel}/> : <ClassicReel reel={reel}/>;
}

function ClassicReel({reel}) {
  const frame=useCurrentFrame();
  const {durationInFrames}=useVideoConfig();
  const scene=reel.scenes.find(s=>s.start<=frame&&frame<s.end) ?? reel.scenes[0];
  const local=frame-scene.start;
  const enter=spring({frame:local,fps,config:{damping:19,stiffness:115,mass:1}});
  const exit=interpolate(scene.end-frame,[0,11],[0,1],{...clamp,easing:ease});
  return <AbsoluteFill className={`reel ${reel.presentation ?? ""}`}>
    <Backdrop frame={frame}/>
    <div className="header"><div className="brand"><span className="brand-mark">KV</span> KATARIA VERSE</div><div className="header-tag">TOOLS &amp; WORKFLOWS</div></div>
    <div className="scene" style={{opacity:Math.min(enter*1.6,exit),transform:`translateY(${(1-enter)*77-(1-exit)*54}px) scale(${.98+.02*enter})`}}>
      <div className="kicker">{scene.kicker}</div>
      <h1>{scene.headline}</h1>
      <Visual scene={scene} local={local}/>
    </div>
    <Captions scene={scene} frame={frame}/>
    <div className="progress"><i style={{width:`${100*(frame+1)/durationInFrames}%`}}/></div>
    <Audio src={staticFile('voice.wav')}/>
  </AbsoluteFill>;
}

registerRoot(()=> <Composition id="MotionReel" component={Reel} width={1080} height={1920}
  fps={fps} durationInFrames={data.scenes.at(-1).end} defaultProps={{reel:data}}/>);

