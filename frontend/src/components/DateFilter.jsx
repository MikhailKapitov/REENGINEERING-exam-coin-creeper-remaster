export default function DateFilter({ value, onChange, style }) {
  const { start, end, enabled } = value;
  return (
    <div className="filter-wrapper" style={style}>
      <input type="datetime-local" aria-label="From" value={start} onChange={e => onChange({ ...value, start: e.target.value })} />
      <input type="datetime-local" aria-label="To" value={end} onChange={e => onChange({ ...value, end: e.target.value })} />
      <button
        onClick={() => onChange({ ...value, enabled: !enabled })}
        style={{ fontSize: '1.2rem' }}
        aria-label={enabled ? 'Turn filter off' : 'Turn filter on'}
      >
        {enabled ? '✓' : '✕'}
      </button>
    </div>
  );
}
