import { useCallback, useEffect, useState } from 'react'
import { api, type Page } from '../lib/api'
import type { StockLevelRow, VarianceReportRow } from '../lib/types'
import { Alert, Pagination, Spinner, StatusBadge, fmt } from '../components/ui'

type FinanceSummary = {
  different_medicine_types_received: number
  total_units_received: number
  total_units_sold: number
  sales_revenue: number
  purchase_cost: number
  operating_expenses: number
  gross_margin_before_operating_expenses: number
  net_after_purchase_cost_and_operating_expenses: number
}
type Receipt = { id:number; medicine_name:string; quantity:number; unit_cost:number; purchase_total:number; supplier:string|null; reference_number:string|null; occurred_at:string }
type Sale = { id:number; medicine_name:string; quantity:number; unit_price:number; revenue:number; payment_method:'CASH'|'LIPA_NAMBA'; occurred_at:string }
type Expense = { id:number; category:string; description:string; amount:number; payment_method:'CASH'|'LIPA_NAMBA'; occurred_at:string }
type DailySale = { date:string; transactions:number; units_sold:number; revenue:number; cash_revenue:number; lipa_namba_revenue:number }
type CashReconciliation = { id:number; business_date:string; opening_cash:number; cash_sales:number; cash_expenses:number; other_cash_in:number; expected_cash:number; actual_cash:number; variance:number; notes:string|null }

export default function Reports() {
  const [tab, setTab] = useState<'variance' | 'levels' | 'finance'>('variance')
  const [rows, setRows] = useState<Page<VarianceReportRow> | Page<StockLevelRow> | null>(null)
  const [page, setPage] = useState(1)
  const [classFilter, setClassFilter] = useState<'ALL' | 'SHORTAGE' | 'SURPLUS' | 'MATCH' | 'UNCOUNTED'>('ALL')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [month,setMonth]=useState(new Date().toISOString().slice(0,7))
  const [summary,setSummary]=useState<FinanceSummary|null>(null)
  const [receipts,setReceipts]=useState<Receipt[]>([])
  const [sales,setSales]=useState<Sale[]>([])
  const [expenses,setExpenses]=useState<Expense[]>([])
  const [dailySales,setDailySales]=useState<DailySale[]>([])
  const [cashRows,setCashRows]=useState<CashReconciliation[]>([])
  const [cashDate,setCashDate]=useState(new Date().toISOString().slice(0,10))
  const [openingCash,setOpeningCash]=useState('0')
  const [otherCashIn,setOtherCashIn]=useState('0')
  const [actualCash,setActualCash]=useState('0')
  const [cashNotes,setCashNotes]=useState('')

  const load = useCallback(async () => {
    setLoading(true); setError(null)
    try {
      if (tab === 'finance') {
        const start = new Date(month+'-01T00:00:00').toISOString()
        const [sum,rec,sale,exp,daily,cash] = await Promise.all([
          api.get<FinanceSummary>(`/api/finance/summary?start=${encodeURIComponent(start)}&end=${encodeURIComponent(new Date(new Date(month+'-01T00:00:00').setMonth(new Date(month+'-01T00:00:00').getMonth()+1)).toISOString())}`),
          api.get<Receipt[]>(`/api/finance/receipts?start=${encodeURIComponent(start)}&end=${encodeURIComponent(new Date(new Date(month+'-01T00:00:00').setMonth(new Date(month+'-01T00:00:00').getMonth()+1)).toISOString())}`),
          api.get<Sale[]>(`/api/finance/sales?start=${encodeURIComponent(start)}&end=${encodeURIComponent(new Date(new Date(month+'-01T00:00:00').setMonth(new Date(month+'-01T00:00:00').getMonth()+1)).toISOString())}`),
          api.get<Expense[]>(`/api/finance/expenses?start=${encodeURIComponent(start)}&end=${encodeURIComponent(new Date(new Date(month+'-01T00:00:00').setMonth(new Date(month+'-01T00:00:00').getMonth()+1)).toISOString())}`),
          api.get<DailySale[]>(`/api/finance/daily-sales?start=${encodeURIComponent(start)}&end=${encodeURIComponent(new Date(new Date(month+'-01T00:00:00').setMonth(new Date(month+'-01T00:00:00').getMonth()+1)).toISOString())}`),
          api.get<CashReconciliation[]>(`/api/finance/cash-reconciliation?start=${encodeURIComponent(start)}&end=${encodeURIComponent(new Date(new Date(month+'-01T00:00:00').setMonth(new Date(month+'-01T00:00:00').getMonth()+1)).toISOString())}`)
        ])
        setSummary(sum);setReceipts(rec);setSales(sale);setExpenses(exp);setDailySales(daily);setCashRows(cash)
      } else if (tab === 'variance') {
        const res = await api.get<Page<VarianceReportRow>>(`/api/reports/variance?page=${page}&page_size=50`)
        const filtered = classFilter === 'ALL' ? res.items : res.items.filter((r) => r.classification === classFilter)
        setRows({ ...res, items: filtered })
      } else {
        setRows(await api.get<Page<StockLevelRow>>(`/api/reports/stock-levels?page=${page}&page_size=50`))
      }
    } catch (err) { setError(err instanceof Error ? err.message : 'Failed to load report') }
    finally { setLoading(false) }
  }, [tab,page,classFilter,month])

  useEffect(() => { void load() }, [load])
  const money=(v:number)=>'TZS '+fmt(v,2)
  const date=(v:string)=>new Date(v).toLocaleString()
  const exportFinance = async () => {
    try {
      const start = new Date(month + '-01T00:00:00').toISOString()
      const end = new Date(new Date(month + '-01T00:00:00').setMonth(new Date(month + '-01T00:00:00').getMonth() + 1)).toISOString()
      const response = await fetch(`/api/finance/export.xlsx?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`, { credentials: 'include' })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail || 'Could not export finance report')
      }
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `pharmacy-finance-${month}.xlsx`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not export finance report')
    }
  }

  return <div>
    <div className="page-header"><div><h1>Reports</h1><p>Stock variance, stock levels, receipts, sales and operating costs.</p></div>
      <div className="btn-row">
        <button className={`btn ${tab==='variance'?'':'btn-ghost'}`} onClick={()=>{setTab('variance');setPage(1)}}>Variance report</button>
        <button className={`btn ${tab==='levels'?'':'btn-ghost'}`} onClick={()=>{setTab('levels');setPage(1)}}>Stock levels</button>
        <button className={`btn ${tab==='finance'?'':'btn-ghost'}`} onClick={()=>setTab('finance')}>Finance & receipts</button>
      </div>
    </div>
    {error&&<Alert kind="error">{error}</Alert>}
    {tab==='finance'?<div>
      <div className="toolbar"><label className="field"><span className="field-label">Month</span><input type="month" value={month} onChange={e=>setMonth(e.target.value)}/></label><button className="btn btn-ghost" type="button" onClick={()=>void exportFinance()}>Export Excel</button></div>
      {loading?<Spinner/>:summary&&<>
        <div className="grid grid-2">
          {[
            ['Different medicine types received',summary.different_medicine_types_received],
            ['Total units received',summary.total_units_received],
            ['Total units sold',summary.total_units_sold],
            ['Sales revenue',money(summary.sales_revenue)],
            ['Medicine purchase cost',money(summary.purchase_cost)],
            ['Operating expenses',money(summary.operating_expenses)],
            ['Revenue less purchase cost',money(summary.gross_margin_before_operating_expenses)],
            ['After purchase cost and expenses',money(summary.net_after_purchase_cost_and_operating_expenses)]
          ].map(([label,value])=><div className="card" key={String(label)}><div className="muted">{label}</div><h2>{value}</h2></div>)}
        </div>
        <div className="card"><h2>Stock received</h2><p className="muted">Medicine, units, supplier and purchase price. Showing up to 500 records.</p><div className="table-wrap"><table><thead><tr><th>Date</th><th>Medicine</th><th>Quantity</th><th>Supplier</th><th>Unit cost</th><th>Total</th></tr></thead><tbody>{receipts.map(r=><tr key={r.id}><td>{date(r.occurred_at)}</td><td>{r.medicine_name}</td><td>{fmt(r.quantity)}</td><td>{r.supplier||'—'}</td><td>{money(r.unit_cost)}</td><td>{money(r.purchase_total)}</td></tr>)}</tbody></table></div>{!receipts.length&&<p className="muted">No receipts for this month.</p>}</div>
        <div className="card"><h2>Daily sales summary</h2><p className="muted">Daily totals use the pharmacy's configured local timezone.</p><div className="table-wrap"><table><thead><tr><th>Date</th><th>Transactions</th><th>Units sold</th><th>Total sales (TZS)</th><th>Cash</th><th>Lipa Namba</th></tr></thead><tbody>{dailySales.map(r=><tr key={r.date}><td>{r.date}</td><td>{fmt(r.transactions,0)}</td><td>{fmt(r.units_sold)}</td><td><strong>{money(r.revenue)}</strong></td><td>{money(r.cash_revenue)}</td><td>{money(r.lipa_namba_revenue)}</td></tr>)}</tbody></table></div>{!dailySales.length&&<p className="muted">No sales for this month.</p>}</div>
        <div className="card"><h2>Daily cash reconciliation</h2><p className="muted">Cash sales and cash expenses are calculated automatically from Cash transactions. Lipa Namba sales and expenses are excluded from drawer cash.</p><form onSubmit={async e=>{e.preventDefault();setLoading(true);setError(null);try{await api.post('/api/finance/cash-reconciliation',{business_date:cashDate,opening_cash:Number(openingCash),other_cash_in:Number(otherCashIn),actual_cash:Number(actualCash),notes:cashNotes||null});await load()}catch(err){setError(err instanceof Error?err.message:'Could not save cash reconciliation')}finally{setLoading(false)}}}><div className="grid grid-2"><label className="field"><span className="field-label">Business date</span><input type="date" value={cashDate} onChange={e=>setCashDate(e.target.value)} required/></label><label className="field"><span className="field-label">Opening cash (TZS)</span><input type="number" min="0" step="0.01" value={openingCash} onChange={e=>setOpeningCash(e.target.value)} required/></label><label className="field"><span className="field-label">Other cash received (TZS)</span><input type="number" min="0" step="0.01" value={otherCashIn} onChange={e=>setOtherCashIn(e.target.value)} required/></label><label className="field"><span className="field-label">Actual cash counted (TZS)</span><input type="number" min="0" step="0.01" value={actualCash} onChange={e=>setActualCash(e.target.value)} required/></label><label className="field"><span className="field-label">Notes</span><input value={cashNotes} onChange={e=>setCashNotes(e.target.value)} maxLength={500}/></label></div><p className="muted">Cash sales and Cash expenses are automatically summed from today's records. Expected cash = opening cash + cash sales + other cash received − cash expenses.</p><button className="btn" type="submit" disabled={loading}>Save daily reconciliation</button></form><div className="table-wrap mt"><table><thead><tr><th>Date</th><th>Cash sales</th><th>Cash expenses</th><th>Expected</th><th>Actual</th><th>Difference</th><th>Notes</th></tr></thead><tbody>{cashRows.map(r=><tr key={r.id}><td>{r.business_date}</td><td>{money(r.cash_sales)}</td><td>{money(r.cash_expenses)}</td><td>{money(r.expected_cash)}</td><td>{money(r.actual_cash)}</td><td><strong>{money(r.variance)}</strong></td><td>{r.notes||'—'}</td></tr>)}</tbody></table></div>{!cashRows.length&&<p className="muted">No cash reconciliations recorded for this month.</p>}</div>
        <div className="card"><h2>Medicine sales</h2><div className="table-wrap"><table><thead><tr><th>Date</th><th>Medicine</th><th>Quantity</th><th>Unit price</th><th>Revenue</th><th>Payment method</th></tr></thead><tbody>{sales.map(r=><tr key={r.id}><td>{date(r.occurred_at)}</td><td>{r.medicine_name}</td><td>{fmt(r.quantity)}</td><td>{money(r.unit_price)}</td><td>{money(r.revenue)}</td><td>{r.payment_method==='LIPA_NAMBA'?'Lipa Namba':'Cash'}</td></tr>)}</tbody></table></div>{!sales.length&&<p className="muted">No sales for this month.</p>}</div>
        <div className="card"><h2>Operating expenses</h2><div className="table-wrap"><table><thead><tr><th>Date</th><th>Category</th><th>Description</th><th>Amount</th><th>Payment method</th></tr></thead><tbody>{expenses.map(r=><tr key={r.id}><td>{date(r.occurred_at)}</td><td>{r.category}</td><td>{r.description}</td><td>{money(r.amount)}</td><td>{r.payment_method==='LIPA_NAMBA'?'Lipa Namba':'Cash'}</td></tr>)}</tbody></table></div>{!expenses.length&&<p className="muted">No expenses for this month.</p>}</div>
      </>}
    </div>:<div className="card">
      {tab==='variance'&&<div className="toolbar"><label className="field"><span className="field-label">Classification</span><select value={classFilter} onChange={e=>{setClassFilter(e.target.value as typeof classFilter);setPage(1)}}><option value="ALL">All</option><option value="SHORTAGE">Shortage</option><option value="SURPLUS">Surplus</option><option value="MATCH">Match</option><option value="UNCOUNTED">Uncounted</option></select></label></div>}
      {loading&&!rows?<Spinner/>:tab==='variance'?<>
        <div className="table-wrap"><table><thead><tr><th>Medicine</th><th>Opening</th><th>Recd</th><th>Issued</th><th>± Adj</th><th>Expected</th><th>Physical</th><th>Variance</th><th>Class</th><th>Operator / Reviewer</th><th>Session</th></tr></thead><tbody>{((rows as Page<VarianceReportRow>)?.items??[]).map(r=><tr key={r.medicine_id}><td><strong>{r.medicine_name}</strong>{r.generic_name&&<div className="muted">{r.generic_name}</div>}</td><td>{fmt(r.opening_stock,0)}</td><td>{fmt(r.received,0)}</td><td>{fmt(r.issued,0)}</td><td>{fmt(Number(r.adjustments_positive)-Number(r.adjustments_negative),0)}</td><td><strong>{fmt(r.expected_stock)}</strong></td><td>{fmt(r.physical_stock)}</td><td>{r.variance==null?'—':<strong>{Number(r.variance)>0?'+':''}{fmt(r.variance)}</strong>}</td><td><StatusBadge value={r.classification}/></td><td className="muted">{r.counting_operator??'—'}{r.reviewer&&<> / {r.reviewer}</>}</td><td className="mono">{r.counting_session_code??'—'}</td></tr>)}</tbody></table></div>
        {rows&&<Pagination page={rows.page} pageSize={rows.page_size} total={rows.total} onPage={setPage}/>}
      </>:<>
        <div className="table-wrap"><table><thead><tr><th>Medicine</th><th>Base unit</th><th>Expected stock</th><th>Reorder level</th><th>Status</th></tr></thead><tbody>{((rows as Page<StockLevelRow>)?.items??[]).map(r=><tr key={r.medicine_id}><td>{r.medicine_name}</td><td>{r.base_unit}s</td><td><strong>{fmt(r.expected_stock)}</strong></td><td>{fmt(r.reorder_level)}</td><td>{r.below_reorder?<span className="badge badge-danger">BELOW REORDER</span>:<span className="badge badge-success">OK</span>}</td></tr>)}</tbody></table></div>
        {rows&&<Pagination page={rows.page} pageSize={rows.page_size} total={rows.total} onPage={setPage}/>}
      </>}
    </div>}
    <div className="card mt">
      <h2>Logical audit example — illustrative data</h2>
      <p className="muted">Mfano wa mahesabu ya audit moja. Hizi ni namba za mfano tu, si taarifa halisi za duka. Stock inahesabiwa kwa base units za dawa.</p>
      <div className="table-wrap"><table><thead><tr><th>Medicine</th><th>Old items</th><th>New items</th><th>Total items</th><th>Camera</th><th>Barcode</th><th>Manual</th><th>Current items</th><th>Sold items</th></tr></thead><tbody>
        <tr><td><strong>Amoxicillin 500mg</strong></td><td>200</td><td>50</td><td>250</td><td>47</td><td>100</td><td>10</td><td><strong>157</strong></td><td><strong>93</strong></td></tr>
      </tbody></table></div>
      <p><strong>Stock calculation:</strong> Total Items = 200 + 50 = 250. Current Items = 47 + 100 + 10 = 157. Sold Items = 250 − 157 = 93.</p>
      <div className="table-wrap"><table><thead><tr><th>Finance calculation</th><th>Example (TZS)</th></tr></thead><tbody>
        <tr><td>Selling price per tablet</td><td>500</td></tr>
        <tr><td>Estimated sales (93 × 500)</td><td>46,500</td></tr>
        <tr><td>Less: expenditure for this audit period</td><td>6,500</td></tr>
        <tr><td>Expected sales cash after expenses</td><td><strong>40,000</strong></td></tr>
        <tr><td>Present cash from sales after expenses</td><td>39,500</td></tr>
        <tr><td>Cash difference (present − expected)</td><td><strong>-500 (shortage)</strong></td></tr>
      </tbody></table></div>
      <p className="muted">Muhimu: Sold Items ni makadirio yanayotokana na tofauti ya stock. Mgawanyo wa Cash na Lipa Namba unatokana na miamala ya mauzo iliyorekodiwa; Lipa Namba haiingii kwenye fedha za droo. Cash reconciliation ya droo pia huzingatia opening cash na cash expenses. Baada ya audit kuidhinishwa, Current Items (157) huwa Old Items ya audit inayofuata.</p>
    </div>
  </div>
}
