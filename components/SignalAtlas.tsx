"use client";

/** An original interactive coverage map. Every label/count is derived from the
 * loaded feed, not a simulated trend, stock price, or third-party request. */
export default function SignalAtlas({ topics, total, onTopic, onBrowse }: {
  topics: [string, number][];
  total: number;
  onTopic: (name: string) => void;
  onBrowse: () => void;
}) {
  const visible = topics.slice(0, 4);
  return (
    <section className="signal-atlas" aria-label="Technology signal map">
      <div className="signal-atlas-caption">
        <h2>Coverage pulse</h2>
        <span>Indexed topics</span>
      </div>
      <div className="signal-constellation">
        <div className="signal-connections" aria-hidden="true"/>
        <button type="button" className="signal-core" onClick={onBrowse}
          aria-label={`Browse all ${total} indexed stories`} title="Browse all indexed stories">
          <span className="signal-orbit" aria-hidden="true"/>
          <strong>{total}</strong>
          <small>loaded stories</small>
        </button>
        {visible.map(([name, count], index) => (
          <button type="button" className={`signal-node signal-node-${index}`}
            key={name} onClick={() => onTopic(name)}
            aria-label={`Explore ${name}, ${count} loaded stories`} title={`Explore ${name}`}>
            <span className="signal-node-light" aria-hidden="true"/>
            <span className="signal-node-name">{name}</span>
            <strong>{count}</strong>
          </button>
        ))}
      </div>
    </section>
  );
}

export function CoverageRow({ name, count, maximum, onSelect }: {
  name: string; count: number; maximum: number; onSelect: () => void;
}) {
  return (
    <button type="button" className="rail-row coverage-row"
      onClick={onSelect} aria-label={`Browse ${name}, ${count} loaded stories`}>
      <span className="coverage-row-label"><span>{name}</span><small>{count}</small></span>
      <span className="coverage-meter" aria-hidden="true">
        <i style={{ width: `${Math.min(100, 100 * count / Math.max(1, maximum))}%` }} />
      </span>
    </button>
  );
}
