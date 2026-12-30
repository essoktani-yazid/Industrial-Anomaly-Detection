import {useState} from 'react'
import {ArrowUpRight, ScanLine, Clock3} from 'lucide-react'
import {ResponsiveContainer,BarChart,Bar,PieChart,Pie,Cell,XAxis,YAxis,Tooltip,CartesianGrid} from 'recharts'
import {classes,colors,labels,type Statistics,type Row,type Label} from '../types'
import {percent,stamp} from '../services/api'
import {Heading,Badge,Start,Export,useData} from '../components/shared'

export function Dashboard(){
  const {data:s,pending}=useData<Statistics>('/stats')
  if(!s)return pending
  const distribution=classes.map(k=>({name:labels[k],value:s.counts[k],color:colors[k]}))
  return <>
    <Heading tag="Suivi des inspections" title="Tableau de bord"><Start title="Nouvelle inspection"/></Heading>
    {!s.total?<div className="card empty">Aucune inspection enregistrée. Les statistiques apparaîtront après la première analyse.</div>:<>
      <div className="grid kpis">
        <div className="card kpi-total"><span>Inspections réalisées <ScanLine size={18} aria-hidden="true"/></span><strong>{s.total}</strong><small>Historique local</small></div>
        {classes.map(k=><a className={'card kpi-class '+k} key={k} href={"#historique/"+k} title={"Voir les inspections · "+labels[k]}><Badge value={k}/><strong>{s.counts[k]} <ArrowUpRight size={16}/></strong><small>{percent(s.counts[k]/s.total)} des inspections</small></a>)}
      </div>
      <div className="grid charts">
        <section className="card">
          <h2>Distribution des prédictions</h2>
          <div className="donut-wrap"><div className="donut-center" aria-hidden="true"><strong>{s.total}</strong><span>inspections</span></div><ResponsiveContainer width="100%" height={214}>
            <PieChart><Pie data={distribution} dataKey="value" innerRadius={74} outerRadius={92} paddingAngle={2} isAnimationActive={false}>
              {distribution.map(c=><Cell key={c.name} fill={c.color}/>)}
            </Pie><Tooltip cursor={{fill:"var(--paper)"}} contentStyle={{border:"1px solid var(--line)",borderRadius:10}}/></PieChart>
          </ResponsiveContainer></div>
          {classes.map(k=><div className="paired" key={k}><span className={'key '+k}>{labels[k]}</span><b>{s.counts[k]} · {percent(s.counts[k]/s.total)}</b></div>)}
        </section>
        <section className="card">
          <h2>Inspections par jour actif</h2>
          <ResponsiveContainer width="100%" height={259}>
            <BarChart data={s.timeline}>
              <CartesianGrid vertical={false} stroke="var(--grid)"/>
              <XAxis dataKey="day" tick={{fill:"var(--meta)"}} fontSize={12} tickFormatter={d=>d.split('-').reverse().join('/')} axisLine={false} tickLine={false}/>
              <YAxis tick={{fill:"var(--meta)",fontSize:12}} allowDecimals={false} width={30} axisLine={false} tickLine={false}/>
              <Bar dataKey="count" name="Inspections" maxBarSize={46} fill="var(--accent)" radius={[6,6,0,0]} isAnimationActive={false}/><Tooltip cursor={{fill:"var(--paper)"}} contentStyle={{border:"1px solid var(--line)",borderRadius:10}}/>
            </BarChart>
          </ResponsiveContainer>
          <div className="paired timing"><span><Clock3 size={16} aria-hidden="true"/> Temps de traitement moyen</span><b>{s.average_ms?.toFixed(1).replace('.',',')} ms</b></div>
        </section>
      </div>
      <p className="caption">Les compteurs portent sur les prédictions enregistrées, y compris les inspections répétées d’une même pièce.</p>
    </>}
  </>
}

export function Log({initial}:{initial?:string}){
  const [query,filter]=useState({q:'',label:classes.includes(initial as Label)?initial||'':'',start:'',end:''})
  const [offset,go]=useState(0)
  const search=new URLSearchParams(Object.entries(query).filter(([,v])=>v)).toString()
  const {data,pending}=useData<{total:number,items:Row[]}>('/history?limit=10&offset='+offset+'&'+search)
  function field(name:keyof typeof query){
    return {value:query[name],onChange:(e:React.ChangeEvent<HTMLInputElement|HTMLSelectElement>)=>{
      filter({...query,[name]:e.target.value});go(0)
    }}
  }
  return <>
    <Heading title="Historique des inspections" tag="Traçabilité"><Export query={search}/></Heading>
    <section className="card log">
      <div className="filters">
        <label>Rechercher<input type="search" maxLength={150} placeholder="Nom de fichier" {...field('q')}/></label>
        <label>Classe prédite<select {...field('label')}><option value="">Toutes les classes</option>
          {classes.map(k=><option key={k} value={k}>{labels[k]}</option>)}</select></label>
        <label>Du<input type="date" {...field('start')}/></label>
        <label>Au<input type="date" {...field('end')}/></label>
      </div>
      {search&&<button className="clear" onClick={()=>{filter({q:'',label:'',start:'',end:''});go(0)}}>Effacer les filtres</button>}
      {!data?pending:!data.total?<div className="empty">{search?'Aucune inspection pour ces critères.':'Aucune inspection enregistrée.'}</div>:<>
        <div className="table" tabIndex={0} aria-label="Liste des inspections"><table>
          <thead><tr>{['Image','Date et heure','Classe','Confiance','Durée','Avis','Détail'].map(t=><th key={t}>{t}</th>)}</tr></thead>
          <tbody>{data.items.map(r=><tr key={r.id}>
            <td><a href={'#resultats/'+r.id}>{r.filename}</a></td><td>{stamp(r.created_at)}</td>
            <td><Badge value={r.predicted_class}/></td><td>{percent(r.confidence)}</td>
            <td>{r.total_processing_time_ms.toFixed(1).replace('.',',')} ms</td>
            <td>{r.feedback_status?<span className={'review-state '+r.feedback_status}>{r.feedback_status==='correct'?'Validée':'Corrigée'}</span>:'—'}</td>
            <td><a aria-label={'Détail '+r.id} href={'#resultats/'+r.id}><ArrowUpRight size={18}/></a></td>
          </tr>)}</tbody>
        </table></div>
        <div className="paired pagination"><span>{offset+1} – {offset+data.items.length} sur {data.total}</span>
          <div className="actions"><button disabled={!offset} onClick={()=>go(offset-10)}>Précédent</button>
          <button disabled={offset+10>=data.total} onClick={()=>go(offset+10)}>Suivant</button></div>
        </div>
      </>}
    </section>
  </>
}

