import { ArrowLeft, Check, CheckCircle2, Circle, Clock3, ShoppingBasket, X } from 'lucide-react'
import type { Action, Decision, Plan, Status } from './api'

const labels: Record<Status, string> = {
  awaiting_approval: 'Needs approval', approved: 'Approved', rejected: 'Rejected',
  executing: 'In progress', completed: 'Completed', failed: 'Failed',
  uncertain: 'Needs review', planned: 'Planned',
}

export function Badge({ status }: { status: Status }) {
  return <span className={'badge ' + status}>{labels[status]}</span>
}

const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const money = (cents: number) => dollars.format(cents / 100)

function Basket({ action, disabled, decide }: {
  action: Action; disabled: boolean; decide: (choice: Decision) => void
}) {
  const { basket, status } = action
  return <section className="basket">
    <h2><ShoppingBasket /> Grocery basket</h2>
    <p>Fictional Market · Simulated checkout</p>
    <dl>
      {basket.lines.map(line => <div key={line.item}>
        <dt>{line.item} × {line.quantity} <small>({money(line.unit_cents)} each)</small></dt>
        <dd>{money(line.unit_cents * line.quantity)}</dd>
      </div>)}
      <div className="total"><dt>Total</dt><dd>{money(basket.total_cents)}</dd></div>
    </dl>
    {status === 'awaiting_approval' && <p>Review the items and prices. Approval lets you run this simulation separately.</p>}
    {status === 'approved' && <p>Approved. You can run the simulation or withdraw approval.</p>}
    {status === 'rejected' && <p>Rejected. The checkout will not run.</p>}
    {status === 'completed' && <p>Simulation complete. No money was spent.<br/>Receipt: {action.receipt}</p>}
    {status === 'executing' && <p>Checkout started. If this status persists, check the activity history before doing anything else.</p>}
    {status === 'uncertain' && <p>The result is uncertain. Check your activity history. This action cannot be repeated.</p>}
    {status === 'failed' && <p>The simulation failed. Review the activity history.</p>}
    {(status === 'awaiting_approval' || status === 'approved') && <div className="buttons">
      <button className="primary" disabled={disabled} onClick={() => decide(status === 'approved' ? 'execute' : 'approve')}>
        <Check />{status === 'approved' ? 'Run simulation' : 'Approve'}
      </button>
      <button className="secondary" disabled={disabled} onClick={() => decide('reject')}>
        <X />{status === 'approved' ? 'Withdraw approval' : 'Reject'}
      </button>
    </div>}
  </section>
}

export function PlanView({ plan, disabled, decide }: {
  plan: Plan; disabled: boolean; decide: (choice: Decision) => void
}) {
  return <article className="panel detail">
    <a className="back" href="#plans"><ArrowLeft /> All plans</a>
    <h1>Your plan</h1>
    <blockquote>{plan.objective}</blockquote>
    <ol className="steps">
      {plan.tasks.map(task => <li key={task.id}>
        {task.status === 'completed' ? <CheckCircle2 /> : task.status === 'planned' ? <Circle /> : <Clock3 />}
        <span>{task.title}</span><Badge status={task.status} />
      </li>)}
    </ol>
    {plan.action ? <Basket action={plan.action} disabled={disabled} decide={decide} />
      : <p>These steps are for you to carry out. No action is waiting for approval.</p>}
  </article>
}
