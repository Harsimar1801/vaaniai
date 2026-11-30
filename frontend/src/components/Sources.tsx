export type Source = { title: string; url: string; snippet: string; provider: string; retrieved_at: string;
  valid_at?: string | null; published_at?: string; source_type: string }

export function Sources({ items }: { items?: Source[] }) {
  if (!items?.length) return null
  return <details><summary>Sources ({items.length})</summary>{items.map(item => <article key={item.url}>
    <a href={item.url} target="_blank" rel="noreferrer">{item.title} · {item.provider}</a>
    <p>{item.snippet}</p><p>{item.valid_at && <>Model estimate for {new Date(item.valid_at).toLocaleString()}.</>}
      {' '}Retrieved {new Date(item.retrieved_at).toLocaleString()}.</p>
    {item.published_at && <p>Published {new Date(item.published_at).toLocaleString()}</p>}
    {item.source_type === "weather_model" && <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>}
  </article>)}</details>
}
