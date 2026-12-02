import React from 'react';
export const Button = ({className='', ...props}: React.ButtonHTMLAttributes<HTMLButtonElement>) => <button className={`rounded-xl bg-blue-600 px-4 py-2 text-white font-medium hover:bg-blue-700 disabled:opacity-50 ${className}`} {...props}/>;
export const Card = ({className='', ...props}: React.HTMLAttributes<HTMLDivElement>) => <div className={`glass rounded-2xl p-5 ${className}`} {...props}/>;
export const Input = ({className='', ...props}: React.InputHTMLAttributes<HTMLInputElement>) => <input className={`w-full rounded-xl border border-slate-300 px-3 py-2 outline-none focus:ring-2 focus:ring-blue-500 ${className}`} {...props}/>;
export const Textarea = ({className='', ...props}: React.TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea className={`w-full rounded-xl border border-slate-300 px-3 py-2 outline-none focus:ring-2 focus:ring-blue-500 ${className}`} {...props}/>;
const tones = { blue:'bg-blue-100 text-blue-700', green:'bg-green-100 text-green-700', amber:'bg-amber-100 text-amber-700', red:'bg-red-100 text-red-700', slate:'bg-slate-100 text-slate-700' } as const;
export const Badge = ({children, tone='blue'}:{children:React.ReactNode;tone?:keyof typeof tones}) => <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${tones[tone]}`}>{children}</span>;
export const Progress = ({value}:{value:number}) => <div className="h-2 rounded-full bg-slate-200"><div className="h-2 rounded-full bg-blue-600" style={{width:`${Math.min(100, Math.max(0,value))}%`}} /></div>;
