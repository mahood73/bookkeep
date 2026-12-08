interface Props {
  englishOnly: boolean;
  onChange: (englishOnly: boolean) => void;
}

export function DirectSearchLanguageFilter({ englishOnly, onChange }: Props) {
  return (
    <div className="space-y-1">
      <label className="flex flex-wrap items-center gap-2 text-sm">
        Direct download language
        <select
          className="rounded-md border border-input bg-background px-3 py-2"
          value={englishOnly ? 'english' : 'all'}
          onChange={event => onChange(event.target.value === 'english')}
        >
          <option value="english">English only</option>
          <option value="all">All languages</option>
        </select>
      </label>
      <p className="text-xs text-muted-foreground">
        English only hides other languages and unknown language metadata.
      </p>
    </div>
  );
}
