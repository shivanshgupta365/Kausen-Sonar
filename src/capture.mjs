// Optional metadata-only Node observer. No network, disk, strings, or audio retention.
const sinks = new WeakMap();
export function bindObserver(owner, sink) {
  if (!owner || typeof sink?.offer !== 'function') throw new TypeError('Invalid observer');
  sinks.set(owner, sink); return () => sinks.delete(owner);
}
export function observe(owner, boundary, kind, metrics = {}) {
  const sink = sinks.get(owner); if (!sink) return false;
  try {
    const values = {};
    for (const [key, value] of Object.entries(metrics)) {
      if (['bytes','queued','generation','isFinal','ready'].includes(key) &&
          (typeof value === 'boolean' || (typeof value === 'number' && Number.isFinite(value)))) values[key] = value;
    }
    return sink.offer({ boundary, kind, metrics: values, monotonicNs: process.hrtime.bigint().toString() }) === true;
  } catch { return false; }
}
export class MetadataQueue {
  constructor(limit = 256) { this.limit=limit; this.items=[]; this.dropped=0; }
  offer(value) {
    if (this.items.length >= this.limit) { this.dropped++; return false; }
    this.items.push(structuredClone(value)); return true;
  }
  take() { return this.items.shift(); }
}
