import { useCallback, useEffect, useRef, useState, type DragEvent, type ReactNode } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Brain,
  CalendarClock,
  CheckCircle2,
  Eye,
  Flame,
  FlaskConical,
  Glasses,
  Keyboard,
  LayoutDashboard,
  Mic,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Upload,
  Volume2,
  VolumeX,
} from "lucide-react";

import { parseLocalDate } from "../lib/format";
import { href } from "../lib/router";
import {
  getOverview,
  talk,
  uploadCourse,
  type Card,
  type Concept,
  type Overview,
  type TalkReply,
  type TraceTurn,
} from "../lib/platform";

type Message = {
  id: number;
  who: "student" | "tutor";
  text: string;
  card?: Card;
  decision?: string;
  blocked?: { reason: string; text: string } | null;
  agent?: string;
};

const STARTERS = [
  "Hello!",
  "I have an algebra exam on December 20",
  "How am I doing?",
  "Help me with 3(x − 1) + 2 = 3 + 5x",
  "Why don't you give me the answer?",
];
const STARTERS_FR = [
  "Bonjour !",
  "J'ai un examen d'algèbre le 20 décembre",
  "Où j'en suis ?",
  "Aide-moi sur 3(x − 1) + 2 = 3 + 5x",
  "Pourquoi tu ne me donnes pas la réponse ?",
];

/** The browser's speech language follows the tutor's (the parent settings): "fr-FR" or "en-US". */
function speechLang(language?: string): string {
  return language === "fr" ? "fr-FR" : "en-US";
}

/* ---------- speech (browser) ---------- */

type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  abort?: () => void;
  onresult: ((e: any) => void) | null;
  onend: (() => void) | null;
  onerror: ((e: any) => void) | null;
};

function makeRecognition(lang: string): Recognition | null {
  const w = window as any;
  const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
  if (!Ctor) return null;
  const r: Recognition = new Ctor();
  r.lang = lang;
  r.interimResults = true;
  r.continuous = false;
  return r;
}

function speak(text: string, lang: string) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text.replace(/[«»“”]/g, ""));
  u.lang = lang;
  u.rate = 1.03;
  const voice = window.speechSynthesis.getVoices().find((v) => v.lang.startsWith(lang.slice(0, 2)));
  if (voice) u.voice = voice;
  window.speechSynthesis.speak(u);
}

/* ---------- small pieces ---------- */

const STATUS = {
  mastered: { label: "Mastered", dot: "bg-navy-600", chip: "bg-navy-600 text-white", icon: CheckCircle2 },
  progress: { label: "In progress", dot: "bg-navy-200", chip: "bg-primary-100 text-navy-800 ring-1 ring-navy-200", icon: TrendingUp },
  gap: { label: "Gap", dot: "bg-warning-600", chip: "bg-warning-50 text-warning-800 ring-1 ring-warning-200", icon: AlertTriangle },
  seen: { label: "Seen", dot: "bg-navy-200", chip: "bg-subtle text-ink-muted ring-1 ring-line", icon: Eye },
} as const;

function Orb({ listening, busy, size = 72, onClick }: { listening: boolean; busy: boolean; size?: number; onClick?: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={listening ? "Listening… tap to stop" : "Talk to the tutor"}
      className="group relative isolate flex items-center justify-center rounded-full focus:outline-none focus-visible:ring-4 focus-visible:ring-navy-200"
      style={{ width: size, height: size }}
    >
      {listening ? (
        <>
          <span className="absolute inset-0 -z-10 animate-ping rounded-full bg-navy-200/70" />
          <span className="absolute -inset-3 -z-20 animate-pulse rounded-full bg-navy-200/40" />
        </>
      ) : null}
      <span
        className={
          "absolute inset-0 -z-10 rounded-full bg-[conic-gradient(from_180deg,#0E6BA8,#0A2472,#001C55,#0E6BA8)] shadow-glow transition-transform duration-300 " +
          (busy ? "animate-spin [animation-duration:2.4s]" : "group-hover:scale-105")
        }
      />
      <span className="absolute inset-[3px] -z-10 rounded-full bg-gradient-to-br from-navy-600 via-navy-800 to-navy-950" />
      <Mic className="h-[38%] w-[38%] text-white" aria-hidden="true" />
    </button>
  );
}

function Panel({ title, icon: Icon, children, right }: { title: string; icon: any; children: ReactNode; right?: ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-white p-4 shadow-card">
      <header className="mb-3 flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-[13px] font-semibold uppercase tracking-wide text-ink-muted">
          <Icon className="h-4 w-4 text-navy-600" aria-hidden="true" />
          {title}
        </h3>
        {right}
      </header>
      {children}
    </section>
  );
}

function LevelRing({ xp, level, next }: { xp: number; level: number; next: number }) {
  const prev = (level - 1) * 50;
  const pct = Math.max(0, Math.min(1, (xp - prev) / Math.max(1, next - prev)));
  const r = 30;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative h-[76px] w-[76px] shrink-0">
      <svg viewBox="0 0 76 76" className="h-full w-full -rotate-90">
        <circle cx="38" cy="38" r={r} fill="none" stroke="rgba(166,225,250,0.18)" strokeWidth="8" />
        <circle
          cx="38"
          cy="38"
          r={r}
          fill="none"
          stroke="url(#lv)"
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - pct)}
          className="transition-[stroke-dashoffset] duration-700"
        />
        <defs>
          <linearGradient id="lv" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#A6E1FA" />
            <stop offset="100%" stopColor="#0E6BA8" />
          </linearGradient>
        </defs>
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-[10px] font-semibold uppercase tracking-wider text-navy-200">Level</span>
        <span className="text-xl font-extrabold leading-none text-white">{level}</span>
      </div>
    </div>
  );
}

function ConceptChips({ concepts, limit = 12 }: { concepts: Concept[]; limit?: number }) {
  if (!concepts.length) {
    return <p className="text-sm text-ink-faint">Nothing measured yet. Talk to me or put on your glasses.</p>;
  }
  return (
    <ul className="flex flex-wrap gap-1.5">
      {concepts.slice(0, limit).map((c) => {
        const s = STATUS[c.status];
        return (
          <li key={c.concept} title={c.last_detail} className={"inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[12px] font-semibold " + s.chip}>
            <s.icon className="h-3.5 w-3.5" aria-hidden="true" />
            {c.label ?? c.concept}
            {c.status === "progress" && c.streak ? <span className="opacity-70">· {c.streak}/3</span> : null}
          </li>
        );
      })}
    </ul>
  );
}

function TraceList({ turns, limit = 4 }: { turns: TraceTurn[]; limit?: number }) {
  if (!turns.length) return <p className="text-sm text-ink-faint">No decisions yet.</p>;
  return (
    <ol className="space-y-2">
      {turns.slice(0, limit).map((t, i) => {
        const blocked = t.steps.some((s) => s.tool === "guard");
        return (
          <li key={i} className="rounded-xl bg-subtle px-3 py-2">
            <div className="flex items-center justify-between gap-2 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">
              <span>{t.route}</span>
              <span className="tabular-nums">{t.total_ms} ms</span>
            </div>
            <p className="mt-0.5 text-[13px] font-medium text-ink">{t.decision || "—"}</p>
            {t.steps.length ? (
              <div className="mt-1.5 flex flex-wrap gap-1">
                {t.steps.map((s, j) => (
                  <span
                    key={j}
                    title={s.summary}
                    className={
                      "rounded-md px-1.5 py-0.5 text-[10.5px] font-semibold " +
                      (s.tool === "guard" ? "bg-danger-50 text-danger-700" : s.ok ? "bg-white text-navy-800 ring-1 ring-line" : "bg-warning-50 text-warning-800")
                    }
                  >
                    {s.tool}
                  </span>
                ))}
              </div>
            ) : null}
            {blocked ? (
              <span className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-bold text-danger-700">
                <ShieldAlert className="h-3.5 w-3.5" /> Blocked by the Harness
              </span>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}

/* ---------- cards drawn under a reply ---------- */

function CardView({ card, onSay, onFile }: { card: Card; onSay: (t: string) => void; onFile: (f: File) => void }) {
  if (!card) return null;
  const d = card.data;
  const box = "mt-3 rounded-2xl border border-line bg-white p-4 shadow-card";
  switch (card.type) {
    case "progress": {
      const o = d as Overview;
      return (
        <div className={box}>
          <div className="grid grid-cols-4 gap-2 text-center">
            {(["mastered", "progress", "gap", "seen"] as const).map((k) => (
              <div key={k} className="rounded-xl bg-subtle px-2 py-3">
                <div className="text-2xl font-extrabold text-navy-950">{(k === "gap" ? o.stats.gaps : o.stats[k]) ?? 0}</div>
                <div className="mt-0.5 flex items-center justify-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">
                  <span className={"h-2 w-2 rounded-full " + STATUS[k].dot} />
                  {STATUS[k].label}
                </div>
              </div>
            ))}
          </div>
          <div className="mt-3">
            <ConceptChips concepts={o.concepts} />
          </div>
          <p className="mt-3 text-[12px] text-ink-faint">“Seen” is not “mastered”: it takes 3 solved alone in a row, or a right first official try.</p>
        </div>
      );
    }
    case "plan": {
      const gaps: Concept[] = d.gaps || [];
      const exams = d.exams || [];
      const sessions = d.plan?.sessions || [];
      return (
        <div className={box}>
          {exams[0] ? (
            <div className="mb-3 flex items-center gap-3 rounded-xl bg-gradient-to-r from-navy-900 to-navy-800 px-4 py-3 text-white">
              <CalendarClock className="h-5 w-5 text-navy-200" />
              <div className="flex-1">
                <div className="text-sm font-bold">{exams[0].title}</div>
                <div className="text-[12px] text-navy-200">{parseLocalDate(exams[0].date).toLocaleDateString("en-US", { weekday: "long", day: "numeric", month: "long" })}</div>
              </div>
              <div className="text-right">
                <div className="text-2xl font-extrabold leading-none">D-{exams[0].days}</div>
              </div>
            </div>
          ) : null}
          <p className="text-[12px] font-semibold uppercase tracking-wide text-ink-faint">Priorities (gaps first)</p>
          <ol className="mt-2 space-y-1.5">
            {gaps.length ? (
              gaps.map((g, i) => (
                <li key={g.concept} className="flex items-center gap-2 text-sm">
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-warning-50 text-[12px] font-bold text-warning-800">{i + 1}</span>
                  <span className="font-semibold text-ink">{g.label ?? g.concept}</span>
                  <span className="truncate text-[12px] text-ink-faint">{g.last_detail}</span>
                </li>
              ))
            ) : (
              <li className="text-sm text-ink-faint">No gaps measured.</li>
            )}
          </ol>
          {sessions.length ? (
            <div className="mt-3 grid gap-1.5 sm:grid-cols-2">
              {sessions.slice(0, 6).map((s: any, i: number) => (
                <div key={i} className="rounded-lg bg-subtle px-3 py-2 text-[12.5px]">
                  <span className="font-semibold text-navy-800">{s.date ? parseLocalDate(s.date).toLocaleDateString("en-US", { day: "numeric", month: "short" }) : `Session ${i + 1}`}</span>
                  {" · "}
                  {s.topic} <span className="text-ink-faint">({s.hours} h)</span>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      );
    }
    case "quiz": {
      const q = d.questions[d.index];
      if (!q) return null;
      return (
        <div className={box}>
          <div className="flex items-center justify-between text-[12px] font-semibold uppercase tracking-wide text-ink-faint">
            <span>QCM {d.concept ? `· ${d.concept}` : ""}</span>
            <span>
              {d.index + 1} / {d.questions.length}
            </span>
          </div>
          <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-subtle">
            <div className="h-full rounded-full bg-navy-600 transition-all" style={{ width: `${(d.index / d.questions.length) * 100}%` }} />
          </div>
          <p className="mt-3 text-[15px] font-semibold text-ink">{q.question}</p>
          <div className="mt-3 grid gap-2">
            {q.options.map((o: string, i: number) => (
              <button
                key={i}
                type="button"
                onClick={() => onSay("ABCD"[i])}
                className="flex items-center gap-3 rounded-xl border border-line bg-white px-3 py-2.5 text-left text-sm font-medium text-ink transition hover:border-navy-600 hover:bg-subtle"
              >
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-navy-900 text-[13px] font-bold text-white">{"ABCD"[i]}</span>
                {o}
              </button>
            ))}
          </div>
          <p className="mt-2 text-[12px] text-ink-faint">Say “A”, “B”, “C” or “D”.</p>
        </div>
      );
    }
    case "quiz_result":
      return (
        <div className={box}>
          <div className="flex items-center gap-4">
            <div className="text-4xl font-extrabold text-navy-950">
              {d.score}
              <span className="text-xl text-ink-faint">/{d.total}</span>
            </div>
            <div className="text-sm">
              <div className="font-semibold text-ink">
                {d.attempt_kind === "official" ? "Official" : d.attempt_kind === "practice" ? "Practice" : "Demo"} attempt
              </div>
              <div className="text-ink-faint">{d.attempt_kind === "official" ? `+${d.xp} XP · counts toward mastery` : "doesn't count toward mastery"}</div>
            </div>
          </div>
          <ul className="mt-3 space-y-1.5">
            {d.results.map((r: any, i: number) => (
              <li key={i} className="flex items-start gap-2 text-[13px]">
                {r.is_correct ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-navy-600" /> : <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning-600" />}
                <span className="text-ink">{r.question}</span>
              </li>
            ))}
          </ul>
        </div>
      );
    case "upload":
      return (
        <label className="mt-3 flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-navy-200 bg-subtle px-4 py-6 text-center transition hover:border-navy-600">
          <Upload className="h-7 w-7 text-navy-600" />
          <span className="text-sm font-semibold text-ink">Upload your course{d.module ? ` · ${d.module.title}` : ""}</span>
          <span className="text-[12px] text-ink-faint">PDF, a photo of a page, or text</span>
          <input type="file" accept=".pdf,.txt,.md,image/*" className="sr-only" onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])} />
        </label>
      );
    case "course":
      return (
        <div className={box}>
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <BookOpen className="h-4 w-4 text-navy-600" /> {d.title} <span className="text-ink-faint">· {d.module}</span>
          </div>
          {d.method?.length ? (
            <>
              <p className="mt-3 text-[12px] font-semibold uppercase tracking-wide text-ink-faint">Teacher's method (followed by the glasses)</p>
              <ul className="mt-1.5 list-disc space-y-1 pl-5 text-[13px] text-ink">
                {d.method.slice(0, 5).map((m: string, i: number) => (
                  <li key={i}>{m}</li>
                ))}
              </ul>
            </>
          ) : null}
        </div>
      );
    case "trace":
      return (
        <div className={box}>
          <TraceList turns={d} limit={6} />
        </div>
      );
    case "research":
      return (
        <div className={box}>
          <ul className="divide-y divide-line">
            {d.research.map((r: any) => (
              <li key={r.principle} className="py-2.5">
                <div className="flex flex-wrap items-baseline gap-x-2">
                  <span className="text-sm font-bold text-navy-900">{r.principle}</span>
                  <span className="text-[13px] text-ink">{r.rule}</span>
                </div>
                <p className="mt-0.5 text-[12px] italic text-ink-faint">{r.ref}</p>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-[12px] font-semibold uppercase tracking-wide text-ink-faint">Connectors</p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {d.connectors.map((c: any) => (
              <span key={c.name} title={c.role} className="rounded-full bg-subtle px-2.5 py-1 text-[12px] font-semibold text-navy-800 ring-1 ring-line">
                {c.name}
              </span>
            ))}
          </div>
        </div>
      );
    case "settings":
      return (
        <div className={box + " grid grid-cols-3 gap-2 text-center"}>
          <div className="rounded-xl bg-subtle py-3">
            <div className="text-2xl font-extrabold text-navy-950">{d.max_hints}</div>
            <div className="text-[11px] font-semibold uppercase text-ink-faint">hints</div>
          </div>
          <div className="rounded-xl bg-subtle py-3">
            <div className="text-lg font-extrabold text-navy-950">{d.allow_solution ? "Yes" : "No"}</div>
            <div className="text-[11px] font-semibold uppercase text-ink-faint">solution</div>
          </div>
          <div className="rounded-xl bg-subtle py-3">
            <div className="text-lg font-extrabold uppercase text-navy-950">{d.language}</div>
            <div className="text-[11px] font-semibold uppercase text-ink-faint">language</div>
          </div>
        </div>
      );
    case "summary":
      return (
        <div className={box}>
          {(d as any[]).slice(0, 1).map((s) => (
            <div key={s.session_id} className="space-y-2 text-[13px]">
              <Row label="Worked on" items={s.concepts_worked} />
              <Row label="Solved alone" items={s.solved_alone} tone="good" />
              <Row label="Gaps" items={s.lacunae} tone="gap" />
              {s.errors?.length ? (
                <ul className="space-y-1">
                  {s.errors.map((e: any, i: number) => (
                    <li key={i} className="flex gap-2">
                      <span className="rounded-md bg-subtle px-1.5 text-[11px] font-bold uppercase text-navy-800">{ERR[e.type] || e.type}</span>
                      <span className="text-ink-muted">{e.mistake}</span>
                    </li>
                  ))}
                </ul>
              ) : null}
              <p className="flex items-center gap-1.5 font-semibold text-navy-800">
                <ArrowRight className="h-4 w-4" /> {s.next_step}
              </p>
            </div>
          ))}
        </div>
      );
    case "glasses":
      return (
        <div className={box + " flex items-center gap-4"}>
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-navy-600 to-navy-950 text-white">
            <Glasses className="h-6 w-6" />
          </div>
          <div className="flex-1 text-sm">
            <div className="font-semibold text-ink">Glasses session</div>
            <div className="text-ink-faint">The live view starts on its own when you write.</div>
          </div>
          <a href={d.live_test} target="_blank" rel="noreferrer" className="rounded-lg bg-navy-900 px-3 py-2 text-[12px] font-semibold text-white hover:bg-navy-800">
            Live view
          </a>
        </div>
      );
    case "exercise":
      return (
        <div className={box}>
          <p className="text-[12px] font-semibold uppercase tracking-wide text-ink-faint">Exercise {d.concept ? `· ${d.concept}` : ""}</p>
          <p className="mt-1 text-lg font-bold text-navy-950">{d.exercise}</p>
        </div>
      );
    case "blocked":
      return (
        <div className="mt-3 flex items-center gap-2 rounded-xl bg-danger-50 px-3 py-2 text-[13px] font-semibold text-danger-700 ring-1 ring-danger-200">
          <ShieldAlert className="h-4 w-4" /> Blocked by the Harness · {d.text}
        </div>
      );
    default:
      return null;
  }
}

const ERR: Record<string, string> = { inattention: "careless", method: "method", habit: "habit" };

function Row({ label, items, tone }: { label: string; items: string[]; tone?: "good" | "gap" }) {
  if (!items?.length) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="w-24 shrink-0 text-[11px] font-semibold uppercase tracking-wide text-ink-faint">{label}</span>
      {items.map((x) => (
        <span key={x} className={"rounded-full px-2 py-0.5 text-[12px] font-semibold " + (tone === "good" ? STATUS.mastered.chip : tone === "gap" ? STATUS.gap.chip : STATUS.seen.chip)}>
          {x}
        </span>
      ))}
    </div>
  );
}

/* ---------- the page ---------- */

export default function Tutor() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [suggestions, setSuggestions] = useState<string[]>(STARTERS);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [busy, setBusy] = useState(false);
  const [voiceOn, setVoiceOn] = useState(true);
  const [typing, setTyping] = useState(false);
  const [draft, setDraft] = useState("");
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<Recognition | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const idRef = useRef(1);

  useEffect(() => {
    getOverview()
      .then((o) => {
        setOverview(o);
        if (o.language === "fr") setSuggestions((cur) => (cur === STARTERS ? STARTERS_FR : cur));
      })
      .catch(() => setError("The StudyLens server isn't answering."));
  }, []);

  // Leaving the page stops the microphone and the tutor's voice, and drops a
  // half-heard question so it is never sent after the page is gone.
  useEffect(
    () => () => {
      const rec = recRef.current;
      if (rec) {
        rec.onresult = null;
        rec.onend = null;
        rec.onerror = null;
        (rec.abort ?? rec.stop).call(rec);
      }
      window.speechSynthesis?.cancel();
    },
    [],
  );

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  const receive = useCallback(
    (r: TalkReply) => {
      setMessages((m) => [...m, { id: idRef.current++, who: "tutor", text: r.reply, card: r.card, decision: r.decision, blocked: r.blocked, agent: r.agent }]);
      setSuggestions(r.suggestions?.length ? r.suggestions : r.overview?.language === "fr" ? STARTERS_FR : STARTERS);
      if (r.overview) setOverview(r.overview);
      if (voiceOn) speak(r.reply, speechLang(r.overview?.language));
    },
    [voiceOn],
  );

  const say = useCallback(
    async (text: string) => {
      const t = text.trim();
      if (!t || busy) return;
      setError(null);
      setMessages((m) => [...m, { id: idRef.current++, who: "student", text: t }]);
      setBusy(true);
      try {
        receive(await talk(t));
      } catch (e) {
        setError(e instanceof Error ? e.message : "Error");
      } finally {
        setBusy(false);
      }
    },
    [busy, receive],
  );

  const sendFile = useCallback(
    async (file: File) => {
      if (busy) return;
      setError(null);
      setMessages((m) => [...m, { id: idRef.current++, who: "student", text: `📄 ${file.name}` }]);
      setBusy(true);
      try {
        receive(await uploadCourse(file, overview?.module?.id));
      } catch (e) {
        setError(e instanceof Error ? e.message : "Error");
      } finally {
        setBusy(false);
      }
    },
    [busy, overview, receive],
  );

  const toggleMic = useCallback(() => {
    if (listening) {
      recRef.current?.stop();
      return;
    }
    const rec = makeRecognition(speechLang(overview?.language));
    if (!rec) {
      setTyping(true);
      setError("Speech recognition isn't available in this browser (use Chrome or Edge).");
      return;
    }
    window.speechSynthesis?.cancel();
    recRef.current = rec;
    let finalText = "";
    rec.onresult = (e: any) => {
      let text = "";
      for (let i = 0; i < e.results.length; i++) {
        text += e.results[i][0].transcript;
        if (e.results[i].isFinal) finalText = text;
      }
      setInterim(text);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => {
      setListening(false);
      setInterim("");
      if (finalText) void say(finalText);
    };
    setListening(true);
    rec.start();
  }, [listening, say, overview?.language]);

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files?.[0];
    if (f) void sendFile(f);
  };

  const st = overview?.stats;
  const exam = overview?.exams?.[0];
  const empty = messages.length === 0;

  return (
    <div
      className="relative min-h-screen bg-white text-ink"
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(e) => {
        if (e.currentTarget === e.target) setDragging(false);
      }}
      onDrop={onDrop}
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 h-[420px] bg-[radial-gradient(60%_100%_at_30%_0%,rgba(166,225,250,0.45),transparent_70%)]" />

      {/* header */}
      <header className="relative z-10 mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-3 px-5 py-4">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-navy-600 to-navy-950 text-white shadow-glow">
            <Glasses className="h-5 w-5" />
          </span>
          <div>
            <div className="text-lg font-extrabold tracking-tight text-navy-950">StudyLens</div>
            <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-navy-600">AI tutor · Maths</div>
          </div>
        </div>
        <nav className="flex flex-wrap items-center gap-2">
          <span className="hidden items-center gap-1.5 rounded-full bg-subtle px-3 py-1.5 text-[12px] font-semibold text-navy-800 ring-1 ring-line sm:inline-flex">
            <ShieldCheck className="h-4 w-4 text-navy-600" /> Harness on
          </span>
          <button
            type="button"
            onClick={() => {
              if (voiceOn) window.speechSynthesis?.cancel();
              setVoiceOn(!voiceOn);
            }}
            aria-label={voiceOn ? "Mute the tutor's voice" : "Turn on the tutor's voice"}
            className="flex h-9 w-9 items-center justify-center rounded-full text-navy-800 ring-1 ring-line hover:bg-subtle"
          >
            {voiceOn ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
          </button>
          <a href={href({ name: "glasses" })} className="inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-[12.5px] font-semibold text-navy-800 ring-1 ring-line hover:bg-subtle">
            <Glasses className="h-4 w-4" /> Live glasses
          </a>
          <a href={href({ name: "dashboard" })} className="inline-flex items-center gap-1.5 rounded-full bg-navy-950 px-3.5 py-2 text-[12.5px] font-semibold text-white hover:bg-navy-900">
            <LayoutDashboard className="h-4 w-4" /> Study space
          </a>
        </nav>
      </header>

      <main className="relative z-10 mx-auto grid max-w-[1400px] gap-6 px-5 pb-6 lg:grid-cols-[minmax(0,1fr)_380px]">
        {/* conversation */}
        <section className="flex min-h-[calc(100vh-110px)] flex-col">
          {empty ? (
            <div className="flex flex-1 flex-col items-center justify-center py-10 text-center">
              <Orb listening={listening} busy={busy} size={148} onClick={toggleMic} />
              <h1 className="mt-8 max-w-xl text-[34px] font-extrabold leading-tight tracking-tight text-navy-950 sm:text-[42px]">
                Talk to me.
                <span className="block bg-gradient-to-r from-navy-600 to-navy-800 bg-clip-text text-transparent">I'll handle the rest.</span>
              </h1>
              <p className="mt-4 max-w-lg text-[15px] leading-relaxed text-ink-muted">
                Your courses, your exams, your gaps: everything happens by talking. Your progress is measured on its own, from what you actually get right.
              </p>
              {interim ? <p className="mt-6 text-lg font-semibold text-navy-800">“{interim}”</p> : null}
            </div>
          ) : (
            <div className="flex-1 space-y-5 overflow-y-auto pb-4 pt-2">
              {messages.map((m) =>
                m.who === "student" ? (
                  <div key={m.id} className="flex justify-end">
                    <div className="max-w-[80%] rounded-2xl rounded-br-md bg-navy-900 px-4 py-2.5 text-[15px] font-medium text-white shadow-card">{m.text}</div>
                  </div>
                ) : (
                  <div key={m.id} className="flex gap-3">
                    <span className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-navy-600 to-navy-950 text-white">
                      {m.agent === "maths" ? <Brain className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}
                    </span>
                    <div className="min-w-0 max-w-[88%] flex-1">
                      <div className="rounded-2xl rounded-tl-md border border-line bg-white px-4 py-3 text-[15px] leading-relaxed text-ink shadow-card">{m.text}</div>
                      {m.blocked ? (
                        <div className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-danger-50 px-3 py-1 text-[12px] font-bold text-danger-700 ring-1 ring-danger-200">
                          <ShieldAlert className="h-3.5 w-3.5" /> Blocked by the Harness
                        </div>
                      ) : null}
                      {m.card && m.card.type !== "blocked" ? <CardView card={m.card} onSay={say} onFile={sendFile} /> : null}
                      {m.decision ? (
                        <p className="mt-1.5 flex items-center gap-1.5 pl-1 text-[11.5px] font-medium text-ink-faint">
                          <ShieldCheck className="h-3.5 w-3.5 text-navy-600" />
                          Harness{m.agent === "maths" ? " · Maths sub-agent" : ""}: {m.decision}
                        </p>
                      ) : null}
                    </div>
                  </div>
                ),
              )}
              {busy ? (
                <div className="flex items-center gap-3 pl-11 text-sm text-ink-faint">
                  <span className="flex gap-1">
                    <span className="h-2 w-2 animate-bounce rounded-full bg-navy-600 [animation-delay:-0.2s]" />
                    <span className="h-2 w-2 animate-bounce rounded-full bg-navy-600 [animation-delay:-0.1s]" />
                    <span className="h-2 w-2 animate-bounce rounded-full bg-navy-600" />
                  </span>
                  The Harness is thinking…
                </div>
              ) : null}
              <div ref={endRef} className="h-40" />
            </div>
          )}

          {/* dock: sticky once the chat scrolls; before that it follows the welcome text, so on a short
              phone screen it never sits on top of it */}
          <div
            data-testid="tutor-dock"
            className={
              empty
                ? "bg-white pb-2 pt-4"
                : "sticky bottom-0 bg-gradient-to-t from-white via-white to-white/0 pb-2 pt-4"
            }
          >
            {error ? <p className="mb-2 text-center text-[13px] font-semibold text-danger-700">{error}</p> : null}
            <div className="mb-3 flex flex-wrap justify-center gap-2">
              {suggestions.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => void say(s)}
                  disabled={busy}
                  className="rounded-full border border-line bg-white px-3.5 py-1.5 text-[13px] font-semibold text-navy-800 shadow-xs transition hover:border-navy-600 hover:bg-subtle disabled:opacity-50"
                >
                  {s}
                </button>
              ))}
            </div>
            <div className="flex items-center justify-center gap-3">
              <button
                type="button"
                onClick={() => setTyping((t) => !t)}
                aria-label="Type instead"
                className="flex h-10 w-10 items-center justify-center rounded-full text-ink-faint ring-1 ring-line hover:bg-subtle"
              >
                <Keyboard className="h-4 w-4" />
              </button>
              {!empty ? <Orb listening={listening} busy={busy} size={68} onClick={toggleMic} /> : null}
              <label className="flex h-10 w-10 cursor-pointer items-center justify-center rounded-full text-ink-faint ring-1 ring-line hover:bg-subtle" aria-label="Upload a course">
                <Upload className="h-4 w-4" />
                <input type="file" accept=".pdf,.txt,.md,image/*" className="sr-only" onChange={(e) => e.target.files?.[0] && void sendFile(e.target.files[0])} />
              </label>
            </div>
            {!empty && interim ? <p className="mt-2 text-center text-[15px] font-semibold text-navy-800">“{interim}”</p> : null}
            {typing ? (
              <form
                className="mx-auto mt-3 flex max-w-xl items-center gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  void say(draft);
                  setDraft("");
                }}
              >
                <input
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder="Or type here…"
                  aria-label="Message to the tutor"
                  className="h-11 flex-1 rounded-full border border-line px-4 text-[15px] outline-none focus:border-navy-600"
                />
                <button type="submit" className="flex h-11 w-11 items-center justify-center rounded-full bg-navy-900 text-white hover:bg-navy-800" aria-label="Send">
                  <Send className="h-4 w-4" />
                </button>
              </form>
            ) : null}
          </div>
        </section>

        {/* automatic tracking */}
        <aside className="space-y-4 lg:sticky lg:top-4 lg:max-h-[calc(100vh-32px)] lg:self-start lg:overflow-y-auto lg:pb-4">
          <div className="rounded-2xl bg-gradient-to-br from-navy-950 via-navy-900 to-navy-800 p-5 text-white shadow-glow">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-navy-200">
              <Activity className="h-3.5 w-3.5" /> Automatic tracking
            </p>
            <div className="mt-3 flex items-center gap-4">
              {st ? <LevelRing xp={st.xp} level={st.level} next={st.next_level_xp} /> : null}
              <div className="flex-1">
                <div className="text-3xl font-extrabold leading-none">
                  {st?.xp ?? 0} <span className="text-base font-semibold text-navy-200">XP</span>
                </div>
                <div className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-1 text-[12px] font-semibold">
                  <Flame className="h-3.5 w-3.5 text-warning-200" /> {st?.streak_days ?? 0} {(st?.streak_days ?? 0) === 1 ? "day" : "days"} in a row
                </div>
              </div>
            </div>
            <div className="mt-4 grid grid-cols-4 gap-2 text-center">
              {(
                [
                  ["Mastered", st?.mastered, "bg-navy-600"],
                  ["In progress", st?.progress, "bg-navy-200"],
                  ["Gaps", st?.gaps, "bg-warning-600"],
                  ["Seen", st?.seen, "bg-navy-200"],
                ] as const
              ).map(([l, v, dot]) => (
                <div key={l} className="rounded-xl bg-white/[0.07] py-2">
                  <div className="text-xl font-extrabold">{v ?? 0}</div>
                  <div className="flex items-center justify-center gap-1 text-[10.5px] font-semibold uppercase tracking-wide text-navy-200">
                    <span className={"h-1.5 w-1.5 rounded-full " + dot} /> {l}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {exam ? (
            <Panel title="Next exam" icon={CalendarClock} right={<span className="text-xl font-extrabold text-navy-950">D-{exam.days}</span>}>
              <p className="text-sm font-semibold text-ink">{exam.title}</p>
              <p className="text-[12.5px] text-ink-faint">{parseLocalDate(exam.date).toLocaleDateString("en-US", { weekday: "long", day: "numeric", month: "long" })}</p>
            </Panel>
          ) : null}

          <Panel title="Topic map" icon={Brain}>
            <ConceptChips concepts={overview?.concepts || []} />
          </Panel>

          {overview?.last_session ? (
            <Panel title="Last session" icon={Glasses}>
              <div className="space-y-2 text-[13px]">
                <Row label="Solved alone" items={overview.last_session.solved_alone} tone="good" />
                <Row label="Gaps" items={overview.last_session.lacunae} tone="gap" />
                <p className="font-semibold text-navy-800">→ {overview.last_session.next_step}</p>
              </div>
            </Panel>
          ) : null}

          <Panel title="The Harness, live" icon={ShieldCheck}>
            <TraceList turns={overview?.trace || []} />
          </Panel>

          <button
            type="button"
            onClick={() => void say("Why don't you give me the answer?")}
            className="flex w-full items-center gap-3 rounded-2xl border border-line bg-subtle px-4 py-3 text-left transition hover:border-navy-600"
          >
            <FlaskConical className="h-5 w-5 shrink-0 text-navy-600" />
            <span className="text-[12.5px] text-ink-muted">
              <span className="font-bold text-navy-900">Built on research.</span> Active recall, step-by-step help, spaced repetition, AI with guardrails.
            </span>
          </button>
        </aside>
      </main>

      {dragging ? (
        <div className="pointer-events-none fixed inset-0 z-50 flex items-center justify-center bg-navy-950/70 backdrop-blur-sm">
          <div className="rounded-3xl border-2 border-dashed border-navy-200 bg-white/95 px-10 py-12 text-center">
            <Upload className="mx-auto h-10 w-10 text-navy-600" />
            <p className="mt-3 text-xl font-extrabold text-navy-950">Drop your course here</p>
            <p className="text-sm text-ink-faint">I read it, and the glasses follow the teacher's method.</p>
          </div>
        </div>
      ) : null}
    </div>
  );
}
