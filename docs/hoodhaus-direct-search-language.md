# Manual Direct Download language filter

Fork issue: https://github.com/mahood73/bookkeep/issues/20

Manual Direct Download searches default to **English only** in both the ebook
and audiobook views. Trimming and case normalization accept `en`, `eng` and
`english`. Other languages and absent/unknown metadata are hidden.

Choose **All languages** to restore the complete provider results without
searching again. Results retain their quality order; tab badges and result
counts reflect the visible set. Missing or blank language metadata is labelled
**Unknown language**. If providers returned results but none qualify as English,
the dialog explains this and offers **Show all languages**. A new dialog session
starts with English only again.

In combined searches, only direct results are filtered; Prowlarr results retain
their existing behavior. This is a frontend display preference. It is never sent
to the backend and cannot broaden automatic direct-download eligibility.

## Verification

- `npm test`: real dialog interactions using fixture query data, including both
  formats, aliases, mixed/unknown languages, counts/order, empty states, All
  languages recovery, and session reset. No network calls.
- `npm run build`: production frontend bundle.
- Backend tests: automatic downloads retain independent English checks, including
  normalized aliases and rejection of higher-ranked non-English/unknown results.

These checks establish source behavior, not provider metadata accuracy or live
deployment behavior. Deployment and upstream submission are separate work.
