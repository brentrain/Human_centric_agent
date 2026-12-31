import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowRight, BookOpen, ChevronRight, ClipboardList, History, House,
  Send, ShieldCheck, ShoppingBasket, SlidersHorizontal, Sparkles, Sprout,
} from 'lucide-react'
import { api, RequestError, type Activity, type Plan, type Preferences as Values } from './api'
import { Badge, PlanView } from './PlanView'
import { Preferences } from './Preferences'
import notebook from './notebook.svg'
import './style.css'

const pages = [
  ['home', 'Home', House], ['plans', 'Plans', ClipboardList],
  ['preferences', 'Preferences', SlidersHorizontal], ['activity', 'Activity', History],
] as const
const examples = [
  ['Shop for groceries', 'Buy apples, bread and milk', ShoppingBasket],
  ['Plan my week', 'Help me plan my week', Sprout],
  ['Organize my notes', 'Help me organize my notes', BookOpen],
] as const
const eventLabels: Record<string, string> = {
  planned: 'Plan created', proposed: 'Checkout proposed', approved: 'Checkout approved',
  denied: 'Action declined or blocked', execution_started: 'Simulation started',
  executed: 'Simulation completed', error: 'Something went wrong',
}
const time = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })
const locationPage = () => window.location.hash.slice(1) || 'home'

function Composer({ busy, submit }: { busy: boolean; submit: (text: string) => Promise<boolean> }) {
  const [text, setText] = useState('')
  const input = useRef<HTMLTextAreaElement>(null)
  return <section className="welcome">
    <div className="hero">
      <h1>How can I help?</h1>
      <p>Tell me what you’d like to get done.</p>
    </div>
    <form className="composer" onSubmit={async e => {
      e.preventDefault()
      if (text.trim() && await submit(text.trim())) setText('')
    }}>
      <label htmlFor="objective" className="visually-hidden">What would you like to get done?</label>
      <textarea ref={input} id="objective" rows={3} required maxLength={2000} value={text}
        placeholder="For example, help me shop for groceries…"
        onChange={e => setText(e.target.value)} disabled={busy}
        onKeyDown={e => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing && e.keyCode !== 229) {
            e.preventDefault()
            e.currentTarget.form?.requestSubmit()
          }
        }}/>
      <div className="send">
        <span>Enter to send</span>
        <button className="primary" disabled={busy || !text.trim()}><Send /> Create plan</button>
      </div>
    </form>
    <div className="suggestions">
      <h2><Sparkles /> Try an example</h2>
      <div className="chips">{examples.map(([label, prompt, Icon]) =>
        <button key={label} disabled={busy} onClick={() => { setText(prompt); input.current?.focus() }}>
          <Icon />{label}
        </button>)}</div>
    </div>
  </section>
}

function PlanList({ plans, recent }: { plans: Plan[]; recent: boolean }) {
  return <section className="panel plans">
    {recent ? <h2><ClipboardList /> Recent plans</h2> : <h1>My plans</h1>}
    {plans.length === 0 ? <div className="empty">
      <img src={notebook} alt="" width="174" height="120" />
      <h3>No plans yet</h3>
      <p>{recent ? 'Your plans will appear here once you create one.' : 'Start with a request on the home page.'}</p>
      {!recent && <a href="#home">Create a plan <ArrowRight /></a>}
    </div> : <>
      {(recent ? plans.slice(0, 3) : plans).map(plan =>
        <a key={plan.id} className="row" href={'#plan/' + plan.id}>
          <div><strong>{plan.objective}</strong><Badge status={plan.action?.status ?? 'planned'} /></div>
          <ChevronRight />
        </a>)}
      {recent && <a className="all" href="#plans">View all plans <ArrowRight /></a>}
    </>}
  </section>
}

function HistoryList({ events, plans }: { events: Activity[]; plans: Plan[] }) {
  const objectives = new Map(plans.map(p => [p.id, p.objective]))
  return <section className="panel detail">
    <h1>Activity</h1>
    {events.length === 0 && <p>Your activity history will appear here.</p>}
    {events.map(event => <div className="event" key={event.id}>
      <strong>{eventLabels[event.kind] ?? event.kind}</strong>
      <time dateTime={event.timestamp}>{time.format(new Date(event.timestamp))}</time>
      {event.plan_id && <a href={'#plan/' + event.plan_id}>{objectives.get(event.plan_id) ?? 'View plan'}</a>}
      {event.detail && <p>{event.detail}</p>}
    </div>)}
  </section>
}

function App() {
  const [page, setPage] = useState(locationPage)
  const [data, setData] = useState<{plans: Plan[]; events: Activity[]; values: Values}>()
  const [connection, setConnection] = useState<'Connecting' | 'Connected' | 'Offline'>('Connecting')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const revision = useRef(0)
  const main = useRef<HTMLElement>(null)
  const detail = page.startsWith('plan/')
  const plan = data?.plans.find(item => item.id === page.slice(5))
  const home = page === 'home'

  async function refresh() {
    const version = ++revision.current
    try {
      const [plans, events, values] = await Promise.all([api.plans(), api.activity(), api.preferences()])
      if (version !== revision.current) return
      const order = new Map(events.filter(e => e.kind === 'planned').map(e => [e.plan_id, e.id]))
      plans.sort((a, b) => (order.get(b.id) ?? 0) - (order.get(a.id) ?? 0))
      setData({ plans, events, values })
      setConnection('Connected')
    } catch {
      if (version === revision.current) setConnection('Offline')
    }
  }

  useEffect(() => {
    function navigate() {
      setPage(locationPage())
      setNotice('')
      setError('')
      main.current?.focus()
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])
  useEffect(() => {
    if (busy) return
    void refresh()
    const interval = window.setInterval(refresh, 12000)
    return () => { window.clearInterval(interval); revision.current++ }
  }, [busy, page])

  async function change(operation: () => Promise<void>, message: string) {
    if (busy || connection !== 'Connected') return false
    setBusy(true)
    setNotice('')
    setError('')
    try {
      await operation()
      setNotice(message)
      return true
    } catch (err) {
      if (err instanceof RequestError && err.offline) setConnection('Offline')
      setError(err instanceof RequestError ? err.message : 'Could not confirm the result. Check your plans before trying again.')
      return false
    } finally {
      setBusy(false)
    }
  }

  function showPlan(updated: Plan) {
    setData(old => old && ({ ...old, plans: [updated, ...old.plans.filter(p => p.id !== updated.id)] }))
    location.hash = 'plan/' + updated.id
  }
  const disabled = busy || connection !== 'Connected'
  return <>
    <header><div className="bar">
      <a className="brand" href="#home">
        <svg width="39" height="39" viewBox="0 0 40 40" aria-hidden="true">
          <path fill="#166b58" d="M20 19Q3 18 3 2Q20 2 20 19M21 20Q21 3 38 3Q38 20 21 20"/>
          <path fill="#75aa79" d="M19 20Q19 37 2 37Q2 20 19 20M20 21Q37 21 37 38Q20 38 20 21"/>
        </svg>
        Human Centric Agent
      </a>
      <nav aria-label="Main">{pages.map(([id, label, Icon]) =>
        <a key={id} href={'#' + id} aria-current={page === id || (detail && id === 'plans') ? 'page' : undefined}>
          <Icon />{label}
        </a>)}</nav>
      <span className={'connection ' + connection} role="status"><i />{connection}</span>
    </div></header>
    <main ref={main} tabIndex={-1}>
      {connection === 'Offline' && <div className="alert" role="alert">
        The local assistant is offline. Check that it’s running on port 8000.
        <button onClick={refresh}>Retry</button>
      </div>}
      {error && <p className="alert" role="alert">{error}</p>}
      <div role="status">{notice && <p className="notice">{notice}</p>}</div>
      <div className="layout">
        <div className="content">
          {home ? <Composer busy={disabled} submit={text => change(async () => showPlan(await api.submit(text)), 'Plan created')} />
            : !data ? <p>{connection === 'Offline' ? 'Reconnect to see your information.' : 'Loading…'}</p>
            : page === 'preferences' ? <Preferences values={data.values} disabled={disabled}
              save={(k, v) => change(() => api.save(k, v), 'Preference saved.')}
              remove={k => change(() => api.remove(k), 'Preference deleted.')} />
            : page === 'activity' ? <HistoryList events={data.events} plans={data.plans} />
            : detail && plan ? <PlanView plan={plan} disabled={disabled} decide={choice => {
              const action = plan.action
              if (action) void change(async () => showPlan(await api.decide(action, choice)), 'Plan updated.')
            }} />
            : detail ? <p>Plan unavailable. <a href="#plans">See all plans</a></p>
            : <PlanList plans={data.plans} recent={false} />}
        </div>
        <aside>
          {home && data && <PlanList plans={data.plans} recent />}
          <section className="control">
            <ShieldCheck />
            <div><h2>You’re in control</h2>
              <p>Nothing runs without your approval. Grocery orders are simulated and never charge you.</p>
            </div>
          </section>
        </aside>
      </div>
    </main>
  </>
}

createRoot(document.getElementById('root')!).render(<App />)
