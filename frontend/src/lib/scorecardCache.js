// Last loaded scorecard for offline reading. Public match data only: no token, user or chat data.
const key = (matchId) => `krikbuzz_scorecard_${matchId}`;
const KEEP = 30;

export const saveScorecard = (matchId, match, balls) => {
  if (!match || !balls.length) return;
  const { viewers, ...publicMatch } = match;
  const slim = balls.slice(-KEEP).map(({ receivedAt, ...b }) => b);
  try {
    localStorage.setItem(key(matchId), JSON.stringify({ match: publicMatch, balls: slim, savedAt: Date.now() }));
  } catch { /* storage full or disabled: offline copy is best-effort */ }
};

export const loadScorecard = (matchId) => {
  try {
    return JSON.parse(localStorage.getItem(key(matchId)));
  } catch {
    return null;
  }
};
