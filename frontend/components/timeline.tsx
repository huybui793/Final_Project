'use client'
import {useCallback,useEffect,useLayoutEffect,useMemo,useRef,useState,type CSSProperties} from 'react'
import Link from 'next/link'
import {Search,X,ArrowUpRight} from 'lucide-react'
import {CATS,PERIODS,EVENTS,catOf,periodOf,dateLabel} from '@/lib/timeline-data'
import type {TLEvent} from '@/lib/timeline-data'
import './timeline.css'

const fold=(s:string)=>s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replace(/đ/g,'d')
const GAP=22 // khoảng cách giữa các dải
const RIB=14 // độ dày dải

// Mỗi giai đoạn (có end) là một "nhánh" tách khỏi trục tại dòng bắt đầu và nhập lại trục tại dòng cuối
// còn nằm trong giai đoạn. Các nhánh chồng nhau được xếp vào các làn khác nhau.
type Span={i:number;last:number;lane:number;color:string;label:string}
function layout(rows:TLEvent[]){
  const spans:Span[]=[]
  const ends:number[]=[]
  rows.forEach((e,i)=>{
    if(e.end==null)return
    let last=i
    for(let j=i+1;j<rows.length&&rows[j].year<=e.end;j++)last=j
    let lane=ends.findIndex(x=>x<i)
    if(lane<0)lane=ends.length
    ends[lane]=last
    spans.push({i,last,lane,color:catOf(e.cat).color,label:e.title+' · '+dateLabel(e)})
  })
  return {spans,count:ends.length}
}

type Geo={ys:number[];bottoms:number[];ax:number;h:number}

export function Timeline({initialId,initialPeriod}:{initialId?:string;initialPeriod?:string}){
  const startPeriod=PERIODS.find(p=>fold(p.title)===fold(initialPeriod||'#')||p.keys.some(k=>fold(k)===fold(initialPeriod||'#')))?.id||''
  const [q,setQ]=useState(''),[period,setPeriod]=useState(startPeriod),[cat,setCat]=useState('')
  const [mode,setMode]=useState<'detail'|'featured'>('detail'),[lanes,setLanes]=useState(true)
  const [from,setFrom]=useState(''),[to,setTo]=useState('')
  const [sel,setSel]=useState<string|undefined>(EVENTS.some(e=>e.id===initialId)?initialId:undefined)
  const [hover,setHover]=useState<string>()

  const rows=useMemo(()=>EVENTS.filter(e=>
    (!period||e.period===period)&&(!cat||e.cat===cat)&&(mode==='detail'||e.featured)&&
    (from===''||e.year>=+from)&&(to===''||e.year<=+to)&&(!q||fold(e.title+' '+e.summary).includes(fold(q)))
  ),[q,period,cat,mode,from,to])
  const lay=useMemo(()=>layout(rows),[rows])
  const laneW=lanes&&lay.count?lay.count*GAP+8:0
  const listRef=useRef<HTMLOListElement>(null)
  const [geo,setGeo]=useState<Geo>({ys:[],bottoms:[],ax:0,h:0})
  const measure=useCallback(()=>{
    const ol=listRef.current
    if(!ol)return
    const o=ol.getBoundingClientRect()
    const ys:number[]=[],bottoms:number[]=[]
    let ax=0
    Array.from(ol.children).forEach(li=>{
      const pill=li.querySelector('.tl-pill')!.getBoundingClientRect()
      const axis=li.querySelector('.tl-axis')!.getBoundingClientRect()
      ys.push(pill.top+pill.height/2-o.top)
      bottoms.push(li.getBoundingClientRect().bottom-o.top)
      ax=axis.left+axis.width/2-o.left
    })
    setGeo({ys,bottoms,ax,h:o.height})
  },[])
  useLayoutEffect(()=>{measure()},[rows,mode,lanes,measure])
  useEffect(()=>{
    const ol=listRef.current
    if(!ol)return
    const ro=new ResizeObserver(measure)
    ro.observe(ol)
    return()=>ro.disconnect()
  },[measure])
  const active=rows.find(r=>r.id===hover)||rows[0]
  const chosen=EVENTS.find(e=>e.id===sel)
  const near=active?EVENTS.filter(e=>e.id!==active.id).sort((a,b)=>Math.abs(a.year-active.year)-Math.abs(b.year-active.year)).slice(0,3).sort((a,b)=>a.year-b.year):[]

  useEffect(()=>{if(!sel)return;const k=(e:KeyboardEvent)=>e.key==='Escape'&&setSel(undefined);addEventListener('keydown',k);return()=>removeEventListener('keydown',k)},[sel])
  const clear=()=>{setQ('');setPeriod('');setCat('');setFrom('');setTo('')}

  return <div className="tl">
    <div className="tl-top"><div className="eyebrow"><span className="rule"/>Những dòng chảy đan xen</div><h1>Dòng thời gian</h1><p>Theo dấu sự kiện, con người và những thay đổi làm nên Việt Nam.</p></div>
    <div className="tl-bar">
      <label className="search-field"><Search size={16}/><input placeholder="Tìm trong dòng thời gian…" aria-label="Tìm trong dòng thời gian" value={q} onChange={e=>setQ(e.target.value)}/></label>
      <label>Thời kỳ<select value={period} onChange={e=>setPeriod(e.target.value)}><option value="">Tất cả thời kỳ</option>{PERIODS.map(p=><option key={p.id} value={p.id}>{p.title}</option>)}</select></label>
      <div className="tl-seg" role="group" aria-label="Chế độ hiển thị"><button className={mode==='featured'?'on':''} onClick={()=>setMode('featured')}>Nổi bật</button><button className={mode==='detail'?'on':''} onClick={()=>setMode('detail')}>Chi tiết</button></div>
      <label><input type="checkbox" checked={lanes} onChange={e=>setLanes(e.target.checked)}/>Dải thời gian</label>
    </div>
    <details className="tl-range"><summary>Chọn khoảng năm</summary><div>Từ <input type="number" placeholder="-2000" value={from} onChange={e=>setFrom(e.target.value)}/> đến <input type="number" placeholder="2007" value={to} onChange={e=>setTo(e.target.value)}/><small>Số âm = TCN</small></div></details>
    <div className="tl-chips"><button className={!cat?'on':''} onClick={()=>setCat('')}><i/>Tất cả</button>{CATS.map(c=><button key={c.id} className={cat===c.id?'on':''} style={{'--c':c.color} as CSSProperties} onClick={()=>setCat(cat===c.id?'':c.id)}><i/>{c.label}</button>)}</div>
    <p className="tl-count" aria-live="polite">{rows.length} mục · {rows.filter(r=>r.end!=null).length} giai đoạn</p>

    <div className="tl-body">
      <nav className="tl-rail" aria-label="Đi qua thời gian"><small>Đi qua thời gian</small>
        <button className={!period?'on':''} onClick={()=>setPeriod('')}>Toàn bộ dòng chảy<span>Từ cổ đại đến hôm nay</span></button>
        {PERIODS.map(p=><button key={p.id} className={period===p.id?'on':''} onClick={()=>setPeriod(p.id)}>{p.title}<span>{p.range}</span></button>)}
      </nav>

      <div>
        <div className="tl-wrap">
          {lanes&&geo.h>0&&<svg className="tl-svg" width="100%" height={geo.h} aria-hidden>{lay.spans.map(sp=>{
            const y0=geo.ys[sp.i],y1=sp.last>sp.i?geo.ys[sp.last]:geo.bottoms[sp.i]-12
            if(y0==null||y1==null||y1-y0<24)return null
            const lx=laneW-RIB-GAP*sp.lane,ax=geo.ax,r=Math.min(64,(y1-y0)/2)
            const d=`M${ax},${y0} C${ax},${y0+r*.75} ${lx},${y0+r*.25} ${lx},${y0+r} L${lx},${y1-r} C${lx},${y1-r*.25} ${ax},${y1-r*.75} ${ax},${y1}`
            const room=y1-y0-2*r,chars=Math.floor((room-12)/6.2)
            return <g key={sp.i}>
              <path d={d} fill="none" stroke={sp.color} strokeWidth={RIB} strokeLinecap="round" opacity=".92"/>
              {chars>=8&&<text transform={`translate(${lx} ${(y0+y1)/2}) rotate(-90)`} textAnchor="middle" dominantBaseline="central" fill="#fff" fontSize="10" fontWeight="700" style={{letterSpacing:'.02em'}}>{sp.label.length>chars?sp.label.slice(0,chars-1)+'…':sp.label}</text>}
            </g>})}</svg>}
        <ol className="tl-list" ref={listRef} style={{'--lw':laneW+'px'} as CSSProperties}>{rows.map((e,i)=>{
          const c=catOf(e.cat),p=periodOf(e.year),np=i===0||periodOf(rows[i-1].year).id!==p.id
          return <li key={e.id} className={'tl-row'+(np?' np':'')} onMouseEnter={()=>setHover(e.id)} onFocus={()=>setHover(e.id)}>
            <div className="tl-axis"><span className="tl-pill" style={{background:c.color}}>{dateLabel(e)}</span></div>
            <div className="tl-main">
              {np&&<h2 className="tl-period">{p.title}<small>{p.range}</small></h2>}
              <button className={'tl-card'+(e.end!=null?' span':'')} style={{'--c':c.color} as CSSProperties} onClick={()=>setSel(e.id)}>
                <small>{dateLabel(e)} · <b>{c.label}</b>{e.end!=null&&' · Giai đoạn'}</small><h3>{e.title}</h3>{mode==='detail'&&<p>{e.summary}</p>}<ArrowUpRight size={16}/>
              </button>
            </div>
          </li>})}</ol>
        </div>
        {!rows.length&&<div className="empty">Chưa có sự kiện phù hợp với bộ lọc này.<button className="btn" onClick={clear}>Xóa bộ lọc</button></div>}
      </div>

      <aside className="tl-side">{active&&<div className="tl-box">
        <small>Cùng thời điểm</small><div className="big">{dateLabel(active)}</div>
        <h4>Thời kỳ</h4><div>{periodOf(active.year).title}</div>
        <h4>Sự kiện lân cận</h4>{near.map(n=><button key={n.id} onClick={()=>setSel(n.id)}><span>{dateLabel(n)}</span>{n.title}</button>)}
        <Link className="tl-ask" href="/ai">Hỏi trợ lý AI về giai đoạn này →</Link>
      </div>}</aside>
    </div>

    {chosen&&<><div className="tl-dim" onClick={()=>setSel(undefined)}/><aside className="tl-drawer" role="dialog" aria-modal="true" aria-label={chosen.title}>
      <header><small>Sự kiện</small><button className="x" aria-label="Đóng" onClick={()=>setSel(undefined)}><X size={16}/></button></header>
      <small style={{color:catOf(chosen.cat).color}}>{dateLabel(chosen)} · {catOf(chosen.cat).label}</small>
      <h2>{chosen.title}</h2><p>{chosen.summary}</p>
      <dl className="tl-facts"><dt>Niên đại</dt><dd>{dateLabel(chosen)}</dd><dt>Thời kỳ</dt><dd>{periodOf(chosen.year).title}</dd><dt>Thể loại</dt><dd>{catOf(chosen.cat).label}</dd>{chosen.note&&<><dt>Ghi chú</dt><dd>{chosen.note}</dd></>}<dt>Nguồn</dt><dd>Sử Việt · Biên soạn học tập</dd></dl>
      <Link className="btn primary" href="/ai">Hỏi trợ lý AI</Link>
    </aside></>}
  </div>
}
