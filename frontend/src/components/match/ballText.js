export const ballNotation = (b) => `${b.over - 1}.${b.legal ? b.ball_in_over : b.ball_in_over + 1}`;

export const chipLabel = (b) => {
  if (b.wicket) return "W";
  if (b.extra_type === "wide") return "wd";
  if (b.extra_type === "noball") return b.runs_bat ? `nb+${b.runs_bat}` : "nb";
  return String(b.runs_bat);
};

export const chipClass = (b) => {
  if (b.wicket) return "bg-red-500 text-white border-red-400";
  if (b.extra_type) return "bg-amber-400/15 text-amber-300 border-amber-400/50";
  if (b.runs_bat === 6) return "bg-[#FF8F1C] text-black border-[#FF8F1C]";
  if (b.runs_bat === 4) return "bg-emerald-500 text-black border-emerald-400";
  return "bg-[#1A2232] text-slate-200 border-[#1F2B3E]";
};

export const outcomeText = (b) => {
  if (b.wicket) return `OUT! ${b.dismissed}, ${b.wicket_kind}`;
  if (b.extra_type === "wide") return "Wide, 1 extra";
  if (b.extra_type === "noball") return `No ball${b.runs_bat ? ` and ${b.runs_bat} off the bat` : ""}`;
  if (b.runs_bat === 6) return "SIX!";
  if (b.runs_bat === 4) return "FOUR!";
  if (b.runs_bat === 0) return "No run";
  return `${b.runs_bat} run${b.runs_bat > 1 ? "s" : ""}`;
};
