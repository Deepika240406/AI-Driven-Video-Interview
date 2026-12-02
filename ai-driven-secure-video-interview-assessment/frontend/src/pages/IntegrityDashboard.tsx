import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../lib/api';
import { Button, Card, Progress } from '../components/ui';

const colors = ['#2563eb', '#dc2626', '#f59e0b', '#7c3aed', '#059669', '#0f172a'];

export default function IntegrityDashboard(){
  const { id } = useParams();
  const [data,setData] = useState<any>();
  async function load(){ const r = await api.get(`/misuse/interviews/${id}/dashboard`); setData(r.data); }
  useEffect(()=>{ load(); const t=setInterval(load,5000); return ()=>clearInterval(t); },[id]);
  if(!data) return <Card>Loading integrity dashboard...</Card>;
  const bti = data.bti;
  const rec = data.recommendation || {};
  const eventRows = data.events || [];
  const distribution = data.misuse_category_distribution?.length ? data.misuse_category_distribution : [{name:'No penalties', value:1}];
  async function download(){ const res = await api.get(`/misuse/interviews/${id}/report/pdf`, { responseType:'blob' }); const url = URL.createObjectURL(res.data); const a=document.createElement('a'); a.href=url; a.download=`interview-${id}-integrity-report.pdf`; a.click(); URL.revokeObjectURL(url); }
  return <div className="space-y-6">
    <div className="flex items-center justify-between"><div><h1 className="text-3xl font-bold">Interview Integrity Dashboard</h1><p className="text-slate-500">Explainable decision support combining performance score, integrity, and event evidence.</p></div><Button onClick={download}>Download PDF</Button></div>
    <div className="grid gap-4 md:grid-cols-4">
      <Card><p className="text-sm text-slate-500">Performance Score</p><b className="text-3xl">{bti.performance_score}</b></Card>
      <Card><p className="text-sm text-slate-500">Total Penalty</p><b className="text-3xl text-red-600">-{bti.total_penalty_score}</b></Card>
      <Card><p className="text-sm text-slate-500">BTI</p><b className="text-3xl">{bti.bti_score}</b><Progress value={bti.bti_score}/></Card>
      <Card><p className="text-sm text-slate-500">Final Score</p><b className="text-3xl">{bti.final_interview_score}</b><p className="text-xs text-slate-500">Performance minus integrity penalties</p></Card>
    </div>

    <Card className="border-blue-200 bg-blue-50">
      <h2 className="text-xl font-bold text-blue-950">Hiring Recommendation: {rec.decision || 'Pending'}</h2>
      <p className="mt-2 text-sm text-blue-900">{rec.reason}</p>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div><h3 className="font-semibold text-green-800">Answer Strengths</h3><ul className="mt-2 list-disc pl-5 text-sm text-slate-700">{(rec.strengths||[]).length ? rec.strengths.map((x:string,i:number)=><li key={i}>{x}</li>) : <li>No strong answer evidence generated yet.</li>}</ul></div>
        <div><h3 className="font-semibold text-red-800">Risks / Review points</h3><ul className="mt-2 list-disc pl-5 text-sm text-slate-700">{(rec.risks||[]).length ? rec.risks.map((x:string,i:number)=><li key={i}>{x}</li>) : <li>No major integrity risks detected.</li>}</ul></div>
      </div>
      <p className="mt-3 text-xs text-slate-500">{rec.score_formula}</p>
      <p className="mt-1 text-xs text-slate-500">{rec.fairness_note}</p>
    </Card>

    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <h2 className="font-semibold mb-4">Misuse Category Distribution</h2>
        <ResponsiveContainer width="100%" height={260}><PieChart><Pie data={distribution} dataKey="value" nameKey="name" outerRadius={90} label>{distribution.map((_:any,i:number)=><Cell key={i} fill={colors[i%colors.length]}/>)}</Pie><Tooltip/></PieChart></ResponsiveContainer>
        <GraphExplanation text={getDistributionExplanation(distribution)} />
      </Card>
      <Card>
        <h2 className="font-semibold mb-4">Penalty Timeline</h2>
        <ResponsiveContainer width="100%" height={260}><BarChart data={eventRows}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="time"/><YAxis/><Tooltip/><Bar dataKey="penalty" fill="#dc2626"/></BarChart></ResponsiveContainer>
        <GraphExplanation text={getPenaltyTimelineExplanation(eventRows)} />
      </Card>
    </div>
    <div className="grid gap-4 lg:grid-cols-3">
      <Chart title="Eye Look-Away Ratio" data={data.charts.eye_contact} domain={[0,1]}/>
      <Chart title="Blink Rate" data={data.charts.blink_rate} domain={[0,35]}/>
      <Chart title="Head Pose Yaw" data={data.charts.head_pose} domain={[-45,45]}/>
      <Chart title="Response Delay" data={data.charts.response_delay}/>
      <Chart title="Background Noise" data={data.charts.background_noise} domain={[20,85]}/>
      <Chart title="Phone Visible Duration" data={data.charts.phone_detection}/>
      <Chart title="Face / Lighting Brightness" data={data.charts.face_visibility} domain={[0,255]}/>
      <Chart title="Browser Security Violations" data={data.charts.browser_security}/>
      <Chart title="Lip-Sync Offset" data={data.charts.lip_sync} domain={[0,0.6]}/>
    </div>
    <Card><h2 className="font-semibold mb-4">Explainable Penalty Events</h2><div className="space-y-3">{eventRows.length===0 && <p className="text-sm text-slate-500">No penalty events recorded yet. Keep the interview running or test phone/tab-switch/fullscreen-exit events.</p>}{eventRows.map((e:any)=><div key={e.id} className="w-full rounded-xl border p-4 text-left hover:bg-slate-50"><div className="flex justify-between"><b>{e.time.toFixed(1)}s · {e.type}</b><span className="font-bold text-red-600">-{e.penalty}</span></div><p className="text-sm text-slate-600">{e.explanation}</p><p className="text-xs text-slate-400">Severity: {e.severity} · Confidence: {(e.confidence*100).toFixed(0)}% · Evidence timestamp: {e.time.toFixed(1)}s {e.screenshot ? `· Screenshot: ${e.screenshot}` : '· Full video replay is not enabled in this demo'}</p></div>)}</div></Card>
  </div>
}

function Chart({title,data,domain}:{title:string;data:any[];domain?:any}){
  const rows=data||[];
  return <Card>
    <h2 className="font-semibold mb-3">{title}</h2>
    {rows.length===0 ? <div className="grid h-[180px] place-items-center rounded-xl border border-dashed text-sm text-slate-400">No data yet</div> : <ResponsiveContainer width="100%" height={180}><LineChart data={rows}><XAxis dataKey="time" tick={{fontSize:10}}/><YAxis domain={domain || ['auto','auto']} tick={{fontSize:10}}/><Tooltip/><Line dataKey="value" stroke="#2563eb" strokeWidth={2} dot={{r:2}}/></LineChart></ResponsiveContainer>}
    <GraphExplanation text={getChartExplanation(title, rows)} />
  </Card>
}

function GraphExplanation({ text }: { text: string }) {
  return <div className="mt-3 rounded-xl bg-slate-50 p-3 text-xs leading-5 text-slate-600 border border-slate-100">{text}</div>;
}

function stats(rows:any[]) {
  const values = rows.map(r=>Number(r.value || 0));
  const max = values.length ? Math.max(...values) : 0;
  const avg = values.length ? values.reduce((a,b)=>a+b,0)/values.length : 0;
  const latest = values.length ? values[values.length-1] : 0;
  const maxRow = rows.length ? rows.reduce((a,b)=>Number(b.value||0)>Number(a.value||0)?b:a, rows[0]) : null;
  return { max, avg, latest, maxTime: maxRow ? Number(maxRow.time || 0) : 0 };
}

function getChartExplanation(title:string, rows:any[]) {
  if (!rows || rows.length === 0) return 'No data has been recorded for this metric yet. It may appear after the candidate starts the interview or when the related behavior is detected.';
  const s = stats(rows);
  const max = s.max.toFixed(2);
  const avg = s.avg.toFixed(2);
  const time = s.maxTime.toFixed(1);

  if (title === 'Eye Look-Away Ratio') {
    if (s.max >= 0.6) return `The candidate looked away for a significant portion of the observation window. Peak look-away ratio was ${max} at ${time}s. This may indicate looking at another screen/person and should be reviewed.`;
    if (s.max > 0.2) return `Minor look-away was detected. Peak ratio was ${max} at ${time}s, but it did not strongly indicate continuous external assistance.`;
    return `Eye gaze was mostly stable. Look-away ratio stayed low with maximum ${max}, so no major gaze violation is visible from this graph.`;
  }

  if (title === 'Blink Rate') {
    if (s.max > 30) return `Blink rate became high, peaking at ${max} blinks/min around ${time}s. This may indicate nervousness, poor lighting, detection noise, or abnormal blinking and should be checked with video evidence.`;
    if (s.avg < 8) return `Blink rate is unusually low on average (${avg}/min). This may indicate poor camera detection or very low eye movement.`;
    return `Blink rate appears mostly within an acceptable range. Average blink rate is about ${avg}/min.`;
  }

  if (title === 'Head Pose Yaw') {
    if (Math.abs(s.max) > 30 || rows.some(r=>Math.abs(Number(r.value||0))>30)) return `Large head turns were detected. Review the timeline around ${time}s to check if the candidate looked toward another person or screen.`;
    return `Head yaw stayed mostly near the center. Maximum recorded yaw magnitude is about ${max} degrees, so no strong side-turn behavior is visible.`;
  }

  if (title === 'Response Delay') {
    if (s.max > 20) return `A long response delay was detected. The maximum delay was ${max}s around ${time}s. This may indicate hesitation, searching for help, or technical issues.`;
    if (s.max > 8) return `Some delayed response behavior was detected. Maximum delay was ${max}s around ${time}s.`;
    return `Response delays were within acceptable range. Maximum delay was ${max}s.`;
  }

  if (title === 'Background Noise') {
    if (s.max > 60) return `High background noise was detected, peaking at ${max} dB around ${time}s. This may affect audio quality and candidate communication evaluation.`;
    if (s.max > 45) return `Moderate background noise was present. Maximum noise was ${max} dB around ${time}s.`;
    return `Background noise was low and mostly acceptable. Average noise was about ${avg} dB.`;
  }

  if (title === 'Phone Visible Duration') {
    if (s.max > 2) return `A phone or phone-like object was visible. Maximum visible duration was ${max}s around ${time}s. This is an integrity concern and should be reviewed with the event evidence.`;
    return `No strong phone visibility duration was detected. Maximum visible duration was ${max}s.`;
  }

  if (title === 'Face / Lighting Brightness') {
    if (s.avg < 58) return `Lighting appears poor. Average brightness is ${avg}, which may reduce face, gaze, and blink detection accuracy.`;
    return `Lighting appears acceptable. Average brightness is ${avg}, which is sufficient for camera-based monitoring.`;
  }

  if (title === 'Browser Security Violations') {
    if (s.max > 0) return `Browser/security violation activity was detected. This may include tab switching, fullscreen exit, restricted shortcut, or external navigation.`;
    return `No browser security violations are visible in this graph.`;
  }

  if (title === 'Lip-Sync Offset') {
    if (s.max > 0.5) return `Severe lip-sync mismatch was detected with maximum offset ${max}s. This may indicate audio/video mismatch or voice inconsistency.`;
    if (s.max > 0.3) return `Moderate lip-sync mismatch was detected with maximum offset ${max}s. Review voice/video evidence if available.`;
    return `Lip-sync offset stayed low. Maximum offset was ${max}s, so no strong mismatch is visible.`;
  }

  return `Recorded ${rows.length} points. Maximum value ${max}, average value ${avg}.`;
}

function getDistributionExplanation(distribution:any[]) {
  if (!distribution || distribution.length === 0 || distribution[0]?.name === 'No penalties') return 'No penalty category has been recorded. This indicates no detected integrity violation so far.';
  const top = distribution.reduce((a,b)=>Number(b.value||0)>Number(a.value||0)?b:a, distribution[0]);
  return `This chart shows which misuse categories contributed most to penalties. The highest category is ${top.name} with ${top.value} penalty point(s). Recruiter should review that category first.`;
}

function getPenaltyTimelineExplanation(events:any[]) {
  if (!events || events.length === 0) return 'No penalty events were recorded in the timeline.';
  const high = events.filter(e=>['HIGH','CRITICAL'].includes(String(e.severity))).length;
  const max = events.reduce((a,b)=>Number(b.penalty||0)>Number(a.penalty||0)?b:a, events[0]);
  return `This timeline shows when penalties occurred. Total events: ${events.length}. High/Critical events: ${high}. Largest penalty was ${max.penalty} at ${Number(max.time||0).toFixed(1)}s for ${max.type}.`;
}
