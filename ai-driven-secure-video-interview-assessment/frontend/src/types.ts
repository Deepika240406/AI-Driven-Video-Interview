export type Role = 'RECRUITER' | 'CANDIDATE' | 'ADMIN';
export interface Interview { id:number; job_id:number; recruiter_id:number; candidate_id:number; scheduled_at:string; duration_minutes:number; max_questions:number; secure_token:string; status:string; current_score:number; final_score?:number; classification?:string; }
export interface Question { id:number; sequence_number:number; question_text:string; difficulty:string; tts_audio_url?:string; avatar_asset_url?:string; }
