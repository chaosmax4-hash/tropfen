// (3.9.7) zlib entpacken, aber höchstens max Byte: Ein paar KB können sonst zu vielen GB werden. pako.inflate() legt erst alles an und lässt
// danach zählen – hier hört es auf, sobald es zu viel wird. Fehlt am Ende etwas, ist das auch ein Fehler.
import pako from "pako";
export function entpacken(data, max) {
  const z = new pako.Inflate(), teile = []; let n = 0;
  z.onData = t => { n += t.length; if (n > max) throw new Error("entpackt zu groß"); teile.push(t); };
  z.push(data, true);
  if (z.err || !z.ended) throw new Error("unlesbar");
  const aus = new Uint8Array(n); let k = 0;
  for (const t of teile) { aus.set(t, k); k += t.length; }
  return aus;
}
