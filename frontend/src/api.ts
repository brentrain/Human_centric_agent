export type Status = 'awaiting_approval' | 'approved' | 'rejected' | 'executing' |
  'completed' | 'failed' | 'uncertain' | 'planned'

export interface Action {
  id: string
  revision: string
  status: Exclude<Status, 'planned'>
  receipt: string | null
  basket: {
    service: 'fictional_market'
    operation: 'simulate_checkout'
    currency: 'USD'
    lines: { item: string; quantity: number; unit_cents: number }[]
    total_cents: number
  }
}

export interface Plan {
  id: string
  objective: string
  tasks: { id: string; title: string; status: Status; priority: number; depends_on: string[] }[]
  action: Action | null
}

export interface Activity {
  id: number
  timestamp: string
  kind: string
  plan_id: string | null
  action_id: string | null
  detail: string | null
}

export type Preferences = Record<string, string>
export type Decision = 'approve' | 'reject' | 'execute'

export class RequestError extends Error {
  constructor(message: string, readonly offline = false) { super(message) }
}

async function request<T>(path: string, method = 'GET', body?: object): Promise<T> {
  const response = await fetch('/api' + path, {
    method,
    cache: 'no-store',
    signal: AbortSignal.timeout(10000),
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => { throw new RequestError('Could not reach the local assistant.', true) })
  if (!response.ok) {
    if (response.status === 409) throw new RequestError('This action has changed or is no longer available. Check the latest plan.')
    if (response.status === 422) throw new RequestError('Check your input and try again. The assistant could not process it.')
    if (response.status === 404) throw new RequestError('This item could not be found.')
    throw new RequestError('The local assistant is unavailable. Check that it is running.', true)
  }
  if (response.status === 204) return undefined as T
  return response.json()
}

export const api = {
  plans: () => request<Plan[]>('/plans'),
  plan: (id: string) => request<Plan>('/plans/' + encodeURIComponent(id)),
  activity: () => request<Activity[]>('/activity?limit=500'),
  preferences: () => request<Preferences>('/preferences'),
  submit: (objective: string) => request<Plan>('/objectives', 'POST', { objective }),
  decide: (action: Action, choice: Decision) => request<Plan>(
    '/actions/' + action.id + '/' + choice, 'POST',
    choice === 'approve' ? { revision: action.revision } : undefined,
  ),
  save: (key: string, value: string) => request<void>('/preferences/' + key, 'PUT', { value }),
  remove: (key: string) => request<void>('/preferences/' + key, 'DELETE'),
}
