import { Component, useEffect, useMemo, useRef, useState, FormEvent } from 'react'
import type { ErrorInfo, ReactNode } from 'react'
import { Link, NavLink, Route, Routes, useLocation, useNavigate, useParams } from 'react-router-dom'
import { Activity, ArrowLeft, ArrowRight, ArrowUpRight, Award, Bell, CalendarDays, Check, CheckCircle2, ChevronDown, ChevronRight, CircleAlert, Clock3, Footprints, Home, LayoutDashboard, FileText, LogIn, LogOut, Mail, Menu, Newspaper, Phone, Plus, Search, Shield, SlidersHorizontal, Table2, Trophy, Users, X } from 'lucide-react'
import { del, get, getToken, patch, post, postIdempotent, setToken } from './lib/api'
import { driveFileId, imageDisplayUrl, safeExternalUrl } from './lib/media'
import { HOUSE_NAMES } from './lib/types'
import type { Announcement, Event, Match, Overview, Performance, PublicContact, PublicFixture, Section, PageContentKind, User } from './lib/types'
import EventContentManager from './features/event-content/EventContentManager'
import { pageContentKinds, pageContentLabels, StructuredMetadata } from './features/event-content/metadata'

const categoryLabel: Record<string,string> = { PHYSICAL_SPORT:'Physical sports', ATHLETICS:'Athletics', CHESS:'Chess' }
const moduleNames: Record<string,string> = { OVERVIEW:'Overview', SCHEDULE:'Schedule & fixtures', RESULTS:'Results', POINTS_TABLE:'Points table', LEADERBOARD:'Leaderboard', ANNOUNCEMENTS:'Event updates', RULES:'Rules & regulations', CATEGORIES:'Categories', DRAWS:'Draws & brackets', PAIRINGS:'Pairings', STANDINGS:'Standings', ROUTE:'Route information', GALLERY:'Gallery', VENUES:'Venue information', PARTICIPANTS:'Participants' }
const allModules = ['OVERVIEW','SCHEDULE','RESULTS','POINTS_TABLE','LEADERBOARD','ANNOUNCEMENTS','RULES','CATEGORIES','ROUTE','GALLERY','VENUES','PARTICIPANTS']
const departmentPublisherRoles = ['CORE','DEPUTY_CORE','SUPER_COORDINATOR','COORDINATOR']
const departmentRoleLabels:Record<string,string> = {CORE:'Sports Core',DEPUTY_CORE:'Sports Deputy Core',SUPER_COORDINATOR:'Super Coordinator',COORDINATOR:'Coordinator',VOLUNTEER:'Volunteer'}
const displayRole=(role:string|null|undefined)=>role?(departmentRoleLabels[role]||role.replaceAll('_',' ').toLowerCase()):'Event team'

const permissionOptions = [{id:'view',label:'View event'}, {id:'edit_content',label:'Edit event page'}, {id:'manage_fixtures',label:'Manage fixtures'}, {id:'submit_results',label:'Submit results'}, {id:'approve_results',label:'Approve results'}, {id:'publish',label:'Publish updates/results'}, {id:'manage_announcements',label:'Manage announcements'}, {id:'manage_sections',label:'Manage custom sections'}, {id:'manage_event_team',label:'Manage event volunteers'}]
const rolePermissions:Record<string,string[]> = {SUPER_COORDINATOR:['view','edit_content','manage_fixtures','submit_results','approve_results','publish','manage_announcements','manage_sections','manage_event_team'],COORDINATOR:['view','edit_content','manage_fixtures','submit_results','manage_announcements','manage_sections'],VOLUNTEER:['view','submit_results'],EVENT_HEAD:['view','edit_content','manage_fixtures','submit_results','approve_results','publish','manage_announcements','manage_sections','manage_event_team'],EVENT_DEPUTY_HEAD:['view','edit_content','manage_fixtures','submit_results','approve_results','publish','manage_announcements','manage_sections','manage_event_team'],EVENT_VOLUNTEER:['view','submit_results']}

class AppErrorBoundary extends Component<{children:ReactNode},{error:Error|null}> {
  state:{error:Error|null}={error:null}
  static getDerivedStateFromError(error:Error){return {error}}
  componentDidCatch(error:Error,info:ErrorInfo){console.error('Application render failed:',error,info.componentStack)}
  render(){
    if(this.state.error)return <main className="app-error-screen" role="alert"><div><CircleAlert size={24}/><h1>Something went wrong</h1><p>The page stopped while rendering. Reload to try again.</p><button type="button" className="button button-dark" onClick={()=>window.location.reload()}>Reload page <ArrowRight size={15}/></button></div></main>
    return this.props.children
  }
}

function App() {
  return <AppErrorBoundary><>
    <NetworkStatus/>
    <Routes>
    <Route path="/" element={<PublicHome/>}/>
    <Route path="/announcements" element={<PublicAnnouncementsPage/>}/>
    <Route path="/contact" element={<PublicContactPage/>}/>
    <Route path="/events/:slug" element={<PublicEventPage/>}/>
    <Route path="/matches/:matchId" element={<PublicMatchPage/>}/>
    <Route path="/admin" element={<AdminLogin/>}/>
    <Route path="/manage/*" element={<AdminDashboard/>}/>
    <Route path="*" element={<NotFound/>}/>
    </Routes>
  </></AppErrorBoundary>
}

function NetworkStatus() {
  const [online,setOnline]=useState(typeof navigator === 'undefined' ? true : navigator.onLine)
  useEffect(()=>{const on=()=>setOnline(true);const off=()=>setOnline(false);window.addEventListener('online',on);window.addEventListener('offline',off);return()=>{window.removeEventListener('online',on);window.removeEventListener('offline',off)}},[])
  return online ? null : <div className="network-status" role="status"><span/> You are offline. Live updates are paused until your connection returns.</div>
}

function PublicHeader() {
  const [menuOpen,setMenuOpen]=useState(false)
  const closeMenu=()=>setMenuOpen(false)
  useEffect(()=>{
    if(!menuOpen)return
    const previousOverflow=document.body.style.overflow
    const onKeyDown=(event:KeyboardEvent)=>{if(event.key==='Escape')closeMenu()}
    document.body.style.overflow='hidden'
    window.addEventListener('keydown',onKeyDown)
    return()=>{document.body.style.overflow=previousOverflow;window.removeEventListener('keydown',onKeyDown)}
  },[menuOpen])
  return <>
    <header className="public-header">
      <Link to="/" className="brand" aria-label="Paradox Sports home" onClick={closeMenu}><img className="brand-logo" src="/icons/paradox-logo.png" alt="" /><span>PARADOX <b>SPORTS</b></span></Link>
      <nav className="public-primary-nav" aria-label="Public navigation">
        <a href="/#match-centre">Fixtures</a>
        <a href="/#competitions">Sports</a>
        <Link to="/announcements">Updates</Link>
        <Link to="/contact">Contact</Link>
        <Link to="/admin" className="admin-link">Staff sign in <ArrowUpRight size={14}/></Link>
      </nav>
      <span className="public-header-context">SPORTS UPDATES · 2027</span>
      <button type="button" className="public-menu-toggle" aria-label={menuOpen?'Close site menu':'Open site menu'} aria-expanded={menuOpen} aria-controls="public-mobile-menu" onClick={()=>setMenuOpen(open=>!open)}>{menuOpen?<X size={20}/>:<Menu size={20}/>}</button>
    </header>
    {menuOpen&&<><button type="button" className="public-nav-backdrop" aria-label="Close site menu" onClick={closeMenu}/><nav id="public-mobile-menu" className="public-mobile-menu" aria-label="Mobile site navigation">
      <a href="/#match-centre" onClick={closeMenu}><CalendarDays size={18}/><span><b>Fixtures & results</b><small>Live scores and schedules</small></span><ArrowRight size={16}/></a>
      <a href="/#competitions" onClick={closeMenu}><Trophy size={18}/><span><b>Sports & events</b><small>Browse competitions</small></span><ArrowRight size={16}/></a>
      <Link to="/announcements" onClick={closeMenu}><Newspaper size={18}/><span><b>Sports updates</b><small>Notices from event teams</small></span><ArrowRight size={16}/></Link>
      <Link to="/contact" onClick={closeMenu}><Mail size={18}/><span><b>Contact the Sports Department</b><small>Get help with an event or the portal</small></span><ArrowRight size={16}/></Link>
      <Link to="/admin" onClick={closeMenu}><Users size={18}/><span><b>Staff sign in</b><small>Event and department management</small></span><ArrowUpRight size={16}/></Link>
    </nav></>}
  </>
}
function PublicFooter() { return <footer className="public-footer"><span>SPORTS AT PARADOX 2027</span><span>Official sports information portal · IIT Madras BS</span><Link to="/contact">Contact Sports Department</Link><Link to="/admin">Staff sign in <ArrowUpRight size={13}/></Link></footer> }

function PublicBottomNav() {
  const navigate=useNavigate()
  const location=useLocation()
  const goToSection=(id:string)=>{navigate(`/#${id}`);window.setTimeout(()=>document.getElementById(id)?.scrollIntoView({behavior:'smooth',block:'start'}),100)}
  return <nav className="public-bottom-nav" aria-label="Sports portal navigation">
    <NavLink to="/" end className={({isActive})=>isActive&&!location.hash?'active':''}><Home size={18}/><span>Home</span></NavLink>
    <button type="button" className={location.pathname==='/'&&location.hash==='#match-centre'?'active':''} onClick={()=>goToSection('match-centre')}><CalendarDays size={18}/><span>Fixtures</span></button>
    <button type="button" className={location.pathname==='/'&&location.hash==='#competitions'?'active':''} onClick={()=>goToSection('competitions')}><Trophy size={18}/><span>Sports</span></button>
    <NavLink to="/announcements" className={({isActive})=>isActive?'active':''}><Newspaper size={18}/><span>Updates</span></NavLink>
    <NavLink to="/contact" className={({isActive})=>isActive?'active':''}><Mail size={18}/><span>Contact</span></NavLink>
  </nav>
}

function PublicHome() {
  const [events,setEvents] = useState<Event[]>([])
  const [updates,setUpdates] = useState<Announcement[]>([])
  const [fixtures,setFixtures] = useState<PublicFixture[]>([])
  const [loading,setLoading] = useState(true)
  const [eventsError,setEventsError] = useState('')
  const [updatesError,setUpdatesError] = useState('')
  const [fixturesError,setFixturesError] = useState('')
  const [query,setQuery] = useState('')
  const [activeSport,setActiveSport] = useState('ALL')
  const [fixtureTab,setFixtureTab] = useState('UPCOMING')
  const [activeHouse,setActiveHouse] = useState('ALL')
  const [fixtureLimit,setFixtureLimit] = useState(12)
  const [fixtureHasMore,setFixtureHasMore] = useState(false)
  const [loadingMoreFixtures,setLoadingMoreFixtures] = useState(false)
  const [loadMoreError,setLoadMoreError] = useState('')
  useEffect(()=>{
    let active = true
    const refresh = async (initial = false) => {
      try {
        const home = await get<{events:Event[];announcements:Announcement[];fixtures:PublicFixture[];fixture_has_more?:boolean;announcement_has_more?:boolean}>('/public/home')
        if (!active) return
        setEvents(home.events);setUpdates(home.announcements);setFixtures(home.fixtures)
        setFixtureHasMore(home.fixture_has_more ?? home.fixtures.length===100)
        setEventsError('');setUpdatesError('');setFixturesError('')
      } catch (err) {
        if (active && initial) {
          const message=(err as Error).message
          setEventsError(message);setUpdatesError(message);setFixturesError(message)
        }
      } finally {
        if (active && initial) setLoading(false)
      }
    }
    void refresh(true)
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') void refresh(false)
    }, 20000)
    const onVisible = () => { if (document.visibilityState === 'visible') void refresh(false) }
    const onDataChange = () => { if (document.visibilityState === 'visible') void refresh(false) }
    document.addEventListener('visibilitychange', onVisible)
    window.addEventListener('sports:data-change', onDataChange)
    window.addEventListener('sports:server-change', onDataChange)
    return () => { active = false; window.clearInterval(timer); document.removeEventListener('visibilitychange', onVisible); window.removeEventListener('sports:data-change', onDataChange); window.removeEventListener('sports:server-change', onDataChange) }
  },[])
  const sports = useMemo(()=>Array.from(new Set(events.map(e=>e.sport_type.trim()).filter(Boolean))).sort((a,b)=>a.localeCompare(b)),[events])
  const filteredEvents = useMemo(()=>events.filter(e=>`${e.name} ${e.sport_type} ${e.category}`.toLowerCase().includes(query.toLowerCase())&&(activeSport==='ALL'||e.sport_type===activeSport||e.category===activeSport)),[events,query,activeSport])
  const sportFixtures = useMemo(()=>activeSport==='ALL'?fixtures:fixtures.filter(f=>f.sport_type===activeSport||f.category===activeSport),[fixtures,activeSport])
  const selectedFixtures = useMemo(()=>activeHouse==='ALL'?sportFixtures:sportFixtures.filter(f=>f.competition_mode==='INTER_HOUSE'&&(f.participant_a_house===activeHouse||f.participant_b_house===activeHouse||f.participant_a===activeHouse||f.participant_b===activeHouse)),[sportFixtures,activeHouse])
  const liveFixtures = useMemo(()=>selectedFixtures.filter(f=>['LIVE','IN_PROGRESS'].includes(f.status.toUpperCase())),[selectedFixtures])
  const visibleFixtures = useMemo(()=>{
    const now = new Date(); const today = new Date(now.getFullYear(),now.getMonth(),now.getDate()).getTime()
    const dayBefore = today - 86400000
    const byDate = (f:PublicFixture)=>f.scheduled_at?new Date(f.scheduled_at).getTime():null
    return selectedFixtures.filter(f=>{
      const status=f.status.toUpperCase(); const date=byDate(f)
      if(fixtureTab==='LIVE') return ['LIVE','IN_PROGRESS'].includes(status)
      if(fixtureTab==='TODAY') return date!==null&&date>=today&&date<today+86400000&&!['COMPLETED','CANCELLED'].includes(status)
      if(fixtureTab==='YESTERDAY') return date!==null&&date>=dayBefore&&date<today
      if(fixtureTab==='RESULTS') return status==='COMPLETED'&&f.result_state==='PUBLISHED'
      return !['COMPLETED','CANCELLED','LIVE','IN_PROGRESS'].includes(status)&&(date===null||date>=today)
    }).sort((a,b)=>{
      const da=byDate(a)??Number.MAX_SAFE_INTEGER, db=byDate(b)??Number.MAX_SAFE_INTEGER
      return da-db
    })
  },[selectedFixtures,fixtureTab])
  useEffect(()=>setFixtureLimit(12),[fixtureTab,activeSport,activeHouse])
  async function loadMoreFixtures() {
    if (loadingMoreFixtures || !fixtureHasMore) return
    setLoadingMoreFixtures(true);setLoadMoreError('')
    try {
      const next = await get<PublicFixture[]>(`/public/fixtures?limit=100&offset=${fixtures.length}`)
      setFixtures(current => {
        const seen = new Set(current.map(item => item.id))
        return [...current, ...next.filter(item => !seen.has(item.id))]
      })
      setFixtureHasMore(next.length===100)
      setFixtureLimit(limit=>limit+12)
    } catch (err) {
      setLoadMoreError((err as Error).message)
    } finally {
      setLoadingMoreFixtures(false)
    }
  }
  const categories = ['PHYSICAL_SPORT','ATHLETICS','CHESS']
  const setSport=(sport:string)=>{setActiveSport(sport);document.getElementById('match-centre')?.scrollIntoView({behavior:'smooth',block:'start'})}
  return <div className="public-shell"><PublicHeader/>
    <main className="sports-home">
      <section className="sports-quick-nav" aria-label="Sports categories">
        <button type="button" className={`sport-pill ${activeSport==='ALL'?'active':''}`} onClick={()=>setSport('ALL')} aria-pressed={activeSport==='ALL'}>All sports</button>
        {sports.map(sport=><button type="button" className={`sport-pill ${activeSport===sport?'active':''}`} key={sport} onClick={()=>setSport(sport)} aria-pressed={activeSport===sport}>{sport}</button>)}
      </section>
      <div className="home-context"><span className="home-context-kicker"><i className="live-dot"/> Official sports centre</span><span className="home-context-season">PARADOX · 2027</span></div>
      <section className="match-centre-section section-pad" id="match-centre">
        <div className="section-heading match-centre-heading"><div><div className="eyebrow dark-eyebrow">Fixtures and results</div><h2>Match centre</h2></div><div className="match-centre-count"><b>{fixtures.length}</b><span>fixtures loaded · updates automatically</span></div></div>
        {liveFixtures.length>0&&fixtureTab!=='LIVE'&&<div className="live-match-block"><div className="live-section-title"><span><i className="live-pulse"/> Live now</span><small>{liveFixtures.length} {liveFixtures.length===1?'match':'matches'}</small></div><div className="live-match-grid">{liveFixtures.slice(0,3).map(f=><PublicMatchCard match={f} key={f.id} live/>)}</div></div>}
        {sportFixtures.some(f=>f.competition_mode==='INTER_HOUSE')&&<div className="house-filter-row"><label htmlFor="house-fixture-filter">Filter by house</label><select id="house-fixture-filter" value={activeHouse} onChange={e=>setActiveHouse(e.target.value)}><option value="ALL">All houses</option>{HOUSE_NAMES.map(h=><option key={h} value={h}>{h}</option>)}</select></div>}
        <div className="fixture-tabs" role="group" aria-label="Fixture date filter">
          {[{id:'YESTERDAY',label:'Yesterday'},{id:'TODAY',label:'Today'},{id:'UPCOMING',label:'Upcoming'},{id:'RESULTS',label:'Results'},{id:'LIVE',label:'Live'}].map(t=><button type="button" key={t.id} aria-pressed={fixtureTab===t.id} className={fixtureTab===t.id?'active':''} onClick={()=>setFixtureTab(t.id)}>{t.label}{t.id==='LIVE'&&liveFixtures.length>0&&<span className="tab-live-count">{liveFixtures.length}</span>}</button>)}
        </div>
        {loading?<div className="loading-block">Loading fixtures <span className="loader"/></div>:fixturesError?<div className="error-block">{fixturesError}<p>Fixtures will retry automatically when the connection is available.</p></div>:visibleFixtures.length?<><div className="match-list">{visibleFixtures.slice(0,fixtureLimit).map(f=><PublicMatchCard match={f} key={f.id} live={['LIVE','IN_PROGRESS'].includes(f.status.toUpperCase())}/>)}</div>{(visibleFixtures.length>fixtureLimit||fixtureHasMore)&&<button type="button" className="button button-light fixtures-more-button" disabled={loadingMoreFixtures} onClick={()=>visibleFixtures.length>fixtureLimit?setFixtureLimit(limit=>limit+12):void loadMoreFixtures()}>{loadingMoreFixtures?'Loading fixtures…':visibleFixtures.length>fixtureLimit?<>Show more fixtures <span>({visibleFixtures.length-fixtureLimit} loaded)</span></>:'Load more fixtures'}</button>}{loadMoreError&&<div className="form-error">{loadMoreError}</div>}</>:<div className="match-empty"><div className="match-empty-icon"><CalendarDays size={20}/></div><b>{fixtureTab==='LIVE'?'No live matches right now':fixtureTab==='RESULTS'?'No published results yet':fixtureTab==='TODAY'?'No matches scheduled today':fixtureTab==='YESTERDAY'?'No fixtures from yesterday':'No upcoming fixtures published yet'}</b><p>Event teams will publish confirmed fixtures and results here.</p>{fixtureHasMore&&<button type="button" className="mini-action" disabled={loadingMoreFixtures} onClick={()=>void loadMoreFixtures()}>{loadingMoreFixtures?'Loading fixtures…':'Load more fixtures'}</button>}</div>}
      </section>
      <section className="section-pad competitions-section" id="competitions"><div className="section-heading"><div><div className="eyebrow dark-eyebrow">Explore competitions</div><h2>Choose your sport</h2></div><div className="section-aside">Open an event for its full schedule, standings and updates.</div></div>
        <div className="search-row"><div className="search-box"><Search size={17}/><input aria-label="Search sports and events" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search sports or events..."/></div><span className="count-label">{filteredEvents.length} events</span></div>
        <div className="category-filter" role="group" aria-label="Filter competition type">
          {[{id:'ALL',label:'All'},{id:'PHYSICAL_SPORT',label:'Physical sports'},{id:'ATHLETICS',label:'Athletics'},{id:'CHESS',label:'Chess'}].map(item=><button key={item.id} type="button" className={activeCategoryForSport(item.id,activeSport)?'filter-chip active':'filter-chip'} aria-pressed={activeCategoryForSport(item.id,activeSport)} onClick={()=>{setActiveSport(item.id==='ALL'?'ALL':item.id);if(item.id!=='ALL')setQuery('')}}>{item.label}</button>)}
        </div>
        {loading?<div className="loading-block">Loading competitions <span className="loader"/></div>:eventsError?<div className="error-block">{eventsError}<p>Competitions will retry automatically when the connection is available.</p></div>:categories.map(cat=>{const group=filteredEvents.filter(e=>e.category===cat);if(!group.length)return null;return <div className="category-group" key={cat}><div className="category-title"><span>{categoryLabel[cat]}</span><span>{group.length} competitions</span></div><div className="event-grid">{group.map(event=><EventCard event={event} key={event.id}/>)}</div></div>})}
        {!loading&&!eventsError&&events.length===0&&<div className="empty-state public-empty-state"><b>No competitions published yet.</b><p>The Sports Department will add event information and fixtures here.</p></div>}{!loading&&!eventsError&&events.length>0&&filteredEvents.length===0&&<div className="empty-state"><b>No competitions found.</b><p>Try another search or clear the selected category.</p><button type="button" className="mini-action" onClick={()=>{setQuery('');setActiveSport('ALL')}}>Clear filters</button></div>}
      </section>
      <section className="updates-section section-pad" id="updates"><div className="section-heading"><div><div className="eyebrow dark-eyebrow">From the organisers</div><h2>Latest updates</h2></div><Link className="text-link" to="/announcements">All sports updates <ArrowRight size={15}/></Link></div><div className="updates-list">{updatesError?<div className="error-block">{updatesError}<p>Sports updates will retry automatically when the connection is available.</p></div>:updates.length?updates.slice(0,5).map(u=><div className="update-row" key={`${u.scope||'EVENT'}-${u.id}`}><div className="update-main"><div className="update-meta">{u.event_name||'Sports Department'} <span>·</span> {new Date(u.created_at).toLocaleDateString('en-IN',{day:'2-digit',month:'short'})}</div><h3>{u.title}</h3><p>{u.body}</p></div><span className={`priority-pill ${u.priority.toLowerCase()}`}>{u.priority.toLowerCase()}</span>{u.scope==='GENERAL'?<Link to="/contact" aria-label="Contact Sports Department"><ArrowUpRight/></Link>:<Link to={`/events/${u.event_slug}`} aria-label="Open event"><ArrowUpRight/></Link>}</div>):<div className="no-updates">No sports updates have been published yet. Check back for notices from event teams.</div>}</div></section>
    </main><PublicFooter/><PublicBottomNav/></div>
}
function PublicAnnouncementsPage() {
  const [items,setItems]=useState<Announcement[]>([])
  const [events,setEvents]=useState<Event[]>([])
  const [query,setQuery]=useState('')
  const [debouncedQuery,setDebouncedQuery]=useState('')
  const [priority,setPriority]=useState('')
  const [eventId,setEventId]=useState(()=>new URLSearchParams(window.location.search).get('event_id')||'')
  const [scope,setScope]=useState(()=>new URLSearchParams(window.location.search).get('scope')|| (new URLSearchParams(window.location.search).has('event_id')?'EVENT':'ALL'))
  const [loading,setLoading]=useState(true)
  const [loadingMore,setLoadingMore]=useState(false)
  const [hasMore,setHasMore]=useState(false)
  const [error,setError]=useState('')
  useEffect(()=>{let active=true;void get<Event[]>('/public/events').then(rows=>{if(active)setEvents(rows)}).catch(()=>{});return()=>{active=false}},[])
  useEffect(()=>{const timer=window.setTimeout(()=>setDebouncedQuery(query.trim()),250);return()=>window.clearTimeout(timer)},[query])
  useEffect(()=>{
    let active=true
    const params=new URLSearchParams({limit:'31',offset:'0'})
    if(debouncedQuery)params.set('q',debouncedQuery)
    if(priority)params.set('priority',priority)
    if(eventId)params.set('event_id',eventId)
    if(scope!=='ALL')params.set('scope',scope)
    setLoading(true);setError('');setItems([])
    void get<Announcement[]>(`/public/announcements?${params.toString()}`).then(rows=>{
      if(active){setItems(rows.slice(0,30));setHasMore(rows.length>30)}
    }).catch(err=>{if(active)setError((err as Error).message)}).finally(()=>{if(active)setLoading(false)})
    return()=>{active=false}
  },[debouncedQuery,priority,eventId,scope])
  async function loadMore(){
    if(loadingMore||!hasMore)return
    const params=new URLSearchParams({limit:'31',offset:String(items.length)})
    if(debouncedQuery)params.set('q',debouncedQuery)
    if(priority)params.set('priority',priority)
    if(eventId)params.set('event_id',eventId)
    if(scope!=='ALL')params.set('scope',scope)
    setLoadingMore(true);setError('')
    try{const rows=await get<Announcement[]>(`/public/announcements?${params.toString()}`);setItems(current=>[...current,...rows.slice(0,30)]);setHasMore(rows.length>30)}catch(err){setError((err as Error).message)}finally{setLoadingMore(false)}
  }
  return <div className="public-shell"><PublicHeader/><main className="announcement-archive">
    <div className="archive-intro"><div className="eyebrow dark-eyebrow">Sports Department · Paradox 2027</div><h1>Sports updates</h1><p>Important notices from the Sports Department and event teams.</p><Link className="back-link" to="/"><ArrowLeft size={15}/> Back to sports home</Link></div>
    <section className="archive-panel" aria-label="Sports updates archive">
      <div className="archive-toolbar"><label className="search-box"><Search size={17}/><input type="search" aria-label="Search sports updates" placeholder="Search sports updates" value={query} onChange={e=>setQuery(e.target.value)}/></label>
        <label>Source<select value={scope} onChange={e=>{setScope(e.target.value);if(e.target.value==='GENERAL')setEventId('')}}><option value="ALL">All updates</option><option value="GENERAL">Department updates</option><option value="EVENT">Event updates</option></select></label>
        <label>Priority<select value={priority} onChange={e=>setPriority(e.target.value)}><option value="">All priorities</option><option value="URGENT">Urgent</option><option value="IMPORTANT">Important</option><option value="NORMAL">Normal</option></select></label>
        <label>Event<select value={eventId} onChange={e=>{setEventId(e.target.value);if(e.target.value)setScope('EVENT')}}><option value="">All events</option>{events.map(event=><option key={event.id} value={event.id}>{event.name}</option>)}</select></label>
      </div>
      {loading?<div className="loading-block">Loading sports updates <span className="loader"/></div>:error&&!items.length?<div className="error-block">{error}</div>:items.length?<div className="archive-list">{items.map(item=><article className="archive-announcement" key={`${item.scope||'EVENT'}-${item.id}`}><div className="archive-announcement-meta"><span>{item.event_name||'Sports Department'}</span><span>·</span><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleDateString('en-IN',{day:'2-digit',month:'long',year:'numeric'})}</time><span className={`priority-pill ${item.priority.toLowerCase()}`}>{item.priority.toLowerCase()}</span></div><h2>{item.title}</h2><p>{item.body}</p>{item.scope==='GENERAL'?<Link to="/contact">Contact Sports Department <ArrowUpRight size={14}/></Link>:item.event_slug&&<Link to={`/events/${item.event_slug}`}>View event <ArrowUpRight size={14}/></Link>}</article>)}</div>:<div className="inline-empty">No updates match these filters. Try clearing a filter or changing your search.</div>}
      {error&&items.length>0&&<div className="form-error">{error}</div>}
      {hasMore&&<button type="button" className="button button-dark archive-more" disabled={loadingMore} onClick={()=>void loadMore()}>{loadingMore?'Loading…':'Load more updates'} <ChevronDown size={15}/></button>}
    </section>
  </main><PublicFooter/><PublicBottomNav/></div>
}

function PublicContactPage() {
  const [contacts,setContacts]=useState<PublicContact[]>([])
  const [loading,setLoading]=useState(true)
  const [error,setError]=useState('')
  const departmentEmail='sports@iitmparadox.org'
  useEffect(()=>{let active=true;void get<{department_email?:string;contacts:PublicContact[]}>('/public/contacts').then(result=>{if(active)setContacts(result.contacts||[])}).catch(err=>{if(active)setError((err as Error).message)}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[])
  return <div className="public-shell"><PublicHeader/><main className="contact-page">
    <section className="contact-hero"><div className="eyebrow">SPORTS DEPARTMENT · IIT MADRAS BS</div><h1>Here to help.</h1><p>Need help with a fixture, result, event page, or something else? Contact the right team below.</p><a className="button button-lime contact-primary-action" href={`mailto:${departmentEmail}`}><Mail size={17}/> Email the Sports Department <ArrowUpRight size={15}/></a></section>
    <section className="contact-main-grid"><article className="department-contact-card"><span className="contact-card-icon"><Mail size={19}/></span><span className="eyebrow dark-eyebrow">General support</span><h2>Sports Department</h2><p>For portal issues, general questions, or help finding the right event contact.</p><a href={`mailto:${departmentEmail}`} className="contact-email">{departmentEmail} <ArrowUpRight size={15}/></a><span className="contact-note">For event-specific questions, use the contact details listed on that event page.</span></article>
      <div className="contact-directory"><div className="contact-directory-heading"><div><span className="eyebrow dark-eyebrow">The people behind the portal</span><h2>Sports team contacts</h2></div><Link to="/#competitions" className="text-link">Browse events <ArrowRight size={14}/></Link></div>
        {loading?<div className="inline-empty">Loading team contacts…</div>:error?<div className="inline-empty">The team directory is temporarily unavailable. Email <a href={`mailto:${departmentEmail}`}>{departmentEmail}</a> for help.</div>:contacts.length?<div className="contact-people-grid">{contacts.map(contact=><article className="contact-person-card" key={contact.id}><span className="contact-person-initials">{contact.name.split(/\s+/).filter(Boolean).slice(0,2).map(part=>part[0]).join('').toUpperCase()}</span><div className="contact-person-details"><h3>{contact.name}</h3>{contact.title&&<p>{contact.title}</p>}<div className="contact-person-actions">{contact.email&&<a href={`mailto:${contact.email}`}><Mail size={14}/>{contact.email}</a>}{contact.phone&&<a href={`tel:${contact.phone.replace(/[^+\d]/g,'')}`}><Phone size={14}/>{contact.phone}</a>}</div></div></article>)}</div>:<div className="contact-empty-state"><Users size={20}/><div><b>Contact details are being updated.</b><p>Email the Sports Department and we’ll direct your question to the right person.</p></div></div>}
      </div></section>
    <section className="contact-next-step"><div><span className="eyebrow dark-eyebrow">Looking for a competition contact?</span><h2>Start with the event page.</h2><p>Event pages list the coordinators responsible for that sport and its schedule.</p></div><Link to="/#competitions" className="button button-dark">Explore competitions <ArrowRight size={15}/></Link></section>
  </main><PublicFooter/><PublicBottomNav/></div>
}

function PublicMatchPage() {
  const {matchId=''}=useParams()
  const [match,setMatch]=useState<PublicFixture|null>(null)
  const [loading,setLoading]=useState(true)
  const [error,setError]=useState('')
  useEffect(()=>{
    let active = true
    setLoading(true); setError(''); setMatch(null)
    const refresh = async (initial = false) => {
      try {
        const value = await get<PublicFixture>(`/public/matches/${matchId}`)
        if (active) { setMatch(value); setError('') }
      } catch (err) {
        if (active && initial) setError((err as Error).message)
      } finally {
        if (active && initial) setLoading(false)
      }
    }
    void refresh(true)
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') void refresh(false) }, 15000)
    const onVisible=()=>{if(document.visibilityState==='visible')void refresh(false)}
    const onDataChange=()=>{if(document.visibilityState==='visible')void refresh(false)}
    document.addEventListener('visibilitychange',onVisible)
    window.addEventListener('sports:data-change',onDataChange)
    window.addEventListener('sports:server-change',onDataChange)
    return () => { active = false; window.clearInterval(timer); document.removeEventListener('visibilitychange',onVisible); window.removeEventListener('sports:data-change',onDataChange); window.removeEventListener('sports:server-change',onDataChange) }
  },[matchId])
  if(loading)return <div className="public-shell"><PublicHeader/><div className="loading-block page-loading">Loading match <span className="loader"/></div><PublicBottomNav/></div>
  if(error||!match)return <div className="public-shell"><PublicHeader/><div className="not-found"><h1>Match not found.</h1><p>{error||'This match is not available.'}</p><Link className="button button-lime" to="/">Back to match centre</Link></div><PublicBottomNav/></div>
  const rawStatus=match.status.toUpperCase()
  const live=['LIVE','IN_PROGRESS'].includes(rawStatus)
  const published=match.result_state==='PUBLISHED'
  const scoreValues=published?Object.values(match.score||{}).filter(v=>v!==null&&v!==undefined).map(String):[]
  const scheduled=match.scheduled_at?new Date(match.scheduled_at):null
  const date=scheduled&&!Number.isNaN(scheduled.getTime())?scheduled.toLocaleDateString('en-IN',{weekday:'long',day:'2-digit',month:'long',year:'numeric'}):'Schedule to be announced'
  const time=scheduled&&!Number.isNaN(scheduled.getTime())?scheduled.toLocaleTimeString('en-IN',{hour:'numeric',minute:'2-digit'}):'Time to be announced'
  const state=live?'LIVE':rawStatus==='COMPLETED'?'FINAL':rawStatus==='POSTPONED'?'POSTPONED':rawStatus==='CANCELLED'?'CANCELLED':'UPCOMING'
  return <div className="public-shell"><PublicHeader/><main className="match-detail-page">
    <div className="match-detail-toolbar"><Link to="/" className="back-to-matches"><ArrowLeft size={16}/> Match centre</Link><span className={`match-detail-state ${state.toLowerCase()}`}>{live&&<i/>}{state}</span></div>
    <section className={`match-detail-scoreboard ${live?'is-live':''}`}>
      <div className="match-detail-heading"><span>{match.event_name} · {match.round_name||match.category_name||match.sport_type}</span><h1>{match.title}</h1></div>
      <div className="match-detail-teams">
        <div className="match-detail-team"><span className="team-crest team-crest-large">{shortTeamName(match.participant_a)}</span><b>{match.participant_a}</b>{match.competition_mode!=='INTER_HOUSE'&&showHouseAffiliation(match.participant_a,match.participant_a_house)&&<small className="match-house-label">{match.participant_a_house}</small>}</div>
        <div className="match-detail-score"><strong>{published&&scoreValues.length?scoreValues.slice(0,2).join(' : '):'VS'}</strong><span>{published?(usefulResultSummary(match.result_summary,match.participant_a,match.participant_b)||'Full time'):live?'Match in progress':state==='POSTPONED'?'Rescheduled timing will be announced':state==='CANCELLED'?'Match cancelled':time}</span></div>
        <div className="match-detail-team"><span className="team-crest team-crest-large">{shortTeamName(match.participant_b||'TBA')}</span><b>{match.participant_b||'To be announced'}</b>{match.competition_mode!=='INTER_HOUSE'&&showHouseAffiliation(match.participant_b,match.participant_b_house)&&<small className="match-house-label">{match.participant_b_house}</small>}</div>
      </div>
      {published&&<div className="match-detail-result"><Trophy size={15}/><span>{match.winner?`${match.winner} won`:usefulResultSummary(match.result_summary,match.participant_a,match.participant_b)||'Official result published'}</span></div>}
      {!published&&live&&<div className="match-detail-live-note"><i className="live-pulse"/> Live status is being maintained by the event team. Official scores will appear once published.</div>}
    </section>
    <section className="match-detail-info-grid">
      <div className="match-info-card"><span><CalendarDays size={14}/> Date</span><b>{date}</b></div>
      <div className="match-info-card"><span><Clock3 size={14}/> Start time</span><b>{time}</b></div>
      <div className="match-info-card"><span><Activity size={14}/> Venue</span><b>{match.venue||'To be announced'}</b></div>
      <div className="match-info-card"><span><Trophy size={14}/> Competition</span><b>{match.sport_type}</b></div>
    </section>
    <section className="match-detail-event-link"><div><span className="eyebrow">Event information</span><b>{match.event_name}</b><p>View the full competition schedule, official results, rules and announcements.</p></div><Link to={`/events/${match.event_slug}`} className="button button-lime">Open event <ArrowUpRight size={15}/></Link></section>
  </main><PublicFooter/><PublicBottomNav/></div>
}

function activeCategoryForSport(category:string,activeSport:string){return category==='ALL'?activeSport==='ALL':activeSport===category||activeSport==='ALL'}

function shortTeamName(value:string){const clean=value.trim().split(/\s+/).filter(Boolean);return (clean.length>1?clean.slice(0,2).map(x=>x[0]).join(''):value.slice(0,3)).toUpperCase()}
function PublicMatchCard({match,live=false}:{match:PublicFixture;live?:boolean}){
  const scheduled=match.scheduled_at?new Date(match.scheduled_at):null
  const time=scheduled&&!Number.isNaN(scheduled.getTime())?scheduled.toLocaleTimeString('en-IN',{hour:'numeric',minute:'2-digit'}):'Time TBA'
  const date=scheduled&&!Number.isNaN(scheduled.getTime())?scheduled.toLocaleDateString('en-IN',{day:'2-digit',month:'short'}):'Date TBA'
  const published=match.result_state==='PUBLISHED'
  const scoreValues=published?Object.values(match.score||{}).filter(v=>v!==null&&v!==undefined).map(String):[]
  const rawStatus=match.status.toUpperCase(); const status=live||rawStatus==='IN_PROGRESS'?'LIVE':rawStatus==='COMPLETED'?'FINAL':rawStatus==='POSTPONED'?'POSTPONED':rawStatus==='CANCELLED'?'CANCELLED':'UPCOMING'
  return <Link to={`/matches/${match.id}`} className={`public-match-card ${live?'is-live':''}`}>
    <div className="public-match-top"><span>{match.event_name} <i>·</i> {match.round_name||match.category_name||match.sport_type}</span><span className={`match-state ${status.toLowerCase()}`}>{status==='LIVE'&&<i/>}{status}</span></div>
    <div className="public-match-main"><div className="match-team"><span className="team-crest">{shortTeamName(match.participant_a)}</span><b>{match.participant_a}</b>{match.competition_mode!=='INTER_HOUSE'&&showHouseAffiliation(match.participant_a,match.participant_a_house)&&<small className="match-house-label">{match.participant_a_house}</small>}</div><div className="match-middle"><strong>{published&&scoreValues.length?scoreValues.slice(0,2).join(' : '):'VS'}</strong><small>{published?(usefulResultSummary(match.result_summary,match.participant_a,match.participant_b)||'Full time'):live?'In progress':time}</small></div><div className="match-team away"><span className="team-crest">{shortTeamName(match.participant_b||'TBA')}</span><b>{match.participant_b||'To be announced'}</b>{match.competition_mode!=='INTER_HOUSE'&&showHouseAffiliation(match.participant_b,match.participant_b_house)&&<small className="match-house-label">{match.participant_b_house}</small>}</div></div>
    <div className="public-match-bottom"><span><CalendarDays size={13}/>{date} · {time}</span><span><span className="venue-dot"/>{match.venue||'Venue to be announced'}</span><ArrowUpRight size={15}/></div>
  </Link>
}
function EventCard({event}:{event:Event}) {
  return <Link to={`/events/${event.slug}`} className="event-card">
    <div className="event-card-top"><span className="event-type">{categoryLabel[event.category]||event.sport_type} · {event.competition_mode==='INTER_HOUSE'?'Inter-house':'Open'}</span><span className="event-arrow"><ArrowUpRight size={16}/></span></div>
    <div className="event-card-bottom"><h3>{event.name}</h3><p>{event.tagline||event.description||'View event information, schedules and results.'}</p><span className="explore-label">Open event <ArrowRight size={14}/></span></div>
  </Link>
}

function EventPoster({url,title}:{url:string;title:string}) {
  const id=driveFileId(url)
  const candidates=id?[
    `https://drive.google.com/thumbnail?id=${encodeURIComponent(id)}&sz=w1600`,
    `https://drive.google.com/uc?export=view&id=${encodeURIComponent(id)}`,
    `https://lh3.googleusercontent.com/d/${encodeURIComponent(id)}`
  ]:[safeExternalUrl(url)]
  const [candidateIndex,setCandidateIndex]=useState(0)
  const [failed,setFailed]=useState(false)
  useEffect(()=>{setCandidateIndex(0);setFailed(false)},[url])
  return <figure className="event-poster-card">
    {!failed?<img src={candidates[candidateIndex]} alt={`${title} event poster`} loading="eager" onError={()=>{if(candidateIndex<candidates.length-1)setCandidateIndex(i=>i+1);else setFailed(true)}}/>:<div className="event-poster-fallback"><FileText size={26}/><b>Poster unavailable</b><span>Check that the image is publicly accessible.</span></div>}
    <figcaption>{title}</figcaption>
  </figure>
}

function PublicEventPage() {
  const {slug=''}=useParams()
  const [event,setEvent]=useState<(Event & {matches:Match[];announcements:Announcement[];performances:Performance[];contacts?:PublicContact[];matches_has_more?:boolean;announcements_has_more?:boolean;matches_count?:number;published_results_count?:number;standings?:ReturnType<typeof buildStandings>})|null>(null)
  const [loading,setLoading]=useState(true);const [error,setError]=useState('')
  const [loadingMoreMatches,setLoadingMoreMatches]=useState(false)
  const [moreMatchesError,setMoreMatchesError]=useState('')
  useEffect(()=>{
    let active = true
    setLoading(true); setError(''); setEvent(null)
    const refresh = async (initial = false) => {
      try {
        const value = await get<Event&{matches:Match[];announcements:Announcement[];performances:Performance[];contacts?:PublicContact[];matches_has_more?:boolean;announcements_has_more?:boolean;matches_count?:number;published_results_count?:number;standings?:ReturnType<typeof buildStandings>}>(`/public/events/${slug}`)
        if (active) { setEvent(current=>current?{...value,matches:[...value.matches,...current.matches.slice(50)]}:value); setError('') }
      } catch (err) {
        if (active && initial) setError((err as Error).message)
      } finally {
        if (active && initial) setLoading(false)
      }
    }
    void refresh(true)
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') void refresh(false) }, 20000)
    const onVisible=()=>{if(document.visibilityState==='visible')void refresh(false)}
    const onDataChange=()=>{if(document.visibilityState==='visible')void refresh(false)}
    document.addEventListener('visibilitychange',onVisible)
    window.addEventListener('sports:data-change',onDataChange)
    window.addEventListener('sports:server-change',onDataChange)
    return () => { active = false; window.clearInterval(timer); document.removeEventListener('visibilitychange',onVisible); window.removeEventListener('sports:data-change',onDataChange); window.removeEventListener('sports:server-change',onDataChange) }
  },[slug])
  async function loadMoreEventMatches(){
    if(!event||loadingMoreMatches||!event.matches_has_more)return
    setLoadingMoreMatches(true);setMoreMatchesError('')
    try{const rows=await get<Match[]>(`/public/events/${slug}/matches?limit=50&offset=${event.matches.length}`);setEvent(current=>current?{...current,matches:[...current.matches,...rows],matches_has_more:rows.length===50}:current)}catch(err){setMoreMatchesError((err as Error).message)}finally{setLoadingMoreMatches(false)}
  }
  if(loading)return <div className="public-shell"><PublicHeader/><div className="loading-block page-loading">Loading event page <span className="loader"/></div><PublicFooter/><PublicBottomNav/></div>
  if(error||!event)return <div className="public-shell"><PublicHeader/><div className="not-found"><h1>Event not found.</h1><p>{error||'This event is not available.'}</p><Link className="button button-lime" to="/">Back to sports home</Link></div><PublicFooter/><PublicBottomNav/></div>
  const storedModules=event.page_config?.modules||['OVERVIEW','SCHEDULE','RESULTS','ANNOUNCEMENTS','RULES'];const modules=[...new Set(storedModules.map(m=>m==='DRAWS'||m==='PAIRINGS'?'SCHEDULE':m==='STANDINGS'?'POINTS_TABLE':m).filter(m=>m!=='DRAWS'&&m!=='PAIRINGS'&&m!=='STANDINGS'))]
  const rulebookVisible = typeof event.page_config?.rulebook_visible === 'boolean'
    ? event.page_config.rulebook_visible
    : Boolean(event.page_config?.rulebook_url) && storedModules.includes('RULES')
  const publishedMatches=event.matches.filter(m=>m.result_state==='PUBLISHED')
  const tables=event.standings||buildStandings(event.matches,{...event.scoring_config,house_groups:event.page_config?.house_groups},event.competition_mode)
  return <div className="public-shell"><PublicHeader/><main className="event-page"><section className={`event-hero ${event.banner_url&&safeExternalUrl(event.banner_url)?'has-event-poster':''}`}>
    <div className="event-hero-content">
      <div className="eyebrow"><Link to="/">All competitions</Link><ChevronRight size={12}/>{categoryLabel[event.category]}</div>
      <span className="event-hero-type">{event.sport_type} · Paradox 2027 · {event.competition_mode==='INTER_HOUSE'?'Inter-house':'Open competition'}</span>
      <h1>{event.name}</h1>
      <p>{event.tagline||event.description}</p>
      <div className="event-hero-actions"><span>{event.matches_count??event.matches.length} fixtures in schedule</span><span>{event.published_results_count??publishedMatches.length} published results</span></div>
    </div>
    {event.banner_url&&safeExternalUrl(event.banner_url)&&<EventPoster url={event.banner_url} title={event.name}/>}
  </section>
    <div className="event-content-wrap" id="event-content"><aside className="event-sidebar"><span className="eyebrow dark-eyebrow">In this event</span>{modules.map(m=><a href={`#module-${m}`} key={m}>{moduleNames[m]||m}</a>)}<a href="#event-contacts">Event contacts</a>{event.sections.filter(s=>s.visible).map(section=><a href={`#custom-section-${section.id}`} key={`custom-${section.id}`}>{section.title}</a>)}<div className="sidebar-note">Published information is managed by the event team.</div></aside><div className="event-main-content">
      {modules.includes('OVERVIEW')&&<section className="content-module" id="module-OVERVIEW"><div className="module-label">Overview</div><h2>About the event</h2><p className="lead-copy">{event.description||'Event information will be updated by the organising team.'}</p></section>}
      {modules.some(m=>['SCHEDULE','DRAWS','PAIRINGS'].includes(m))&&<section className="content-module" id={`module-${modules.find(m=>['SCHEDULE','DRAWS','PAIRINGS'].includes(m))}`}><div className="module-label">Schedule</div><h2>Schedule and fixtures</h2><div className="fixture-list">{event.matches.length?event.matches.map(m=><FixtureRow key={m.id} match={m}/>):<div className="inline-empty">Fixtures will be published here by the event team.</div>}</div></section>}
      {modules.includes('RESULTS')&&<section className="content-module" id="module-RESULTS"><div className="module-label">Results</div><h2>Results</h2><div className="result-list">{publishedMatches.length?publishedMatches.map(m=><div className="result-row" key={m.id}><span className="result-round">{m.round_name||m.category_name||'Match result'}</span><div className="result-teams"><b>{m.participant_a}</b><span>vs</span><b>{m.participant_b||'—'}</b></div><div className="result-score"><div className="result-scoreline"><b>{String(m.score?.side_a??'—')}</b><span>:</span><b>{String(m.score?.side_b??'—')}</b></div>{usefulResultSummary(m.result_summary,m.participant_a,m.participant_b)&&<small>{usefulResultSummary(m.result_summary,m.participant_a,m.participant_b)}</small>}</div><span className="result-winner"><Trophy size={13}/> {m.winner||'Completed'}</span></div>):<div className="inline-empty">Official results will appear here after verification and publication.</div>}</div></section>}
      {(modules.includes('POINTS_TABLE')||modules.includes('STANDINGS'))&&<section className="content-module" id={`module-${modules.includes('POINTS_TABLE')?'POINTS_TABLE':'STANDINGS'}`}><div className="module-label">Standings</div><h2>{modules.includes('STANDINGS')?'Tournament standings':'Points table'}</h2><PointsTable groups={tables} competitionMode={event.competition_mode}/></section>}
      {modules.includes('LEADERBOARD')&&<section className="content-module" id="module-LEADERBOARD"><div className="module-label">Performance rankings</div><h2>Performance leaderboard</h2><PerformanceLeaderboard rows={event.performances||[]}/></section>}
      {event.matches_has_more&&<div className="event-list-more"><button type="button" className="button button-light" disabled={loadingMoreMatches} onClick={()=>void loadMoreEventMatches()}>{loadingMoreMatches?'Loading fixtures…':'Load more fixtures and results'} <ChevronDown size={15}/></button>{moreMatchesError&&<div className="form-error">{moreMatchesError}</div>}</div>}
      {modules.includes('ANNOUNCEMENTS')&&<section className="content-module" id="module-ANNOUNCEMENTS"><div className="module-label">Event updates</div><div className="module-title-row"><h2>Event updates</h2><Link to={`/announcements?event_id=${event.id}`} className="text-link">View all <ArrowRight size={14}/></Link></div>{event.announcements.length?<div className="event-notices">{event.announcements.map(a=><article key={a.id}><div className="notice-meta">{new Date(a.created_at).toLocaleString('en-IN')} · {a.priority.toLowerCase()}</div><h3>{a.title}</h3><p>{a.body}</p></article>)}</div>:<div className="inline-empty">No event-specific updates yet.</div>}</section>}
      <section className="content-module event-contacts-module" id="event-contacts"><div className="module-label">Get in touch</div><h2>Event contacts</h2>{event.contacts?.length?<div className="event-contact-grid">{event.contacts.map(contact=><article className="event-contact-card" key={contact.id}><span className="contact-person-initials">{contact.name.split(/\s+/).filter(Boolean).slice(0,2).map(part=>part[0]).join('').toUpperCase()}</span><div><h3>{contact.name}</h3>{contact.title&&<p>{contact.title}</p>}<div className="contact-person-actions">{contact.email&&<a href={`mailto:${contact.email}`}><Mail size={14}/>{contact.email}</a>}{contact.phone&&<a href={`tel:${contact.phone.replace(/[^+\d]/g,'')}`}><Phone size={14}/>{contact.phone}</a>}</div></div></article>)}</div>:<div className="event-contact-empty"><div><b>Need help with this event?</b><p>Contact the Sports Department and we’ll direct your question to the event team.</p></div><Link to="/contact" className="button button-light">Contact Sports Department <ArrowUpRight size={14}/></Link></div>}</section>
      {event.sections.filter(s=>s.visible).map((section,i)=><section className="content-module" id={`custom-section-${section.id}`} key={section.id}><div className="module-label">Additional information</div><h2>{section.title}</h2><SectionContent section={section}/></section>)}
      {modules.includes('RULES')&&<section className="content-module" id="module-RULES"><div className="module-label">Rules</div><h2>{rulebookVisible?String(event.page_config?.rulebook_title||'Rules and regulations'):'Rules and regulations'}</h2>{rulebookVisible&&Boolean(event.page_config?.rulebook_description)&&<p className="lead-copy">{String(event.page_config.rulebook_description)}</p>}{rulebookVisible&&typeof event.page_config?.rulebook_url==='string'&&safeExternalUrl(event.page_config.rulebook_url)?<a className="custom-section-link" href={safeExternalUrl(String(event.page_config.rulebook_url))} target="_blank" rel="noreferrer">Open official rulebook <ArrowUpRight size={15}/></a>:<div className="inline-empty">The official rulebook will be published by the event team.</div>}</section>}
      {pageContentKinds.map(kind=>{
        if(!modules.includes(kind))return null
        const records=(event.page_content||[]).filter(item=>item.visible&&item.kind===kind)
        const emptyCopy:Record<PageContentKind,string>={CATEGORIES:'The event team has not added category information yet.',ROUTE:'The event team has not added route details yet.',GALLERY:'Event photos will appear here when the team adds them.',VENUES:'Venue details will appear here when the team adds them.',PARTICIPANTS:'Participant and team information will appear here when it is ready.'}
        return <section className="content-module" id={`module-${kind}`} key={kind}>
          <div className="module-label">{pageContentLabels[kind]}</div><h2>{pageContentLabels[kind]}</h2>
          {records.length?<div className={`structured-content-grid ${kind.toLowerCase()}-content`}>{records.map(item=><article className="structured-content-card" key={item.id}>
            {kind==='GALLERY'&&item.url&&safeExternalUrl(item.url)&&<img src={imageDisplayUrl(item.url)} alt={String(item.metadata.alt_text||item.title)} loading="lazy"/>}
            <h3>{item.title}</h3>{item.description&&<p>{item.description}</p>}<StructuredMetadata kind={kind} metadata={item.metadata}/>
            {item.url&&kind!=='GALLERY'&&safeExternalUrl(item.url)&&<a className="custom-section-link" href={safeExternalUrl(item.url)} target="_blank" rel="noreferrer">{kind==='VENUES'?'Open venue map':kind==='ROUTE'?'Open route map':kind==='CATEGORIES'?'Open category details':'Open participant details'} <ArrowUpRight size={14}/></a>}
          </article>)}</div>:<div className="inline-empty">{emptyCopy[kind]}</div>}
        </section>
      })}
    </div></div></main><PublicFooter/><PublicBottomNav/></div>
}
function normalizedTeamLabel(value?:string|null){return (value||'').normalize('NFKD').toLocaleLowerCase().replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]/g,'')}
function showHouseAffiliation(participant?:string|null,house?:string|null){return Boolean(house&&normalizedTeamLabel(house)!==normalizedTeamLabel(participant))}
function usefulResultSummary(summary?:string|null,participantA?:string|null,participantB?:string|null){
  const value=(summary||'').trim()
  if(!value)return ''
  const normalized=normalizedTeamLabel(value)
  const a=normalizedTeamLabel(participantA),b=normalizedTeamLabel(participantB)
  if(a&&b&&normalized.includes(a)&&normalized.includes(b)&&/\d/.test(value))return ''
  return value
}
function FixtureRow({match}:{match:Match}) { return <div className="fixture-row"><div className="fixture-date"><CalendarDays size={15}/><span>{match.scheduled_at?new Date(match.scheduled_at).toLocaleDateString('en-IN',{day:'2-digit',month:'short'}):'TBA'}</span></div><div className="fixture-match"><small>{match.round_name||match.category_name||'Fixture'}</small><b>{match.participant_a} <span>vs</span> {match.participant_b||'—'}</b>{(showHouseAffiliation(match.participant_a,match.participant_a_house)||showHouseAffiliation(match.participant_b,match.participant_b_house))&&<small className="fixture-house-line">{showHouseAffiliation(match.participant_a,match.participant_a_house)?match.participant_a_house:match.participant_a} vs {showHouseAffiliation(match.participant_b,match.participant_b_house)?match.participant_b_house:(match.participant_b||'—')}</small>}</div><div className="fixture-venue">{match.venue}</div><span className={`status-chip ${match.status.toLowerCase()}`}>{match.status.replaceAll('_',' ').toLowerCase()}</span></div> }
function buildStandings(matches:Match[],config:Record<string,unknown>,competitionMode:'INTER_HOUSE'|'OPEN'='OPEN') {
  const pointsPerWin=Number(config.points_per_win??3),drawPoints=Number(config.points_per_draw??1)
  type Row={team:string;played:number;won:number;drawn:number;lost:number;points:number}
  const grouped:Record<string,Record<string,Row>>={}
  const houseGroup=new Map<string,string>()
  const houseGroups=Array.isArray(config.house_groups)?config.house_groups as {name:string;houses:string[]}[]:[]
  const ensureGroup=(name:string)=>grouped[name]??(grouped[name]={})
  const ensureRow=(rows:Record<string,Row>,team:string)=>rows[team]??(rows[team]={team,played:0,won:0,drawn:0,lost:0,points:0})
  if(competitionMode==='INTER_HOUSE') houseGroups.forEach(group=>{
    const rows=ensureGroup(group.name)
    group.houses.forEach(house=>{houseGroup.set(house,group.name);ensureRow(rows,house)})
  })
  matches.forEach(m=>{
    if(!m.participant_a||!m.participant_b)return
    const aName=competitionMode==='INTER_HOUSE'?(m.participant_a_house||HOUSE_NAMES.find(h=>h.toLowerCase()===m.participant_a.toLowerCase())||m.participant_a):m.participant_a
    const bName=competitionMode==='INTER_HOUSE'?(m.participant_b_house||HOUSE_NAMES.find(h=>h.toLowerCase()===m.participant_b.toLowerCase())||m.participant_b):m.participant_b
    const assignedA=houseGroup.get(aName),assignedB=houseGroup.get(bName)
    const inferred=assignedA&&assignedA===assignedB?assignedA:'Overall'
    const group=(m.group_name||inferred).trim()||'Overall'
    const rows=ensureGroup(group),a=ensureRow(rows,aName),b=ensureRow(rows,bName)
    if(m.result_state!=='PUBLISHED')return
    a.played++;b.played++
    if(m.winner===m.participant_a||m.winner===aName){a.won++;a.points+=pointsPerWin;b.lost++}
    else if(m.winner===m.participant_b||m.winner===bName){b.won++;b.points+=pointsPerWin;a.lost++}
    else{a.drawn++;b.drawn++;a.points+=drawPoints;b.points+=drawPoints}
  })
  return Object.entries(grouped).sort(([a],[b])=>a.localeCompare(b)).map(([name,rows])=>({name,rows:Object.values(rows).sort((a,b)=>b.points-a.points||b.won-a.won||b.drawn-a.drawn||a.team.localeCompare(b.team))}))
}
function PerformanceLeaderboard({rows}:{rows:Performance[]}) {
  const groups = rows.reduce<Record<string,Performance[]>>((acc,row)=>{(acc[row.category_name]??=[]).push(row);return acc},{})
  return Object.keys(groups).length?<div className="performance-groups">{Object.entries(groups).map(([category,items])=><div className="performance-group" key={category}><div className="performance-category">{category}</div><div className="performance-table"><div className="performance-head"><span>Rank</span><span>Participant</span><span>House</span><span>Performance</span></div>{items.map((p,i)=><div className="performance-row" key={p.id}><b>{String(p.rank||i+1)}</b><span>{p.participant_name}</span><span>{p.house_name||'—'}</span><strong>{p.performance_value} {p.performance_unit}</strong></div>)}</div></div>)}</div>:<div className="inline-empty">Official timings and performance rankings will appear here after the event team submits and publishes verified results.</div>
}

function PointsTable({groups,competitionMode='OPEN'}:{groups:ReturnType<typeof buildStandings>;competitionMode?:'INTER_HOUSE'|'OPEN'}) { return groups.length?<div className="points-groups">{groups.map(group=><section className="points-group" key={group.name}><div className="points-group-heading"><h3>{group.name==='Overall'?'Overall standings':group.name}</h3><span>{group.rows.length} {competitionMode==='INTER_HOUSE'?'houses':'participants'}</span></div><div className="points-table-wrap"><table className="points-table"><thead><tr><th>Position</th><th>{competitionMode==='INTER_HOUSE'?'House':'Team / participant'}</th><th>Played</th><th>Won</th><th>Drawn</th><th>Lost</th><th>Points</th></tr></thead><tbody>{group.rows.map((r,i)=><tr key={r.team}><td>{i+1}</td><td><b>{r.team}</b></td><td>{r.played}</td><td>{r.won}</td><td>{r.drawn}</td><td>{r.lost}</td><td><b>{r.points}</b></td></tr>)}</tbody></table></div></section>)}<p className="table-footnote">Each group is calculated independently from published results assigned to that group.</p></div>:<div className="inline-empty">The points table will populate after official results are published.</div> }

function AdminLogin() {
  const navigate=useNavigate();const [email,setEmail]=useState('');const [password,setPassword]=useState('');const [error,setError]=useState('');const [busy,setBusy]=useState(false)
  useEffect(()=>{if(getToken())navigate('/manage',{replace:true})},[navigate])
  async function submit(e:FormEvent){e.preventDefault();setBusy(true);setError('');try{const res=await post<{access_token:string}>('/auth/login',{email,password});setToken(res.access_token);navigate('/manage')}catch(err){setError((err as Error).message)}finally{setBusy(false)}}
  return <div className="login-shell">
    <div className="login-art">
      <Link to="/" className="brand"><img className="brand-logo" src="/icons/paradox-logo.png" alt="" /><span>PARADOX <b>SPORTS</b></span></Link>
      <div className="login-art-copy"><div className="eyebrow dark-eyebrow">Sports Department · Paradox 2027</div><h1>Team workspace</h1><p>For authorised department and event team members.</p></div>
    </div>
    <div className="login-panel"><Link to="/" className="back-link"><ArrowLeft size={15}/> Back to public portal</Link><div className="login-form-wrap"><div className="eyebrow dark-eyebrow">Team access</div><h2>Sign in</h2><p>Use the account provided by Sports Core.</p><form onSubmit={submit} className="form-stack"><label>Email address<input type="email" autoComplete="username" required value={email} onChange={e=>setEmail(e.target.value)} placeholder="name@example.com"/></label><label>Password<input type="password" autoComplete="current-password" required value={password} onChange={e=>setPassword(e.target.value)} placeholder="Enter your password"/></label>{error&&<div className="form-error"><CircleAlert size={15}/>{error}</div>}<button type="submit" className="button button-dark full-button" disabled={busy}>{busy?'Signing in...':'Sign in'} <ArrowRight size={16}/></button></form><div className="login-note">Participants can view all published information without signing in.</div></div></div>
  </div>
}

function CommandCentre() {
  const [data,setData]=useState<any|null>(null); const [error,setError]=useState(''); const [loading,setLoading]=useState(true)
  useEffect(()=>{let active=true;let busy=false;const load=()=>{if(busy||document.visibilityState!=='visible')return;busy=true;void get<any>('/admin/command-centre').then(value=>{if(active){setData(value);setError('')}}).catch(e=>{if(active)setError((e as Error).message)}).finally(()=>{busy=false;if(active)setLoading(false)})};load();const timer=window.setInterval(load,30000);const onChange=()=>load();const onVisible=()=>{if(document.visibilityState==='visible')load()};window.addEventListener('sports:server-change',onChange);window.addEventListener('sports:data-change',onChange);document.addEventListener('visibilitychange',onVisible);return()=>{active=false;window.clearInterval(timer);window.removeEventListener('sports:server-change',onChange);window.removeEventListener('sports:data-change',onChange);document.removeEventListener('visibilitychange',onVisible)}},[])
  if(loading&&!data)return <div className="loading-block">Loading operational snapshot…</div>
  if(error&&!data)return <section className="manager-card"><div className="form-error">{error}</div></section>
  return <div className="manager-grid"><section className="manager-card span-2"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Live operations</span><h2>Live match desk</h2><p className="helper-copy">A consolidated view of the events and fixtures within your access scope.</p></div><span className="published-tag is-published">{data?.live_matches?.length||0} live</span></div><div className="overview-stats"><div><b>{data?.live_matches?.length||0}</b><span>Live matches</span></div><div><b>{(data?.pending_results?.length||0)+(data?.pending_performances?.length||0)}</b><span>Results awaiting action</span></div><div><b>{data?.venue_conflicts?.length||0}</b><span>Venue conflicts</span></div><div><b>{data?.draft_announcements||0}</b><span>Draft announcements</span></div></div>{error&&<div className="callout-note">The latest refresh failed. Showing the last successful snapshot.</div>}</section><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Match control</span><h2>Live matches</h2></div></div>{data?.live_matches?.length?data.live_matches.map((m:any)=><article className="audit-row" key={m.id}><span className="audit-dot"/><div><b>{m.title}</b><small>{m.venue} · {m.participant_a} vs {m.participant_b}</small></div></article>):<div className="inline-empty">No matches are currently marked live.</div>}</section><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Review queue</span><h2>Pending results</h2></div></div>{data?.pending_results?.length||data?.pending_performances?.length?<>{(data?.pending_results||[]).map((m:any)=><article className="audit-row" key={`match-${m.id}`}><span className="audit-dot"/><div><b>{m.title}</b><small>{m.result_state} · {m.participant_a} vs {m.participant_b}</small></div></article>)}{(data?.pending_performances||[]).map((p:any)=><article className="audit-row" key={`performance-${p.id}`}><span className="audit-dot"/><div><b>{p.participant_name}</b><small>{p.result_state} · {p.category_name} · {p.performance_value} {p.performance_unit}</small></div></article>)}</>:<div className="inline-empty">No results are waiting for review or publication.</div>}</section><section className="manager-card span-2"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Schedule integrity</span><h2>Venue conflicts</h2></div><span className="small-count">{data?.venue_conflicts?.length||0} detected</span></div>{data?.venue_conflicts?.length?data.venue_conflicts.map((c:any,i:number)=><div className="audit-row" key={i}><span className="audit-dot"/><div><b>{c.venue}</b><small>{c.slot} · Match IDs: {c.match_ids.join(', ')}</small></div></div>):<div className="inline-empty">No same-venue, same-time conflicts were detected in the current fixture set.</div>}</section></div>
}

function AdminDashboard() {
  const navigate=useNavigate();const location=useLocation();const [user,setUser]=useState<User|null>(null);const [overview,setOverview]=useState<Overview|null>(null);const [loading,setLoading]=useState(true);const [error,setError]=useState('');const [loadAttempt,setLoadAttempt]=useState(0);const [eventId,setEventId]=useState<number|null>(()=>{const requested=Number(new URLSearchParams(window.location.search).get('event'));return Number.isInteger(requested)&&requested>0?requested:null});const [mobileNav,setMobileNav]=useState(false)
  useEffect(()=>{
    if(!mobileNav)return
    const previousOverflow=document.body.style.overflow
    const onKeyDown=(event:KeyboardEvent)=>{if(event.key==='Escape')setMobileNav(false)}
    document.body.style.overflow='hidden'
    window.addEventListener('keydown',onKeyDown)
    return()=>{document.body.style.overflow=previousOverflow;window.removeEventListener('keydown',onKeyDown)}
  },[mobileNav])
  const routeSegment=location.pathname.replace(/^\/manage\/?/,'').split('/')[0]
  const validTabs=['overview','command','page','content','fixtures','groups','announcements','team','general-announcements','contacts','users','security','audit']
  const tab=validTabs.includes(routeSegment)?routeSegment:'overview'
  const tabUrl=(next:string,nextEvent=eventId)=>{const params=new URLSearchParams(location.search);if(nextEvent!==null)params.set('event',String(nextEvent));else params.delete('event');return `/manage/${next}${params.size?`?${params.toString()}`:''}`}
  const goToTab=(next:string,nextEvent=eventId)=>{setMobileNav(false);navigate(tabUrl(next,nextEvent))}
  const selectEvent=(next:number)=>{setEventId(next);goToTab(tab,next)}
  useEffect(()=>{if(!routeSegment||!validTabs.includes(routeSegment))navigate('/manage/overview',{replace:true})},[routeSegment,navigate])
  useEffect(()=>{if(!getToken())navigate('/admin',{replace:true})},[navigate])
  useEffect(()=>{
    if(!getToken())return
    let active=true
    async function loadDashboard(){
      setLoading(true);setError('')
      try{
        const currentUser=await get<User>('/auth/me')
        if(!active)return
        setUser(currentUser)
        const currentOverview=await get<Overview>('/admin/overview')
        if(active){setOverview(currentOverview);const requested=Number(new URLSearchParams(window.location.search).get('event'));setEventId(currentOverview.events.some(event=>event.id===requested)?requested:currentOverview.events[0]?.id??null)}
      }catch(err){if(active)setError((err as Error).message)}
      finally{if(active)setLoading(false)}
    }
    void loadDashboard()
    return()=>{active=false}
  },[loadAttempt])
  useEffect(()=>{const expired=()=>navigate('/admin',{replace:true});window.addEventListener('sports:auth-expired',expired);return()=>window.removeEventListener('sports:auth-expired',expired)},[navigate])
  useEffect(()=>{
    if(!getToken()||!overview)return
    let active=true
    let inFlight=false
    const refresh=async()=>{
      if(document.visibilityState!=='visible'||inFlight)return
      inFlight=true
      try{
        const latest=await get<Overview>('/admin/overview')
        if(active)setOverview(latest)
      }catch{/* Keep the last good dashboard data visible during transient network failures. */}
      finally{inFlight=false}
    }
    const timer=window.setInterval(()=>void refresh(),15000)
    const onVisible=()=>{if(document.visibilityState==='visible')void refresh()}
    const onDataChange=()=>{if(document.visibilityState==='visible')void refresh()}
    document.addEventListener('visibilitychange',onVisible)
    window.addEventListener('sports:data-change',onDataChange)
    window.addEventListener('sports:server-change',onDataChange)
    return()=>{active=false;window.clearInterval(timer);document.removeEventListener('visibilitychange',onVisible);window.removeEventListener('sports:data-change',onDataChange);window.removeEventListener('sports:server-change',onDataChange)}
  },[!!overview])
  const selected=overview?.events.find(e=>e.id===eventId)||null
  const isRoot=user?.department_role==='CORE'||user?.department_role==='DEPUTY_CORE'
  const canManageDepartment=departmentPublisherRoles.includes(user?.department_role||'')
  const assignmentPermissions=new Set(user?.assignments.filter(a=>a.event_id===eventId).flatMap(a=>a.permissions)||[])
  const hasPermission=(permission:string)=>!!isRoot||assignmentPermissions.has(permission)
  const eventPermissions={edit_content:hasPermission('edit_content'),manage_sections:hasPermission('manage_sections'),manage_fixtures:hasPermission('manage_fixtures'),submit_results:hasPermission('submit_results'),approve_results:hasPermission('approve_results'),publish:hasPermission('publish'),manage_announcements:hasPermission('manage_announcements'),manage_event_team:hasPermission('manage_event_team')}
  const canOpenPage=eventPermissions.edit_content||eventPermissions.manage_sections
  const canOpenFixtures=eventPermissions.manage_fixtures||eventPermissions.submit_results||eventPermissions.approve_results||eventPermissions.publish
  const canOpenAnnouncements=eventPermissions.manage_announcements||eventPermissions.publish
  const nav=[
    {id:'overview',group:'workspace',label:'Dashboard',description:'Your events, fixtures, and recent team activity.',icon:LayoutDashboard},
    {id:'command',group:'workspace',label:'Live match desk',description:'Monitor live games, pending results, and schedule conflicts.',icon:Activity},
    {id:'page',group:'events',label:'Event page settings',description:'Control event visibility and the sections shown to visitors.',icon:SlidersHorizontal,needsEvent:true,show:canOpenPage},
    {id:'content',group:'events',label:'Event content',description:'Update event information, media, and structured content.',icon:FileText,needsEvent:true,show:eventPermissions.manage_sections||eventPermissions.edit_content},
    {id:'fixtures',group:'events',label:'Fixtures & results',description:'Schedule matches, enter results, and publish score updates.',icon:CalendarDays,needsEvent:true,show:canOpenFixtures},
    {id:'groups',group:'events',label:'House groups',description:'Organise teams into groups and manage event standings.',icon:Users,needsEvent:true,show:canOpenPage},
    {id:'team',group:'events',label:'Event team',description:'Manage the people and contacts responsible for this event.',icon:Users,needsEvent:true,show:eventPermissions.manage_event_team},
    {id:'announcements',group:'communication',label:'Event updates',description:'Publish notices for this event and its participants.',icon:Bell,needsEvent:true,show:canOpenAnnouncements},
    {id:'general-announcements',group:'communication',label:'Department updates',description:'Publish announcements that apply across the sports programme.',icon:Newspaper,show:canManageDepartment},
    {id:'contacts',group:'communication',label:'Contact directory',description:'Manage the people listed on the public Sports Department contact page.',icon:Mail,show:canManageDepartment},
    {id:'users',group:'administration',label:'People & access',description:'Create team accounts and assign department designations.',icon:Shield,show:isRoot},
    {id:'security',group:'administration',label:'Account security',description:'Change your password and protect your management account.',icon:Shield},
    {id:'audit',group:'administration',label:'Activity log',description:'Review recent changes made by the management team.',icon:Activity},
  ].filter(n=>n.show!==false)
  const navGroups=[{id:'workspace',label:'Workspace'},{id:'events',label:'Event management'},{id:'communication',label:'Communications'},{id:'administration',label:'Administration'}].map(group=>({...group,items:nav.filter(item=>item.group===group.id)})).filter(group=>group.items.length>0)
  const routeAvailable=nav.some(item=>item.id===tab)
  useEffect(()=>{if(user&&!routeAvailable)navigate('/manage/overview',{replace:true})},[user,routeAvailable,navigate])
  if(loading)return <div className="admin-loading"><span className="loader"/> Opening team workspace...</div>
  if(error||!user||!overview)return <div className="admin-loading admin-load-error" role="alert"><div><CircleAlert size={22}/><h1>Management data could not be loaded</h1><p>{error||'The management account or event overview is unavailable.'}</p><div className="button-row"><button type="button" className="button button-dark" onClick={()=>setLoadAttempt(value=>value+1)}>Try again <ArrowRight size={15}/></button><Link to="/" className="button button-light">Return to public portal</Link></div></div></div>
  function logout(){setToken(null);navigate('/')}
  return <div className="admin-shell"><aside className={`admin-sidebar ${mobileNav?'sidebar-open':''}`}><div className="admin-brand"><Link to="/" className="brand"><img className="brand-logo" src="/icons/paradox-logo.png" alt="" /><span>PARADOX <b>SPORTS</b></span></Link><span className="admin-tag">Management</span></div><div className="sidebar-user"><div className="avatar">{user.name.split(' ').map(s=>s[0]).slice(0,2).join('')}</div><div><b>{user.name}</b><span>{user.department_role?displayRole(user.department_role):displayRole(user.assignments[0]?.event_role||'Team member')}</span></div><span className="online-indicator"/></div><nav className="admin-nav" aria-label="Management pages">{navGroups.map(group=><div className="admin-nav-group" key={group.id}><div className="side-group-label">{group.label}</div>{group.items.map(n=><Link to={tabUrl(n.id)} key={n.id} onClick={()=>setMobileNav(false)} aria-current={tab===n.id?'page':undefined} className={tab===n.id?'active':''}><n.icon size={17}/><span>{n.label}</span>{n.needsEvent&&<span className="nav-dot"/>}</Link>)}</div>)}</nav><div className="sidebar-bottom"><div className="sidebar-season"><span>Season</span><b>Paradox '27</b><small>Sports Department</small></div><button type="button" onClick={logout} className="logout-button"><LogOut size={16}/> Sign out</button><Link to="/" className="public-view-link"><ArrowUpRight size={14}/> View public portal</Link></div></aside>{mobileNav&&<button type="button" className="admin-nav-backdrop" aria-label="Close navigation" onClick={()=>setMobileNav(false)}/>}<div className="admin-main"><header className="admin-topbar"><button type="button" className="mobile-menu admin-mobile-menu" aria-label={mobileNav?'Close navigation':'Open navigation'} aria-expanded={mobileNav} onClick={()=>setMobileNav(!mobileNav)}>{mobileNav?<X size={19}/>:<Menu size={19}/>}</button><div className="breadcrumb">Sports Department <ChevronRight size={13}/> <b>{nav.find(n=>n.id===tab)?.label}</b></div><div className="topbar-right"><Link className="admin-public-link" to="/"><ArrowUpRight size={14}/> Public portal</Link><span className="admin-status"><span className="live-dot"/> System status: operational</span><div className="topbar-avatar">{user.name[0]}</div></div></header><div className="admin-content">
    {tab==='overview'&&<AdminOverview overview={overview} user={user} isRoot={!!isRoot} onCreated={e=>{setOverview({...overview,events:[...overview.events,e],event_count:overview.event_count+1});setEventId(e.id);goToTab('page',e.id)}} onOpenEvent={id=>{setEventId(id);goToTab('fixtures',id)}}/>}
    {tab!=='overview'&&<div className="admin-page-heading"><div><div className="eyebrow dark-eyebrow">Sports Department · Paradox 2027</div><h1>{nav.find(n=>n.id===tab)?.label}</h1><p>{nav.find(n=>n.id===tab)?.description}</p></div>{nav.some(n=>n.id===tab&&n.needsEvent)&&<select className="event-select" value={eventId??''} onChange={e=>selectEvent(Number(e.target.value))}>{overview.events.map(ev=><option key={ev.id} value={ev.id}>{ev.name}</option>)}</select>}</div>}
    {tab==='command'&&<CommandCentre/>}
    {tab==='content'&&selected&&<EventContentManager event={selected} canEdit={eventPermissions.edit_content} canManage={eventPermissions.manage_sections} onUpdated={e=>setOverview({...overview,events:overview.events.map(x=>x.id===e.id?e:x)})}/>}
    {tab==='page'&&selected&&<EventPageManager event={selected} permissions={eventPermissions} onUpdated={e=>setOverview({...overview,events:overview.events.map(x=>x.id===e.id?e:x)})}/>}
    {tab==='fixtures'&&selected&&<FixturesManager event={selected} permissions={eventPermissions}/>}
    {tab==='groups'&&selected&&<HouseGroupsManager event={selected} onUpdated={e=>setOverview({...overview,events:overview.events.map(x=>x.id===e.id?e:x)})}/>}
    {tab==='announcements'&&selected&&<AnnouncementsManager event={selected} permissions={eventPermissions}/>} 
    {tab==='team'&&selected&&<TeamManager event={selected} isRoot={!!isRoot}/>} 
    {tab==='general-announcements'&&canManageDepartment&&<GeneralAnnouncementsManager/>}
    {tab==='contacts'&&canManageDepartment&&<ContactDirectoryManager/>}
    {tab==='users'&&isRoot&&<UsersManager isCore={user.department_role==='CORE'}/>}
    {tab==='security'&&<SecurityManager/>}
    {tab==='audit'&&<AuditManager/>}
    {!selected&&['page','content','fixtures','announcements','team'].includes(tab)&&<div className="empty-state">No events have been assigned to this account yet.</div>}
  </div></div><nav className="admin-bottom-nav" aria-label="Management shortcuts">{nav.filter(n=>['overview','fixtures','announcements','team'].includes(n.id)).slice(0,4).map(n=><Link to={tabUrl(n.id)} key={n.id} aria-current={tab===n.id?'page':undefined} className={tab===n.id?'active':''}><n.icon size={18}/><span>{n.id==='overview'?'Dashboard':n.id==='fixtures'?'Fixtures':n.id==='announcements'?'Updates':'Team'}</span></Link>)}</nav></div>
}
function AdminOverview({overview,user,isRoot,onCreated,onOpenEvent}:{overview:Overview;user:User;isRoot:boolean;onCreated:(event:Event)=>void;onOpenEvent:(id:number)=>void}) {
  const [showCreate,setShowCreate]=useState(false);const [form,setForm]=useState({name:'',sport_type:'',category:'PHYSICAL_SPORT',competition_mode:'OPEN',tagline:'',description:''});const [error,setError]=useState('');const [busy,setBusy]=useState(false)
  async function createEvent(e:FormEvent){e.preventDefault();setBusy(true);setError('');const modules=form.category==='ATHLETICS'?['OVERVIEW','CATEGORIES','SCHEDULE','LEADERBOARD','RESULTS','ANNOUNCEMENTS','RULES']:form.category==='CHESS'?['OVERVIEW','PAIRINGS','STANDINGS','RESULTS','ANNOUNCEMENTS','RULES']:['OVERVIEW','SCHEDULE','RESULTS','ANNOUNCEMENTS','RULES'];if(form.competition_mode==='INTER_HOUSE'&&form.category!=='ATHLETICS')modules.splice(3,0,'POINTS_TABLE');try{const created=await post<Event>('/admin/events',{...form,published:false,page_config:{modules},scoring_config:form.category==='CHESS'?{points_per_win:1,points_per_draw:0.5}:{points_per_win:3,points_per_draw:1}});onCreated(created);setShowCreate(false);setForm({name:'',sport_type:'',category:'PHYSICAL_SPORT',competition_mode:'OPEN',tagline:'',description:''})}catch(err){setError((err as Error).message)}finally{setBusy(false)}}
  return <><div className="welcome-line"><div><div className="eyebrow dark-eyebrow">Sports Department · Paradox 2027</div><h1>Department overview</h1><p>Summary of your assigned events and current activity.</p></div><div className="welcome-actions">{isRoot&&<button type="button" className="button button-dark" onClick={()=>setShowCreate(true)}><Plus size={15}/> Create event</button>}<div className="overview-mark"><img src="/icons/paradox-logo.png" alt="Paradox logo" /></div></div></div><div className="metric-grid"><Metric icon={Trophy} label="Assigned events" value={overview.event_count}/><Metric icon={CalendarDays} label="Upcoming fixtures" value={overview.upcoming_matches}/><Metric icon={Clock3} label="Pending results" value={overview.pending_results} alert={overview.pending_results>0}/><Metric icon={Bell} label="Published notices" value={overview.published_announcements}/></div><div className="dashboard-grid"><section className="dashboard-card events-dashboard"><div className="card-heading"><div><span className="eyebrow dark-eyebrow">Your workspace</span><h2>Assigned events</h2></div><span className="small-count">{overview.events.length} events</span></div><div className="assigned-event-list">{overview.events.map(e=><button type="button" key={e.id} className="assigned-event-row" onClick={()=>onOpenEvent(e.id)}><span className="assigned-event-name"><b>{e.name}</b><small>{categoryLabel[e.category]} · {e.sport_type}</small></span><span className={`published-tag ${e.published?'is-published':'is-draft'}`}>{e.published?'Published':'Draft'}</span><ArrowUpRight size={16}/></button>)}</div></section><section className="dashboard-card activity-dashboard"><div className="card-heading"><div><span className="eyebrow dark-eyebrow">Activity log</span><h2>Recent activity</h2></div><Activity size={18}/></div><div className="activity-list">{overview.recent_activity.length?overview.recent_activity.map(a=><div className="activity-item" key={a.id}><span className="activity-icon"><CheckCircle2 size={14}/></span><div><b>{a.action.replaceAll('_',' ').toLowerCase()}</b><small>{a.entity_type.toLowerCase()} #{a.entity_id??'—'} · {new Date(a.created_at).toLocaleString('en-IN')}</small></div></div>):<div className="inline-empty">Activity will appear here as your team works.</div>}</div></section></div>{showCreate&&<div className="modal-backdrop" onClick={()=>setShowCreate(false)}><form className="modal-card" onSubmit={createEvent} onClick={e=>e.stopPropagation()}><button type="button" className="modal-close" aria-label="Close dialog" onClick={()=>setShowCreate(false)}><X size={18}/></button><span className="eyebrow dark-eyebrow">New event</span><h2>Create event</h2><label>Event name<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></label><label>Category<select value={form.category} onChange={e=>setForm({...form,category:e.target.value})}><option value="PHYSICAL_SPORT">Physical sport</option><option value="ATHLETICS">Athletics</option><option value="CHESS">Chess</option></select></label><label>Sport / format<input required value={form.sport_type} onChange={e=>setForm({...form,sport_type:e.target.value})} placeholder="Enter the sport or competition format"/></label><label>Competition format<select value={form.competition_mode} onChange={e=>setForm({...form,competition_mode:e.target.value})}><option value="OPEN">Open competition</option><option value="INTER_HOUSE">Inter-house</option></select></label><p className="helper-copy span-2">Choose Inter-house if fixtures are between the 12 official houses. Choose Open competition for individual, club, team or category-based entries without house-versus-house fixtures.</p><label>Tagline<input value={form.tagline} onChange={e=>setForm({...form,tagline:e.target.value})}/></label><label>Short description<textarea rows={3} value={form.description} onChange={e=>setForm({...form,description:e.target.value})}/></label><div className="callout-note">The new event is created as a draft. Assign an Event Head and configure the public page before publishing.</div>{error&&<div className="form-error">{error}</div>}<button type="submit" className="button button-dark full-button" disabled={busy}>Create event <ArrowRight size={15}/></button></form></div>}</>
}
function Metric({icon:Icon,label,value,alert=false}:{icon:any;label:string;value:number;alert?:boolean}) {return <div className={`metric-card ${alert?'metric-alert':''}`}><div className="metric-top"><span>{label}</span><Icon size={17}/></div><b>{value}</b><small>{alert?'Needs attention':'Current total'}</small></div>}

function HouseGroupsManager({event,onUpdated}:{event:Event;onUpdated:(event:Event)=>void}) {
  type Group = {name:string;houses:string[]}
  const initial=(event.page_config?.house_groups as Group[]|undefined)||[]
  const [groups,setGroups]=useState<Group[]>(initial)
  const [name,setName]=useState('')
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [message,setMessage]=useState('')
  useEffect(()=>{setGroups((event.page_config?.house_groups as Group[]|undefined)||[])},[event.id,event.page_config])
  const assigned=new Set(groups.flatMap(g=>g.houses))
  function addGroup(){const clean=name.trim();if(!clean)return;if(groups.some(g=>g.name.toLowerCase()===clean.toLowerCase())){setError('That group already exists.');return}setGroups([...groups,{name:clean,houses:[]}]);setName('');setError('')}
  function toggle(groupIndex:number,house:string){setGroups(old=>old.map((g,i)=>i!==groupIndex?g:{...g,houses:g.houses.includes(house)?g.houses.filter(h=>h!==house):[...g.houses,house]}))}
  async function save(){setBusy(true);setError('');setMessage('');try{const updated=await patch<Event>(`/admin/events/${event.id}`,{page_config:{...event.page_config,house_groups:groups}});onUpdated(updated);setMessage('House groups saved. Fixture group labels will follow these assignments.')}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  return <div className="manager-grid house-groups-workspace"><section className="manager-card span-2"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Tournament structure · {event.name}</span><h2>Assign houses to groups</h2><p className="helper-copy">Create the pools for this event, then assign each house. A house can belong to only one group.</p></div><span className="published-tag is-draft">{event.competition_mode==='INTER_HOUSE'?'Inter-house':'Open competition'}</span></div>{event.competition_mode!=='INTER_HOUSE'&&<div className="callout-note">This event is currently an Open competition. Change its competition format to Inter-house in Event page settings to use house groups.</div>}<div className="group-create-row"><label>New group name<input value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Group A" onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();addGroup()}}}/></label><button type="button" className="button button-dark" onClick={addGroup} disabled={!name.trim()}><Plus size={15}/> Add group</button></div><div className="house-group-list">{groups.map((g,i)=><section className="house-group-card" key={`${g.name}-${i}`}><div className="house-group-title"><div><span className="eyebrow dark-eyebrow">Pool {i+1}</span><h3>{g.name}</h3><small>{g.houses.length} of 12 houses assigned</small></div><button type="button" className="icon-button danger" aria-label={`Remove ${g.name}`} onClick={()=>setGroups(groups.filter((_,j)=>j!==i))}><X size={15}/></button></div><div className="house-assignment-grid">{HOUSE_NAMES.map(h=><label className={`house-choice ${g.houses.includes(h)?'selected':''} ${assigned.has(h)&&!g.houses.includes(h)?'assigned-elsewhere':''}`} key={h}><input type="checkbox" checked={g.houses.includes(h)} disabled={assigned.has(h)&&!g.houses.includes(h)} onChange={()=>toggle(i,h)}/><span>{h}</span>{assigned.has(h)&&!g.houses.includes(h)&&<small>Assigned</small>}</label>)}</div></section>)}{groups.length===0&&<div className="inline-empty">No groups created yet. Add Group A, Group B or the pool names used in this competition.</div>}</div><div className="group-save-bar"><div>{assigned.size} houses assigned · {12-assigned.size} unassigned</div><button type="button" className="button button-dark" onClick={save} disabled={busy||event.competition_mode!=='INTER_HOUSE'}>{busy?'Saving…':'Save group assignments'} <Check size={15}/></button></div>{error&&<div className="form-error">{error}</div>}{message&&<div className="success-message">{message}</div>}</section><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Assignment summary</span><h2>Group coverage</h2></div></div>{groups.map(g=><div className="group-summary-row" key={g.name}><b>{g.name}</b><span>{g.houses.length} houses</span><small>{g.houses.join(' · ')||'No houses assigned'}</small></div>)}<div className="group-summary-row"><b>Unassigned</b><span>{12-assigned.size} houses</span><small>{HOUSE_NAMES.filter(h=>!assigned.has(h)).join(' · ')||'All houses assigned'}</small></div><p className="helper-copy">Unassigned houses will not appear in a group's points table until assigned to that pool.</p></section></div>
}

function EventPageManager({event,onUpdated,permissions}:{event:Event;onUpdated:(e:Event)=>void;permissions:{edit_content:boolean}}) {
  const [form,setForm]=useState({name:event.name,competition_mode:event.competition_mode||'OPEN',tagline:event.tagline,description:event.description,banner_url:event.banner_url,accent:event.accent,published:event.published,modules:event.page_config?.modules||[] as string[],points_per_win:Number(event.scoring_config?.points_per_win??3),points_per_draw:Number(event.scoring_config?.points_per_draw??1)})
  const [saving,setSaving]=useState(false);const [message,setMessage]=useState('');const [error,setError]=useState('')
  useEffect(()=>{setForm({name:event.name,competition_mode:event.competition_mode||'OPEN',tagline:event.tagline,description:event.description,banner_url:event.banner_url,accent:event.accent,published:event.published,modules:event.page_config?.modules||[],points_per_win:Number(event.scoring_config?.points_per_win??3),points_per_draw:Number(event.scoring_config?.points_per_draw??1)})},[event.id])
  function toggleModule(m:string){setForm(f=>({...f,modules:f.modules.includes(m)?f.modules.filter(x=>x!==m):[...f.modules,m]}))}
  async function save(){setSaving(true);setError('');setMessage('');try{const updated=await patch<Event>(`/admin/events/${event.id}`,{name:form.name,competition_mode:form.competition_mode,tagline:form.tagline,description:form.description,banner_url:form.banner_url,accent:form.accent,published:form.published,page_config:{...event.page_config,modules:form.modules},scoring_config:{...event.scoring_config,points_per_win:form.points_per_win,points_per_draw:form.points_per_draw}});onUpdated(updated);setMessage(updated.published?`Published successfully. Public page: /events/${updated.slug}`:'Event page settings saved as draft.')}catch(e){setError((e as Error).message)}finally{setSaving(false)}}
  async function setPublication(next:boolean){setSaving(true);setError('');setMessage('');try{const updated=await patch<Event>(`/admin/events/${event.id}`,{name:form.name,competition_mode:form.competition_mode,tagline:form.tagline,description:form.description,banner_url:form.banner_url,accent:form.accent,published:next,page_config:{...event.page_config,modules:form.modules},scoring_config:{...event.scoring_config,points_per_win:form.points_per_win,points_per_draw:form.points_per_draw}});setForm(f=>({...f,published:next}));onUpdated(updated);setMessage(next?`Event is live. Public link: https://sports-at-paradox.vercel.app/events/${updated.slug}`:'Event unpublished. It is hidden from participants.')}catch(e){setError((e as Error).message)}finally{setSaving(false)}}
  return <div className="manager-grid">{permissions.edit_content&&<><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Page details</span><h2>Event details</h2></div><span className={`published-tag ${form.published?'is-published':'is-draft'}`}>{form.published?'Live on public portal':'Draft · hidden'}</span></div><div className="form-grid"><label className="span-2">Event name<input value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></label><label>Competition format<select value={form.competition_mode} onChange={e=>{const mode=e.target.value as 'INTER_HOUSE'|'OPEN';setForm(f=>({...f,competition_mode:mode,modules:mode==='INTER_HOUSE'&&event.category!=='ATHLETICS'?[...new Set([...f.modules,'POINTS_TABLE'])]:mode==='OPEN'?f.modules.filter(m=>m!=='POINTS_TABLE'):f.modules}))}}><option value="OPEN">Open competition</option><option value="INTER_HOUSE">Inter-house</option></select></label><label className="span-2">Tagline<input value={form.tagline} onChange={e=>setForm({...form,tagline:e.target.value})}/></label><label className="span-2">Description<textarea rows={4} value={form.description} onChange={e=>setForm({...form,description:e.target.value})}/></label><label className="span-2">Event poster image URL<input value={form.banner_url} onChange={e=>setForm({...form,banner_url:e.target.value})} placeholder="Paste poster image URL or Google Drive share link"/><small className="field-hint">Google Drive: set General access to Anyone with the link · Viewer, then paste the share link.</small></label>{form.banner_url.trim()&&safeExternalUrl(form.banner_url)&&<div className="poster-admin-preview"><span className="field-hint">Poster preview</span><EventPoster url={form.banner_url} title={form.name||'Event poster'}/></div>}<label>Accent colour<input type="color" value={form.accent} onChange={e=>setForm({...form,accent:e.target.value})}/></label><label className="toggle-label">{form.published?'Visible on public portal':'Keep event hidden'}<input type="checkbox" checked={form.published} onChange={e=>setForm({...form,published:e.target.checked})}/><span className="toggle-ui"/></label>{(form.modules.includes('POINTS_TABLE')||form.modules.includes('STANDINGS'))&&<><label>Points per win<input type="number" min="0" step="0.5" value={form.points_per_win} onChange={e=>setForm({...form,points_per_win:Number(e.target.value)})}/></label><label>Points per draw<input type="number" min="0" step="0.5" value={form.points_per_draw} onChange={e=>setForm({...form,points_per_draw:Number(e.target.value)})}/></label></>}</div><div className="button-row"><button type="button" className="button button-dark" disabled={saving} onClick={save}>{saving?'Saving...':'Save page settings'} <Check size={15}/></button>{!form.published?<button type="button" className="button button-lime" disabled={saving} onClick={()=>setPublication(true)}>{saving?'Publishing...':'Publish event'} <ArrowUpRight size={15}/></button>:<button type="button" className="button button-light" disabled={saving} onClick={()=>setPublication(false)}>Unpublish event</button>}<Link className="button button-light" target="_blank" to={`/events/${event.slug}`}>Preview public page <ArrowUpRight size={15}/></Link></div></section><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Page sections</span><h2>Public page sections</h2></div></div><p className="helper-copy">Turn platform modules on or off to fit the format of your competition. Core data modules remain structured.</p><div className="module-picker">{allModules.map(m=><label key={m} className={`module-option ${form.modules.includes(m)?'selected':''}`}><input type="checkbox" checked={form.modules.includes(m)} onChange={()=>toggleModule(m)} aria-label={`Show ${moduleNames[m]} section`}/><span><b>{moduleNames[m]}</b><small>{m==='POINTS_TABLE'?'Calculated from published results':m==='LEADERBOARD'?'Performance-based event rankings':'Platform section'}</small></span></label>)}</div><div className="button-row"><button type="button" className="button button-dark" onClick={save} disabled={saving}>Save module layout <Check size={15}/></button></div></section></>}{message&&<div className="success-message span-2"><CheckCircle2 size={15}/>{message}</div>}{error&&<div className="form-error span-2"><CircleAlert size={15}/>{error}</div>}</div>
}

function SectionContent({section}:{section:Section}) {
  if(section.section_type==='IMAGE')return safeExternalUrl(section.content)?<img className="custom-section-image" src={imageDisplayUrl(section.content)} alt={section.title} loading="lazy"/>:<div className="inline-empty">Add a valid https:// image URL to display this image.</div>;
  if(section.section_type==='LINK')return safeExternalUrl(section.content)?<a className="custom-section-link" href={safeExternalUrl(section.content)} target="_blank" rel="noreferrer">Open {section.title} <ArrowUpRight size={15}/></a>:<div className="inline-empty">Add a valid https:// destination URL to display this link.</div>;
  if(section.section_type==='TABLE'){
    try{const data=JSON.parse(section.content) as {headers:string[];rows:(string|number)[][]};return <div className="points-table-wrap"><table className="points-table"><thead><tr>{data.headers.map((h,i)=><th key={i}>{h}</th>)}</tr></thead><tbody>{data.rows.map((row,i)=><tr key={i}>{row.map((cell,j)=><td key={j}>{cell}</td>)}</tr>)}</tbody></table></div>}catch{return <div className="inline-empty">This table has not been configured correctly yet.</div>}
  }
  return <p className="lead-copy">{section.content}</p>
}
function FixturesManager({event,permissions}:{event:Event;permissions:{manage_fixtures:boolean;submit_results:boolean;approve_results:boolean;publish:boolean}}) {
  const blankForm = () => ({title:'',round_name:'',group_name:'',category_name:'',participant_a:'',participant_b:'',participant_a_house:'',participant_b_house:'',venue:'',scheduled_at:'',status:'UPCOMING'})
  const [matches,setMatches]=useState<Match[]>([])
  const loadedMoreMatches=useRef(false)
  const [fixtureQuery,setFixtureQuery]=useState('')
  const [debouncedFixtureQuery,setDebouncedFixtureQuery]=useState('')
  const [matchStatusFilter,setMatchStatusFilter]=useState('')
  const [resultFilter,setResultFilter]=useState('')
  const [hasMoreMatches,setHasMoreMatches]=useState(false)
  const [loadingMoreMatches,setLoadingMoreMatches]=useState(false)
  const [loading,setLoading]=useState(true)
  const [error,setError]=useState('')
  const [showForm,setShowForm]=useState(false)
  const [editingId,setEditingId]=useState<number|null>(null)
  const [form,setForm]=useState(blankForm)
  const [resultFor,setResultFor]=useState<Match|null>(null)
  const [resultForm,setResultForm]=useState({score_a:'',score_b:'',result_summary:'',winner:''})
  const [busy,setBusy]=useState(false)
  const [showGenerator,setShowGenerator]=useState(false)
  const [generatorNames,setGeneratorNames]=useState('')
  const [generatorVenue,setGeneratorVenue]=useState('')
  const [generatorFirstMatchAt,setGeneratorFirstMatchAt]=useState('')
  const [generatorInterval,setGeneratorInterval]=useState('60')
  const [replaceDrafts,setReplaceDrafts]=useState(false)
  const [generatorFormat,setGeneratorFormat]=useState<'ROUND_ROBIN'|'SINGLE_ELIMINATION'>('ROUND_ROBIN')
  const [generatorGroup,setGeneratorGroup]=useState('')
  const [draftRestoreAttempted,setDraftRestoreAttempted]=useState(false)
  const eventGroups=(event.page_config?.house_groups as {name:string;houses:string[]}[]|undefined)||[]
  const houseToGroup=new Map(eventGroups.flatMap(g=>g.houses.map(h=>[h,g.name] as [string,string])))
  const matchListUrl=(offset:number)=>{const params=new URLSearchParams({limit:'51',offset:String(offset)});if(debouncedFixtureQuery)params.set('q',debouncedFixtureQuery);if(matchStatusFilter)params.set('status',matchStatusFilter);if(resultFilter)params.set('result_state',resultFilter);return `/admin/events/${event.id}/matches?${params.toString()}`}
  const refresh=()=>{loadedMoreMatches.current=false;return get<Match[]>(matchListUrl(0)).then(rows=>{setMatches(rows.slice(0,50));setHasMoreMatches(rows.length>50)}).catch(e=>setError(e.message)).finally(()=>setLoading(false))}
  useEffect(()=>{const timer=window.setTimeout(()=>setDebouncedFixtureQuery(fixtureQuery.trim()),250);return()=>window.clearTimeout(timer)},[fixtureQuery])
  useEffect(()=>{let active=true;loadedMoreMatches.current=false;setLoading(true);setMatches([]);setHasMoreMatches(false);const load=()=>{if(document.visibilityState!=='visible'||loadedMoreMatches.current)return;void get<Match[]>(matchListUrl(0)).then(rows=>{if(active){setMatches(rows.slice(0,50));setHasMoreMatches(rows.length>50);setError('')}}).catch(e=>{if(active)setError(e.message)}).finally(()=>{if(active)setLoading(false)})};load();const timer=window.setInterval(load,12000);const visible=()=>{if(document.visibilityState==='visible')load()};document.addEventListener('visibilitychange',visible);window.addEventListener('sports:server-change',load);return()=>{active=false;window.clearInterval(timer);document.removeEventListener('visibilitychange',visible);window.removeEventListener('sports:server-change',load)}},[event.id,debouncedFixtureQuery,matchStatusFilter,resultFilter])
  async function loadMoreMatches(){if(loadingMoreMatches||!hasMoreMatches)return;setLoadingMoreMatches(true);try{const rows=await get<Match[]>(matchListUrl(matches.length));loadedMoreMatches.current=true;setMatches(current=>[...current,...rows.slice(0,50)]);setHasMoreMatches(rows.length>50)}catch(e){setError((e as Error).message)}finally{setLoadingMoreMatches(false)}}
  useEffect(()=>{if(draftRestoreAttempted||!matches.length)return;try{const raw=sessionStorage.getItem(`sports-result-draft-${event.id}`);if(raw){const draft=JSON.parse(raw);const match=matches.find(item=>item.id===draft.match_id);if(match&&draft.form){setResultFor(match);setResultForm(draft.form)}}}catch{/* Ignore a damaged local draft and keep the live server data. */}finally{setDraftRestoreAttempted(true)}},[matches,event.id,draftRestoreAttempted])
  useEffect(()=>{if(!draftRestoreAttempted)return;const key=`sports-result-draft-${event.id}`;if(resultFor){sessionStorage.setItem(key,JSON.stringify({match_id:resultFor.id,form:resultForm,saved_at:new Date().toISOString()}))}else{sessionStorage.removeItem(key)}},[resultFor,resultForm,event.id,draftRestoreAttempted])

  function closeFixtureForm(){setShowForm(false);setEditingId(null);setForm(blankForm())}
  function startCreate(){setEditingId(null);setForm(blankForm());setError('');setShowForm(v=>!v)}
  function startEdit(match:Match){
    const localDate=match.scheduled_at?(()=>{const value=new Date(match.scheduled_at as string);return Number.isNaN(value.getTime())?'':new Date(value.getTime()-value.getTimezoneOffset()*60000).toISOString().slice(0,16)})():''
    setEditingId(match.id)
    setForm({title:match.title,round_name:match.round_name||'',group_name:match.group_name||'',category_name:match.category_name||'',participant_a:match.participant_a,participant_b:match.participant_b||'',participant_a_house:match.participant_a_house||(event.competition_mode==='INTER_HOUSE'?HOUSE_NAMES.find(h=>h.toLowerCase()===match.participant_a.toLowerCase())||'':''),participant_b_house:match.participant_b_house||(event.competition_mode==='INTER_HOUSE'?HOUSE_NAMES.find(h=>h.toLowerCase()===match.participant_b.toLowerCase())||'':''),venue:match.venue||'',scheduled_at:localDate,status:match.status==='IN_PROGRESS'?'LIVE':match.status})
    setError('');setShowForm(true)
  }
  async function saveFixture(e:FormEvent){
    e.preventDefault();setBusy(true);setError('')
    const inferredGroup=event.competition_mode==='INTER_HOUSE'&&houseToGroup.get(form.participant_a_house)===houseToGroup.get(form.participant_b_house)?(houseToGroup.get(form.participant_a_house)||''):'';const payload={...form,group_name:form.group_name||inferredGroup,...(event.competition_mode==='INTER_HOUSE'?{participant_a:form.participant_a_house,participant_b:form.participant_b_house}:{}),scheduled_at:form.scheduled_at?new Date(form.scheduled_at).toISOString():null}
    try{
      if(editingId!==null) await patch(`/admin/matches/${editingId}`,payload)
      else await post(`/admin/events/${event.id}/matches`,payload)
      closeFixtureForm();await refresh()
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function generateFixtures(e:FormEvent){
    e.preventDefault();setBusy(true);setError('')
    const participants=generatorNames.split(/[\\n,;]+/).map(x=>x.trim()).filter(Boolean)
    if(generatorFormat==='ROUND_ROBIN'&&event.competition_mode==='INTER_HOUSE'&&!generatorGroup){setError('Select a configured group.');setBusy(false);return}
    if(generatorFormat==='ROUND_ROBIN'&&event.competition_mode==='OPEN'&&participants.length<2){setError('Enter at least two teams or participants.');setBusy(false);return}
    if(generatorFormat==='SINGLE_ELIMINATION'&&participants.length<2){setError('Enter at least two participants.');setBusy(false);return}
    if(!generatorVenue.trim()||!generatorFirstMatchAt){setError('Enter a venue and the first match date and time.');setBusy(false);return}
    try{
      const path=generatorFormat==='ROUND_ROBIN'?`/admin/events/${event.id}/generate/round-robin`:`/admin/events/${event.id}/generate/single-elimination`
      const payload=generatorFormat==='ROUND_ROBIN'
        ?{...(event.competition_mode==='OPEN'?{participants}:{}),group_name:generatorGroup,venue:generatorVenue,first_match_at:new Date(generatorFirstMatchAt).toISOString(),interval_minutes:Number(generatorInterval),replace_drafts:replaceDrafts}
        :{participants,venue:generatorVenue,first_match_at:new Date(generatorFirstMatchAt).toISOString(),interval_minutes:Number(generatorInterval)}
      await post(path,payload);setShowGenerator(false);setGeneratorNames('');setReplaceDrafts(false);await refresh()
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function submitResult(e:FormEvent){e.preventDefault();if(!resultFor)return;setBusy(true);setError('');try{await postIdempotent(`/admin/matches/${resultFor.id}/submit-result`,{score:{side_a:resultForm.score_a,side_b:resultForm.score_b},result_summary:resultForm.result_summary.trim()||undefined,winner:resultForm.winner});setResultFor(null);await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  async function resultAction(id:number,action:string){setBusy(true);setError('');try{await post(`/admin/matches/${id}/${action}-result`);await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  async function updateMatchStatus(id:number,status:string){setBusy(true);setError('');try{await patch(`/admin/matches/${id}`,{status});await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  async function deleteMatch(id:number){if(!window.confirm('Delete this fixture? This cannot be undone.'))return;setBusy(true);setError('');try{await del(`/admin/matches/${id}`);await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}

  return <div className="manager-card fixture-manager">
    <div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Fixtures · {event.name}</span><h2>Schedule and results</h2></div>{permissions.manage_fixtures&&<button type="button" className="button button-dark" onClick={startCreate}><Plus size={15}/> Add fixture</button>}</div>
    <div className="fixture-summary"><span>{matches.length} shown{hasMoreMatches?' · more available':''}</span><span>{matches.filter(m=>m.result_state==='SUBMITTED').length} results need review in this view</span><span>{matches.filter(m=>m.result_state==='PUBLISHED').length} published in this view</span></div>
    <div className="admin-list-toolbar"><label className="search-box"><Search size={16}/><input type="search" value={fixtureQuery} onChange={e=>setFixtureQuery(e.target.value)} placeholder="Search fixtures, teams or venues" aria-label="Search fixtures"/></label><label>Status<select value={matchStatusFilter} onChange={e=>setMatchStatusFilter(e.target.value)}><option value="">All statuses</option><option value="UPCOMING">Upcoming</option><option value="LIVE">Live</option><option value="COMPLETED">Completed</option><option value="POSTPONED">Postponed</option><option value="CANCELLED">Cancelled</option></select></label><label>Result<select value={resultFilter} onChange={e=>setResultFilter(e.target.value)}><option value="">All result states</option><option value="NONE">No result</option><option value="SUBMITTED">Needs review</option><option value="APPROVED">Approved</option><option value="PUBLISHED">Published</option><option value="REJECTED">Rejected</option></select></label></div>
    {permissions.manage_fixtures&&<div className="button-row fixture-generator-actions"><button type="button" className="button button-light" onClick={()=>{setShowGenerator(v=>!v);setShowForm(false)}}><Table2 size={15}/> Generate tournament fixtures</button></div>}
    {showGenerator&&permissions.manage_fixtures&&<form className="inline-form" onSubmit={generateFixtures}>
      <h3>Generate tournament fixtures</h3>
      <p className="helper-copy">Single round-robin means every house in the selected group plays every other house exactly once. No return fixtures are created.</p>
      <div className="form-grid">
        <label>Format<select value={generatorFormat} onChange={e=>setGeneratorFormat(e.target.value as 'ROUND_ROBIN'|'SINGLE_ELIMINATION')}><option value="ROUND_ROBIN">Single round-robin (once per opponent)</option><option value="SINGLE_ELIMINATION">Single elimination / knockout</option></select></label>
        {generatorFormat==='ROUND_ROBIN'&&event.competition_mode==='INTER_HOUSE'&&<label>Group<select required value={generatorGroup} onChange={e=>setGeneratorGroup(e.target.value)}><option value="">Select group</option>{eventGroups.map(g=><option key={g.name} value={g.name}>{g.name} · {g.houses.length} houses</option>)}</select></label>}
        {generatorFormat==='ROUND_ROBIN'&&event.competition_mode==='INTER_HOUSE'&&<div className="span-2 callout-note"><b>Participants loaded automatically:</b> {(eventGroups.find(g=>g.name===generatorGroup)?.houses||[]).join(' · ')||'Select a group to preview its assigned houses.'}</div>}
        {(generatorFormat==='SINGLE_ELIMINATION'||event.competition_mode==='OPEN')&&<label className="span-2">Participants, one per line or comma-separated<textarea rows={4} required value={generatorNames} onChange={e=>setGeneratorNames(e.target.value)} placeholder="Team A, Team B, Team C…"/></label>}
        <label>Venue<input required value={generatorVenue} onChange={e=>setGeneratorVenue(e.target.value)} placeholder="e.g. Main Football Ground"/></label>
        <label>First match date and time<input required type="datetime-local" value={generatorFirstMatchAt} onChange={e=>setGeneratorFirstMatchAt(e.target.value)}/></label>
        <label>Minutes between matches<input type="number" min="5" max="1440" step="5" value={generatorInterval} onChange={e=>setGeneratorInterval(e.target.value)}/></label>
        {generatorFormat==='ROUND_ROBIN'&&<label className="toggle-label">Replace existing draft fixtures<input type="checkbox" checked={replaceDrafts} onChange={e=>setReplaceDrafts(e.target.checked)}/><span className="toggle-ui"/></label>}
      </div>
      <p className="helper-copy">The system schedules fixtures sequentially from the start time using the selected interval and venue. It will not overwrite any group containing submitted, approved or published results.</p>
      <div className="button-row"><button type="submit" className="button button-dark" disabled={busy}>{busy?'Generating…':'Generate fixtures'} <Check size={15}/></button><button type="button" className="button button-light" onClick={()=>setShowGenerator(false)}>Cancel</button></div>
    </form>}
    {showForm&&permissions.manage_fixtures&&<form className="inline-form" onSubmit={saveFixture}>
      <h3>{editingId!==null?'Edit fixture':'New fixture'}</h3>
      <div className="form-grid">
        <label>Match title<input required value={form.title} onChange={e=>setForm({...form,title:e.target.value})}/></label>
        <label>Round / stage<input value={form.round_name} onChange={e=>setForm({...form,round_name:e.target.value})} placeholder="League stage"/></label><label>Group / pool<select value={form.group_name} onChange={e=>setForm({...form,group_name:e.target.value})}><option value="">{eventGroups.length?"Auto from house assignment":"Overall / no group"}</option>{eventGroups.map(g=><option key={g.name} value={g.name}>{g.name}</option>)}</select><small className="field-hint">For inter-house fixtures, the group is inferred from the assigned houses when both belong to the same pool.</small></label>
        {event.competition_mode==='INTER_HOUSE'?<>
          <label>House A<select required value={form.participant_a_house} onChange={e=>setForm({...form,participant_a:e.target.value,participant_a_house:e.target.value,participant_b:e.target.value===form.participant_b_house?'':form.participant_b,participant_b_house:e.target.value===form.participant_b_house?'':form.participant_b_house})}><option value="">Select first house</option>{HOUSE_NAMES.map(h=><option key={h} value={h}>{h}</option>)}</select></label>
          <label>House B<select required value={form.participant_b_house} onChange={e=>setForm({...form,participant_b:e.target.value,participant_b_house:e.target.value})}><option value="">Select opposing house</option>{HOUSE_NAMES.filter(h=>h!==form.participant_a_house).map(h=><option key={h} value={h}>{h}</option>)}</select></label>
        </>:<>
          <label>Team / participant A<input required value={form.participant_a} onChange={e=>setForm({...form,participant_a:e.target.value})} placeholder="Enter team, player or pair name"/></label>
          <label>Team / participant B<input required value={form.participant_b} onChange={e=>setForm({...form,participant_b:e.target.value})} placeholder="Enter team, player or pair name"/></label>
          {editingId!==null&&<><label>House affiliation · Side A<select value={form.participant_a_house} onChange={e=>setForm({...form,participant_a_house:e.target.value})}><option value="">No house / optional</option>{HOUSE_NAMES.map(h=><option key={h} value={h}>{h}</option>)}</select></label><label>House affiliation · Side B<select value={form.participant_b_house} onChange={e=>setForm({...form,participant_b_house:e.target.value})}><option value="">No house / optional</option>{HOUSE_NAMES.map(h=><option key={h} value={h}>{h}</option>)}</select></label></>}
        </>}
        <label>Venue<input value={form.venue} onChange={e=>setForm({...form,venue:e.target.value})}/></label>
        <label>Date and time<input type="datetime-local" value={form.scheduled_at} onChange={e=>setForm({...form,scheduled_at:e.target.value})}/></label>
        <label>Match status<select value={form.status} onChange={e=>setForm({...form,status:e.target.value})}><option value="UPCOMING">Upcoming</option><option value="LIVE">Live now</option><option value="POSTPONED">Postponed</option><option value="CANCELLED">Cancelled</option></select></label>
      </div>
      {event.competition_mode==='INTER_HOUSE'&&<p className="helper-copy">Select two different houses. The fixture will be displayed everywhere as <b>House A vs House B</b>; no separate team name is used.</p>}
      {event.competition_mode==='OPEN'&&editingId!==null&&<p className="helper-copy">House affiliation is optional for open events. You can add it here if the participant represents a house.</p>}
      <div className="button-row"><button type="submit" className="button button-dark" disabled={busy}>{editingId!==null?'Save fixture changes':'Create fixture'} <Check size={15}/></button><button type="button" className="button button-light" onClick={closeFixtureForm}>Cancel</button></div>
    </form>}
    {loading?<div className="loading-block">Loading fixtures <span className="loader"/></div>:<div className="admin-fixture-list">{matches.map(m=>{
      const locked=['SUBMITTED','APPROVED','PUBLISHED'].includes(m.result_state)
      const currentStatus=m.status==='IN_PROGRESS'?'LIVE':m.status
      return <div className="admin-fixture" key={m.id}>
        <div className="admin-fixture-main"><div className="admin-fixture-meta"><span>{[m.group_name,m.round_name||m.category_name||'Fixture'].filter(Boolean).join(' · ')}</span><span>{m.scheduled_at?new Date(m.scheduled_at).toLocaleString('en-IN',{day:'2-digit',month:'short',hour:'numeric',minute:'2-digit'}):'Time TBA'}</span></div><b>{m.participant_a} <i>vs</i> {m.participant_b||'—'}</b><small>{[m.title,m.venue].filter(Boolean).join(' · ')}</small>{m.result_summary&&<p>{m.result_summary} {m.winner&&`· Winner: ${m.winner}`}</p>}</div>
        <div className="admin-fixture-actions"><span className={`status-chip ${currentStatus.toLowerCase()}`}>{currentStatus.replaceAll('_',' ').toLowerCase()}</span>{m.result_state!=='NONE'&&<span className={`status-chip ${m.result_state.toLowerCase()}`}>{m.result_state.replaceAll('_',' ').toLowerCase()}</span>}
          {permissions.manage_fixtures&&!locked&&<><label className="fixture-status-control"><span>Match status</span><select className="fixture-status-select" value={m.status} disabled={busy} onChange={e=>updateMatchStatus(m.id,e.target.value==='IN_PROGRESS'?'LIVE':e.target.value)}><option value="UPCOMING">Upcoming</option><option value="LIVE">Live now</option><option value="POSTPONED">Postponed</option><option value="CANCELLED">Cancelled</option></select></label><button type="button" className="mini-action subtle" disabled={busy} onClick={()=>startEdit(m)}>Edit fixture</button><button type="button" className="mini-action subtle" disabled={busy} onClick={()=>deleteMatch(m.id)}>Delete fixture</button></>}
          {m.result_state==='SUBMITTED'?permissions.approve_results?<><button type="button" className="mini-action" disabled={busy} onClick={()=>resultAction(m.id,'approve')}>Approve</button><button type="button" className="mini-action subtle" disabled={busy} onClick={()=>resultAction(m.id,'reject')}>Reject</button></>:<small>Awaiting authorised review</small>:m.result_state==='APPROVED'?permissions.publish?<button type="button" className="mini-action" disabled={busy} onClick={()=>resultAction(m.id,'publish')}>Publish</button>:<small>Awaiting publication</small>:permissions.submit_results?<button type="button" className="mini-action subtle" onClick={()=>{setResultFor(m);setResultForm({score_a:String(m.score?.side_a??''),score_b:String(m.score?.side_b??''),result_summary:m.result_summary||'',winner:m.winner||''})}}>Enter result</button>:null}
        </div>
      </div>
    })}{!matches.length&&<div className="inline-empty">{fixtureQuery||matchStatusFilter||resultFilter?'No fixtures match these filters. Clear a filter or try another search.':'No fixtures added yet. Create the first fixture for this event.'}</div>}</div>}{hasMoreMatches&&<button type="button" className="button button-light list-more-button" disabled={loadingMoreMatches} onClick={()=>void loadMoreMatches()}>{loadingMoreMatches?'Loading fixtures…':'Load 50 more fixtures'} <ChevronDown size={15}/></button>}
    {event.category==='ATHLETICS'&&<AthleticsResultsManager event={event} permissions={permissions}/>}
    {resultFor&&<div className="modal-backdrop" onClick={()=>setResultFor(null)}><form className="modal-card" onSubmit={submitResult} onClick={e=>e.stopPropagation()}><button type="button" className="modal-close" aria-label="Close result dialog" onClick={()=>setResultFor(null)}><X size={18}/></button><span className="eyebrow dark-eyebrow">Result entry</span><h2>Submit result</h2><p>{resultFor.participant_a} vs {resultFor.participant_b}</p><div className="form-grid result-score-grid"><label>{resultFor.participant_a} score<input required value={resultForm.score_a} onChange={e=>setResultForm({...resultForm,score_a:e.target.value})} placeholder="Enter score"/></label><label>{resultFor.participant_b} score<input required value={resultForm.score_b} onChange={e=>setResultForm({...resultForm,score_b:e.target.value})} placeholder="Enter score"/></label></div><label>Result summary (optional)<input value={resultForm.result_summary} onChange={e=>setResultForm({...resultForm,result_summary:e.target.value})} placeholder="Auto-generated if left blank"/></label><label>Winner / result<select value={resultForm.winner} onChange={e=>setResultForm({...resultForm,winner:e.target.value})}><option value="">Draw / No winner</option><option value={resultFor.participant_a}>{event.competition_mode==='INTER_HOUSE'&&showHouseAffiliation(resultFor.participant_a,resultFor.participant_a_house)?`${resultFor.participant_a} · ${resultFor.participant_a_house}`:resultFor.participant_a}</option><option value={resultFor.participant_b}>{event.competition_mode==='INTER_HOUSE'&&showHouseAffiliation(resultFor.participant_b,resultFor.participant_b_house)?`${resultFor.participant_b} · ${resultFor.participant_b_house}`:resultFor.participant_b}</option>{resultForm.winner&&!([resultFor.participant_a,resultFor.participant_b].includes(resultForm.winner))&&<option value={resultForm.winner}>{resultForm.winner} · existing value</option>}</select></label><div className="callout-note">Submitting sends this result for verification. It will not appear publicly until approved and published.</div><button type="submit" className="button button-dark full-button" disabled={busy}>Submit for verification <ArrowRight size={15}/></button></form></div>}
    {error&&<div className="form-error"><CircleAlert size={15}/>{error}</div>}
  </div>
}

function AthleticsResultsManager({event,permissions}:{event:Event;permissions:{submit_results:boolean;approve_results:boolean;publish:boolean}}) {
  const [rows,setRows]=useState<Performance[]>([]);const [form,setForm]=useState({category_name:'',participant_name:'',house_name:'',performance_label:'Finish time',performance_value:'',performance_unit:'seconds',direction:'ASC',note:''});const [error,setError]=useState('');const [busy,setBusy]=useState(false)
  const refresh=()=>get<Performance[]>(`/admin/events/${event.id}/performances`).then(setRows).catch(e=>setError(e.message))
  useEffect(()=>{let active=true;const load=()=>{if(document.visibilityState==='visible')void get<Performance[]>(`/admin/events/${event.id}/performances`).then(rows=>{if(active)setRows(rows)}).catch(e=>{if(active)setError(e.message)})};load();const timer=window.setInterval(load,15000);const visible=()=>{if(document.visibilityState==='visible')load()};document.addEventListener('visibilitychange',visible);window.addEventListener('sports:server-change',load);return()=>{active=false;window.clearInterval(timer);document.removeEventListener('visibilitychange',visible);window.removeEventListener('sports:server-change',load)}},[event.id])
  async function submit(e:FormEvent){e.preventDefault();setBusy(true);try{await post(`/admin/events/${event.id}/performances`,{...form,performance_value:Number(form.performance_value)});setForm({...form,participant_name:'',house_name:'',performance_value:'',note:''});await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  async function action(id:number,name:string){setBusy(true);try{await post(`/admin/performances/${id}/${name}`);await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  return <section className="manager-card athletics-manager"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Athletics · performance entry</span><h2>Timing and rankings</h2></div><span className="small-count">{rows.length} entries</span></div><p className="helper-copy">Enter individual race times, distances or other measurable performances. Choose ASC for time-based events (lower is better) and DESC for distance/height events (higher is better).</p>{permissions.submit_results&&<form className="performance-entry-form" onSubmit={submit}><label>Category<input required value={form.category_name} onChange={e=>setForm({...form,category_name:e.target.value})} placeholder="3 KM / Men's High Jump"/></label><label>Participant<input required value={form.participant_name} onChange={e=>setForm({...form,participant_name:e.target.value})}/></label><label>House affiliation {event.competition_mode==='INTER_HOUSE'?'(required)':'(optional)'}<select required={event.competition_mode==='INTER_HOUSE'} value={form.house_name} onChange={e=>setForm({...form,house_name:e.target.value})}><option value="">{event.competition_mode==='INTER_HOUSE'?'Select house':'No house / open entry'}</option>{HOUSE_NAMES.map(h=><option key={h} value={h}>{h}</option>)}</select></label><label>Result label<input value={form.performance_label} onChange={e=>setForm({...form,performance_label:e.target.value})}/></label><label>Value<input required type="number" step="any" value={form.performance_value} onChange={e=>setForm({...form,performance_value:e.target.value})}/></label><label>Unit<input value={form.performance_unit} onChange={e=>setForm({...form,performance_unit:e.target.value})} placeholder="seconds / metres"/></label><label>Ranking direction<select value={form.direction} onChange={e=>setForm({...form,direction:e.target.value})}><option value="ASC">Lower is better</option><option value="DESC">Higher is better</option></select></label><label>Note (optional)<input value={form.note} onChange={e=>setForm({...form,note:e.target.value})}/></label><button type="submit" className="button button-dark" disabled={busy}>{busy?'Submitting...':'Submit performance'} <Plus size={15}/></button></form>}<div className="performance-admin-list">{rows.map(p=><div className="performance-admin-row" key={p.id}><div><b>{p.participant_name}</b><small>{p.category_name} · {p.house_name||'No house'} · {p.performance_value} {p.performance_unit}</small></div><span className={`status-chip ${p.result_state.toLowerCase()}`}>{p.result_state.replaceAll('_',' ').toLowerCase()}</span><div className="performance-actions">{p.result_state==='SUBMITTED'&&permissions.approve_results&&<><button type="button" className="mini-action" onClick={()=>action(p.id,'approve')} disabled={busy}>Approve</button><button type="button" className="mini-action subtle" onClick={()=>action(p.id,'reject')} disabled={busy}>Reject</button></>}{p.result_state==='APPROVED'&&permissions.publish&&<button type="button" className="mini-action" onClick={()=>action(p.id,'publish')} disabled={busy}>Publish</button>}</div></div>)}{!rows.length&&<div className="inline-empty">No performance entries yet.</div>}</div>{error&&<div className="form-error">{error}</div>}</section>
}

function AnnouncementsManager({event,permissions}:{event:Event;permissions:{manage_announcements:boolean;publish:boolean}}) {
  const [items,setItems]=useState<Announcement[]>([])
  const loadedMoreAnnouncements=useRef(false)
  const [query,setQuery]=useState('')
  const [debouncedQuery,setDebouncedQuery]=useState('')
  const [statusFilter,setStatusFilter]=useState('')
  const [priorityFilter,setPriorityFilter]=useState('')
  const [hasMore,setHasMore]=useState(false)
  const [loading,setLoading]=useState(true)
  const [loadingMore,setLoadingMore]=useState(false)
  const [form,setForm]=useState({title:'',body:'',priority:'NORMAL'})
  const [editingId,setEditingId]=useState<number|null>(null)
  const [error,setError]=useState('');const [message,setMessage]=useState('');const [busy,setBusy]=useState(false)
  const announcementUrl=(offset:number)=>{const params=new URLSearchParams({limit:'26',offset:String(offset)});if(debouncedQuery)params.set('q',debouncedQuery);if(statusFilter)params.set('status',statusFilter);if(priorityFilter)params.set('priority',priorityFilter);return `/admin/events/${event.id}/announcements?${params.toString()}`}
  const refresh=()=>{loadedMoreAnnouncements.current=false;return get<Announcement[]>(announcementUrl(0)).then(rows=>{setItems(rows.slice(0,25));setHasMore(rows.length>25)}).catch(e=>setError(e.message))}
  useEffect(()=>{const timer=window.setTimeout(()=>setDebouncedQuery(query.trim()),250);return()=>window.clearTimeout(timer)},[query])
  useEffect(()=>{let active=true;loadedMoreAnnouncements.current=false;setLoading(true);setItems([]);setHasMore(false);const load=()=>{if(document.visibilityState!=='visible'||loadedMoreAnnouncements.current)return;void get<Announcement[]>(announcementUrl(0)).then(rows=>{if(active){setItems(rows.slice(0,25));setHasMore(rows.length>25);setError('')}}).catch(e=>{if(active)setError(e.message)}).finally(()=>{if(active)setLoading(false)})};load();const timer=window.setInterval(load,20000);const visible=()=>{if(document.visibilityState==='visible')load()};document.addEventListener('visibilitychange',visible);window.addEventListener('sports:server-change',load);return()=>{active=false;window.clearInterval(timer);document.removeEventListener('visibilitychange',visible);window.removeEventListener('sports:server-change',load)}},[event.id,debouncedQuery,statusFilter,priorityFilter])
  async function loadMore(){if(loadingMore||!hasMore)return;setLoadingMore(true);try{const rows=await get<Announcement[]>(announcementUrl(items.length));loadedMoreAnnouncements.current=true;setItems(current=>[...current,...rows.slice(0,25)]);setHasMore(rows.length>25)}catch(e){setError((e as Error).message)}finally{setLoadingMore(false)}}
  function resetForm(){setForm({title:'',body:'',priority:'NORMAL'});setEditingId(null)}
  function startEdit(item:Announcement){setEditingId(item.id);setForm({title:item.title,body:item.body,priority:item.priority});setError('');setMessage('')}
  async function save(e:FormEvent){
    e.preventDefault();setBusy(true);setError('');setMessage('')
    try {
      if(editingId){await patch(`/admin/announcements/${editingId}`,form);setMessage('Draft updated.')}
      else {await post(`/admin/events/${event.id}/announcements`,form);setMessage('Announcement saved as a draft.')}
      resetForm();await refresh()
    } catch(e) {setError((e as Error).message)} finally {setBusy(false)}
  }
  async function changeVisibility(item:Announcement){
    setBusy(true);setError('');setMessage('')
    try {await patch(`/admin/announcements/${item.id}/${item.published?'unpublish':'publish'}`,{});setMessage(item.published?'Announcement withdrawn from the public page.':'Announcement published.');await refresh()}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function removeDraft(item:Announcement){
    if(!window.confirm(`Delete the draft “${item.title}”? This cannot be undone.`))return
    setBusy(true);setError('');setMessage('')
    try {await del(`/admin/announcements/${item.id}`);if(editingId===item.id)resetForm();setMessage('Draft deleted.');await refresh()}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  return <div className="manager-grid">
    <section className="manager-card">
      <div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Event updates · {event.name}</span><h2>{editingId?'Edit draft':'New event update'}</h2></div></div>
      {permissions.manage_announcements&&<form className="form-stack" onSubmit={save}>
        <label>Update title<input required maxLength={180} value={form.title} onChange={e=>setForm({...form,title:e.target.value})}/></label>
        <label>Message<textarea rows={5} required maxLength={8000} value={form.body} onChange={e=>setForm({...form,body:e.target.value})}/></label>
        <label>Priority<select value={form.priority} onChange={e=>setForm({...form,priority:e.target.value})}><option value="NORMAL">Normal</option><option value="IMPORTANT">Important</option><option value="URGENT">Urgent</option></select></label>
        <div className="callout-note">{editingId?'Save your changes as a draft. Withdraw a published notice before editing it.':'New event updates are saved as drafts. Publish them when ready for participants.'}</div>
        <div className="button-row"><button type="submit" className="button button-dark" disabled={busy}>{busy?'Saving…':editingId?'Save draft':'Save announcement'} <Check size={15}/></button>{editingId&&<button type="button" className="button button-light" disabled={busy} onClick={resetForm}>Cancel</button>}</div>
      </form>}
      {message&&<div className="success-message">{message}</div>}{error&&<div className="form-error">{error}</div>}
    </section>
    <section className="manager-card">
      <div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Update history</span><h2>Event updates</h2></div><span className="small-count">{items.length} shown{hasMore?' · more available':''}</span></div>
      <div className="admin-list-toolbar announcement-toolbar"><label className="search-box"><Search size={16}/><input type="search" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search sports updates" aria-label="Search sports updates"/></label><label>Status<select value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><option value="">All statuses</option><option value="published">Published</option><option value="draft">Drafts</option></select></label><label>Priority<select value={priorityFilter} onChange={e=>setPriorityFilter(e.target.value)}><option value="">All priorities</option><option value="URGENT">Urgent</option><option value="IMPORTANT">Important</option><option value="NORMAL">Normal</option></select></label></div>
      <div className="announcement-admin-list">{loading?<div className="loading-block">Loading sports updates <span className="loader"/></div>:items.map(item=><article key={item.id}>
        <div className="announcement-meta"><span className={`priority-pill ${item.priority.toLowerCase()}`}>{item.priority.toLowerCase()}</span><span>{new Date(item.created_at).toLocaleString('en-IN')}</span><span className={`published-tag ${item.published?'is-published':'is-draft'}`}>{item.published?'Published':'Draft'}</span></div>
        <h3>{item.title}</h3><p>{item.body}</p>
        {item.updated_at&&item.updated_at!==item.created_at&&<small className="announcement-edited">Edited {new Date(item.updated_at).toLocaleString('en-IN')}</small>}
        <div className="button-row announcement-actions">
          {permissions.publish&&<button type="button" className="mini-action" disabled={busy} onClick={()=>void changeVisibility(item)}>{item.published?'Withdraw':'Publish update'} <ArrowUpRight size={13}/></button>}
          {permissions.manage_announcements&&!item.published&&<><button type="button" className="mini-action subtle" disabled={busy} onClick={()=>startEdit(item)}>Edit</button><button type="button" className="mini-action subtle" disabled={busy} onClick={()=>void removeDraft(item)}>Delete draft</button></>}
        </div>
      </article>)}{!loading&&!items.length&&<div className="inline-empty">{query||statusFilter||priorityFilter?'No updates match these filters.':'No updates for this event yet.'}</div>}</div>
      {hasMore&&<button type="button" className="button button-light list-more-button" disabled={loadingMore} onClick={()=>void loadMore()}>{loadingMore?'Loading sports updates…':'Load 25 more updates'} <ChevronDown size={15}/></button>}
    </section>
  </div>
}

function GeneralAnnouncementsManager() {
  const [items,setItems]=useState<Announcement[]>([])
  const [form,setForm]=useState({title:'',body:'',priority:'NORMAL'})
  const [editingId,setEditingId]=useState<number|null>(null)
  const [query,setQuery]=useState('')
  const [debouncedQuery,setDebouncedQuery]=useState('')
  const [statusFilter,setStatusFilter]=useState('')
  const [priorityFilter,setPriorityFilter]=useState('')
  const [loading,setLoading]=useState(true)
  const [loadingMore,setLoadingMore]=useState(false)
  const [hasMore,setHasMore]=useState(false)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [message,setMessage]=useState('')
  const loadedMore=useRef(false)
  const listUrl=(offset:number)=>{const params=new URLSearchParams({limit:'26',offset:String(offset)});if(debouncedQuery)params.set('q',debouncedQuery);if(statusFilter)params.set('status',statusFilter);if(priorityFilter)params.set('priority',priorityFilter);return `/admin/general-announcements?${params.toString()}`}
  const refresh=()=>{loadedMore.current=false;return get<Announcement[]>(listUrl(0)).then(rows=>{setItems(rows.slice(0,25));setHasMore(rows.length>25)}).catch(err=>setError((err as Error).message))}
  useEffect(()=>{const timer=window.setTimeout(()=>setDebouncedQuery(query.trim()),250);return()=>window.clearTimeout(timer)},[query])
  useEffect(()=>{let active=true;loadedMore.current=false;setLoading(true);setItems([]);setHasMore(false);const load=()=>{if(document.visibilityState!=='visible'||loadedMore.current)return;void get<Announcement[]>(listUrl(0)).then(rows=>{if(active){setItems(rows.slice(0,25));setHasMore(rows.length>25);setError('')}}).catch(err=>{if(active)setError((err as Error).message)}).finally(()=>{if(active)setLoading(false)})};load();const timer=window.setInterval(load,20000);const visible=()=>{if(document.visibilityState==='visible')load()};document.addEventListener('visibilitychange',visible);window.addEventListener('sports:server-change',load);return()=>{active=false;window.clearInterval(timer);document.removeEventListener('visibilitychange',visible);window.removeEventListener('sports:server-change',load)}},[debouncedQuery,statusFilter,priorityFilter])
  function reset(){setEditingId(null);setForm({title:'',body:'',priority:'NORMAL'})}
  function edit(item:Announcement){setEditingId(item.id);setForm({title:item.title,body:item.body,priority:item.priority});setMessage('');setError('')}
  async function save(e:FormEvent){e.preventDefault();setBusy(true);setError('');setMessage('');try{if(editingId!==null){await patch(`/admin/general-announcements/${editingId}`,form);setMessage('Department update draft updated.')}else{await post('/admin/general-announcements',form);setMessage('Department update saved as a draft.')}reset();await refresh()}catch(err){setError((err as Error).message)}finally{setBusy(false)}}
  async function visibility(item:Announcement){setBusy(true);setError('');try{await patch(`/admin/general-announcements/${item.id}/${item.published?'unpublish':'publish'}`,{});setMessage(item.published?'Announcement withdrawn.':'Department update published.');await refresh()}catch(err){setError((err as Error).message)}finally{setBusy(false)}}
  async function remove(item:Announcement){if(!window.confirm(`Delete the draft “${item.title}”? This cannot be undone.`))return;setBusy(true);try{await del(`/admin/general-announcements/${item.id}`);if(editingId===item.id)reset();setMessage('Draft deleted.');await refresh()}catch(err){setError((err as Error).message)}finally{setBusy(false)}}
  async function loadMore(){if(loadingMore||!hasMore)return;setLoadingMore(true);try{const rows=await get<Announcement[]>(listUrl(items.length));loadedMore.current=true;setItems(current=>[...current,...rows.slice(0,25)]);setHasMore(rows.length>25)}catch(err){setError((err as Error).message)}finally{setLoadingMore(false)}}
  return <div className="manager-grid"><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Sports Department · public portal</span><h2>{editingId!==null?'Edit department update':'New department update'}</h2></div></div><p className="helper-copy">These notices appear in the public announcements feed and home page. They are not attached to an individual event.</p><form className="form-stack" onSubmit={save}><label>Update title<input required maxLength={180} value={form.title} onChange={e=>setForm({...form,title:e.target.value})}/></label><label>Message<textarea rows={5} required maxLength={8000} value={form.body} onChange={e=>setForm({...form,body:e.target.value})}/></label><label>Priority<select value={form.priority} onChange={e=>setForm({...form,priority:e.target.value})}><option value="NORMAL">Normal</option><option value="IMPORTANT">Important</option><option value="URGENT">Urgent</option></select></label><div className="button-row"><button type="submit" className="button button-dark" disabled={busy}>{busy?'Saving…':editingId!==null?'Save draft':'Save announcement'} <Check size={15}/></button>{editingId!==null&&<button type="button" className="button button-light" disabled={busy} onClick={reset}>Cancel</button>}</div></form>{message&&<div className="success-message">{message}</div>}{error&&<div className="form-error">{error}</div>}</section><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Department-wide notices</span><h2>Department updates</h2></div><span className="small-count">{items.length} shown{hasMore?' · more available':''}</span></div><div className="admin-list-toolbar announcement-toolbar"><label className="search-box"><Search size={16}/><input type="search" value={query} onChange={e=>setQuery(e.target.value)} aria-label="Search department updates" placeholder="Search sports updates"/></label><label>Status<select value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><option value="">All statuses</option><option value="published">Published</option><option value="draft">Drafts</option></select></label><label>Priority<select value={priorityFilter} onChange={e=>setPriorityFilter(e.target.value)}><option value="">All priorities</option><option value="URGENT">Urgent</option><option value="IMPORTANT">Important</option><option value="NORMAL">Normal</option></select></label></div><div className="announcement-admin-list">{loading?<div className="loading-block">Loading sports updates <span className="loader"/></div>:items.map(item=><article key={item.id}><div className="announcement-meta"><span className={`priority-pill ${item.priority.toLowerCase()}`}>{item.priority.toLowerCase()}</span><span>{new Date(item.created_at).toLocaleString('en-IN')}</span><span className={`published-tag ${item.published?'is-published':'is-draft'}`}>{item.published?'Published':'Draft'}</span></div><h3>{item.title}</h3><p>{item.body}</p><div className="button-row announcement-actions"><button type="button" className="mini-action" disabled={busy} onClick={()=>void visibility(item)}>{item.published?'Withdraw':'Publish update'} <ArrowUpRight size={13}/></button>{!item.published&&<><button type="button" className="mini-action subtle" disabled={busy} onClick={()=>edit(item)}>Edit</button><button type="button" className="mini-action subtle" disabled={busy} onClick={()=>void remove(item)}>Delete draft</button></>}</div></article>)}{!loading&&!items.length&&<div className="inline-empty">{query||statusFilter||priorityFilter?'No department updates match these filters.':'No department-wide updates yet.'}</div>}</div>{hasMore&&<button type="button" className="button button-light list-more-button" disabled={loadingMore} onClick={()=>void loadMore()}>{loadingMore?'Loading sports updates…':'Load 25 more updates'} <ChevronDown size={15}/></button>}</section></div>
}

function ContactDirectoryManager({event}:{event?:Event}) {
  const [contacts,setContacts]=useState<PublicContact[]>([])
  const [form,setForm]=useState({name:'',title:'',email:'',phone:'',sort_order:0,is_active:true})
  const [editingId,setEditingId]=useState<number|null>(null)
  const [loading,setLoading]=useState(true)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [message,setMessage]=useState('')
  const endpoint=event?`/admin/events/${event.id}/contacts`:'/admin/contacts'
  async function refresh(){try{setContacts(await get<PublicContact[]>(endpoint));setError('')}catch(err){setError((err as Error).message)}finally{setLoading(false)}}
  useEffect(()=>{let active=true;setLoading(true);void get<PublicContact[]>(endpoint).then(rows=>{if(active){setContacts(rows);setError('')}}).catch(err=>{if(active)setError((err as Error).message)}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[endpoint])
  function reset(){setEditingId(null);setForm({name:'',title:'',email:'',phone:'',sort_order:0,is_active:true})}
  function edit(contact:PublicContact){setEditingId(contact.id);setForm({name:contact.name,title:contact.title,email:contact.email,phone:contact.phone,sort_order:contact.sort_order,is_active:contact.is_active});setError('');setMessage('')}
  async function save(e:FormEvent){e.preventDefault();setBusy(true);setError('');setMessage('');try{if(editingId!==null){const path=event?`/admin/event-contacts/${editingId}`:`/admin/contacts/${editingId}`;await patch(path,form);setMessage('Contact details updated.')}else{await post(endpoint,form);setMessage('Contact added to the public page.')}reset();await refresh()}catch(err){setError((err as Error).message)}finally{setBusy(false)}}
  async function remove(contact:PublicContact){if(!window.confirm(`Remove ${contact.name} from the public contact page?`))return;setBusy(true);setError('');try{const path=event?`/admin/event-contacts/${contact.id}`:`/admin/contacts/${contact.id}`;await del(path);if(editingId===contact.id)reset();setMessage('Contact removed.');await refresh()}catch(err){setError((err as Error).message)}finally{setBusy(false)}}
  return <section className={`manager-card contact-directory-manager ${event?'span-2':''}`}><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">{event?`Public event contacts · ${event.name}`:'Public contact page'}</span><h2>{editingId!==null?'Edit contact':'Contact directory'}</h2></div><span className="small-count">{contacts.length} contacts</span></div>{!event&&<p className="helper-copy">Sports Department support email: <a href="mailto:sports@iitmparadox.org">sports@iitmparadox.org</a>. Add people who should also appear on the public Contact page.</p>}{event&&<p className="helper-copy">These contacts appear on the public page for this event. Add only people who have agreed to publish these contact details.</p>}<form className="form-grid contact-editor" onSubmit={save}><label>Name<input required minLength={2} maxLength={120} value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></label><label>Role or title<input maxLength={120} value={form.title} onChange={e=>setForm({...form,title:e.target.value})} placeholder="Event coordinator"/></label><label>Email<input type="email" maxLength={180} value={form.email} onChange={e=>setForm({...form,email:e.target.value})} placeholder="name@example.com"/></label><label>Phone<input type="tel" maxLength={60} value={form.phone} onChange={e=>setForm({...form,phone:e.target.value})} placeholder="Optional"/></label><label>Display order<input type="number" min="0" max="500" value={form.sort_order} onChange={e=>setForm({...form,sort_order:Number(e.target.value)})}/></label><label className="toggle-label">Show on public page<input type="checkbox" checked={form.is_active} onChange={e=>setForm({...form,is_active:e.target.checked})}/><span className="toggle-ui"/></label><div className="button-row contact-form-actions"><button type="submit" className="button button-dark" disabled={busy}>{busy?'Saving…':editingId!==null?'Save contact':'Add contact'} <Check size={15}/></button>{editingId!==null&&<button type="button" className="button button-light" disabled={busy} onClick={reset}>Cancel</button>}</div></form>{error&&<div className="form-error">{error}</div>}{message&&<div className="success-message">{message}</div>}<div className="contact-admin-list">{loading?<div className="loading-block">Loading contacts <span className="loader"/></div>:contacts.map(contact=><article className={!contact.is_active?'is-hidden':''} key={contact.id}><div><b>{contact.name}</b>{contact.title&&<span>{contact.title}</span>}<small>{[contact.email,contact.phone].filter(Boolean).join(' · ')}</small></div><div className="contact-admin-actions"><span className={`published-tag ${contact.is_active?'is-published':'is-draft'}`}>{contact.is_active?'Public':'Hidden'}</span><button type="button" className="mini-action subtle" disabled={busy} onClick={()=>edit(contact)}>Edit</button><button type="button" className="mini-action subtle" disabled={busy} onClick={()=>void remove(contact)}>Remove</button></div></article>)}{!loading&&!contacts.length&&<div className="inline-empty">No contact people have been added yet.</div>}</div></section>
}

function TeamManager({event,isRoot}:{event:Event;isRoot:boolean}) {
  const [team,setTeam]=useState<any[]>([]);const [users,setUsers]=useState<User[]>([]);const [form,setForm]=useState({user_id:'',event_role:'EVENT_VOLUNTEER',permissions:rolePermissions.EVENT_VOLUNTEER});const [error,setError]=useState('');const [message,setMessage]=useState('');const [busy,setBusy]=useState(false)
  const refresh=()=>get<any[]>(`/admin/events/${event.id}/team`).then(setTeam).catch(e=>setError(e.message))
  useEffect(()=>{
    let active=true
    const load=()=>{if(document.visibilityState==='visible')void get<any[]>(`/admin/events/${event.id}/team`).then(rows=>{if(active)setTeam(rows)}).catch(e=>{if(active)setError(e.message)})}
    load();void get<User[]>(`/admin/events/${event.id}/available-users`).then(rows=>{if(active)setUsers(rows)}).catch(()=>{})
    const timer=window.setInterval(load,15000)
    const visible=()=>{if(document.visibilityState==='visible')load()}
    document.addEventListener('visibilitychange',visible)
    window.addEventListener('sports:server-change',load)
    return()=>{active=false;window.clearInterval(timer);document.removeEventListener('visibilitychange',visible);window.removeEventListener('sports:server-change',load)}
  },[event.id,isRoot])
  async function add(e:FormEvent){e.preventDefault();if(!form.user_id)return;setBusy(true);setError('');setMessage('');try{await post('/admin/assignments',{user_id:Number(form.user_id),event_id:event.id,event_role:form.event_role,...(isRoot?{permissions:form.permissions}:{})});setMessage('Team assignment added.');setForm({...form,user_id:''});await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  async function remove(id:number){if(!window.confirm('Remove this event assignment?'))return;setBusy(true);setError('');try{await del(`/admin/assignments/${id}`);await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  return <div className="manager-grid"><section className="manager-card span-2"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Event team · {event.name}</span><h2>Event team members</h2></div><span className="small-count">{team.length} assignments</span></div><div className="team-table"><div className="team-table-head"><span>Member</span><span>Department role</span><span>Event role</span><span>Access</span><span/></div>{team.map(m=><TeamAssignmentRow key={m.assignment_id} member={m} isRoot={isRoot} onRemove={()=>remove(m.assignment_id)} onUpdated={refresh} />)}{!team.length&&<div className="inline-empty">No members assigned yet.</div>}</div><div className="role-note"><Shield size={16}/><p>Sports Core and Sports Deputy Core control department and event assignments. Event Head and Event Deputy Head can add or remove Event Volunteers for their event only. Access is enforced separately for every assigned event.</p></div></section><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Event access</span><h2>Assign a member</h2></div></div>{isRoot&&users.length===0?<p className="helper-copy">Create an account in Accounts & Roles first.</p>:<form className="form-stack" onSubmit={add}><label>Existing user<select required value={form.user_id} onChange={e=>setForm({...form,user_id:e.target.value})}><option value="">Select a user</option>{users.map(u=><option value={u.id} key={u.id}>{u.name} · {u.email}</option>)}</select></label><label>Assignment role<select value={form.event_role} onChange={e=>{const role=e.target.value;setForm({...form,event_role:role,permissions:rolePermissions[role]||['view']})}}>{isRoot?<><optgroup label="Department hierarchy"><option value="SUPER_COORDINATOR">Super Coordinator</option><option value="COORDINATOR">Coordinator</option><option value="VOLUNTEER">Volunteer</option></optgroup><optgroup label="Event team"><option value="EVENT_HEAD">Event Head</option><option value="EVENT_DEPUTY_HEAD">Event Deputy Head</option><option value="EVENT_VOLUNTEER">Event Volunteer</option></optgroup></>:<option value="EVENT_VOLUNTEER">Event Volunteer</option>}</select></label>{isRoot&&<div className="permission-grant"><div className="permission-title">Permissions</div><div className="permission-checks">{permissionOptions.map(p=><label key={p.id}><input type="checkbox" checked={form.permissions.includes(p.id)} disabled={p.id==='view'} onChange={e=>setForm({...form,permissions:e.target.checked?[...form.permissions,p.id]:form.permissions.filter(x=>x!==p.id)})}/>{p.label}</label>)}</div></div>}<button type="submit" className="button button-dark" disabled={busy||!form.user_id}>{busy?'Assigning...':'Assign to event'} <Plus size={15}/></button></form>}<p className="helper-copy">The selected designation must match the user's department role for department-level assignments. Sports Core or Sports Deputy Core provisions new accounts first.</p>{message&&<div className="success-message">{message}</div>}{error&&<div className="form-error">{error}</div>}</section><ContactDirectoryManager event={event}/></div>
}

function TeamAssignmentRow({member,isRoot,onRemove,onUpdated}:{member:any;isRoot:boolean;onRemove:()=>void;onUpdated:()=>void}) {
  const [editing,setEditing]=useState(false);const [permissions,setPermissions]=useState<string[]>(member.permissions||[]);const [busy,setBusy]=useState(false);const [error,setError]=useState('')
  useEffect(()=>setPermissions(member.permissions||[]),[member.assignment_id,member.permissions?.join(',')])
  async function save(){setBusy(true);setError('');try{await patch(`/admin/assignments/${member.assignment_id}`,{permissions});setEditing(false);onUpdated()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  const canRemove=isRoot||member.event_role==='EVENT_VOLUNTEER'
  return <><div className="team-table-row"><div><b>{member.name}</b><small>{member.email}</small></div><span>{displayRole(member.department_role)}</span><span>{displayRole(member.event_role)}</span><span className="team-permission">{member.permissions.length} permissions</span><div className="team-row-actions">{isRoot&&<button type="button" className="mini-action subtle" onClick={()=>setEditing(!editing)}>{editing?'Close':'Edit access'}</button>}{canRemove&&<button type="button" className="icon-button danger" onClick={onRemove} aria-label="Remove assignment"><X size={15}/></button>}</div></div>{editing&&isRoot&&<div className="permission-editor"><div className="permission-checks">{permissionOptions.map(p=><label key={p.id}><input type="checkbox" checked={permissions.includes(p.id)} disabled={p.id==='view'} onChange={e=>setPermissions(e.target.checked?[...permissions,p.id]:permissions.filter(x=>x!==p.id))}/>{p.label}</label>)}</div><div className="permission-editor-footer"><button type="button" className="mini-action" onClick={save} disabled={busy}>{busy?'Saving':'Save access'}</button>{error&&<small>{error}</small>}</div></div>}</>
}

function UsersManager({isCore}:{isCore:boolean}) {
  const [users,setUsers]=useState<User[]>([]);const [form,setForm]=useState({name:'',email:'',password:'',department_role:'COORDINATOR'});const [error,setError]=useState('');const [message,setMessage]=useState('');const [busy,setBusy]=useState(false)
  const refresh=()=>get<User[]>('/admin/users').then(setUsers).catch(e=>setError(e.message))
  useEffect(()=>{refresh()},[])
  async function create(e:FormEvent){e.preventDefault();setBusy(true);setError('');setMessage('');try{await post('/admin/users',{...form,department_role:form.department_role||null});setForm({name:'',email:'',password:'',department_role:'COORDINATOR'});setMessage('Account created. Assign the user to one or more events from the relevant Event Team page.');await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  return <div className="manager-grid"><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Account management</span><h2>Create account</h2></div></div><form className="form-stack" onSubmit={create}><label>Full name<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></label><label>Email address<input required type="email" autoComplete="email" value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/></label><label>Temporary password<input type="password" autoComplete="new-password" required minLength={12} value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/></label><label>Department designation<select value={form.department_role} onChange={e=>setForm({...form,department_role:e.target.value})}><option value="">Event team only</option>{isCore&&<option value="DEPUTY_CORE">Sports Deputy Core</option>}<option value="SUPER_COORDINATOR">Super Coordinator</option><option value="COORDINATOR">Coordinator</option><option value="VOLUNTEER">Volunteer</option></select></label>{!isCore&&<p className="helper-copy">Only Sports Core can appoint a Sports Deputy Core.</p>}<button type="submit" className="button button-dark" disabled={busy}>{busy?'Creating account...':'Create account'} <Plus size={15}/></button></form>{message&&<div className="success-message">{message}</div>}{error&&<div className="form-error">{error}</div>}</section><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Accounts</span><h2>Team members</h2></div><span className="small-count">{users.length} accounts</span></div><div className="user-directory">{users.map(u=><div className="user-row" key={u.id}><div className="avatar small-avatar">{u.name.split(' ').map(s=>s[0]).slice(0,2).join('')}</div><div><b>{u.name}</b><small>{u.email}</small></div><span>{displayRole(u.department_role)}</span></div>)}</div></section></div>
}
function SecurityManager() {
  const [form,setForm]=useState({current_password:'',new_password:'',confirm_password:''});const [error,setError]=useState('');const [message,setMessage]=useState('');const [busy,setBusy]=useState(false)
  async function change(e:FormEvent){e.preventDefault();setError('');setMessage('');if(form.new_password!==form.confirm_password){setError('The new passwords do not match.');return}setBusy(true);try{const result=await post<{message:string;access_token:string}>('/auth/change-password',{current_password:form.current_password,new_password:form.new_password});setToken(result.access_token);setMessage(result.message);setForm({current_password:'',new_password:'',confirm_password:''})}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  return <div className="manager-grid"><section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Account settings</span><h2>Account security</h2></div><Shield size={19}/></div><p className="helper-copy">Change the temporary password provided by the Sports Department. Use a unique password with at least 12 characters.</p><form className="form-stack" onSubmit={change}><label>Current password<input type="password" required value={form.current_password} onChange={e=>setForm({...form,current_password:e.target.value})}/></label><label>New password<input type="password" required minLength={12} value={form.new_password} onChange={e=>setForm({...form,new_password:e.target.value})}/></label><label>Confirm new password<input type="password" required minLength={12} value={form.confirm_password} onChange={e=>setForm({...form,confirm_password:e.target.value})}/></label>{error&&<div className="form-error">{error}</div>}{message&&<div className="success-message"><CheckCircle2 size={15}/>{message}</div>}<button type="submit" className="button button-dark" disabled={busy}>{busy?'Updating...':'Update password'} <Check size={15}/></button></form></section></div>
}

function AuditManager(){const [items,setItems]=useState<any[]>([]);const [error,setError]=useState('');useEffect(()=>{let active=true;let inFlight=false;const load=()=>{if(document.visibilityState!=='visible'||inFlight)return;inFlight=true;void get<any[]>('/admin/audit').then(rows=>{if(active){setItems(rows);setError('')}}).catch(e=>{if(active&&items.length===0)setError(e.message)}).finally(()=>{inFlight=false})};load();const timer=window.setInterval(load,20000);const visible=()=>{if(document.visibilityState==='visible')load()};document.addEventListener('visibilitychange',visible);window.addEventListener('sports:server-change',load);return()=>{active=false;window.clearInterval(timer);document.removeEventListener('visibilitychange',visible);window.removeEventListener('sports:server-change',load)}},[]);return <section className="manager-card"><div className="manager-card-heading"><div><span className="eyebrow dark-eyebrow">Accountability</span><h2>Activity log</h2></div><span className="small-count">{items.length} entries</span></div><div className="audit-list">{items.map(a=><div className="audit-row" key={a.id}><span className="audit-dot"/><div><b>{a.action.replaceAll('_',' ')}</b><small>{a.entity_type} #{a.entity_id??'—'} · Event #{a.event_id??'—'} · Actor #{a.actor_id??'system'}</small></div><time>{new Date(a.created_at).toLocaleString('en-IN')}</time></div>)}{!items.length&&!error&&<div className="inline-empty">No activity recorded yet.</div>}{error&&<div className="form-error">{error}</div>}</div></section>}
function NotFound(){return <div className="public-shell"><PublicHeader/><div className="not-found"><h1>Page not found.</h1><Link to="/" className="button button-dark">Back home <ArrowRight size={15}/></Link></div><PublicBottomNav/></div>}

export default App
