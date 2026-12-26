import { Crown, LogOut, Sparkles, Trophy, MessageCircle } from "lucide-react";
import { MatchCentre } from "@/components/match/MatchCentre";
import { Shell } from "@/components/Shell";
import { useAuth } from "@/context/AuthContext";
import { HOME } from "@/constants/testIds";

const RoleBadge = ({ role }) => role === "admin" ? (
  <span data-testid={HOME.roleBadge} className="inline-flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full text-white kb-admin-badge">
    <Crown className="h-3 w-3" aria-hidden="true" /><span data-testid={HOME.adminBadge}>Admin</span>
  </span>
) : (
  <span data-testid={HOME.roleBadge} className="inline-flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full text-emerald-300 bg-emerald-500/15 border border-emerald-500/40">
    <Trophy className="h-3 w-3" aria-hidden="true" /><span data-testid={HOME.fanBadge}>Fan</span>
  </span>
);

const TEASERS = [
  { icon: Trophy, label: "Over predictions" },
  { icon: MessageCircle, label: "Fan chat" },
  { icon: Sparkles, label: "Ask the match" },
];

export default function HomePage() {
  const { user, logout } = useAuth();
  const logoutBtn = (
    <button data-testid={HOME.logoutButton} onClick={logout}
      className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-400 hover:text-red-400 transition-colors duration-200">
      <LogOut className="h-4 w-4" aria-hidden="true" /> Log out
    </button>
  );
  return (
    <Shell right={logoutBtn}>
      <section className="px-6 pt-6 pb-5 flex items-center gap-4 kb-rise">
        <div aria-hidden="true" className="h-14 w-14 rounded-2xl bg-[#1A2232] border border-[#FF8F1C]/40 grid place-items-center font-display text-2xl font-extrabold text-[#FF8F1C]">
          {user.name.charAt(0).toUpperCase()}
        </div>
        <div className="min-w-0">
          <h1 data-testid={HOME.userName} className="font-display text-3xl font-extrabold uppercase leading-none truncate">{user.name}</h1>
          <p data-testid={HOME.userEmail} className="text-sm text-slate-400 truncate mt-1">{user.email}</p>
          <div className="mt-2"><RoleBadge role={user.role} /></div>
        </div>
      </section>
      <MatchCentre matchId="demo" />
      <p className="px-6 font-mono text-[10px] uppercase tracking-wider text-slate-500">Coming next</p>
      <ul className="grid grid-cols-3 gap-3 p-5 pt-3">
        {TEASERS.map(({ icon: Icon, label }, i) => (
          <li key={label} className="rounded-xl bg-[#1A2232] border border-[#1F2B3E] p-4 kb-rise" style={{ animationDelay: `${200 + i * 60}ms` }}>
            <Icon className="h-5 w-5 text-[#FF8F1C]" aria-hidden="true" />
            <p className="mt-2 text-sm font-medium">{label}</p>
          </li>
        ))}
      </ul>
    </Shell>
  );
}
