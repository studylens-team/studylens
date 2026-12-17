import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowRight,
  Brain,
  Camera,
  CheckCircle2,
  Glasses as GlassesIcon,
  GraduationCap,
  History,
  Lightbulb,
  MessageCircle,
  PlayCircle,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Target,
  Timer,
} from "lucide-react";

import { ERROR_KINDS, ERROR_ORDER, type ErrorKind } from "../components/ErrorGrid";
import { href } from "../lib/router";
import { usePolling } from "../lib/usePolling";
import { getLiveFeed, getOverview, startReplay, type LiveEvent, type Overview, type PageLine } from "../lib/platform";

/* ---------- live feed (polls the server, nothing to click) ---------- */

function useLiveFeed() {
  const [events, setEvents] = useState<LiveEvent[]>([]);
  const [page, setPage] = useState<PageLine[]>([]);
  const [active, setActive] = useState(false);
  const [replaying, setReplaying] = useState(false);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const seqRef = useRef(0);
  const sessionRef = useRef("");

  useEffect(() => {
    let stop = false;
    let timer: number | undefined;
    const tick = async () => {
      if (document.hidden) {
        // A hidden tab asks for nothing; the feed keeps its place (seq) and catches up when shown.
        if (!stop) timer = window.setTimeout(tick, 600);
        return;
      }
      try {
        const f = await getLiveFeed(seqRef.current);
        if (stop) return;
        if (f.seq < seqRef.current) seqRef.current = 0; // the server restarted
        let fresh = f.events;
        const start = [...fresh].reverse().find((e) => e.kind === "session_start");
        if (start || (f.session_id && f.session_id !== sessionRef.current && seqRef.current === 0)) {
          const from = start ? fresh.indexOf(start) : 0;
          fresh = fresh.slice(from);
          sessionRef.current = f.session_id;
          setEvents(fresh);
        } else if (fresh.length) {
          setEvents((old) => [...old, ...fresh]);
        }
        seqRef.current = f.seq;
        setPage(f.page || []);
        setActive(f.active);
        setReplaying(f.replaying);
        if (f.active && f.elapsed !== null) setStartedAt(Date.now() - f.elapsed * 1000);
        if (!f.active) setStartedAt(null);
      } catch {
        /* the server is restarting: try again */
      }
      if (!stop) timer = window.setTimeout(tick, 600);
    };
    void tick();
    return () => {
      stop = true;
      window.clearTimeout(timer);
    };
  }, []);

  return { events, page, active, replaying, startedAt };
}

function useClock(startedAt: number | null) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), 500);
    return () => window.clearInterval(t);
  }, []);
  if (startedAt === null) return null;
  const s = Math.max(0, Math.floor((now - startedAt) / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/* ---------- pieces ---------- */

function Sheet({ lines, small = false }: { lines: PageLine[]; small?: boolean }) {
  return (
    <div
      className={
        "relative overflow-hidden rounded-xl border border-[#e7e2d3] bg-[#fffdf6] shadow-card " + (small ? "px-4 py-3" : "px-6 py-5")
      }
      style={{
        backgroundImage: "repeating-linear-gradient(to bottom, transparent 0, transparent 37px, rgba(14,107,168,0.16) 37px, rgba(14,107,168,0.16) 38px)",
        backgroundPositionY: small ? 8 : 14,
      }}
    >
      <span aria-hidden="true" className="absolute inset-y-0 left-3 w-px bg-danger-200" />
      {lines.length === 0 ? (
        <p className="py-6 text-center text-sm text-ink-faint">The worksheet shows up here as soon as the glasses see it.</p>
      ) : (
        <ul className={small ? "space-y-0" : "space-y-0.5"}>
          {lines.map((l, i) => (
            <li
              key={i}
              className={
                "font-hand leading-[38px] transition-all duration-500 " +
                (small ? "text-[22px] " : "text-[30px] ") +
                (l.struck ? "text-ink-faint line-through decoration-danger-600 decoration-[3px]" : "text-[#1b2a6b]") +
                (i === lines.length - 1 && !small ? " animate-[fadeIn_.6s_ease]" : "")
              }
            >
              {l.text}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function StreakDots({ n, of }: { n: number; of: number }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      {Array.from({ length: of }).map((_, i) => (
        <span key={i} className={"h-3 w-3 rounded-full " + (i < n ? "bg-navy-600 ring-2 ring-navy-200" : "bg-line")} />
      ))}
    </span>
  );
}

function Decision({ text }: { text?: string }) {
  if (!text) return null;
  return (
    <p className="mt-2 flex items-start gap-1.5 text-[12px] font-medium text-ink-faint">
      <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-navy-600" />
      <span>
        <span className="font-semibold text-navy-800">Harness decision:</span> {text}
      </span>
    </p>
  );
}

function HarnessCard({ e }: { e: LiveEvent }) {
  const det = e.detected || { concept: null, mistake: null, step: null };
  if (e.tool === "memory_recall" && e.reminder) {
    return (
      <Shell icon={History} tone="bg-navy-900 text-white" title="Memory · reminder at the start of the session">
        <p className="text-[14px] font-semibold text-navy-950">
          {e.reminder.when === "hier" ? "Yesterday" : e.reminder.when}: “{e.reminder.mistake}”
        </p>
        <p className="text-[12.5px] text-ink-faint">
          {e.reminder.concept} · {e.reminder.count} times already · read from the student's memory
        </p>
      </Shell>
    );
  }
  if (e.blocked) {
    return (
      <Shell icon={ShieldAlert} tone="bg-danger-600 text-white" title="Blocked by the Harness">
        <p className="text-[14px] font-semibold text-danger-700">{e.caption}</p>
        <Decision text={e.decision} />
      </Shell>
    );
  }
  if (e.tool === "give_hint") {
    const n = e.hints_given || 1;
    const max = e.max_hints || 3;
    return (
      <Shell icon={Lightbulb} tone="bg-navy-600 text-white" title={`Hint ${n} of ${max} · without the answer`}>
        <div className="flex items-center gap-2">
          {Array.from({ length: max }).map((_, i) => (
            <span
              key={i}
              className={
                "flex h-7 flex-1 items-center justify-center rounded-lg text-[11px] font-bold " +
                (i < n ? "bg-navy-600 text-white" : "bg-subtle text-ink-faint ring-1 ring-line")
              }
            >
              {i < max ? `Hint ${i + 1}` : ""}
            </span>
          ))}
          <span className="flex h-7 flex-1 items-center justify-center rounded-lg bg-subtle text-[11px] font-bold text-ink-faint ring-1 ring-dashed ring-line">
            Solution
          </span>
        </div>
        <Decision text={e.decision} />
      </Shell>
    );
  }
  if (e.tool === "new_exercise") {
    return (
      <Shell icon={Target} tone="bg-navy-800 text-white" title="Exercise aimed at the weak spot">
        <p className="text-[13.5px] font-semibold text-navy-950">Targets: “{det.mistake}”</p>
        <Decision text={e.decision} />
      </Shell>
    );
  }
  if (e.error_type && e.error_type in ERROR_KINDS) {
    const k = ERROR_KINDS[e.error_type as ErrorKind];
    const title =
      e.error_type === "habit" ? "Habit: the same trap as yesterday" : e.error_type === "inattention" ? "Careless mistake" : "Method mistake";
    return (
      <Shell icon={k.icon} tone={k.solid + " text-white"} title={title} right={e.proactive ? <Chip>Steps in on its own after a silence</Chip> : null}>
        <p className={"text-[14px] font-semibold " + k.text}>{det.mistake}</p>
        <p className="text-[12px] text-ink-faint">
          {e.concept || det.concept}
          {det.step ? ` · line ${det.step}` : ""} · saved to memory
        </p>
        <Decision text={e.decision} />
      </Shell>
    );
  }
  if (e.tool === "check_work" && e.streak) {
    return (
      <Shell icon={CheckCircle2} tone="bg-gradient-to-br from-navy-600 to-navy-900 text-white" title="Correct · confirmed on the photo">
        <div className="flex items-center gap-3">
          <StreakDots n={e.streak.streak} of={e.streak.needed} />
          <p className="text-[14px] font-bold text-navy-950">
            {e.streak.streak} of {e.streak.needed} to master “{e.concept}”
          </p>
        </div>
        <p className="mt-1 text-[12px] text-ink-faint">Solved alone, without the solution: +10 XP. Seen is not mastered: it takes 3 in a row.</p>
        <Decision text={e.decision} />
      </Shell>
    );
  }
  return (
    <Shell icon={ShieldCheck} tone="bg-navy-600 text-white" title={e.caption || "Check"}>
      <Decision text={e.decision} />
    </Shell>
  );
}

function Chip({ children }: { children: React.ReactNode }) {
  return <span className="rounded-full bg-subtle px-2.5 py-0.5 text-[11px] font-bold text-navy-800 ring-1 ring-line">{children}</span>;
}

function Shell({
  icon: Icon,
  tone,
  title,
  right,
  children,
}: {
  icon: any;
  tone: string;
  title: string;
  right?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="mx-auto w-full max-w-[640px] animate-[slideUp_.45s_ease] rounded-2xl border border-line bg-white p-4 shadow-card">
      <div className="mb-2 flex items-center gap-2.5">
        <span className={"flex h-8 w-8 items-center justify-center rounded-lg " + tone}>
          <Icon className="h-4 w-4" aria-hidden="true" />
        </span>
        <p className="flex-1 text-[12px] font-bold uppercase tracking-[0.08em] text-navy-800">{title}</p>
        {right}
      </div>
      {children}
    </div>
  );
}

function Bubble({ e }: { e: LiveEvent }) {
  if (e.kind === "student") {
    return (
      <div className="flex animate-[slideUp_.4s_ease] justify-end">
        <div className="max-w-[78%]">
          <p className="mb-1 text-right text-[11px] font-bold uppercase tracking-wider text-ink-faint">Student · glasses</p>
          <div className="rounded-2xl rounded-br-md bg-navy-900 px-4 py-2.5 text-[16px] font-medium text-white shadow-card">“{e.text}”</div>
        </div>
      </div>
    );
  }
  return (
    <div className="flex animate-[slideUp_.4s_ease] gap-3">
      <span className="mt-6 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-navy-600 to-navy-950 text-white">
        <Sparkles className="h-4 w-4" />
      </span>
      <div className="max-w-[78%]">
        <p className="mb-1 text-[11px] font-bold uppercase tracking-wider text-ink-faint">Tutor · voice in the glasses</p>
        <div className="rounded-2xl rounded-tl-md border border-line bg-white px-4 py-2.5 text-[16px] leading-relaxed text-ink shadow-card">{e.text}</div>
      </div>
    </div>
  );
}

function Indicator({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-white p-4 shadow-card">
      <h3 className="mb-3 text-[12px] font-bold uppercase tracking-[0.1em] text-ink-muted">{label}</h3>
      {children}
    </section>
  );
}

/* ---------- page ---------- */

export default function GlassesLive() {
  const { events, page, active, replaying, startedAt } = useLiveFeed();
  const clock = useClock(startedAt);
  const [overview, setOverview] = useState<Overview | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const autoReplay = useRef(false);

  usePolling(() => {
    getOverview().then(setOverview).catch(() => undefined);
  }, 2000);

  // #/lunettes?replay=1 starts the stage script by itself (for the screen recording).
  useEffect(() => {
    if (autoReplay.current) return;
    if (/[?&]replay=1/.test(window.location.hash)) {
      autoReplay.current = true;
      const speed = Number((window.location.hash.match(/speed=([\d.]+)/) || [])[1] || 1);
      void startReplay(speed);
    }
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [events.length]);

  const shown = events.filter((e) => e.kind !== "page" && e.kind !== "session_start");
  const errors = useMemo(() => {
    const c: Record<ErrorKind, number> = { inattention: 0, habit: 0, method: 0 };
    for (const e of events) if (e.kind === "harness" && e.error_type && e.error_type in c) c[e.error_type as ErrorKind] += 1;
    return c;
  }, [events]);
  const hints = useMemo(() => {
    const h = events.filter((e) => e.tool === "give_hint");
    const last = h[h.length - 1];
    return { n: last?.hints_given || 0, max: last?.max_hints || 3 };
  }, [events]);
  const streak = [...events].reverse().find((e) => e.streak)?.streak;
  const recall = events.find((e) => e.tool === "memory_recall")?.reminder;
  const summary = [...events].reverse().find((e) => e.kind === "session_end")?.summary;
  const st = overview?.stats;
  const concept = overview?.concepts.find((c) => c.concept.startsWith("équations"));
  const live = active;

  return (
    <div className="flex min-h-screen flex-col bg-white text-ink lg:h-screen lg:overflow-hidden">
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 h-[360px] bg-[radial-gradient(55%_100%_at_25%_0%,rgba(166,225,250,0.45),transparent_70%)]" />

      {/* header */}
      <header className="relative z-10 flex flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-navy-600 to-navy-950 text-white shadow-glow">
            <GlassesIcon className="h-5 w-5" />
          </span>
          <div>
            <div className="text-lg font-extrabold tracking-tight text-navy-950">StudyLens · Glasses session</div>
            <div className="text-[11.5px] font-semibold uppercase tracking-[0.14em] text-navy-600">
              Student s1 · Mouad · {overview?.language === "fr" ? "French" : "English"} · from the glasses
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <span
            className={
              "inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-[13px] font-bold ring-1 " +
              (live ? "bg-danger-50 text-danger-700 ring-danger-200" : "bg-subtle text-ink-muted ring-line")
            }
          >
            <span className={"h-2.5 w-2.5 rounded-full " + (live ? "animate-pulse bg-danger-600" : "bg-ink-faint")} />
            {live ? "Live from the glasses" : events.length ? "Session over" : "Waiting for the glasses"}
          </span>
          {clock && !/[?&]noclock=1/.test(window.location.hash) ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-navy-950 px-3.5 py-1.5 text-[13px] font-bold tabular-nums text-white">
              <Timer className="h-4 w-4 text-navy-200" /> {clock}
            </span>
          ) : null}
          <span className="hidden items-center gap-1.5 rounded-full bg-subtle px-3 py-1.5 text-[12px] font-semibold text-navy-800 ring-1 ring-line md:inline-flex">
            <ShieldCheck className="h-4 w-4 text-navy-600" /> Harness on
          </span>
          <a href={href({ name: "tutor" })} className="inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-[12.5px] font-semibold text-navy-800 ring-1 ring-line hover:bg-subtle">
            <MessageCircle className="h-4 w-4" /> Talk to the tutor
          </a>
          <a href={href({ name: "dashboard" })} className="inline-flex items-center gap-1.5 rounded-full bg-navy-950 px-3.5 py-2 text-[12.5px] font-semibold text-white hover:bg-navy-900">
            <GraduationCap className="h-4 w-4" /> Study space
          </a>
          {!live && !replaying ? (
            <button
              type="button"
              onClick={() => void startReplay(1)}
              title="Replays the demo session with the real Harness"
              className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-[12px] font-semibold text-ink-faint hover:bg-subtle"
            >
              <PlayCircle className="h-4 w-4" /> Replay the demo
            </button>
          ) : null}
        </div>
      </header>

      <main className="relative z-10 grid flex-1 gap-5 px-4 pb-5 sm:px-6 lg:min-h-0 lg:grid-cols-[360px_minmax(0,1fr)_360px]">
        {/* the sheet */}
        <aside className="flex min-h-0 flex-col gap-4 overflow-y-auto">
          <section>
            <h3 className="mb-2 flex items-center gap-2 text-[12px] font-bold uppercase tracking-[0.1em] text-ink-muted">
              <Camera className="h-4 w-4 text-navy-600" /> What the glasses see
            </h3>
            <Sheet lines={page} />
          </section>
          {recall ? (
            <section className="rounded-2xl bg-gradient-to-br from-navy-950 via-navy-900 to-navy-800 p-4 text-white shadow-glow">
              <p className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-[0.14em] text-navy-200">
                <History className="h-3.5 w-3.5" /> Student memory
              </p>
              <p className="mt-2 text-[14px] font-semibold leading-snug">“{recall.mistake}”</p>
              <p className="mt-1 text-[12px] text-navy-200">
                {recall.concept} · {recall.when} · {recall.count} times
              </p>
            </section>
          ) : null}
        </aside>

        {/* timeline */}
        <section className="flex min-h-[460px] flex-col rounded-3xl border border-line bg-subtle/60 lg:min-h-0">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b border-line px-5 py-3">
            <p className="flex items-center gap-2 text-[13px] font-bold text-navy-900">
              <Brain className="h-4 w-4 text-navy-600" /> The session, as the Harness lives it
            </p>
            <p className="text-[12px] text-ink-faint">Nothing to type: everything comes from the glasses</p>
          </div>
          <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-5">
            {shown.length === 0 ? (
              <div className="flex min-h-full flex-col items-center justify-center py-6 text-center">
                <span className="flex h-20 w-20 items-center justify-center rounded-full bg-white shadow-card">
                  <GlassesIcon className="h-9 w-9 text-navy-600" />
                </span>
                <p className="mt-4 text-xl font-extrabold text-navy-950">Put on your glasses and start the live session.</p>
                <p className="mt-1 max-w-md text-sm text-ink-faint">Every sentence, mistake and hint shows up here live, and progress updates on its own.</p>
              </div>
            ) : null}
            {shown.map((e) => {
              if (e.kind === "student" || e.kind === "tutor") return <Bubble key={e.seq} e={e} />;
              if (e.kind === "harness") return <HarnessCard key={e.seq} e={e} />;
              if (e.kind === "photo_request")
                return (
                  <Shell key={e.seq} icon={Camera} tone="bg-navy-200 text-navy-950" title="Blurry image: the tutor asks for a sharp photo" />
                );
              if (e.kind === "photo")
                return (
                  <Shell key={e.seq} icon={Camera} tone="bg-navy-600 text-white" title="Sharp photo taken by the glasses">
                    {e.picture ? (
                      <img src={e.picture} alt="Photo of the worksheet" className="max-h-56 rounded-lg" />
                    ) : (
                      <div className="max-w-[380px]">
                        <Sheet lines={e.lines || []} small />
                      </div>
                    )}
                  </Shell>
                );
              if (e.kind === "session_end")
                return (
                  <Shell key={e.seq} icon={CheckCircle2} tone="bg-navy-950 text-white" title="End of session · summary written to the Study space">
                    <p className="text-[13.5px] text-ink-muted">{e.summary?.next_step}</p>
                    <a href={href({ name: "dashboard" })} className="mt-2 inline-flex items-center gap-1.5 text-[13px] font-bold text-navy-800 hover:underline">
                      See the sorted mistakes <ArrowRight className="h-4 w-4" />
                    </a>
                  </Shell>
                );
              if (e.kind === "error") return <p key={e.seq} className="text-center text-[12px] text-danger-700">{e.text}</p>;
              return null;
            })}
            <div ref={endRef} />
          </div>
        </section>

        {/* live indicators */}
        <aside className="flex min-h-0 flex-col gap-4 overflow-y-auto">
          <Indicator label="Mistakes this session">
            <div className="space-y-2">
              {ERROR_ORDER.map((k) => {
                const s = ERROR_KINDS[k];
                const n = errors[k];
                return (
                  <div key={k} className={"flex items-center gap-3 rounded-xl px-3 py-2 transition-colors duration-500 " + (n ? s.soft : "bg-subtle")}>
                    <span className={"flex h-8 w-8 items-center justify-center rounded-lg text-white " + (n ? s.solid : "bg-line")}>
                      <s.icon className="h-4 w-4" />
                    </span>
                    <span className="flex-1">
                      <span className="block text-[14px] font-bold text-navy-950">{s.label}</span>
                      <span className="block text-[11.5px] text-ink-faint">{s.long}</span>
                    </span>
                    <span className="text-2xl font-extrabold tabular-nums text-navy-950">{n}</span>
                  </div>
                );
              })}
            </div>
          </Indicator>

          <Indicator label="Hint ladder">
            <div className="flex items-center gap-1.5">
              {Array.from({ length: hints.max }).map((_, i) => (
                <span key={i} className={"h-2.5 flex-1 rounded-full transition-colors duration-500 " + (i < hints.n ? "bg-navy-600" : "bg-line")} />
              ))}
              <span className="h-2.5 flex-1 rounded-full border border-dashed border-line-strong" />
            </div>
            <p className="mt-2 text-[13px] text-ink-muted">
              <span className="font-bold text-navy-950">
                {hints.n} hint{hints.n === 1 ? "" : "s"} of {hints.max}
              </span>{" "}
              · the solution only after hint {hints.max}
            </p>
          </Indicator>

          <Indicator label="Mastery · linear equations">
            <div className="flex items-center gap-4">
              <div className="text-4xl font-extrabold tabular-nums text-navy-950">
                {streak?.streak ?? concept?.streak ?? 0}
                <span className="text-xl text-ink-faint">/{streak?.needed ?? 3}</span>
              </div>
              <div className="flex-1">
                <StreakDots n={streak?.streak ?? concept?.streak ?? 0} of={streak?.needed ?? 3} />
                <p className="mt-1.5 text-[12px] text-ink-faint">solved alone in a row · 3 to master</p>
              </div>
            </div>
          </Indicator>

          <section className="rounded-2xl bg-gradient-to-br from-navy-950 via-navy-900 to-navy-800 p-4 text-white shadow-glow">
            <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-navy-200">Automatic tracking</p>
            <div className="mt-2 flex items-end gap-4">
              <div className="text-3xl font-extrabold leading-none">
                {st?.xp ?? 0} <span className="text-sm font-semibold text-navy-200">XP</span>
              </div>
              <div className="text-[12.5px] font-semibold text-navy-200">Level {st?.level ?? 1}</div>
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2 text-center">
              {(
                [
                  ["Mastered", st?.mastered],
                  ["In progress", st?.progress],
                  ["Gaps", st?.gaps],
                ] as const
              ).map(([l, v]) => (
                <div key={l} className="rounded-xl bg-white/[0.08] py-2">
                  <div className="text-xl font-extrabold">{v ?? 0}</div>
                  <div className="text-[10px] font-semibold uppercase tracking-wide text-navy-200">{l}</div>
                </div>
              ))}
            </div>
            {summary ? <p className="mt-3 text-[12.5px] leading-snug text-navy-200">→ {summary.next_step}</p> : null}
          </section>
        </aside>
      </main>
    </div>
  );
}
