import clsx from 'clsx'

const STYLES = {
  GO: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30',     // legacy
  YES: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30',    // new
  MAYBE: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
  PASS: 'bg-red-500/20 text-red-400 border-red-500/30',               // legacy
  NO: 'bg-red-500/20 text-red-400 border-red-500/30',                 // new
  DEAD: 'bg-gray-500/20 text-gray-400 border-gray-500/30',            // legacy
}

export default function VerdictBadge({ verdict }) {
  return (
    <span
      className={clsx(
        'inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border',
        STYLES[verdict] || STYLES.PASS
      )}
    >
      {verdict}
    </span>
  )
}
