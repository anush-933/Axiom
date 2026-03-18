export function PromptVersionBadge({ version }: { version: string }) {
  if (!version) return null
  return (
    <span className="inline-flex items-center gap-1 px-1.5 py-0.5 bg-gray-800 border border-gray-700 rounded text-xs font-mono text-gray-400">
      <span className="text-orange-500">⚙</span>
      {version}
    </span>
  )
}
