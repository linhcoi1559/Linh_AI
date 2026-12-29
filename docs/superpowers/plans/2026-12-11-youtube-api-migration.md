# Nova YouTube API migration — implementation plan

> For agentic workers: use superpowers:executing-plans. Execute inline; request one final independent review of the complete change.

Goal: authorize exactly six owner channels and replace browser uploads only after API validation, preserving tonight's schedule.
Architecture: keep all existing schedules and media selection. Add an opt-in API transport at the shared publishing entry point. OAuth credentials must bind an exact known channel ID, never the first account or a fuzzy name.
Tech stack: existing Python 3.14, requests/stdlib HTTP, existing YouTube uploader, existing secrets_store and publishing locks/dedup.
Spec: owner's request in this chat on 2026-12-11; six channels, careful verification, no impact to tonight.

## Constraints
- Nova E:/Nova, media E:/NovaMedia; no Git, cloud deployment, or server restart.
- Preserve 30 reminders and tonight's four long-video jobs for six channels.
- Default transport stays browser until each channel is authorized, verified and explicitly activated.
- All OAuth refresh/access tokens encrypted at rest; never printed or sent to chat/Telegram.
- Same-PC loopback OAuth, state and PKCE; minimum youtube.upload and youtube.readonly scopes.
- No automatic browser retry after an API upload may have started: reconcile first to avoid duplicates.
- Private test upload per authorized channel, thumbnail and identity/privacy verification before enabling real uploads.
- Document Google OAuth testing-mode seven-day refresh-token expiry; confirm production/personal configuration before activation.

## Exact channel bindings
| Alias | Channel | Expected YouTube ID |
| main | L&A Sport | UCflwZeNJ0KO6Nb_ca-KBRVg |
| sinhton24h | Camera Sự Thật 24h | UCmEL1aRYLKB4Nb-gX74t3aA |
| giaimaxephang60s | Giải Mã & Xếp Hạng 60s | UCTUE5mNVr4D0Pey3M6AdsYw |
| nhipcongnghe60s | Nhịp Công Nghệ 60s | UCdfHFSmkoxCvvtot88V0FmA |
| loannguyenhn1559 | Frost Chronicles | UCoXQ2uxP_Ldk_0kGiDuieTw |
| locontentai | Lò Content AI | UCSdfOiZ9bvvH17GVutvMxWA |

## Tasks
- [ ] Owner creates Google Cloud project, enables YouTube Data API, configures OAuth audience and Desktop client, saves local JSON. Guide one step at a time.
- [ ] Review this plan before production code changes; owner chooses inline execution or delegates.
- [ ] Tests first: wrong account rejected, stale/missing scopes rejected, encrypted token round trip, state/PKCE mismatch, opt-in routing, unknown upload outcome blocks duplicate fallback.
- [ ] Implement OAuth helper and secure token persistence; reuse existing uploader only where its behavior is safe. Back up touched files before editing.
- [ ] Implement API transport with account locks, durable journal, thumbnails, exact result verification and existing dedup-compatible return fields; leave disabled.
- [ ] Guide consent separately for six channels; verify channels.list mine against expected ID.
- [ ] Private test and reconcile API state per channel; never use a scheduled production asset for the test.
- [ ] Run regression tests, review full change independently, compare live reminders and app health.
- [ ] Activate only verified channels in a publishing-free interval; preserve browser route for other channels; record actual results and remaining blockers.

## Review focus
- Shared Google accounts/Brand Accounts selecting a different channel.
- Token expiry, revoked consent and Google project's testing mode.
- Crash after upload acceptance but before local dedup write.
- API privacy/processing/thumbnail failures; do not report a public post as successful prematurely.
- Shared Chrome locks in legacy runners and consistent expected-channel mappings across transports.

## Current status
2026-12-11 16:40 UTC+7: Google client file absent; zero API-authorized channels. Owner requests step-by-step Google Cloud guidance. No production code or live schedule changed.

## Owner cancellation
2026-12-11: Owner said “thôi đăng thủ công đi hết tiền rồi”. Stop the API migration. Keep the existing Chrome-based publishing path and scheduled jobs unchanged. No production implementation or API activation was performed in this task. Resume only if the owner requests it again.
