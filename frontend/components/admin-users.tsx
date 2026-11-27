'use client'
import {useState,useTransition} from 'react'
import {useRouter} from 'next/navigation'
import {Trash2} from 'lucide-react'
import {adminCreateTeacher,adminSetRole,adminDeleteUser} from '@/lib/api'
import type {AdminUser} from '@/lib/types'

const roleName:Record<string,string>={student:'Học sinh',teacher:'Giáo viên',admin:'Quản trị'}

export function AdminUsers({users,meId}:{users:AdminUser[];meId:string}){
  const router=useRouter()
  const [pending,start]=useTransition()
  const [filter,setFilter]=useState('all')
  const [q,setQ]=useState('')
  const [msg,setMsg]=useState<{ok:boolean;text:string}|null>(null)
  const [form,setForm]=useState({name:'',email:'',password:''})

  const shown=users.filter(u=>(filter==='all'||u.role===filter)&&(u.name+' '+u.email).toLowerCase().includes(q.trim().toLowerCase()))
  const count=(r:string)=>users.filter(u=>u.role===r).length

  function run(action:()=>Promise<{error?:string}>,okText:string,after?:()=>void){
    start(async()=>{
      const r=await action()
      if(r.error){setMsg({ok:false,text:r.error});return}
      setMsg({ok:true,text:okText});after?.();router.refresh()
    })
  }

  function create(e:React.FormEvent){
    e.preventDefault()
    if(form.password.length<8){setMsg({ok:false,text:'Mật khẩu cần ít nhất 8 ký tự.'});return}
    run(()=>adminCreateTeacher(form.name.trim(),form.email.trim(),form.password),'Đã tạo tài khoản giáo viên.',()=>setForm({name:'',email:'',password:''}))
  }

  return <>
    <div className="tile-grid" style={{marginTop:24}}>
      {['student','teacher','admin'].map(r=><div key={r} className="result-stat"><small>{roleName[r]}</small><b>{count(r)}</b></div>)}
    </div>

    <form className="tile admin-form" onSubmit={create}>
      <h3>Tạo tài khoản giáo viên</h3>
      <div className="admin-fields">
        <input className="field" required placeholder="Họ và tên" value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/>
        <input className="field" required type="email" placeholder="Email" value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/>
        <input className="field" required type="password" placeholder="Mật khẩu (tối thiểu 8 ký tự)" value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/>
        <button className="btn primary" disabled={pending}>{pending?'Đang xử lý…':'Tạo tài khoản'}</button>
      </div>
      {msg&&<p role="status" style={{color:msg.ok?'var(--ink)':'var(--rose)',margin:'12px 0 0',fontSize:13}}>{msg.text}</p>}
    </form>

    <div className="toolbar">
      <label className="search-field"><input placeholder="Tìm theo tên hoặc email" value={q} onChange={e=>setQ(e.target.value)}/></label>
      <div className="chips">
        {[['all','Tất cả'],['student','Học sinh'],['teacher','Giáo viên'],['admin','Quản trị']].map(([v,t])=>
          <button key={v} type="button" className={filter===v?'chosen':''} onClick={()=>setFilter(v)}>{t}</button>)}
      </div>
    </div>

    <div className="table-wrap">
      <table className="admin-table">
        <thead><tr><th>Họ tên</th><th>Email</th><th>Vai trò</th><th>Ngày tạo</th><th/></tr></thead>
        <tbody>
          {shown.map(u=>{
            const self=String(u.id)===meId
            return <tr key={u.id}>
              <td>{u.name}{self&&<small className="you"> (bạn)</small>}</td>
              <td>{u.email}</td>
              <td>
                <select value={u.role} disabled={self||pending} aria-label={'Vai trò của '+u.name}
                  onChange={e=>run(()=>adminSetRole(u.id,e.target.value),'Đã đổi vai trò.')}>
                  {Object.entries(roleName).map(([v,t])=><option key={v} value={v}>{t}</option>)}
                </select>
              </td>
              <td>{u.created_at?new Date(u.created_at).toLocaleDateString('vi-VN'):'—'}</td>
              <td>
                <button className="icon-btn" disabled={self||pending} aria-label={'Xóa '+u.name}
                  onClick={()=>{if(confirm(`Xóa tài khoản ${u.email}?`))run(()=>adminDeleteUser(u.id),'Đã xóa tài khoản.')}}>
                  <Trash2 size={16}/>
                </button>
              </td>
            </tr>})}
          {!shown.length&&<tr><td colSpan={5} className="empty">Không có tài khoản phù hợp.</td></tr>}
        </tbody>
      </table>
    </div>
  </>
}