'use server'
import {cookies} from 'next/headers'
import type {ManagedExam,ExamDetail} from './types'
import type {AdminAccount,AdminExam,AdminOverview,ExamReport,AdminStudent,StudentDetail,AdminInsights,AdminAnalytics} from './types'
import type {Assignment} from './types'
import {EVENTS as TL_EVENTS} from './timeline-data'
import {PEOPLE,PLACES,STORIES} from './library-hub-data'
import {LIBRARY} from './library-data'
import type {Period,Entry,SearchHit,Question,Quiz,Result,Person,Profile,DocJob,AdminUser,TeacherExam} from './types'
const API=process.env.API_URL||'http://127.0.0.1:8000'
const SESSION='sv-session'
class ApiError extends Error{constructor(public status:number,message:string){super(message)}}
async function token(){return (await cookies()).get(SESSION)?.value}
async function call<T>(path:string,o:{method?:string;body?:unknown;token?:string;timeout?:number}={}):Promise<T>{const res=await fetch(API+path,{method:o.method||'GET',cache:'no-store',signal:AbortSignal.timeout(o.timeout??10000),headers:{...(o.body?{'Content-Type':'application/json'}:{}),...(o.token?{Authorization:'Bearer '+o.token}:{})},body:o.body?JSON.stringify(o.body):undefined});if(!res.ok){const e=await res.json().catch(()=>null);throw new ApiError(res.status,typeof e?.detail==='string'?e.detail:'Yêu cầu không hợp lệ.')}return res.json()}
async function startSession(path:string,body:object):Promise<{error?:string}>{try{const r=await call<{token:string}>(path,{method:'POST',body});(await cookies()).set(SESSION,r.token,{httpOnly:true,sameSite:'lax',secure:process.env.COOKIE_SECURE==='true',path:'/',maxAge:2592000});return {}}catch(e){return {error:e instanceof ApiError?e.message:'Không kết nối được máy chủ. Vui lòng thử lại sau.'}}}
export async function login(email:string,password:string){return startSession('/api/auth/login',{email,password})}
export async function register(name:string,email:string,password:string){return startSession('/api/auth/register',{name,email,password})}
export async function logout(){(await cookies()).delete(SESSION)}
const periods:Period[]=[['Hồng Bàng – Văn Lang','2879 TCN – 258 TCN','plate0'],['Bắc thuộc','179 TCN – 938','plate1'],['Nhà Lý','1009 – 1225','plate2'],['Nhà Trần','1225 – 1400','plate3'],['Nhà Lê','1428 – 1789','plate4'],['Nhà Nguyễn','1802 – 1945','hue'],['Việt Nam hiện đại','1945 – Nay','plate5']].map(([title,date,image],i)=>({id:String(i),title,date,image:`/${image}.webp`}))
const events:Entry[]=([
[938,'Chiến thắng Bạch Đằng','Bắc thuộc','Chiến tranh','Ngô Quyền đánh bại quân Nam Hán trên sông Bạch Đằng, mở ra thời kỳ độc lập lâu dài.'],[1010,'Thăng Long được định đô','Nhà Lý','Chính trị','Lý Thái Tổ dời đô từ Hoa Lư ra Đại La và đổi tên thành Thăng Long.'],[1258,'Ba lần kháng chiến chống Nguyên – Mông','Nhà Trần','Chiến tranh','Trong các năm 1258, 1285 và 1287–1288, quân dân Đại Việt bảo vệ nền độc lập dưới triều Trần.'],[1418,'Khởi nghĩa Lam Sơn','Thời thuộc Minh','Chiến tranh','Lê Lợi dựng cờ khởi nghĩa tại Lam Sơn, Thanh Hóa. Sau mười năm, cuộc khởi nghĩa giành thắng lợi.'],[1954,'Chiến thắng Điện Biên Phủ','Việt Nam hiện đại','Chiến tranh','Ngày 7 tháng 5 năm 1954, chiến dịch Điện Biên Phủ kết thúc thắng lợi sau 56 ngày đêm.'],[1975,'Đại thắng mùa Xuân','Việt Nam hiện đại','Chính trị','Ngày 30 tháng 4 đánh dấu miền Nam được giải phóng, mở đường cho thống nhất đất nước.'],[40,'Khởi nghĩa Hai Bà Trưng','Bắc thuộc','Chiến tranh','Trưng Trắc và Trưng Nhị phất cờ khởi nghĩa tại Hát Môn.'],[248,'Khởi nghĩa Bà Triệu','Bắc thuộc','Chiến tranh','Triệu Thị Trinh lãnh đạo cuộc khởi nghĩa chống chính quyền Đông Ngô.'],[544,'Thành lập nước Vạn Xuân','Bắc thuộc','Chính trị','Lý Bí lên ngôi hoàng đế, đặt quốc hiệu Vạn Xuân.'],[968,'Đại Cồ Việt ra đời','Nhà Đinh','Triều đại','Đinh Bộ Lĩnh thống nhất đất nước, định đô tại Hoa Lư.'],[1009,'Khởi đầu triều Lý','Nhà Lý','Triều đại','Lý Công Uẩn lên ngôi, mở đầu triều đại nhà Lý.'],[1049,'Dựng chùa Diên Hựu','Nhà Lý','Văn hóa','Lý Thái Tông cho dựng chùa Diên Hựu, gắn với kiến trúc Liên Hoa Đài.'],[1070,'Dựng Văn Miếu','Nhà Lý','Văn hóa','Văn Miếu được xây tại Thăng Long dưới triều Lý Thánh Tông.'],[1075,'Khoa thi Nho học đầu tiên','Nhà Lý','Xã hội','Triều đình tổ chức khoa thi Minh kinh bác học và Nho học tam trường.'],[1225,'Mở đầu vương triều Trần','Nhà Trần','Triều đại','Trần Cảnh lên ngôi, mở ra một giai đoạn mới trong lịch sử Đại Việt.'],[1288,'Bạch Đằng mùa xuân 1288','Nhà Trần','Chiến tranh','Trần Hưng Đạo chỉ huy trận quyết chiến trên sông Bạch Đằng.'],[1428,'Bình Ngô đại cáo','Nhà Lê','Văn hóa','Nguyễn Trãi thay lời Lê Lợi viết bản cáo tuyên bố thắng lợi của khởi nghĩa Lam Sơn.'],[1484,'Dựng bia tiến sĩ','Nhà Lê','Văn hóa','Lê Thánh Tông cho dựng bia ghi danh người đỗ đại khoa tại Văn Miếu.'],[1802,'Thành lập triều Nguyễn','Nhà Nguyễn','Triều đại','Nguyễn Ánh lên ngôi, lấy niên hiệu Gia Long, đặt kinh đô tại Phú Xuân.'],[1945,'Tuyên ngôn Độc lập','Việt Nam hiện đại','Chính trị','Ngày 2 tháng 9, Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập tại quảng trường Ba Đình.'],[1986,'Khởi đầu công cuộc Đổi mới','Việt Nam hiện đại','Kinh tế','Đại hội VI đề ra đường lối Đổi mới, mở ra giai đoạn phát triển kinh tế mới.']
] as [number,string,string,string,string][]).map(([year,title,period,category,description],i)=>({id:`e${i}`,year,title,period,category,description,date:String(year),image:periods.find(p=>p.title===period)?.image||'/etching.webp',source:'Sử Việt · Biên soạn học tập'}))
const resources:Entry[]=LIBRARY.map(([title,category,period,date,description,related],i)=>({id:`r${i}`,title,category,period,date,description,related,year:0,image:periods.find(p=>p.title===period)?.image||'/etching.webp',source:'Bộ sưu tập Sử Việt · Hình minh họa theo thời kỳ'}))
const people:Person[]=['Ngô Quyền','Lý Thái Tổ','Trần Hưng Đạo','Lê Lợi','Nguyễn Trãi','Trưng Trắc','Trưng Nhị','Triệu Thị Trinh','Lý Bí','Hồ Chí Minh'].map((name,i)=>({name,description:events[[0,1,15,3,16,6,6,7,8,19][i]].description}))
const places:Person[]=[{name:'Điện Biên Phủ',description:events[4].description},{name:'Thăng Long',description:events[1].description},{name:'Hoa Lư',description:events[9].description},{name:'Huế',description:events[18].description}]
const norm=(s:string)=>s.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/đ/g,'d')
export async function getHistoricalPeriods(){return periods}
export async function getHistoricalEvents(){return events}
export async function getHistoricalEventById(id:string){return events.find(e=>e.id===id)}
export async function getHistoricalFigures(){return people}
export async function getHistoricalLocations(){return places}
export async function getLibraryResources(){return resources}
export async function getArchiveStats(){return [TL_EVENTS.length,PEOPLE.length,PLACES.length+LIBRARY.length]}
export async function getCurrentUser():Promise<Profile|null>{const t=await token();if(!t)return null;try{return await call<Profile>('/api/me',{token:t})}catch{return null}}
export async function searchHistory(q:string):Promise<SearchHit[]>{const hits=[...TL_EVENTS.map(e=>({title:e.title,category:'Sự kiện',href:'/timeline?id='+e.id})),...resources.map(e=>({title:e.title,category:'Tư liệu',href:'/library?id='+e.id})),...periods.map(p=>({title:p.title,category:'Thời kỳ',href:'/timeline?period='+encodeURIComponent(p.title)})),...PEOPLE.map((p,i)=>({title:p[0],category:'Nhân vật',href:'/library?tab=people&id=p'+i})),...PLACES.map((p,i)=>({title:p[0],category:'Địa danh',href:'/library?tab=places&id=l'+i})),...STORIES.map((p,i)=>({title:p.title,category:'Câu chuyện',href:'/library?tab=stories&id=s'+i}))];return hits.filter(e=>norm(e.title).includes(norm(q.trim()))).slice(0,15)}
export async function getSuggestions(){return ['Vì sao chiến thắng Bạch Đằng năm 938 có ý nghĩa đặc biệt?','Kể cho tôi về triều đại nhà Trần.','So sánh phong trào Cần Vương và Đông Du.','Tóm tắt chiến dịch Điện Biên Phủ.']}
export async function sendAIMessage(text:string){const t=await token();if(!t)return 'Vui lòng đăng nhập để trò chuyện với trợ lý lịch sử.';const r=await call<{answer:string;sources:string[];videos:{title:string;url:string}[]}>('/api/chat',{method:'POST',body:{message:text.slice(0,2000)},token:t,timeout:90000});let out=r.answer;if(r.sources.length)out+='\n\nNguồn tư liệu: '+r.sources.join('; ');if(r.videos.length)out+='\n\nVideo tham khảo:\n'+r.videos.map(v=>`• ${v.title} — ${v.url}`).join('\n');return out}
const questions:Question[]=events.slice(0,10).map((e,i)=>({title:`${e.title} diễn ra vào năm nào?`,options:[String(e.year-10),String(e.year),String(e.year+2),String(e.year+10)].sort((a,b)=>Number(a)% (i+5)-Number(b)%(i+5)),answer:0,explanation:e.description})).map((q,i)=>({...q,answer:q.options.indexOf(events[i].date)}))
const quizzes:Quiz[]=[{id:'moc-son',title:'Những dấu mốc lịch sử',category:'Trắc nghiệm',level:'Cơ bản',questions},{id:'vuong-trieu',title:'Các vương triều Đại Việt',category:'Theo thời kỳ',level:'Trung bình',questions:[10,11,12,14,16].map(i=>({title:`${events[i].title} gắn với thời kỳ nào?`,options:['Nhà Lý','Nhà Trần','Nhà Lê','Nhà Nguyễn'],answer:['Nhà Lý','Nhà Trần','Nhà Lê','Nhà Nguyễn'].indexOf(events[i].period),explanation:events[i].description}))},{id:'dung-sai',title:'Nhận diện sự kiện',category:'Đúng / Sai',level:'Cơ bản',questions:events.slice(0,5).map((e,i)=>({title:`${e.title} diễn ra năm ${e.year+(i%2?1:0)}.`,options:['Đúng','Sai'],answer:i%2,explanation:e.description}))}]
export async function getQuizList(){const t=await token();if(!t)return quizzes;try{const own=await call<Quiz[]>('/api/quizzes',{token:t});return [...own,...quizzes]}catch(e){console.error('[quizzes]',e);return quizzes}}
export async function getQuizById(id:string){return (await getQuizList()).find(q=>q.id===id)}
export async function startQuiz(id:string):Promise<{remaining?:number|null;error?:string}>{if(!id.startsWith('exam:'))return {remaining:null};const t=await token();if(!t)return {error:'Cần đăng nhập để làm bài kiểm tra'};try{const r=await call<{remaining_seconds:number|null}>(`/api/quizzes/${encodeURIComponent(id.slice(5))}/start`,{method:'POST',token:t});return {remaining:r.remaining_seconds}}catch(e){return {error:e instanceof ApiError?e.message:'Không kết nối được máy chủ.'}}}
export async function submitQuiz(id:string,answers:number[],leaves=0):Promise<Result>{const t=await token();if(id.startsWith('exam:')){if(!t)throw Error('Cần đăng nhập để nộp bài kiểm tra');return call<Result>(`/api/quizzes/${encodeURIComponent(id.slice(5))}/submit`,{method:'POST',body:{answers,leaves},token:t})}const q=quizzes.find(x=>x.id===id);if(!q||answers.length!==q.questions.length)throw Error('Bài làm chưa hoàn chỉnh');const result={title:q.title,score:q.questions.filter((x,i)=>answers[i]===x.answer).length,total:answers.length,date:new Date().toISOString()};if(t){await call('/api/results',{method:'POST',body:{title:result.title,score:result.score,total:result.total},token:t});return result}const jar=await cookies();const old=await getLearningResults();jar.set('sv-practice',JSON.stringify([result,...old].slice(0,8)),{httpOnly:true,sameSite:'lax',maxAge:2592000});return result}
export async function getLearningResults():Promise<Result[]>{const t=await token();if(t){try{return await call<Result[]>('/api/results',{token:t})}catch{return []}}try{const raw=JSON.parse((await cookies()).get('sv-practice')?.value||'null');if(Array.isArray(raw))return raw.filter(x=>typeof x?.score==='number'&&typeof x?.total==='number'&&typeof x?.title==='string'&&typeof x?.date==='string').slice(0,8)}catch{}return [{title:'Các vương triều Đại Việt',score:4,total:5,date:'2026-11-18'},{title:'Những dấu mốc lịch sử',score:7,total:10,date:'2026-11-17'}]}
export async function getDocumentStatus(id:string){const t=await token();if(!t)throw Error('Cần đăng nhập');return call<DocJob>('/api/documents/'+encodeURIComponent(id),{token:t})}
export async function adminListUsers():Promise<AdminUser[]>{const t=await token();if(!t)throw Error('Cần đăng nhập');return call<AdminUser[]>('/api/admin/users',{token:t})}
export async function adminCreateTeacher(name:string,email:string,password:string):Promise<{error?:string}>{const t=await token();if(!t)return {error:'Cần đăng nhập'};try{await call('/api/admin/users',{method:'POST',body:{name,email,password,role:'teacher'},token:t});return {}}catch(e){return {error:e instanceof ApiError?e.message:'Không kết nối được máy chủ.'}}}
export async function adminSetRole(id:string|number,role:string):Promise<{error?:string}>{const t=await token();if(!t)return {error:'Cần đăng nhập'};try{await call(`/api/admin/users/${encodeURIComponent(String(id))}/role`,{method:'PATCH',body:{role},token:t});return {}}catch(e){return {error:e instanceof ApiError?e.message:'Không kết nối được máy chủ.'}}}
export async function adminDeleteUser(id:string|number):Promise<{error?:string}>{const t=await token();if(!t)return {error:'Cần đăng nhập'};try{await call(`/api/admin/users/${encodeURIComponent(String(id))}`,{method:'DELETE',token:t});return {}}catch(e){return {error:e instanceof ApiError?e.message:'Không kết nối được máy chủ.'}}}
export async function teacherPublishExam(title:string,questions:Question[],deadline:string|null,duration:number|null,mode:'test'|'practice'='practice'):Promise<{error?:string}>{const t=await token();if(!t)return {error:'Cần đăng nhập'};try{await call('/api/teacher/exams',{method:'POST',body:{title,questions,deadline,duration_minutes:duration,mode},token:t});return {}}catch(e){return {error:e instanceof ApiError?e.message:'Không kết nối được máy chủ.'}}}
export async function teacherListExams():Promise<TeacherExam[]>{const t=await token();if(!t)throw Error('Cần đăng nhập');return call<TeacherExam[]>('/api/teacher/exams',{token:t})}
export async function getAssignments():Promise<{items:Assignment[];error?:string}>{const t=await token();if(!t)return {items:[]};try{return {items:await call<Assignment[]>('/api/assignments',{token:t})}}catch(e){console.error('[assignments]',e);return {items:[],error:e instanceof ApiError?`Lỗi ${e.status}: ${e.message}`:'Không kết nối được máy chủ.'}}}
async function adm<T>(path:string,method='GET',body?:unknown):Promise<{data?:T;error?:string}>{const t=await token();if(!t)return {error:'Cần đăng nhập'};try{return {data:await call<T>('/api/admin'+path,{method,body,token:t})}}catch(e){return {error:e instanceof ApiError?e.message:'Không kết nối được máy chủ.'}}}
export async function adminGetOverview(){return adm<AdminOverview>('/overview')}
export async function adminGetUsers(){return adm<AdminAccount[]>('/users')}
export async function adminCreateUser(b:{name:string;email:string;password:string;role:string}){return adm<{ok:boolean}>('/users','POST',b)}
export async function adminUpdateUser(id:string,b:{name?:string;email?:string;role?:string;is_active?:boolean}){return adm<{ok:boolean}>('/users/'+encodeURIComponent(id),'PATCH',b)}
export async function adminRemoveUser(id:string){return adm<{ok:boolean}>('/users/'+encodeURIComponent(id),'DELETE')}
export async function adminGetExams(){return adm<AdminExam[]>('/exams')}
export async function adminUpdateExam(id:string,b:{title?:string;deadline?:string|null;duration_minutes?:number|null;clear_deadline?:boolean;clear_duration?:boolean}){return adm<{ok:boolean}>('/exams/'+encodeURIComponent(id),'PATCH',b)}
export async function adminRemoveExam(id:string){return adm<{ok:boolean}>('/exams/'+encodeURIComponent(id),'DELETE')}
export async function adminGetExamReport(id:string){return adm<ExamReport>('/exams/'+encodeURIComponent(id)+'/results')}
export async function adminGetStudents(){return adm<AdminStudent[]>('/students')}
export async function adminGetStudent(id:string){return adm<StudentDetail>('/students/'+encodeURIComponent(id))}
export async function adminGetInsights(){return adm<AdminInsights>('/insights')}
export async function adminGetAnalytics(examId:string){return adm<AdminAnalytics>('/analytics'+(examId?'?exam_id='+encodeURIComponent(examId):''))}
async function mng<T>(path:string,method='GET',body?:unknown):Promise<{data?:T;error?:string}>{const t=await token();if(!t)return {error:'Cần đăng nhập'};try{return {data:await call<T>('/api/manage/exams'+path,{method,body,token:t})}}catch(e){return {error:e instanceof ApiError?`Lỗi ${e.status}: ${e.message}`:'Không kết nối được máy chủ.'}}}
export async function manageListExams(){return mng<ManagedExam[]>('')}
export async function manageGetExam(id:string){return mng<ExamDetail>('/'+encodeURIComponent(id))}
export async function manageSaveExam(id:string,b:{title:string;deadline:string|null;duration_minutes:number|null;questions:Question[]}){return mng<{ok:boolean}>('/'+encodeURIComponent(id),'PUT',b)}
export async function manageDeleteExam(id:string){return mng<{ok:boolean}>('/'+encodeURIComponent(id),'DELETE')}
// Kiểm tra phiên đăng nhập còn hợp lệ không (tài khoản có thể vừa bị khóa, bị xóa hoặc đổi vai trò).
// - 'invalid': backend trả 401 -> xóa cookie để người dùng thật sự bị đăng xuất.
// - 'unknown': không kết nối được backend -> KHÔNG đăng xuất (tránh văng mọi người khi server khởi động lại).
export type SessionState={status:'ok'|'none'|'invalid'|'unknown';role?:Profile['role']}
export async function checkSession():Promise<SessionState>{
  const t=await token()
  if(!t)return {status:'none'}
  try{
    const me=await call<Profile>('/api/me',{token:t})
    return {status:'ok',role:me.role}
  }catch(e){
    if(e instanceof ApiError&&e.status===401){
      (await cookies()).delete(SESSION)
      return {status:'invalid'}
    }
    return {status:'unknown'}
  }
}
