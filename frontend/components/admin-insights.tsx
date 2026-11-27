'use client'
import {useEffect,useState} from 'react'
import {adminGetInsights} from '@/lib/api'
import type {AdminInsights} from '@/lib/types'

const TZ='Asia/Ho_Chi_Minh'
const fmt=(s:string)=>new Date(s).toLocaleString('vi-VN',{timeZone:TZ,hour:'2-digit',minute:'2-digit',day:'2-digit',month:'2-digit'})

function Kpi({label,value,sub}:{label:string;value:string|number;sub:string}){
  return <div className="result-stat"><small>{label}</small><b>{value}</b><p>{sub}</p></div>
}

export function AdminInsights(){
  const [d,setD]=useState<AdminInsights|null>(null)
  const [err,setErr]=useState('')

  useEffect(()=>{
    let alive=true
    adminGetInsights().then(r=>{
      if(!alive)return
      if(r.error)setErr(r.error)
      else setD(r.data??null)
    })
    return()=>{alive=false}
  },[])

  if(err)return <div className="notice" style={{marginBottom:16}}>Chưa tải được phần cần chú ý: {err}</div>
  if(!d)return null
  const calm=!d.closing_soon.length&&!d.most_missed.length&&!d.low_scorers.length&&!d.never_started.length

  return <>
    <div className="ad-stats">
      <Kpi label="Tỷ lệ hoàn thành" value={d.completion_rate===null?'—':d.completion_rate+'%'} sub="Bài đã nộp trên tổng bài được giao"/>
      <Kpi label="Nợ bài quá hạn" value={d.missed_total} sub="Lượt bài đã hết hạn mà chưa làm"/>
      <Kpi label="Học sinh làm đủ bài" value={`${d.caught_up}/${d.students}`} sub="Không nợ và không còn bài chờ"/>
      <Kpi label="Bài điểm thấp nhất" value={d.hardest?d.hardest.avg_percent+'%':'—'} sub={d.hardest?d.hardest.title:'Cần ít nhất 2 bài đã có người nộp'}/>
    </div>

    <h3 className="ad-h" style={{marginTop:22}}>Cần chú ý</h3>
    {calm?<div className="notice">Hiện chưa có gì cần chú ý. Mọi học sinh đang theo kịp bài.</div>:<div className="ad-attn">
      {d.closing_soon.length>0&&<div className="tile">
        <h3>Sắp hết hạn, còn người chưa nộp</h3>
        <p>Các bài hết hạn trong 48 giờ tới.</p>
        {d.closing_soon.map(c=><div className="ad-row" key={c.id}><span>{c.title}</span><b className="ad-late"><small>{c.missing} chưa nộp · hạn {fmt(c.deadline)}</small></b></div>)}
      </div>}
      {d.most_missed.length>0&&<div className="tile">
        <h3>Nợ bài quá hạn nhiều nhất</h3>
        <p>Học sinh có nhiều bài đã hết hạn mà chưa làm.</p>
        {d.most_missed.map(s=><div className="ad-row" key={s.id}><span>{s.name}</span><b className="ad-late">{s.missed} bài</b></div>)}
      </div>}
      {d.low_scorers.length>0&&<div className="tile">
        <h3>Điểm trung bình dưới 50%</h3>
        <p>Những học sinh có thể cần hỗ trợ thêm.</p>
        {d.low_scorers.map(s=><div className="ad-row" key={s.id}><span>{s.name}</span><b className="ad-pct low">{s.avg_percent}%</b></div>)}
      </div>}
      {d.never_started.length>0&&<div className="tile">
        <h3>Chưa làm bài nào</h3>
        <p>Học sinh đang hoạt động nhưng chưa nộp bài kiểm tra nào.</p>
        {d.never_started.map(s=><div className="ad-row" key={s.id}><span>{s.name}</span></div>)}
      </div>}
    </div>}
  </>
}