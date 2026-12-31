import { useState } from 'react'
import { Pencil, Trash2 } from 'lucide-react'
import type { Preferences as Values } from './api'

export function Preferences({ values, disabled, save, remove }: {
  values: Values; disabled: boolean
  save: (key: string, value: string) => Promise<boolean>
  remove: (key: string) => Promise<boolean>
}) {
  const [key, setKey] = useState('grocery_items')
  const [value, setValue] = useState(values.grocery_items ?? '')
  const [deleting, setDeleting] = useState('')
  const [editing, setEditing] = useState(false)
  const name = key.trim().toLowerCase().replaceAll(/\s+/g, '_')
  const existing = Object.hasOwn(values, name)
  function edit(name: string) {
    setEditing(true)
    setKey(name)
    setValue(values[name])
    document.getElementById('value')?.focus()
  }
  return <section className="panel detail">
    <h1>Preferences</h1>
    <p>Saved on this computer. For a general grocery request, I use your usual groceries. Other preferences are saved for reference.</p>
    <form className="settings" onSubmit={async e => {
      e.preventDefault()
      if (await save(name, value.trim())) { setValue(''); setKey(''); setEditing(false) }
    }}>
      <label htmlFor="key">Preference name</label>
      <input id="key" required maxLength={64} value={key} readOnly={editing} onChange={e => setKey(e.target.value)}
        pattern="[a-zA-Z][a-zA-Z0-9_ ]*" title="Start with a letter. Use letters, numbers, spaces or underscores." />
      <label htmlFor="value">Value</label>
      <input id="value" required maxLength={500} value={value} onChange={e => setValue(e.target.value)}
        placeholder={name === 'grocery_items' ? 'For example, oats and bread' : 'Enter a preference'} />
      <div className="buttons">
        <button className="primary" disabled={disabled || !value.trim() || !name}>{existing ? 'Update preference' : 'Save preference'}</button>
        {editing && <button className="secondary" type="button" onClick={() => {
          setEditing(false); setKey(''); setValue('')
        }}>Cancel</button>}
      </div>
    </form>
    <h2>Saved preferences</h2>
    {Object.keys(values).length === 0 && <p>No preferences saved yet.</p>}
    {Object.entries(values).map(([k, v]) => <div className="saved" key={k}>
      <div><strong>{k.replaceAll('_', ' ')}</strong><p>{v}</p></div>
      {deleting === k ? <div className="buttons">
        <button className="secondary" disabled={disabled} onClick={async () => {
          if (await remove(k)) {
            setDeleting('')
            if (name === k) { setValue(''); setEditing(false) }
          }
        }}>Confirm delete</button>
        <button className="secondary" onClick={() => setDeleting('')}>Cancel</button>
      </div> : <div className="buttons">
        <button aria-label={'Edit ' + k} onClick={() => edit(k)}><Pencil /></button>
        <button aria-label={'Delete ' + k} onClick={() => setDeleting(k)}><Trash2 /></button>
      </div>}
    </div>)}
  </section>
}
