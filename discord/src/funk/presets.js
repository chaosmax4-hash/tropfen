// Funk-Arten und Stufen wie tropfen/audio/presets.py
import { OFDM_MOD_NAMES, OFDM_RATE_NAMES, ofdmNetBps } from "./ofdm.js";
export const FUNK_LEITERN = {
  walkie: [[1, 1, 0], [0, 1, 1], [0, 2, 0], [0, 2, 2], [0, 4, 0], [0, 4, 2], [0, 6, 1], [0, 6, 2], [0, 8, 1], [0, 8, 2]],
  fm: [[0, 1, 1], [0, 2, 0], [2, 2, 0], [2, 2, 2], [2, 4, 0], [2, 4, 2], [2, 6, 1], [2, 6, 2], [2, 8, 1], [2, 8, 2]],
  am: [[1, 1, 0], [0, 1, 0], [0, 1, 2], [0, 2, 0], [0, 2, 1], [0, 2, 2], [0, 4, 0], [0, 4, 1], [0, 4, 2], [0, 6, 1]],
  chat: [[1, 1, 0], [0, 1, 0], [0, 1, 2], [0, 2, 0], [0, 2, 2], [2, 2, 0], [0, 4, 0], [2, 2, 2], [0, 4, 2], [2, 4, 0]],
};
export const funkErlaubt = art => (art in FUNK_LEITERN ? new Set(FUNK_LEITERN[art].map(m => m.join(","))) : null);
export const funkProfile = art => (art in FUNK_LEITERN ? [...new Set(FUNK_LEITERN[art].map(m => m[0]))].sort() : [0, 1, 2]);
export const HAND_STUFEN = [[1, 1], [0, 1], [2, 1], [0, 2], [2, 2], [0, 4], [0, 6], [2, 4], [0, 8], [0, 10], [2, 6], [2, 8], [2, 10]];
export const BAND_NAMEN = { 0: "schmal", 1: "sehr schmal", 2: "breit" };
export const kbpsText = (pid, b, ri) => `${(ofdmNetBps(pid, b, ri) / 1000).toFixed(1).replace(".", ",")} kbit/s`;
export const handText = (k, ri) => { const [p, b] = HAND_STUFEN[k - 1]; return `Stufe ${k}: ${OFDM_MOD_NAMES[b]} · ${BAND_NAMEN[p]} · ${kbpsText(p, b, ri)}`; };
export const handMode = (k, ri) => { const [p, b] = HAND_STUFEN[k - 1]; return [p, b, ri]; };
export const modeText = m => `${OFDM_MOD_NAMES[m.b]} ${OFDM_RATE_NAMES[m.ri]} · P${m.pid} · ${kbpsText(m.pid, m.b, m.ri)}`;
