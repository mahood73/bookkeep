import assert from 'node:assert/strict';
import { after, before, test, mock } from 'node:test';
import { JSDOM } from 'jsdom';
import type { ReleaseInfo } from '@/lib/api';
import { filterManualReleases, releaseLanguageLabel } from '@/lib/manual-release-language';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'http://localhost', pretendToBeVisual: true });
for (const key of ['window', 'document', 'navigator', 'HTMLElement', 'HTMLInputElement',
  'MutationObserver', 'Node', 'NodeFilter', 'CustomEvent', 'Event', 'getComputedStyle',
  'requestAnimationFrame', 'cancelAnimationFrame']) {
  Object.defineProperty(globalThis, key, { value: dom.window[key], configurable: true });
}
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
after(() => dom.window.close());
let act: typeof import('react').act;
let createRoot: typeof import('react-dom/client').createRoot;
let QueryClient: typeof import('@tanstack/react-query').QueryClient;
let QueryClientProvider: typeof import('@tanstack/react-query').QueryClientProvider;
let SearchReleaseDialog: typeof import('./SearchReleaseDialog').SearchReleaseDialog;
before(async () => {
  ({ act } = await import('react'));
  ({ createRoot } = await import('react-dom/client'));
  ({ QueryClient, QueryClientProvider } = await import('@tanstack/react-query'));
  ({ SearchReleaseDialog } = await import('./SearchReleaseDialog'));
});
const network = mock.method(globalThis, 'fetch', async () => {
  throw new Error('Search dialog tests must not contact a network');
});

function release(language: string | null, index: number, protocol = 'direct'): ReleaseInfo {
  return {
    title: `Fixture edition ${index}`, download_url: `https://fixture.invalid/${index}`,
    protocol, indexer: 'Fixture', size_bytes: 1000, seeders: null,
    format: 'epub', language, quality_score: 100 - index, published_date: null,
    already_downloaded: false, info_url: null,
  };
}
const mixed = ['de', ' EN ', null, 'eNg', '', ' English ', 'unknown'].map((lang, i) => release(lang, i));

test('manual filtering normalizes aliases, retains quality order and provider data', () => {
  const snapshot = JSON.stringify(mixed);
  assert.deepEqual(filterManualReleases(mixed).map(r => r.title),
    ['Fixture edition 1', 'Fixture edition 3', 'Fixture edition 5']);
  assert.deepEqual(filterManualReleases(mixed, false), mixed);
  assert.equal(JSON.stringify(mixed), snapshot);
  assert.equal(releaseLanguageLabel(null), 'Unknown language');
  assert.equal(releaseLanguageLabel('  '), 'Unknown language');
  assert.equal(releaseLanguageLabel(' ENG '), 'English');
});

test('language preference leaves Prowlarr results eligible in combined searches', () => {
  const torrent = release(null, 10, 'torrent');
  const usenet = release('de', 11, 'usenet');
  assert.deepEqual(filterManualReleases([mixed[0], torrent, mixed[1], usenet]), [torrent, mixed[1], usenet]);
});

async function dialog(releases: ReleaseInfo[], formatType: 'ebook' | 'audiobook', sourceFilter: 'direct' | 'prowlarr' | undefined = 'direct') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity, staleTime: Infinity } } });
  client.setQueryData(['direct-downloads', 'settings'], { enabled: true });
  client.setQueryData(['ensure-book', 'Fixture book'], 123);
  for (const format of ['ebook', 'audiobook']) {
    client.setQueryData(['downloads', 'search', 123, format, sourceFilter], { releases, total: releases.length });
  }
  client.setQueryData(['download-tasks', 123], []);
  const host = document.createElement('div');
  document.body.append(host);
  const root = createRoot(host);
  const render = async (open: boolean) => act(async () => root.render(
    <QueryClientProvider client={client}>
      <SearchReleaseDialog book={{ id: 123, title: 'Fixture book', author: 'Fixture author' }}
        open={open} onOpenChange={() => {}} formatType={formatType} sourceFilter={sourceFilter} />
    </QueryClientProvider>
  ));
  await render(true);
  return {
    render,
    text: () => document.body.textContent ?? '',
    select: () => document.querySelector('select')!,
    async allLanguages() {
      await act(async () => {
        const select = document.querySelector('select')!;
        select.value = 'all';
        select.dispatchEvent(new Event('change', { bubbles: true }));
      });
    },
    async close() {
      await act(async () => root.unmount());
      host.remove();
      client.clear();
      assert.equal(network.mock.callCount(), 0);
    },
  };
}

for (const format of ['ebook', 'audiobook'] as const) {
  test(`${format}: English default, filtered counts, All languages and session reset`, async () => {
    const ui = await dialog(mixed, format);
    try {
      assert.equal(ui.select().value, 'english');
      assert.match(ui.text(), /Found 3 releases/);
      assert.match(ui.text(), /4 direct releases hidden/);
      assert.doesNotMatch(ui.text(), /Fixture edition 0|Fixture edition 2/);
      for (const tab of document.querySelectorAll('[role="tab"]')) assert.match(tab.textContent!, /3$/);
      await ui.allLanguages();
      assert.match(ui.text(), /Found 7 releases/);
      assert.match(ui.text(), /Unknown language/);
      for (const tab of document.querySelectorAll('[role="tab"]')) assert.match(tab.textContent!, /7$/);
      assert.deepEqual([...document.querySelectorAll('h4')].map(h => h.textContent), mixed.map(r => r.title));
      await ui.render(false);
      await ui.render(true);
      assert.equal(ui.select().value, 'english');
      assert.match(ui.text(), /Found 3 releases/);
    } finally { await ui.close(); }
  });

  test(`${format}: no English matches offers recovery without another search`, async () => {
    const ui = await dialog([mixed[0], mixed[2]], format);
    try {
      assert.match(ui.text(), /Found 0 releases/);
      assert.match(ui.text(), /No English Releases Found/);
      const showAll = [...document.querySelectorAll('button')].find(b => b.textContent === 'Show all languages')!;
      await act(async () => showAll.click());
      assert.equal(ui.select().value, 'all');
      assert.match(ui.text(), /Found 2 releases/);
      assert.match(ui.text(), /Fixture edition 0/);
      assert.doesNotMatch(ui.text(), /No English Releases Found/);
    } finally { await ui.close(); }
  });
}

test('no provider results has a distinct empty state', async () => {
  const ui = await dialog([], 'ebook');
  try {
    assert.match(ui.text(), /No Releases Found/);
    assert.doesNotMatch(ui.text(), /No English Releases Found|Show all languages/);
  } finally { await ui.close(); }
});

test('Prowlarr-only search keeps results and has no direct language control', async () => {
  const ui = await dialog([release(null, 1, 'torrent')], 'ebook', 'prowlarr');
  try {
    assert.equal(ui.select(), null);
    assert.match(ui.text(), /Found 1 release/);
    assert.match(ui.text(), /Fixture edition 1/);
  } finally { await ui.close(); }
});
