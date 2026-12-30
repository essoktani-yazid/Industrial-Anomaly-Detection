import {useState} from 'react'
import {ChartNoAxesColumn,Grid2X2,ChartLine,FlaskConical} from 'lucide-react'
import {Bar,BarChart,CartesianGrid,ResponsiveContainer,Tooltip,XAxis,YAxis,Line,LineChart,ReferenceLine,Legend} from 'recharts'
import {Badge,Heading,useData} from '../components/shared'
import {asset,percent} from '../services/api'
import {correct,decimal,modelNames,networks,share} from '../services/metrics'
import {classes,labels,type Label,type Model,type ModelKey,type Score,type Series} from '../types'
import {Playground} from './Playground'
import '../styles/lab.css'

type Selection={m:Model,keys:ModelKey[]}
const palette={resnet18_improved:'#075AA8',baseline_cnn:'#64748B'}
const tabs=[
  ['Par classe',ChartNoAxesColumn],['Matrices',Grid2X2],
  ['Apprentissage',ChartLine],['Playground',FlaskConical]
] as const
const short=['Normal','Superficiel','Critique']
const indicators:Record<Score,string>={precision:'Précision',recall:'Rappel',f1_score:'Score F1'}

function Network({id}:{id:ModelKey}){
  return <span className="network"><i style={{background:palette[id]}}/>{modelNames[id]}</span>
}

function Kpis({m,keys}:Selection){
  const cards=['Exactitude','Macro-F1','Rappel critique','Inférence CPU']
  const values=keys.map(key=>{
    const model=m.models[key], t=model.test_metrics, row=t.confusion_matrix[2]
    return {key,items:[percent(t.accuracy),decimal(t.macro_f1),percent(t.critical_recall),
      model.inference_time_ms_cpu.toLocaleString('fr-FR')+' ms'],
      notes:[correct(t.confusion_matrix)+' réponses correctes','Moyenne des trois F1',
        row[2]+' sur '+row.reduce((a,b)=>a+b)+' détectés','Mesure d’origine']}
  })
  return <div className="grid kpis lab-kpis" aria-live="polite">
    {cards.map((title,i)=><div key={title} className="card">
      <div className="metric-title">{title}</div>
      <strong>{values[0].items[i]}</strong>
      <small className="main-note">{values[0].notes[i]}</small>
      {values.length===2?<div className="reference"><Network id={values[1].key}/><b>{values[1].items[i]}</b></div>:null}
    </div>)}
  </div>
}

function PerClass({m,keys}:Selection){
  const [active,choose]=useState<Label>('defaut_critique')
  const rows=(Object.keys(indicators) as Score[]).map(score=>({
    name:indicators[score],...Object.fromEntries(keys.map(k=>[k,m.models[k].test_metrics.per_class_report[active][score]]))
  }))
  const index=classes.indexOf(active)
  return <>
    <div className="paired lab-head"><h2>Performances par classe</h2>
      <select aria-label="Classe étudiée" value={active} onChange={e=>choose(e.target.value as Label)}>
        {classes.map(k=><option value={k} key={k}>{labels[k]}</option>)}
      </select>
    </div>
    <div className="grid lab-split">
      <div>
        <div className="actions">{keys.map(k=><Network key={k} id={k}/>)}</div>
        <ResponsiveContainer width="100%" height={256}>
          <BarChart data={rows} margin={{top:14,left:0,right:8,bottom:0}} accessibilityLayer>
            <CartesianGrid vertical={false} stroke="var(--line)"/>
            <XAxis dataKey="name" axisLine={false} tickLine={false} interval={0} tick={{fontSize:12,fill:'var(--body)'}}/>
            <YAxis width={48} domain={[0,1]} ticks={[0,.25,.5,.75,1]} tickFormatter={percent} axisLine={false} tickLine={false} tick={{fontSize:12,fill:'var(--body)'}}/>
            <Tooltip formatter={(n:number)=>percent(n)} cursor={{fill:'var(--paper)'}}/>
            {keys.map(k=><Bar key={k} dataKey={k} name={modelNames[k]} fill={palette[k]} radius={[4,4,0,0]} maxBarSize={32} isAnimationActive={false}/>)}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="lab-summary">
        {keys.map(k=>{
          const t=m.models[k].test_metrics, r=t.per_class_report[active], matrix=t.confusion_matrix
          const hits=matrix[index][index], predicted=matrix.reduce((a,row)=>a+row[index],0)
          return <article key={k}>
            <div className="paired"><Network id={k}/><b>{hits} / {r.support} détectés</b></div>
            <div className="metric-list">
              {Object.entries(indicators).map(([key,title])=><div key={key}>{title}<b>{percent(r[key as Score])}</b></div>)}
            </div>
            <small>{r.support-hits} manqués · {predicted-hits} faux positifs{!predicted?' · Aucune prédiction de cette classe. Précision fixée à zéro.':''}</small>
          </article>
        })}
      </div>
    </div>
  </>
}

function Matrices({m,keys}:Selection){
  const [ratio,normalize]=useState(false)
  const [[i,j],pick]=useState([2,0])
  return <>
    <div className="paired lab-head"><h2>Matrices de confusion</h2>
      <div className="switch">
        <button aria-pressed={!ratio} onClick={()=>normalize(false)}>Effectifs</button>
        <button aria-pressed={ratio} onClick={()=>normalize(true)}>% par ligne</button>
      </div>
    </div>
    <div className={'grid '+(keys.length===2?'columns':'')}>
      {keys.map(k=>{
        const matrix=m.models[k].test_metrics.confusion_matrix
        return <div key={k}>
          <Network id={k}/>
          <table className="matrix" aria-label={'Matrice de confusion de '+modelNames[k]}>
            <thead><tr><th>Réel ↓<br/>Prédit →</th>{short.map(s=><th key={s}>{s}</th>)}</tr></thead>
            <tbody>{matrix.map((row,a)=><tr key={a}>
              <th scope="row">{short[a]}</th>
              {row.map((n,b)=>{
                const part=share(row,b)
                const value=ratio?(part===null?'—':percent(part)):n
                return <td key={b}><button aria-pressed={a===i&&b===j} className={a===b?'hit':n?'miss':''}
                  aria-label={short[a]+' classé '+short[b]+' · '+value} onClick={()=>pick([a,b])}>{value}</button></td>
              })}
            </tr>)}</tbody>
          </table>
        </div>
      })}
    </div>
    <div className="cell-readout" aria-live="polite">
      <b>{labels[classes[i]]} → {labels[classes[j]]}</b>
      {keys.map(k=>{
        const row=m.models[k].test_metrics.confusion_matrix[i]
        return <span key={k}>{modelNames[k]} · {row[j]} sur {row.reduce((a,b)=>a+b)}</span>
      })}
    </div>
    <small>Sélectionnez une case pour lire le même cas dans chaque matrice. La diagonale indique les réponses correctes.</small>
  </>
}

function Learning({m,keys}:Selection){
  const [loss,toggle]=useState(false)
  const [zoom,enlarge]=useState(false)
  const [epoch,go]=useState(m.models[keys[0]].training_meta.best_epoch)
  const max=Math.max(...keys.map(k=>m.models[k].training_meta.epochs_trained))
  const raw=keys.every(k=>m.models[k].history)
  const series:Series[]=loss?['train_loss','val_loss']:['val_acc','val_macro_f1']
  const names={train_loss:'Entraînement',val_loss:'Validation',val_acc:'Exactitude',val_macro_f1:'Macro-F1'}
  const data=raw?Array.from({length:max},(_,i)=>({epoch:i+1,...Object.fromEntries(
    keys.flatMap(k=>series.map(s=>[k+s,m.models[k].history?.[s][i]])))})):[]
  return <>
    <div className="paired lab-head"><h2>Courbes d’apprentissage</h2>
      <div className="switch">
        <button aria-pressed={!loss} onClick={()=>toggle(false)}>Validation</button>
        <button aria-pressed={loss} onClick={()=>toggle(true)}>Pertes</button>
      </div>
    </div>
    <div className="grid lab-split">
      <div>
        {raw?<ResponsiveContainer width="100%" height={300}>
          <LineChart data={data} margin={{left:0,right:16,top:8,bottom:6}} accessibilityLayer>
            <CartesianGrid vertical={false} stroke="var(--line)"/><XAxis dataKey="epoch" tick={{fontSize:12}} axisLine={false} tickLine={false}/><YAxis width={44} domain={loss?['auto','auto']:[0,1]} tick={{fontSize:12}} axisLine={false} tickLine={false}/>
            <Tooltip labelFormatter={x=>'Époque '+x}/><Legend wrapperStyle={{fontSize:12}}/>
            <ReferenceLine x={epoch} stroke="var(--ink)"/>
            {keys.flatMap(k=>series.map((s,i)=><Line key={k+s} name={modelNames[k]+' · '+names[s]}
              dataKey={k+s} stroke={palette[k]} strokeWidth={2.2} strokeDasharray={!i?'5 4':undefined} dot={false} isAnimationActive={false}/>))}
          </LineChart>
        </ResponsiveContainer>:<>
          {/* The archived Matplotlib figure stores two panels, with no numeric epoch log.
              Clip only the requested panel. Coordinates follow its labelled epoch axis. */}
          <div className="plot-scroll">
            <svg className={zoom?'zoom':''} viewBox={loss?'0 116 1339 914':'1339 116 1339 914'} role="img" aria-label={loss?'Pertes en entraînement et validation':'Exactitude et macro-F1 de validation'}>
              <image href={asset('training_curves.png')} width="2678" height="1030"/>
              <rect x={(loss?130:1465)+epoch*47-17} y="185" height="734" width="34" fill="#2563eb" opacity=".12"/>
            </svg>
          </div>
          <div className="paired"><button aria-pressed={zoom} onClick={()=>enlarge(!zoom)}>{zoom?'Réduire':'Agrandir'}</button>
            <a href={asset('training_curves.png')} target="_blank" rel="noreferrer">Figure originale ↗</a></div>
        </>}
      </div>
      <div>
        <label className="epoch">Époque {epoch} / {max}
          <input type="range" min={1} max={max} value={epoch} onChange={e=>go(+e.target.value)}/>
        </label>
        {keys.map(k=>{
          const info=m.models[k].training_meta
          return <div className="best" key={k}><Network id={k}/>
            <p>Meilleur macro-F1 de validation <b>{decimal(info.best_val_macro_f1)}</b></p>
            <button onClick={()=>go(info.best_epoch)}>Époque {info.best_epoch} sur {info.epochs_trained}</button>
          </div>
        })}
        {!raw&&<small>La figure archivée montre les deux réseaux. Le curseur repère une époque. Seuls les meilleurs scores ont été conservés sous forme numérique.</small>}
        {loss&&<small>{m.dataset_summary.grouping?'Les deux réseaux utilisent la même entropie croisée pondérée avec lissage des étiquettes. Les courbes sont issues des entraînements sélectionnés.':'La perte de ResNet-18 est pondérée. Les valeurs des deux réseaux ne se comparent pas directement.'}</small>}
      </div>
    </div>
  </>
}

function Technical({m}:{m:Model}){
  const d=m.dataset_summary, prep=m.preprocessing
  return <div className="lab-notes card">
    <h2>Protocole et limites scientifiques</h2>
    <details><summary>Architectures et prétraitement</summary>
      {networks.map(k=><p key={k}>{m.models[k].architecture_label}</p>)}
      <p>Images RGB · {prep.spatial_resolution} pixels · Redimensionnement bilinéaire sans recadrage. Après mise à l’échelle entre 0 et 1, normalisation ImageNet par canal.</p>
      <p>Moyennes [{prep.normalization.mean.join(', ')}] · Écarts-types [{prep.normalization.std.join(', ')}]</p>
    </details>
    <details><summary>Jeu de données et classes</summary>
      <p>Magnetic Tile Surface Defects · {d.total_images_used.toLocaleString('fr-FR')} images dont {d.split_sizes.train} en entraînement, {d.split_sizes.val} en validation et {d.split_sizes.test} en test.</p>
      {m.classes.map(c=><div className="paired" key={c.name}>
        <Badge value={c.name}/><span>{c.source_folders.join(', ')} · {d.target_class_counts[c.name]}</span>
      </div>)}
      <p>{m.mapping_note}</p>
    </details>
    <details><summary>Limites d’utilisation</summary>
      {d.grouping?<p>Le découpage sépare les groupes visuels : {d.grouping.cross_partition_flagged_pairs} des {d.grouping.flagged_pairs} paires signalées traversent les partitions. Les groupes ne sont pas des identifiants de pièces ou de lots physiques ; une validation externe reste nécessaire.</p>:<p>Le découpage historique sépare les fichiers. Des vues très proches apparaissent dans plusieurs partitions. Une validation sur des lots distincts reste nécessaire.</p>}
      {m.limitations.map(line=><p key={line}>{line}</p>)}
    </details>
    <details><summary>Calibration des scores</summary>
      {networks.map(k=>{
        const c=m.models[k].calibration
        return <p key={k}>{modelNames[k]} : {c?<>température {decimal(c.temperature)} (ajustée sur validation) · ECE test {decimal(c.test_before.ece_15)} avant / {decimal(c.test_after.ece_15)} après.</>:'scores softmax non calibrés.'}</p>
      })}
      <p>La confiance ne garantit pas la justesse de la prédiction sur des lots externes.</p>
    </details>
    <small>{m.ai_notice}</small>
  </div>
}

export function ModelPage(){
  const {data:m,pending}=useData<Model>('/model-info')
  const [selection,select]=useState<ModelKey|'both'>('both')
  const [tab,open]=useState(0)
  if(!m)return pending
  const keys=selection==='both'?networks:[selection]
  return <div className="model">
    <Heading title="Model Lab" tag={m.framework+' · Inspection avec '+modelNames[m.architecture]}>
      {tab!==3&&<div className="switch" role="group" aria-label="Sélection des modèles">
        <button aria-pressed={selection==='both'} onClick={()=>select('both')}>Comparer</button>
        {networks.map(k=><button key={k} aria-pressed={selection===k} onClick={()=>select(k)}>{modelNames[k]}</button>)}
      </div>}
    </Heading>
    {tab!==3&&<>
      <div className="lab-context"><Network id={keys[0]}/> <span>{m.dataset_summary.grouping?'Groupes visuels séparés · ':''}Test · {m.dataset_summary.split_sizes.test} images</span></div>
      <Kpis m={m} keys={keys}/>
    </>}
    <div className="lab-nav" role="group" aria-label="Vues du laboratoire">
      {tabs.map(([label,Icon],i)=><button key={label} aria-pressed={tab===i} onClick={()=>open(i)}><Icon size={16}/>{label}</button>)}
    </div>
    <section className="card lab-panel">
      {tab===0?<PerClass m={m} keys={keys}/>:tab===1?<Matrices m={m} keys={keys}/>:
        tab===2?<Learning key={selection} m={m} keys={keys}/>:<Playground available={m.comparison_available}/>}
    </section>
    <Technical m={m}/>
  </div>
}
