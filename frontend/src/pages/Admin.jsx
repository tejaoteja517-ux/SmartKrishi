import { useCallback, useEffect, useState } from 'react'
import { api } from '../lib/api'
import Header from '../components/Header.jsx'
import { KN_CROP, KN_PLACE } from '../lib/i18n.js'
import { AGRI_MARKET } from '../lib/cropImages.js'

const TABS = ['Overview', 'Import CSV', 'Schemes', 'Crop & APMC', 'Sources', 'Users']

function useLoad(fn, deps = []) {
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')
  const reload = useCallback(() => { setErr(''); fn().then(setData).catch((e) => setErr(e.message)) }, deps) // eslint-disable-line
  useEffect(reload, [reload])
  return [data, err, reload]
}

const Err = ({ msg }) => msg ? <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{msg}</p> : null

function Stat({ label, value }) {
  return <div className="card"><div className="text-sm text-slate-500">{label}</div><div className="text-2xl font-bold text-krishi-900">{value ?? '–'}</div></div>
}

function Overview() {
  const [s, err] = useLoad(api.admin.stats)
  return (
    <div className="grid gap-4">
      <Err msg={err} />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <Stat label="Records" value={s?.records} />
        <Stat label="Verified" value={s?.verified_records} />
        <Stat label="Users" value={s?.users} />
        <Stat label="Queries" value={s?.queries} />
        <Stat label="Unanswered" value={s?.unanswered_queries} />
      </div>
      <div className="card overflow-x-auto">
        <h3 className="mb-2 font-semibold">Recent questions</h3>
        <table className="w-full text-left text-sm">
          <thead className="text-slate-500"><tr><th className="py-1">Question</th><th>Lang</th><th>Intent</th><th>Result</th></tr></thead>
          <tbody>
            {(s?.recent_queries || []).map((q) => (
              <tr key={q.id} className="border-t border-krishi-100">
                <td className="py-1.5 pr-2">{q.question}</td><td>{q.language}</td><td>{q.intent}</td>
                <td>{q.answered ? '✓ answered' : `✗ ${q.reason || ''}`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}


function ImportCsv() {
  const [file, setFile] = useState(null)
  const [source, setSource] = useState('Agmarknet')
  const [verified, setVerified] = useState(true)
  const [rep, setRep] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')

  async function run(dryRun) {
    if (!file) return
    setBusy(true); setErr('')
    try { setRep(await api.admin.importCsv(file, { source, dryRun, verified })) } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return (
    <div className="grid gap-4">
      <div className="card grid gap-3">
        <h3 className="font-semibold">Import mandi price CSV</h3>
        <p className="text-sm text-slate-600">Columns are matched by name (Agmarknet and data.gov.in exports work as they are). Needed: market, commodity, date, modal price. Optional: state, district, variety, min, max, arrivals. Prices are Rs per quintal. Only Karnataka rows are kept. Run a check first to see what would be accepted.</p>
        <div className="grid gap-3 md:grid-cols-3">
          <label className="grid gap-1 text-sm md:col-span-2">CSV file<input id="csvfile" className="input" type="file" accept=".csv,text/csv" onChange={(e) => { setFile(e.target.files[0]); setRep(null) }} /></label>
          <label className="grid gap-1 text-sm">Source name<input className="input" value={source} onChange={(e) => setSource(e.target.value)} /></label>
        </div>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={verified} onChange={(e) => setVerified(e.target.checked)} /> Mark as verified (shown in dashboard and used by the chatbot)</label>
        <div className="flex gap-2">
          <button className="btn btn-ghost" disabled={!file || busy} onClick={() => run(true)}>Check only</button>
          <button className="btn btn-primary" disabled={!file || busy} onClick={() => run(false)}>{busy ? 'Working…' : 'Import'}</button>
        </div>
        <Err msg={err} />
      </div>
      {rep && (
        <div className="card grid gap-2 text-sm">
          <h3 className="font-semibold">{rep.dry_run ? 'Check result (nothing stored)' : 'Import result'}</h3>
          <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
            <Stat label="Rows read" value={rep.rows} /><Stat label="Price records" value={rep.price_records} />
            <Stat label="Arrival records" value={rep.arrival_records} /><Stat label="Rejected" value={rep.rejected} />
            <Stat label={rep.dry_run ? 'Would store' : 'Stored'} value={rep.dry_run ? rep.price_records + rep.arrival_records : rep.stored} />
          </div>
          <p>Dates: {rep.date_min || '–'} to {rep.date_max || '–'}. Other-state rows skipped: {rep.skipped_other_state}.</p>
          <p className="text-slate-600">Columns used: {Object.entries(rep.columns_used).map(([k, v]) => `${k} ← ${v}`).join(', ') || 'none'}. Ignored: {rep.columns_ignored.join(', ') || 'none'}.</p>
          {rep.problems.length > 0 && <ul className="list-disc pl-5 text-red-700">{rep.problems.map((p, i) => <li key={i}>{p}</li>)}</ul>}
        </div>
      )}
    </div>
  )
}

function SchemesAdmin() {
  const [rows, err, reload] = useLoad(api.admin.schemes)
  const [edit, setEdit] = useState(null)
  const [msg, setMsg] = useState('')

  async function save(approve) {
    setMsg('')
    const clean = (v) => (v == null || String(v).trim() === '' ? null : String(v).trim())
    try {
      await api.admin.saveScheme({ ...edit, benefits: clean(edit.benefits), eligibility: clean(edit.eligibility), how_to_apply: clean(edit.how_to_apply),
        documents: clean(edit.documents), helpline: clean(edit.helpline), official_url: clean(edit.official_url),
        last_checked: new Date().toISOString().slice(0, 10), verified: approve })
      setMsg(approve ? 'Saved and approved' : 'Saved as draft'); setEdit(null); reload()
    } catch (e) { setMsg(e.message) }
  }
  const F = ({ k, label, rows = 3 }) => (
    <label className="grid gap-1 text-sm">{label}<textarea className="input" rows={rows} value={edit[k] || ''} onChange={(e) => setEdit({ ...edit, [k]: e.target.value })} /></label>
  )

  return (
    <div className="grid gap-4">
      <div className="card flex flex-wrap items-center gap-3">
        <p className="grow text-sm text-slate-600">Only approved schemes are shown to farmers and used by the chatbot. Drafts list what still needs confirming from the official source.</p>
        <button className="btn btn-ghost" onClick={async () => { try { const r = await api.admin.loadSchemeSeed(); setMsg(`Loaded ${r.stored} schemes from the starter file`); reload() } catch (e) { setMsg(e.message) } }}>Load starter set</button>
        {msg && <span className="w-full text-sm text-slate-700">{msg}</span>}
      </div>
      <Err msg={err} />
      {edit && (
        <div className="card grid gap-3">
          <h3 className="font-semibold">{edit.name_en}</h3>
          {(edit.review_notes || []).length > 0 && (
            <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900"><b>To confirm from the official source:</b><ul className="list-disc pl-5">{edit.review_notes.map((n, i) => <li key={i}>{n}</li>)}</ul></div>
          )}
          <F k="benefits" label="Benefits" rows={4} /><F k="eligibility" label="Who can apply" /><F k="how_to_apply" label="How to apply" /><F k="documents" label="Documents needed" />
          <div className="grid gap-3 md:grid-cols-2">
            <label className="grid gap-1 text-sm">Official website<input className="input" value={edit.official_url || ''} onChange={(e) => setEdit({ ...edit, official_url: e.target.value })} /></label>
            <label className="grid gap-1 text-sm">Helpline<input className="input" value={edit.helpline || ''} onChange={(e) => setEdit({ ...edit, helpline: e.target.value })} /></label>
          </div>
          <div className="flex gap-2"><button className="btn btn-primary" onClick={() => save(true)}>Save and approve</button><button className="btn btn-ghost" onClick={() => save(false)}>Save as draft</button><button className="btn btn-ghost" onClick={() => setEdit(null)}>Cancel</button></div>
        </div>
      )}
      <div className="card overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-slate-500"><tr><th>Scheme</th><th>Level</th><th>Status</th><th>Checked</th><th /></tr></thead>
          <tbody>{(rows || []).map((s) => (
            <tr key={s.id} className="border-t border-krishi-100">
              <td className="py-1.5 pr-2">{s.name_en}</td><td>{s.level}</td>
              <td><span className={`rounded-full px-2 py-0.5 text-xs ${s.verified ? 'bg-krishi-100 text-krishi-700' : 'bg-amber-50 text-amber-700'}`}>{s.verified ? 'approved' : `draft (${(s.review_notes || []).length} to check)`}</span></td>
              <td>{s.last_checked}</td>
              <td className="whitespace-nowrap"><button className="text-krishi-700 hover:underline" onClick={() => setEdit(s)}>Edit</button>{' · '}
                <button className="text-slate-600 hover:underline" onClick={async () => { await api.admin.verifyScheme(s.id, !s.verified); reload() }}>{s.verified ? 'Unapprove' : 'Approve'}</button></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  )
}

const EMPTY = {
  record_type: 'price', commodity: '', market: '', min_price: '', max_price: '', modal_price: '',
  price_unit: 'Quintal', arrival_qty: '', auction_time: '', title: '', body: '',
  record_date: new Date().toISOString().slice(0, 10), source_name: 'Agmarknet', source_url: '', verified: true,
}

function Records() {
  const [filters, setFilters] = useState({ record_type: '', commodity: '', market: '', record_date: '' })
  const [rows, err, reload] = useLoad(() => api.admin.records(filters), [filters])
  const [f, setF] = useState(EMPTY)
  const [msg, setMsg] = useState('')
  const [editId, setEditId] = useState(null)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  async function save(e) {
    e.preventDefault(); setMsg('')
    const num = (v) => (v === '' ? null : Number(v))
    const clean = (v) => (v === '' ? null : v)
    try {
      const payload = {
        ...f, commodity: clean(f.commodity), market: clean(f.market), title: clean(f.title), body: clean(f.body),
        auction_time: clean(f.auction_time), source_url: clean(f.source_url),
        min_price: num(f.min_price), max_price: num(f.max_price), modal_price: num(f.modal_price), arrival_qty: num(f.arrival_qty),
      }
      if (editId) await api.admin.updateRecord(editId, payload)
      else await api.admin.createRecord(payload)
      setMsg(editId ? 'Record updated ✓' : 'Saved and embedded ✓')
      setEditId(null); setF(EMPTY); reload()
    } catch (ex) { setMsg(ex.message) }
  }

  function edit(r) {
    setEditId(r.id)
    setF({
      ...EMPTY, record_type: r.record_type, commodity: r.commodity || '', market: r.market || '',
      min_price: r.min_price ?? '', max_price: r.max_price ?? '', modal_price: r.modal_price ?? '',
      price_unit: r.price_unit || 'Quintal', arrival_qty: r.arrival_qty ?? '', auction_time: r.auction_time || '',
      title: r.title || '', record_date: r.record_date, source_name: r.source_name || 'Agmarknet',
      source_url: r.source_url || '', verified: r.verified,
    })
  }

  const t = f.record_type
  return (
    <div className="grid gap-4">
      <form onSubmit={save} className="card grid gap-3 md:grid-cols-4">
        <h3 className="font-semibold md:col-span-4">{editId ? 'Update record' : 'Add record'}</h3>
        <label className="grid gap-1 text-sm">Type
          <select className="input" value={t} onChange={set('record_type')}>{['price', 'arrival', 'auction', 'notice'].map((x) => <option key={x}>{x}</option>)}</select></label>
        {t !== 'notice' && <label className="grid gap-1 text-sm">Crop<select className="input" required value={f.commodity} onChange={set('commodity')}><option value="">Select crop</option>{Object.keys(KN_CROP).map((x) => <option key={x}>{x}</option>)}</select></label>}
        {t !== 'notice' && <label className="grid gap-1 text-sm">APMC market<select className="input" required value={f.market} onChange={set('market')}><option value="">Select market</option>{Object.keys(KN_PLACE).map((x) => <option key={x}>{x}</option>)}</select></label>}
        <label className="grid gap-1 text-sm">Date<input className="input" type="date" required value={f.record_date} onChange={set('record_date')} /></label>
        {t === 'price' && ['min_price', 'max_price', 'modal_price'].map((k) => (
          <label key={k} className="grid gap-1 text-sm">{k.replace('_', ' ')}<input className="input" type="number" min="0.01" step="0.01" required value={f[k]} onChange={set(k)} /></label>
        ))}
        {t === 'price' && <label className="grid gap-1 text-sm">Price unit<select className="input" value={f.price_unit} onChange={set('price_unit')}><option>Quintal</option><option>Kg</option></select></label>}
        {t === 'arrival' && <label className="grid gap-1 text-sm">Arrival (quintals)<input className="input" type="number" min="0" required value={f.arrival_qty} onChange={set('arrival_qty')} /></label>}
        {t === 'auction' && <label className="grid gap-1 text-sm">Auction time<input className="input" required value={f.auction_time} onChange={set('auction_time')} placeholder="6:00 AM - 1:00 PM" /></label>}
        {t === 'notice' && <>
          <label className="grid gap-1 text-sm md:col-span-2">Title<input className="input" required value={f.title} onChange={set('title')} /></label>
          <label className="grid gap-1 text-sm md:col-span-4">Details<textarea className="input" rows={3} value={f.body} onChange={set('body')} /></label>
        </>}
        <label className="grid gap-1 text-sm">Source<input className="input" required value={f.source_name} onChange={set('source_name')} /></label>
        <label className="grid gap-1 text-sm">Source URL<input className="input" value={f.source_url} onChange={set('source_url')} /></label>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.verified} onChange={set('verified')} /> Verified</label>
        <div className="flex items-center gap-3 md:col-span-4">
          <button className="btn btn-primary">{editId ? 'Update record' : 'Save record'}</button>
          {editId && <button type="button" className="btn btn-ghost" onClick={() => { setEditId(null); setF(EMPTY) }}>Cancel</button>}
          <span className="text-sm text-slate-600">{msg}</span>
        </div>
      </form>

      <div className="card overflow-x-auto">
        <div className="mb-3 grid gap-2 md:grid-cols-5">
          <h3 className="font-semibold md:col-span-5">Records</h3>
          <select className="input" value={filters.record_type} onChange={(e) => setFilters({ ...filters, record_type: e.target.value })}>
            <option value="">All types</option>{['price', 'arrival', 'auction', 'notice'].map((x) => <option key={x}>{x}</option>)}
          </select>
          <select className="input" value={filters.commodity} onChange={(e) => setFilters({ ...filters, commodity: e.target.value })}>
            <option value="">All crops</option>{Object.keys(KN_CROP).map((x) => <option key={x}>{x}</option>)}
          </select>
          <select className="input" value={filters.market} onChange={(e) => setFilters({ ...filters, market: e.target.value })}>
            <option value="">All markets</option>{Object.keys(KN_PLACE).map((x) => <option key={x}>{x}</option>)}
          </select>
          <input className="input" type="date" value={filters.record_date} onChange={(e) => setFilters({ ...filters, record_date: e.target.value })} />
          <button type="button" className="btn btn-ghost" onClick={() => setFilters({ record_type: '', commodity: '', market: '', record_date: '' })}>Clear</button>
        </div>
        <Err msg={err} />
        <table className="w-full text-left text-sm">
          <thead className="text-slate-500"><tr><th>Type</th><th>Crop</th><th>Market</th><th>Value</th><th>Date</th><th>Source</th><th>Verified</th><th /></tr></thead>
          <tbody>
            {(rows || []).map((r) => (
              <tr key={r.id} className="border-t border-krishi-100">
                <td className="py-1.5">{r.record_type}</td><td>{r.commodity}</td><td>{r.market}</td>
                <td>{r.record_type === 'price' ? `₹${r.modal_price}/${r.price_unit || 'Quintal'}` : r.record_type === 'arrival' ? `${r.arrival_qty} q` : r.auction_time || r.title}</td>
                <td>{r.record_date}</td><td>{r.source_name}</td>
                <td><input type="checkbox" checked={r.verified} aria-label="verified" onChange={async (e) => { await api.admin.setVerified(r.id, e.target.checked); reload() }} /></td>
                <td className="whitespace-nowrap"><button className="text-krishi-700 hover:underline" onClick={() => edit(r)}>Edit</button>{' · '}
                  <button className="text-red-600 hover:underline" onClick={async () => { if (confirm('Delete this record?')) { await api.admin.deleteRecord(r.id); reload() } }}>Delete</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function Sources() {
  const [rows, err, reload] = useLoad(api.admin.sources)
  const [f, setF] = useState({ name: '', url: '', kind: 'portal' })
  const [ing, setIng] = useState('')
  const [busy, setBusy] = useState(false)

  async function runIngest() {
    setBusy(true); setIng('')
    try { const r = await api.admin.ingest(); setIng(`Fetched ${r.fetched}, valid ${r.valid}, stored ${r.stored}, rejected ${r.rejected}`); reload() }
    catch (e) { setIng(e.message) } finally { setBusy(false) }
  }

  return (
    <div className="grid gap-4">
      <div className="card flex flex-wrap items-center gap-3">
        <div className="grow"><h3 className="font-semibold">Automated ingestion</h3><p className="text-sm text-slate-600">Pull today's Karnataka mandi prices from Agmarknet (data.gov.in), validate, embed and store.</p></div>
        <button className="btn btn-primary" onClick={runIngest} disabled={busy}>{busy ? 'Running…' : 'Sync Agmarknet now'}</button>
        {ing && <p className="w-full text-sm text-slate-700">{ing}</p>}
      </div>
      <form className="card grid gap-3 md:grid-cols-4" onSubmit={async (e) => { e.preventDefault(); await api.admin.createSource(f); setF({ name: '', url: '', kind: 'portal' }); reload() }}>
        <label className="grid gap-1 text-sm">Name<input className="input" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
        <label className="grid gap-1 text-sm">URL<input className="input" value={f.url} onChange={(e) => setF({ ...f, url: e.target.value })} /></label>
        <label className="grid gap-1 text-sm">Kind<select className="input" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>{['portal', 'api', 'notice', 'manual'].map((k) => <option key={k}>{k}</option>)}</select></label>
        <button className="btn btn-primary self-end">Add source</button>
      </form>
      <div className="card overflow-x-auto">
        <Err msg={err} />
        <table className="w-full text-left text-sm">
          <thead className="text-slate-500"><tr><th>Name</th><th>Kind</th><th>URL</th><th>Last synced</th><th /></tr></thead>
          <tbody>{(rows || []).map((s) => (
            <tr key={s.id} className="border-t border-krishi-100"><td className="py-1.5">{s.name}</td><td>{s.kind}</td><td>{s.url}</td><td>{s.last_synced_at?.slice(0, 16).replace('T', ' ') || '–'}</td>
              <td><button className="text-red-600 hover:underline" onClick={async () => { if (confirm('Delete source?')) { await api.admin.deleteSource(s.id); reload() } }}>Delete</button></td></tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  )
}

function Users() {
  const [rows, err, reload] = useLoad(api.admin.users)
  return (
    <div className="card overflow-x-auto">
      <Err msg={err} />
      <table className="w-full text-left text-sm">
        <thead className="text-slate-500"><tr><th>Name</th><th>District</th><th>Language</th><th>Role</th><th>Joined</th></tr></thead>
        <tbody>{(rows || []).map((u) => (
          <tr key={u.id} className="border-t border-krishi-100"><td className="py-1.5">{u.full_name}</td><td>{u.district}</td><td>{u.preferred_language}</td>
            <td><select className="rounded border border-krishi-200 px-1 py-0.5" value={u.role} onChange={async (e) => { try { await api.admin.setRole(u.id, e.target.value) } catch (x) { alert(x.message) } reload() }}><option>farmer</option><option>admin</option></select></td>
            <td>{u.created_at?.slice(0, 10)}</td></tr>
        ))}</tbody>
      </table>
    </div>
  )
}

export default function Admin() {
  const [tab, setTab] = useState('Overview')
  const View = { Overview, 'Import CSV': ImportCsv, Schemes: SchemesAdmin, 'Crop & APMC': Records, Sources, Users }[tab]
  return (
    <div
      className="admin-market-page min-h-screen"
      style={{ backgroundImage: `linear-gradient(rgba(236,253,245,.84), rgba(236,253,245,.84)), url("${AGRI_MARKET}")` }}
    >
      <Header />
      <main className="mx-auto max-w-5xl px-4 py-5">
        <h1 className="mb-3 text-xl font-bold text-krishi-900">Admin dashboard</h1>
        <nav className="mb-4 flex gap-1 border-b border-krishi-200" aria-label="Admin sections">
          {TABS.map((x) => (
            <button key={x} onClick={() => setTab(x)} aria-current={tab === x}
              className={`-mb-px border-b-2 px-4 py-2 text-sm font-medium ${tab === x ? 'border-krishi-600 text-krishi-700' : 'border-transparent text-slate-500 hover:text-krishi-700'}`}>{x}</button>
          ))}
        </nav>
        <View />
      </main>
    </div>
  )
}
