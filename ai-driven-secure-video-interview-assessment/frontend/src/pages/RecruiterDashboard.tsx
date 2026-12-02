import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, RadarChart, PolarGrid, PolarAngleAxis, Radar } from 'recharts';
import { api } from '../lib/api';
import { Button, Card, Input, Progress } from '../components/ui';

export default function RecruiterDashboard() {
  const [interviews, setInterviews] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [candidates, setCandidates] = useState<any[]>([]);
  const [dash, setDash] = useState<any>();
  const [selectedInterviewId, setSelectedInterviewId] = useState<number | null>(null);
  const [message, setMessage] = useState('');
  const [schedule, setSchedule] = useState({
    job_id: '',
    candidate_id: '',
    scheduled_at: '',
    duration_minutes: 30,
    max_questions: 15,
  });

  async function loadAll() {
    const [interviewRes, jobRes, candidateRes] = await Promise.all([
      api.get('/interviews/'),
      api.get('/jobs/'),
      api.get('/resumes/candidates'),
    ]);
    setInterviews(interviewRes.data);
    setJobs(jobRes.data);
    setCandidates(candidateRes.data);

    const first = interviewRes.data[0];
    if (first) {
      setSelectedInterviewId(first.id);
      const dashboard = await api.get(`/dashboards/recruiter/interviews/${first.id}`);
      setDash(dashboard.data);
    }
  }

  useEffect(() => {
    loadAll().catch(() => setMessage('Unable to load recruiter data. Please login as recruiter.'));
  }, []);

  async function openDashboard(interviewId: number) {
    setSelectedInterviewId(interviewId);
    const dashboard = await api.get(`/dashboards/recruiter/interviews/${interviewId}`);
    setDash(dashboard.data);
  }

  async function scheduleInterview(e: React.FormEvent) {
    e.preventDefault();
    setMessage('');
    if (!schedule.job_id || !schedule.candidate_id || !schedule.scheduled_at) {
      setMessage('Please select job, candidate and date/time.');
      return;
    }

    const scheduledAt = new Date(schedule.scheduled_at).toISOString();
    const payload = {
      job_id: Number(schedule.job_id),
      candidate_id: Number(schedule.candidate_id),
      scheduled_at: scheduledAt,
      duration_minutes: Number(schedule.duration_minutes),
      max_questions: Number(schedule.max_questions),
    };

    try {
      const { data: interview } = await api.post('/interviews/', payload);

      // Auto-compute job match immediately so recruiter dashboard does not show empty match.
      try {
        await api.post(`/jobs/${payload.job_id}/match/${payload.candidate_id}`);
      } catch {
        // Candidate may not have uploaded resume yet. Dashboard will show a helpful zero/empty state.
      }

      setMessage(`Interview #${interview.id} scheduled successfully.`);
      await loadAll();
      await openDashboard(interview.id);
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setMessage(typeof detail === 'string' ? detail : 'Failed to schedule interview.');
    }
  }

  const trend = dash?.charts?.performance_trend || [];
  const radar = dash?.charts?.modality_radar || [];

  return (
    <div className="space-y-6">
      <div className="flex justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">Recruiter Dashboard</h1>
          <p className="text-slate-500">Create jobs, schedule interviews, view job match and reports.</p>
        </div>
        <Link to="/recruiter/jobs/new"><Button>Create Job</Button></Link>
      </div>

      {message && <Card className="border-blue-200 bg-blue-50 text-blue-800">{message}</Card>}

      <div className="grid gap-4 md:grid-cols-4">
        <Card><p className="text-sm text-slate-500">Jobs</p><b className="text-3xl">{jobs.length}</b></Card>
        <Card><p className="text-sm text-slate-500">Candidates</p><b className="text-3xl">{candidates.length}</b></Card>
        <Card><p className="text-sm text-slate-500">Interviews</p><b className="text-3xl">{interviews.length}</b></Card>
        <Card><p className="text-sm text-slate-500">Selected Job Match</p><b className="text-3xl">{dash?.job_match?.overall_match ?? 0}%</b><Progress value={dash?.job_match?.overall_match ?? 0}/></Card>
      </div>

      <Card>
        <h2 className="mb-4 text-xl font-semibold">Schedule Interview</h2>
        <p className="mb-4 text-sm text-slate-500">Now you can schedule interviews fully from the frontend. No Swagger needed.</p>
        <form onSubmit={scheduleInterview} className="grid gap-4 md:grid-cols-2 lg:grid-cols-5">
          <select className="rounded-xl border border-slate-300 px-3 py-2" value={schedule.job_id} onChange={(e)=>setSchedule({...schedule, job_id:e.target.value})}>
            <option value="">Select Job</option>
            {jobs.map((job:any)=><option key={job.id} value={job.id}>#{job.id} - {job.title}</option>)}
          </select>
          <select className="rounded-xl border border-slate-300 px-3 py-2" value={schedule.candidate_id} onChange={(e)=>setSchedule({...schedule, candidate_id:e.target.value})}>
            <option value="">Select Candidate</option>
            {candidates.map((c:any)=><option key={c.id} value={c.id}>#{c.id} - {c.full_name} {c.has_resume ? '✓ Resume' : '⚠ No resume'}</option>)}
          </select>
          <Input type="datetime-local" value={schedule.scheduled_at} onChange={(e)=>setSchedule({...schedule, scheduled_at:e.target.value})}/>
          <Input type="number" min={5} max={180} value={schedule.duration_minutes} onChange={(e)=>setSchedule({...schedule, duration_minutes:Number(e.target.value)})}/>
          <Button>Schedule</Button>
        </form>
      </Card>

      <Card>
        <h2 className="mb-4 text-xl font-semibold">Scheduled Interviews</h2>
        <div className="space-y-2">
          {interviews.length === 0 && <p className="text-sm text-slate-500">No interviews scheduled yet.</p>}
          {interviews.map((i:any)=>(
            <div key={i.id} className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3 ${selectedInterviewId === i.id ? 'border-blue-500 bg-blue-50' : ''}`}>
              <span>Interview #{i.id} · Job #{i.job_id} · Candidate #{i.candidate_id} · {i.status}</span>
              <div className="flex gap-2">
                <Button onClick={()=>openDashboard(i.id)}>View Analysis</Button>
                <Link to={`/recruiter/interviews/${i.id}/integrity`}><Button>Integrity</Button></Link>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid gap-4 md:grid-cols-4">
        <Card><p className="text-sm text-slate-500">Current Score</p><b className="text-3xl">{dash?.interview?.current_score ?? 0}</b></Card>
        <Card><p className="text-sm text-slate-500">Classification</p><b className="text-2xl">{dash?.interview?.classification ?? 'Pending'}</b></Card>
        <Card><p className="text-sm text-slate-500">Skill Match</p><b className="text-3xl">{dash?.job_match?.skill_match ?? 0}%</b></Card>
        <Card><p className="text-sm text-slate-500">Experience Match</p><b className="text-3xl">{dash?.job_match?.experience_match ?? 0}%</b></Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <h2 className="font-semibold mb-4">Question-wise Performance</h2>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={trend}><XAxis dataKey="q"/><YAxis domain={[0,100]}/><Tooltip/><Line type="monotone" dataKey="value" stroke="#2563eb" strokeWidth={3}/></LineChart>
          </ResponsiveContainer>
        </Card>
        <Card>
          <h2 className="font-semibold mb-4">Multimodal Radar</h2>
          <ResponsiveContainer width="100%" height={260}>
            <RadarChart data={radar}><PolarGrid/><PolarAngleAxis dataKey="metric"/><Radar dataKey="value" fill="#2563eb" fillOpacity={0.35}/><Tooltip/></RadarChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <Card>
        <h2 className="font-semibold mb-4">Question Analysis</h2>
        <div className="space-y-3">
          {(dash?.question_analysis || []).length === 0 && <p className="text-sm text-slate-500">Question analysis appears after the candidate starts answering.</p>}
          {(dash?.question_analysis || []).map((q:any)=>(
            <div key={q.question_id} className="rounded-xl border p-4">
              <p className="font-medium">Q{q.sequence_number}: {q.question}</p>
              <p className="text-sm text-slate-500">{q.difficulty} | Overall: {q.scores?.overall ?? 'Pending'} | Text: {q.scores?.text} Audio: {q.scores?.audio} Video: {q.scores?.video}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
