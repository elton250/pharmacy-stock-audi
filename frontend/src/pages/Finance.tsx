import { useEffect, useState, type FormEvent } from 'react'
import { api, type Page } from '../lib/api'
import type { MedicineOut, PackageOut, ScanResult } from '../lib/types'
import { Alert, Field, fmt, useToast } from '../components/ui'

type Mode = 'stock-in' | 'sales' | 'expenses'
export default function Finance({ mode }: { mode: Mode }) {
  const { element: toast, show } = useToast()
  const [search,setSearch]=useState('')
  const [barcode,setBarcode]=useState('')
  const [results,setResults]=useState<MedicineOut[]>([])
  const [medicine,setMedicine]=useState<MedicineOut|null>(null)
  const [packageId,setPackageId]=useState('')
  const [quantity,setQuantity]=useState('')
  const [price,setPrice]=useState('')
  const [paymentMethod,setPaymentMethod]=useState<'CASH'|'LIPA_NAMBA'>('CASH')
  const [supplier,setSupplier]=useState('')
  const [reference,setReference]=useState('')
  const [category,setCategory]=useState('Transport')
  const [description,setDescription]=useState('')
  const [date,setDate]=useState(new Date().toISOString().slice(0,16))
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState<string|null>(null)
  const title=mode==='stock-in'?'Receive stock':mode==='sales'?'Record medicine sale':'Operating expenses'
  const selectedPackage: PackageOut|undefined=medicine?.packages.find(p=>String(p.id)===packageId)
  const unitsPerPackage=selectedPackage ? Number(selectedPackage.units_in_base ?? selectedPackage.units_per_parent) : 1
  const baseQuantity=Number(quantity||0)*unitsPerPackage

  useEffect(()=>{
    if(!search.trim()){setResults([]);return}
    const timer=setTimeout(()=>{api.get<Page<MedicineOut>>('/api/medicines?search='+encodeURIComponent(search)+'&page_size=8&is_active=true').then(r=>setResults(r.items)).catch(e=>setError(e.message))},250)
    return ()=>clearTimeout(timer)
  },[search])

  if(mode==='sales') return <DailySalesEntry />

  function chooseMedicine(m:MedicineOut){
    setMedicine(m);setSearch(m.name);setResults([])
    setPackageId(m.packages.length===1?String(m.packages[0].id):'')
    setQuantity('')
  }
  async function scanBarcode(){
    const code=barcode.trim()
    if(!code)return
    setBusy(true);setError(null)
    try{
      const result=await api.get<ScanResult>('/api/medicines/scan?barcode='+encodeURIComponent(code))
      if(!result.found||!result.medicine)throw new Error(result.message||'Barcode not recognised')
      chooseMedicine(result.medicine)
      setBarcode('')
      show('Medicine identified: '+result.medicine.name)
    }catch(err){setError(err instanceof Error?err.message:'Barcode scan failed')}
    finally{setBusy(false)}
  }
  async function submit(e:FormEvent){
    e.preventDefault();setBusy(true);setError(null)
    try{
      const occurred_at=new Date(date).toISOString()
      if(mode==='expenses'){
        await api.post('/api/finance/expenses',{category,description,amount:Number(price),payment_method:paymentMethod,occurred_at})
      }else{
        if(!medicine)throw new Error('Select or scan a medicine first')
        if(!Number.isFinite(baseQuantity)||baseQuantity<=0)throw new Error('Enter a valid quantity')
        await api.post(mode==='stock-in'?'/api/finance/stock-in':'/api/finance/sales',{
          medicine_id:medicine.id,quantity:baseQuantity,
          ...(mode==='stock-in'?{unit_cost:Number(price),supplier:supplier||null,reference_number:reference||null}:{unit_price:Number(price),payment_method:paymentMethod}),
          occurred_at
        })
      }
      show(mode==='stock-in'?'Stock receipt saved':'Expense recorded')
      setMedicine(null);setSearch('');setQuantity('');setPrice('');setSupplier('');setReference('');setDescription('');setPackageId('')
    }catch(err){setError(err instanceof Error?err.message:'Could not save record')}
    finally{setBusy(false)}
  }
  return <div>{toast}<div className="page-header"><div><h1>{title}</h1><p>{mode==='stock-in'?'Record supplier deliveries and purchase cost. Stock increases automatically.':'Record running costs separately from stock losses and adjustments.'}</p></div></div>
  {error&&<Alert kind="error">{error}</Alert>}
  <div className="card"><form onSubmit={submit}><div className="grid grid-2">
  {mode==='expenses'?<><Field label="Expense category"><select value={category} onChange={e=>setCategory(e.target.value)}>{['Transport','Electricity','Rent','Water','Salaries','Other'].map(x=><option key={x}>{x}</option>)}</select></Field><Field label="Description"><input value={description} onChange={e=>setDescription(e.target.value)} required maxLength={500}/></Field><Field label="Payment method"><select value={paymentMethod} onChange={e=>setPaymentMethod(e.target.value as 'CASH'|'LIPA_NAMBA')}><option value="CASH">Cash</option><option value="LIPA_NAMBA">Lipa Namba</option></select></Field></>:<>
  <div>
    <Field label="Scan full-box barcode" hint="Use the handheld scanner; strips/blisters are counted with Vision Scan.">
      <input value={barcode} onChange={e=>setBarcode(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();void scanBarcode()}}} placeholder="Scan or type barcode" />
    </Field>
    <button type="button" className="btn btn-sm btn-ghost mb" disabled={busy||!barcode.trim()} onClick={()=>void scanBarcode()}>Identify barcode</button>
    <Field label="Medicine" hint="Search manually or identify it with the barcode above."><input value={medicine?medicine.name:search} onChange={e=>{setMedicine(null);setPackageId('');setSearch(e.target.value)}} required={!medicine}/></Field>
    {!medicine&&results.length>0&&<div className="table-wrap mb"><table><tbody>{results.map(m=><tr key={m.id}><td>{m.name}<div className="muted">{m.strength||''} · stock {fmt(m.expected_stock)} {m.base_unit}</div></td><td><button type="button" className="btn btn-sm btn-ghost" onClick={()=>chooseMedicine(m)}>Select</button></td></tr>)}</tbody></table></div>}
  </div>
  {medicine&&<>
    <Field label="Package scanned" hint="Choose the box configuration; quantity is converted to base units.">
      <select value={packageId} onChange={e=>setPackageId(e.target.value)}>
        <option value="">Loose {medicine.base_unit}s</option>
        {medicine.packages.map(p=><option key={p.id} value={p.id}>{p.name} (1 = {fmt(p.units_in_base??p.units_per_parent,0)} {medicine.base_unit}s)</option>)}
      </select>
    </Field>
    <Field label={selectedPackage?'Number of packages':'Quantity in '+medicine.base_unit+'s'}>
      <input type="number" min="0.001" step="any" value={quantity} onChange={e=>setQuantity(e.target.value)} required/>
    </Field>
    <div className="muted">Stock transaction quantity: <strong>{fmt(baseQuantity)} {medicine.base_unit}s</strong></div>
  </>}
  {mode==='stock-in'&&<><Field label="Supplier"><input value={supplier} onChange={e=>setSupplier(e.target.value)} maxLength={250}/></Field><Field label="Reference / invoice"><input value={reference} onChange={e=>setReference(e.target.value)} maxLength={120}/></Field></>}
  </>}
  <Field label={mode==='stock-in'?'Purchase cost per base unit (TZS)':'Amount (TZS)'}><input type="number" min="0" step="0.01" value={price} onChange={e=>setPrice(e.target.value)} required/></Field>
  <Field label="Date and time"><input type="datetime-local" value={date} onChange={e=>setDate(e.target.value)} required/></Field>
  </div><button className="btn" disabled={busy|| (mode!=='expenses'&&(!medicine||!quantity))}>{busy?'Saving…':'Save record'}</button></form></div>
  {mode==='expenses'&&<ExpensesHistory />}
  </div>
}


type ExpenseRow={id:number;category:string;description:string;amount:number|string;payment_method:string;occurred_at:string}

function ExpensesHistory(){
  const [rows,setRows]=useState<ExpenseRow[]>([])
  const [start,setStart]=useState('')
  const [end,setEnd]=useState('')
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState<string|null>(null)

  async function load(){
    setBusy(true);setError(null)
    try{
      const params=new URLSearchParams()
      if(start)params.set('start',new Date(start+'T00:00:00').toISOString())
      if(end)params.set('end',new Date(new Date(end+'T00:00:00').getTime()+86400000).toISOString())
      const data=await api.get<ExpenseRow[]>('/api/finance/expenses'+(params.size?'?'+params.toString():''))
      setRows(data)
    }catch(e){setError(e instanceof Error?e.message:'Could not load expense history')}
    finally{setBusy(false)}
  }

  useEffect(()=>{void load()},[start,end])

  const total=rows.reduce((sum,row)=>sum+Number(row.amount||0),0)
  return <section className="card">
    <div className="page-header"><div><h2>Expense History</h2><p>Previously recorded operating expenses, newest first.</p></div><button type="button" className="btn btn-sm btn-ghost" onClick={()=>void load()} disabled={busy}>{busy?'Loading…':'Refresh'}</button></div>
    <div className="grid grid-2 mb">
      <Field label="From date"><input type="date" value={start} onChange={e=>setStart(e.target.value)}/></Field>
      <Field label="To date"><input type="date" value={end} onChange={e=>setEnd(e.target.value)}/></Field>
    </div>
    {error&&<Alert kind="error">{error}</Alert>}
    {busy?<p className="muted">Loading expense history…</p>:rows.length===0?<p className="muted">No expenses found for this period.</p>:<>
      <div className="card mb"><div className="muted">TOTAL EXPENSES IN THIS PERIOD</div><h2>{fmt(total)} TZS</h2><div className="muted">{rows.length} record(s)</div></div>
      <div className="table-wrap"><table><thead><tr><th>Date</th><th>Category</th><th>Description</th><th>Payment</th><th>Amount (TZS)</th></tr></thead>
        <tbody>{rows.map(row=><tr key={row.id}><td>{new Date(row.occurred_at).toLocaleString()}</td><td>{row.category}</td><td>{row.description}</td><td>{row.payment_method==='LIPA_NAMBA'?'Lipa Namba':'Cash'}</td><td><strong>{fmt(Number(row.amount))}</strong></td></tr>)}</tbody>
        <tfoot><tr><th colSpan={4}>Total</th><th>{fmt(total)}</th></tr></tfoot>
      </table></div>
    </>}
  </section>
}


function localBusinessDate(){
  const now=new Date()
  const offset=now.getTimezoneOffset()*60000
  return new Date(now.getTime()-offset).toISOString().slice(0,10)
}

function DailySalesEntry(){
  const {element:toast,show}=useToast()
  const [businessDate,setBusinessDate]=useState(localBusinessDate())
  const [cash,setCash]=useState('')
  const [lipa,setLipa]=useState('')
  const [notes,setNotes]=useState('')
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState<string|null>(null)
  const [history,setHistory]=useState<Array<{date:string;transactions:number;units_sold:number;revenue:number;cash_revenue:number;lipa_namba_revenue:number}>>([])
  const [historyBusy,setHistoryBusy]=useState(false)
  const [historyError,setHistoryError]=useState<string|null>(null)
  const [historyStart,setHistoryStart]=useState('')
  const [historyEnd,setHistoryEnd]=useState('')
  const total=Number(cash||0)+Number(lipa||0)

  async function loadHistory(){
    setHistoryBusy(true);setHistoryError(null)
    try{
      const params=new URLSearchParams()
      if(historyStart)params.set('start',new Date(historyStart+'T00:00:00').toISOString())
      if(historyEnd)params.set('end',new Date(new Date(historyEnd+'T00:00:00').getTime()+86400000).toISOString())
      const rows=await api.get<Array<{date:string;transactions:number;units_sold:number;revenue:number;cash_revenue:number;lipa_namba_revenue:number}>>('/api/finance/daily-sales'+(params.size?'?'+params.toString():''))
      setHistory(rows)
    }catch(e){setHistoryError(e instanceof Error?e.message:'Could not load sales history')}
    finally{setHistoryBusy(false)}
  }

  useEffect(()=>{void loadHistory()},[historyStart,historyEnd])

  useEffect(()=>{
    let active=true
    setBusy(true);setError(null)
    api.get<{id:number;business_date:string;cash_sales:string;lipa_namba_sales:string;notes:string|null}|null>(
      '/api/finance/daily-sales-summary?business_date='+encodeURIComponent(businessDate)
    ).then(row=>{
      if(!active)return
      setCash(row?String(row.cash_sales):'')
      setLipa(row?String(row.lipa_namba_sales):'')
      setNotes(row?.notes||'')
    }).catch(e=>{if(active)setError(e instanceof Error?e.message:'Could not load daily sales')})
      .finally(()=>{if(active)setBusy(false)})
    return ()=>{active=false}
  },[businessDate])

  async function save(e:FormEvent){
    e.preventDefault();setBusy(true);setError(null)
    try{
      if(!Number.isFinite(Number(cash))||!Number.isFinite(Number(lipa))||Number(cash)<0||Number(lipa)<0)
        throw new Error('Enter valid non-negative sales amounts')
      await api.put('/api/finance/daily-sales-summary',{
        business_date:businessDate,cash_sales:Number(cash),lipa_namba_sales:Number(lipa),notes:notes||null
      })
      show('Daily sales saved')
      await loadHistory()
    }catch(err){setError(err instanceof Error?err.message:'Could not save daily sales')}
    finally{setBusy(false)}
  }

  return <div>{toast}
    <div className="page-header"><div><h1>Daily Sales</h1><p>Enter the total money received today. This record does not change medicine stock.</p></div></div>
    {error&&<Alert kind="error">{error}</Alert>}
    <div className="card"><form onSubmit={save}>
      <div className="grid grid-2">
        <Field label="Business date"><input type="date" value={businessDate} onChange={e=>setBusinessDate(e.target.value)} required/></Field>
        <Field label="Cash Sales (TZS)" hint="Jumla ya fedha taslimu iliyopokelewa leo."><input type="number" min="0" step="0.01" value={cash} onChange={e=>setCash(e.target.value)} required/></Field>
        <Field label="Lipa Namba Sales (TZS)" hint="Jumla ya malipo yaliyopokelewa kwa Lipa Namba."><input type="number" min="0" step="0.01" value={lipa} onChange={e=>setLipa(e.target.value)} required/></Field>
        <Field label="Notes (optional)"><input value={notes} onChange={e=>setNotes(e.target.value)} maxLength={500}/></Field>
      </div>
      <div className="card mb"><div className="muted">TOTAL SALES</div><h2>{fmt(total)} TZS</h2><div className="muted">Cash + Lipa Namba. Lipa Namba is not included in physical drawer cash.</div></div>
      <button className="btn" disabled={busy}>{busy?'Saving…':'Save daily sales'}</button>
    </form></div>
    <div className="card">
      <div className="page-header"><div><h2>Sales History</h2><p>Daily cash and Lipa Namba totals, newest first.</p></div><button type="button" className="btn btn-sm btn-ghost" onClick={()=>void loadHistory()} disabled={historyBusy}>{historyBusy?'Loading…':'Refresh'}</button></div>
      <div className="grid grid-2 mb">
        <Field label="From date"><input type="date" value={historyStart} onChange={e=>setHistoryStart(e.target.value)}/></Field>
        <Field label="To date"><input type="date" value={historyEnd} onChange={e=>setHistoryEnd(e.target.value)}/></Field>
      </div>
      {historyError&&<Alert kind="error">{historyError}</Alert>}
      {historyBusy?<p className="muted">Loading sales history…</p>:history.length===0?<p className="muted">No sales records found for this period.</p>:<>
        <div className="table-wrap"><table><thead><tr><th>Date</th><th>Cash (TZS)</th><th>Lipa Namba (TZS)</th><th>Total (TZS)</th></tr></thead>
          <tbody>{history.map(row=><tr key={row.date}><td>{new Date(row.date+'T00:00:00').toLocaleDateString()}</td><td>{fmt(row.cash_revenue)}</td><td>{fmt(row.lipa_namba_revenue)}</td><td><strong>{fmt(row.revenue)}</strong></td></tr>)}</tbody>
          <tfoot><tr><th>Total</th><th>{fmt(history.reduce((sum,row)=>sum+Number(row.cash_revenue||0),0))}</th><th>{fmt(history.reduce((sum,row)=>sum+Number(row.lipa_namba_revenue||0),0))}</th><th>{fmt(history.reduce((sum,row)=>sum+Number(row.revenue||0),0))}</th></tr></tfoot>
        </table></div>
      </>}
    </div>
  </div>
}
