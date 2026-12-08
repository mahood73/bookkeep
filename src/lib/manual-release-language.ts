import type { ReleaseInfo } from './api';

function isEnglish(language: string | null | undefined): boolean {
  return ['en', 'eng', 'english'].includes(language?.trim().toLowerCase() ?? '');
}

// This is a manual display preference only. Automatic eligibility is enforced
// independently by the backend orchestrator.
export function filterManualReleases(releases: ReleaseInfo[], englishOnly = true): ReleaseInfo[] {
  return englishOnly
    ? releases.filter(release => release.protocol !== 'direct' || isEnglish(release.language))
    : releases;
}

export function releaseLanguageLabel(language: string | null | undefined): string {
  if (isEnglish(language)) return 'English';
  return language?.trim() || 'Unknown language';
}
