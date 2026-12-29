import React from 'react'
import {createRoot} from 'react-dom/client'
import {Stage,Card,Row,Text,Collapse,Stream,type Act} from '@stageshow'
import {installVirtualClock} from '@stageshow/clock'
import scene from 'virtual:scene'
import {ArrowRight,Check} from 'lucide-react'
import './style.css'
installVirtualClock({fps:scene.fps})
const words=scene.title.split(' ').length
const initial={words:0,shown:0}
async function script(a:Act<typeof initial>){
 await a.wait(120)
 for(let i=1;i<=words;i++){a.put({words:i});await a.wait(Math.min(90,scene.duration*200/words))}
 const interval=Math.max(250,(scene.duration*1000-1400)/(scene.steps.length+1))
 for(let i=1;i<=scene.steps.length;i++){await a.wait(interval);a.put({shown:i})}
 await a.wait(scene.duration*1000)
}
function App(){return <Stage width={scene.width} height={scene.height} initial={initial} poster={{words,shown:scene.steps.length}} script={script} play="once" accent="#1769dc" fidelity="realistic" className="motion-scene">
 {s=><div className="content" style={{fontSize:Math.min(scene.width,scene.height)*.035}}>
 <div className="kicker">{scene.kicker||'NOVA · MOTION'}</div>
 <div className="title"><Stream text={scene.title} count={s.words}/></div>
 {scene.body&&<div className="body">{scene.body}</div>}
 <div className="steps">{scene.steps.map((step:string,i:number)=><Collapse key={i} open={s.shown>i} reveal="drop"><Card className="step-card"><Row lead={<ArrowRight size={24}/>} title={<Text>{step}</Text>} meta={<Check size={22}/>}/></Card></Collapse>)}</div>
 <div className="foot">{scene.footer||'Minh họa chuyển động · Nova'}</div>
 </div>}
 </Stage>}
createRoot(document.getElementById('root')!).render(<App/>);
