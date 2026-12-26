import { useState } from "react";
import { Loader2 } from "lucide-react";
import { Shell } from "@/components/Shell";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";
import { errorText } from "@/lib/api";
import { AUTH, LOGIN, SIGNUP } from "@/constants/testIds";

const Field = ({ id, label, testId, ...props }) => (
  <div className="space-y-1.5">
    <Label htmlFor={id} className="text-xs uppercase tracking-wider text-slate-300">{label}</Label>
    <Input id={id} data-testid={testId} required className="kb-input h-11" {...props} />
  </div>
);

export default function AuthPage() {
  const { authenticate } = useAuth();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const ids = mode === "login" ? LOGIN : SIGNUP;
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    const body = mode === "login" ? { email: form.email, password: form.password } : form;
    try { await authenticate(mode, body); } catch (err) { setError(errorText(err)); setBusy(false); }
  };

  const tab = (m, label, testId) => (
    <button type="button" role="tab" aria-selected={mode === m} data-testid={testId}
      onClick={() => { setMode(m); setError(""); }}
      className={`flex-1 py-2.5 rounded-lg text-sm font-bold uppercase tracking-wider transition-colors duration-200 ${mode === m ? "bg-[#FF8F1C] text-black" : "text-slate-400 hover:text-white"}`}>
      {label}
    </button>
  );

  return (
    <Shell>
      <div className="kb-hero px-6 pt-10 pb-8">
        <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-[#FF8F1C] kb-rise">Ball-by-ball. Every fan. Live.</p>
        <h1 className="font-display mt-3 text-5xl font-extrabold uppercase leading-[0.9] kb-rise" style={{ animationDelay: "80ms" }}>
          The match<br />never sleeps.
        </h1>
      </div>
      <section className="px-6 pb-8 flex-1">
        <div role="tablist" aria-label="Authentication" className="flex gap-1 p-1 rounded-xl bg-[#0B0E14] border border-[#1F2B3E]">
          {tab("login", "Log in", AUTH.toggleLogin)}
          {tab("signup", "Join as fan", AUTH.toggleSignup)}
        </div>
        <form onSubmit={submit} className="mt-6 space-y-4" noValidate={false}>
          {mode === "signup" && <Field id="name" label="Name" testId={SIGNUP.nameInput} value={form.name} onChange={set("name")} autoComplete="name" maxLength={60} />}
          <Field id="email" label="Email" type="email" testId={ids.emailInput} value={form.email} onChange={set("email")} autoComplete="email" />
          <Field id="password" label="Password" type="password" testId={ids.passwordInput} value={form.password} onChange={set("password")}
            autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={mode === "signup" ? 8 : undefined} />
          {mode === "signup" && <p className="text-xs text-slate-500">At least 8 characters.</p>}
          {error && <p role="alert" data-testid={AUTH.errorMessage} className="text-sm text-red-400 bg-red-500/10 border border-red-500/30 rounded-lg px-3 py-2">{error}</p>}
          <button type="submit" disabled={busy} data-testid={ids.submitButton}
            className="w-full flex items-center justify-center gap-2 bg-[#FF8F1C] hover:bg-[#FFA143] disabled:opacity-60 text-black font-extrabold uppercase tracking-wider py-3 rounded-xl transition-transform duration-150 active:scale-[0.98]">
            {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
            {mode === "login" ? "Log in" : "Create account"}
          </button>
        </form>
      </section>
    </Shell>
  );
}
