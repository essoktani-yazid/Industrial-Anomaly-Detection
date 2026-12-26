import {useEffect,useRef,useState} from 'react'
import {Upload} from 'lucide-react'
import {Badge} from '../components/shared'
import {api,percent,request,sample,validate} from '../services/api'
import {classes,colors,labels,type Comparison} from '../types'
import {modelNames,networks} from '../services/metrics'

export function Playground({available}:{available:boolean}){
  const [file,select]=useState<File>()
  const [preview,show]=useState('')
  const [busy,working]=useState(false)
  const [error,fail]=useState('')
  const [results,update]=useState<Comparison>()
  const input=useRef<HTMLInputElement>(null)
  useEffect(()=>{
    if(!file){show('');return}
    const url=URL.createObjectURL(file)
    show(url)
    return ()=>URL.revokeObjectURL(url)
  },[file])
  function choose(next?:File){
    if(!next)return
    update(undefined)
    const warning=validate(next)
    fail(warning)
    select(warning?undefined:next)
  }
  async function load(n:number){
    working(true)
    try{
      const blob=await (await request('/assets/exemple_'+n+'.jpg')).blob()
      choose(new File([blob],'exemple_'+n+'.jpg',{type:'image/jpeg'}))
    }catch(e){fail((e as Error).message);select(undefined);update(undefined)}
    finally{working(false)}
  }
  async function compare(){
    if(!file||busy)return
    working(true)
    fail('')
    update(undefined)
    try{
      const body=new FormData()
      body.append('file',file)
      update(await api<Comparison>('/compare',{method:'POST',body}))
    }catch(e){fail((e as Error).message)}
    finally{working(false)}
  }
  if(!available)return <p role="alert">Comparaison indisponible. Les deux modèles doivent être chargés au démarrage de l’API.</p>
  return <>
    <h2>Model Playground</h2>
    <div className="grid lab-split">
      <div>
        <input hidden type="file" ref={input} accept=".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff" onChange={e=>{choose(e.target.files?.[0]);e.target.value=''}}/>
        <button className="drop lab-drop" disabled={busy} onClick={()=>input.current?.click()}
          onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(!busy)choose(e.dataTransfer.files[0])}}>
          {preview?<img src={preview} alt="Image à comparer" onError={()=>show('')}/>:<Upload size={21}/>}
          <strong>{file?.name||'Importer ou déposer une image'}</strong>
          <small>{file?'Changer d’image':'JPG, PNG, WebP, BMP ou TIFF · 10 Mo maximum'}</small>
        </button>
        <div className="samples">{[1,2,3].map(n=><button key={n} disabled={busy} onClick={()=>load(n)}>
          <img src={sample(n)} alt=""/>Exemple 0{n}</button>)}</div>
        {error&&<p role="alert">{error}</p>}
        <button className="primary wide" disabled={!file||busy} onClick={compare}>{busy?'Traitement…':'Comparer les prédictions'}</button>
      </div>
      <div aria-live="polite">
        {results?<><h3>{results.baseline_cnn.predicted_class===results.resnet18_improved.predicted_class?
          'Les deux modèles concordent':'Les modèles divergent'}</h3>
          {networks.map(key=>{
            const r=results[key]
            return <div className="play-result" key={key}>
              <div className="paired"><b>{modelNames[key]}</b><Badge value={r.predicted_class}/></div>
              {classes.map(k=>{
                const score=r.top_3.find(item=>item.class_name===k)!.probability_percent
                return <div key={k} className="lab-score"><span>{labels[k]}</span>
                  <div className="track"><div style={{width:score+'%',background:colors[k]}}/></div>
                  <b>{percent(score/100)}</b></div>
              })}
              <small>Inférence · {r.inference_time_ms.toLocaleString('fr-FR')} ms</small>
            </div>
          })}</>:<div className="play-intro"><h3>Une image, deux prédictions</h3>
          <p>Choisissez un exemple ou une photo de tuile. Les deux réseaux reçoivent exactement les mêmes pixels normalisés.</p>
          <p>Comparez leurs trois scores et le temps d’inférence. Un score élevé ne garantit pas une bonne réponse.</p>
        </div>}
        <small>Scores issus des modèles actifs ; consulter le Model Lab pour la calibration. Cet essai ne modifie ni l’historique ni les statistiques.</small>
      </div>
    </div>
  </>
}
