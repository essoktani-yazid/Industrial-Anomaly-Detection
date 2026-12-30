import {useState, useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import {House, ScanLine, ClipboardCheck, LayoutDashboard, History, FlaskConical} from 'lucide-react'
import {api} from './services/api'
import {Home} from './pages/Home'
import {Inspect,Results} from './pages/Inspection'
import {ModelPage} from './pages/ModelLab'
import {Dashboard,Log} from './pages/Monitoring'
import './styles/theme.css'
import './style.css'
import './styles/workspace.css'

const menu = {
  accueil: 'Accueil', inspection: 'Inspection', resultats: 'Résultats',
  tableau: 'Tableau de bord', historique: 'Historique', modele: 'Modèle',
}

const menuIcons = {accueil:House, inspection:ScanLine, resultats:ClipboardCheck, tableau:LayoutDashboard, historique:History, modele:FlaskConical}

function App() {
  const [route,setRoute] = useState(location.hash)
  const [online,status] = useState<boolean>()
  const [page,id] = route.slice(1).split('/')
  const active = Object.hasOwn(menu,page) ? page as keyof typeof menu : 'accueil'
  useEffect(()=>{
    function change(){setRoute(location.hash);window.scrollTo(0,0)}
    window.addEventListener('hashchange',change)
    return ()=>window.removeEventListener('hashchange',change)
  },[])
  useEffect(()=>{
    function health(){
      api<{model_loaded:boolean}>('/health').then(data=>status(data.model_loaded)).catch(()=>status(false))
    }
    health()
    const timer=setInterval(health,30000)
    return ()=>clearInterval(timer)
  },[])
  useEffect(()=>{document.title=menu[active]+' · TileVision AI'},[active])
  return <>
    <a className="skip-link" href="#main-content" onClick={e=>{e.preventDefault();document.getElementById('main-content')?.focus()}}>Aller au contenu</a>
    <header><div className="shell topbar">
      <a href="#accueil" className="brand" aria-label="TileVision AI">
        <span className="mark" aria-hidden="true"><ScanLine size={23}/></span><span>TileVision<span className="brand-ai"> AI</span></span>
      </a>
      <nav aria-label="Navigation principale">
        {(Object.keys(menu) as (keyof typeof menu)[]).map(key=>{
          const Icon=menuIcons[key]
          return <a key={key} href={'#'+key} aria-current={active===key?'page':undefined}><Icon size={16} aria-hidden="true"/>{menu[key]}</a>
        })}
      </nav>
      <span role="status" className={'health '+(online?'on':'')}>
        <i/>{online===undefined?'Connexion…':online?'En ligne':'Hors ligne'}
      </span>
    </div></header>
    <main id="main-content" tabIndex={-1} className="shell" key={route}>
      {active==='inspection'?<Inspect sampleId={id}/>:active==='resultats'?<Results id={id||sessionStorage.getItem('last')}/>:
       active==='tableau'?<Dashboard/>:active==='historique'?<Log initial={id}/>:active==='modele'?<ModelPage/>:<Home/>}
    </main>
    <footer className="shell"><span>TileVision AI · ENSET Mohammedia</span><span>Aide à l’inspection par IA · Validation humaine nécessaire</span></footer>
  </>
}
createRoot(document.getElementById('root')!).render(<App/>)
