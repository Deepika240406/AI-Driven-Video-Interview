import { Button } from './ui';

type Props = {
  open: boolean;
  accepted: boolean;
  onAcceptedChange: (value: boolean) => void;
  onClose: () => void;
};

export default function InterviewGuidelinesModal({
  open,
  accepted,
  onAcceptedChange,
  onClose,
}: Props) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[80] grid place-items-center bg-slate-950/80 p-4">
      <div className="max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-3xl bg-white shadow-2xl">
        <div className="sticky top-0 border-b bg-white p-6">
          <h1 className="text-2xl font-bold text-slate-950">
            Online Interview Guidelines & Malpractice Policy
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Please read and accept these instructions before starting the interview. The interview will be monitored for fairness, security, and identity integrity.
          </p>
        </div>

        <div className="space-y-5 p-6 text-sm text-slate-800">
          <section>
            <h2 className="font-bold text-blue-800">1. Environment Requirements</h2>
            <ul className="mt-2 list-disc space-y-1 pl-6">
              <li>Sit alone in a quiet room with proper lighting.</li>
              <li>Your face must be clearly visible throughout the interview.</li>
              <li>Keep your camera and microphone enabled until the interview is completed.</li>
              <li>Use a stable internet connection and keep your device charged.</li>
              <li>Only one display/screen should be used unless explicitly allowed by the recruiter.</li>
            </ul>
          </section>

          <section>
            <h2 className="font-bold text-blue-800">2. Prohibited Items and Assistance</h2>
            <ul className="mt-2 list-disc space-y-1 pl-6">
              <li>Do not use mobile phones, tablets, smart watches, books, notes, or another computer.</li>
              <li>Do not receive help from another person during the interview.</li>
              <li>No other person should appear in the camera frame.</li>
              <li>Do not read answers from paper, another screen, or external prompts.</li>
              <li>Do not use AI assistants such as ChatGPT, Gemini, Claude, Perplexity, Copilot, or similar tools.</li>
            </ul>
          </section>

          <section>
            <h2 className="font-bold text-blue-800">3. Browser and System Restrictions</h2>
            <ul className="mt-2 list-disc space-y-1 pl-6">
              <li>Do not switch tabs, minimize the browser, or open other websites.</li>
              <li>Do not exit fullscreen mode during the interview.</li>
              <li>Do not copy, paste, right-click, take screenshots, or use restricted shortcuts.</li>
              <li>Do not use remote access or screen sharing tools such as AnyDesk, TeamViewer, UltraViewer, OBS, or similar tools.</li>
              <li>If a secure desktop proctor is used, forbidden applications and multiple displays may be detected.</li>
            </ul>
          </section>

          <section>
            <h2 className="font-bold text-blue-800">4. Answering Guidelines</h2>
            <ul className="mt-2 list-disc space-y-1 pl-6">
              <li>Answer naturally using your own knowledge and experience.</li>
              <li>Start answering promptly after each question is asked.</li>
              <li>Very long response delays may be flagged for review.</li>
              <li>For voice answers, speak clearly near the microphone.</li>
              <li>For text answers, type only your own response without external help.</li>
            </ul>
          </section>

          <section>
            <h2 className="font-bold text-red-700">5. Activities That May Be Treated as Malpractice</h2>
            <ul className="mt-2 list-disc space-y-1 pl-6">
              <li>Mobile phone or another device visible during the interview.</li>
              <li>Another person appearing or assisting.</li>
              <li>Tab switching, fullscreen exit, or external navigation.</li>
              <li>Use of AI tools, search engines, notes, or external websites.</li>
              <li>Repeatedly looking away from the screen for a long time.</li>
              <li>Face not visible, poor lighting, or camera being blocked.</li>
              <li>Unusual response delay, suspicious speech inconsistency, or abnormal behavior.</li>
            </ul>
          </section>

          <section className="rounded-2xl border border-amber-300 bg-amber-50 p-4">
            <h2 className="font-bold text-amber-900">Important Notice</h2>
            <p className="mt-2">
              Suspicious activities may be timestamped, assigned penalty points, stored as evidence, and shown to the recruiter. Serious or repeated violations may lead to manual review or rejection.
            </p>
          </section>

          <label className="flex items-start gap-3 rounded-2xl border bg-slate-50 p-4 font-medium text-slate-900">
            <input
              type="checkbox"
              className="mt-1 h-4 w-4"
              checked={accepted}
              onChange={(e) => onAcceptedChange(e.target.checked)}
            />
            <span>
              I have read and understood all interview guidelines. I agree that malpractice or suspicious activity may be recorded and may lead to rejection or manual review.
            </span>
          </label>
        </div>

        <div className="sticky bottom-0 flex flex-wrap justify-end gap-3 border-t bg-white p-5">
          <Button className="bg-slate-600 hover:bg-slate-700" onClick={onClose}>
            Review Later
          </Button>
          <Button disabled={!accepted} onClick={onClose}>
            I Agree, Continue to Interview
          </Button>
        </div>
      </div>
    </div>
  );
}
