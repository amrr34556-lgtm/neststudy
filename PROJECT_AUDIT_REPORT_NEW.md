# StudyNest project audit

**Revision 158d89c · 26 December 2026 · Read-only review**

## 1. Executive Summary

**Hold production rollout for real student data.** The web build, static checks and 27 existing tests passed. A student can nevertheless lose an entire workspace when the API restarts. FastAPI creates new Python stores on startup, including the file store. In an isolated check the same user received a different workspace ID from a second repository. The SQL migrations describe a more complete system than the running API uses.

The next most important issues affect what users can trust. A deletion request has no consumer. Export returned 100 of 101 test subjects. A 60-day-old task counted in a seven-day report. The quiz generator always puts the correct option first. Operator cost limits are saved without changing runtime behavior. These need acceptance tests that follow the data after the initial HTTP response.

The public design is cohesive and the test suite already exercises meaningful service behavior. Keep the existing Next.js, FastAPI, Supabase and worker boundaries. Prioritize connecting them and making incomplete states explicit. No breach or loss in a deployed environment was observed.

**Evidence conventions.** B = observed in automated Chrome, T = test or isolated Python check, S = source inspection, R = conditional risk. Unless specified, findings are S. NOT VERIFIED means no claim of successful live operation. The review covered the tracked tree by inventory, route and source scans, targeted code reading, tests and browser checks. It was not a line-by-line proof of every branch or a click test of every signed-in control. Appendices give reproducible locations and limits.

## 2. Project Architecture

All references are relative to the project root. **W** means `apps/web/`, **A** means `apps/api/app/`, **V** means `apps/api/app/api/v1/`. A route's file in the page table is relative to `apps/web/app/`. Migration numbers M1–M8 map to exact paths in the schema appendix.

- **Web** — Next.js App Router, React 19, TypeScript, Tailwind, class-variance-authority, Lucide, Recharts and Supabase JS. W `app/layout.tsx:1–48` supplies Inter, Manrope, theme, auth and toast contexts. Four shells compose pages. Most private data lives in component state and effects. W `lib/api-client.ts:182–282` handles bearer tokens, typed requests, timeout, errors and 204s. No separate Next API route or server-action layer found.
- **Identity** — Browser Supabase Auth → W `components/auth-provider.tsx:31–88` → GET /me → A `auth/jwt.py:23–114` and `auth/dependencies.py:32–86` → personal workspace bootstrap, membership, profile and admin checks. W `middleware.ts:9–33` conditionally redirects by cookie presence. Theme uses local storage.
- **Services** — FastAPI entry A `main.py:70–168` mounts the versioned router, health checks, CORS and request IDs. Pydantic request models, a repository and several per-domain stores handle operations. A `rag/` covers parsing, chunking, embeddings, hybrid ranking and generation. Redis/Celery worker and scheduler are configured separately. See appendix for HTTP methods.
- **Intended persistence** — Supabase PostgreSQL, pgvector, private Storage, RLS and eight migrations. The application checks dependency health independently of its actual data path. Billing always constructs the sandbox adapter. Supabase handles auth email. No separate notification delivery worker found.
- **Configuration** — W `lib/supabase.ts:5–28` needs public project URL and publishable key for auth. W `lib/api-client.ts:185–190` uses the public API origin. Also review public app origin, edge-auth toggle and development preview switch. A `core/config.py:15–90` covers runtime environment, logging, origins, database and migration connections, JWKS, Redis, Celery, storage limits, AI provider/model/profile/budget and billing. Staging and production require a webhook secret even in the sandbox path (A `main.py:90–91`). No local environment values were used in the report.
- **Delivery** — `infra/docker/` contains API/web images and API/Redis/worker/scheduler Compose references. `infra/scripts/` contains checks, migration and provider smoke scripts. `docs/adr/` records tenancy, boundaries, providers, worker and deployment choices. `PHASE_STATUS.md:157–261` is planning context. Runtime evidence takes precedence. CI is in `.github/workflows/ci.yml`.

## 3. Page-by-Page Audit

Each row is an individual route. Dynamic slots used synthetic path segments, without authenticated records. Status codes describe page delivery only. Priorities apply to the recommendation in the row.

| Route | Source and line | HTTP | Observation and recommendation |
|---|---|---:|---|
| `/auth/callback` | `(auth)/auth/callback/page.tsx:16–39` | 200 | P2 Without a code the callback redirects before confirming a session. Resolve the session or show link failure before onboarding. Test both recovery and confirmation callbacks. |
| `/login` | `(auth)/login/page.tsx:50–61,75–81` | 200 | P2 Password sign-in forwards to the requested destination. The unconfigured warning overflows at 320px (B). Show recovery guidance and wrap technical identifiers. |
| `/register` | `(auth)/register/page.tsx:25–32,60–75,154–164` | 200 | P1 Paid tier appears in the notice but is absent from sign-up and onboarding. Preserve an intended selection separately from entitlements. Link the terms the checkbox asks people to accept. |
| `/reset-password` | `(auth)/reset-password/page.tsx:50–68,92–98` | 200 | P1 Generic API acknowledgement precedes the actual browser email request. Check the provider result and distinguish service failure without disclosing account existence. |
| `/features` | `(public)/features/page.tsx:22–60` | 200 | P1 Advertises subject-specific chat and full export and deletion control. UI offers document or workspace scope and privacy processing is incomplete. Correct the claims until verified. |
| `/` | `(public)/page.tsx:78–110,147–181` | 200 | P3 Primary CTA and How It Works link are present. Keep the clear heading. Consider showing a real excerpt and its citation in the hero. |
| `/pricing` | `(public)/pricing/page.tsx:14–23` | 200 | P1 Yearly Plus navigation works (B). Mark the catalog as preview while checkout is sandboxed, including when the plans request fails. |
| `/app/billing` | `(student)/app/billing/page.tsx:55–104,128–147` | 200 | P2 Only two tier/interval combinations appear and the portal action prints a URL. Label simulations clearly. Keep live payment off pending approval. |
| `/app/chat` | `(student)/app/chat/page.tsx:81–105,133–160,202–224,270` | 200 | P1 Selected sources affect new threads only. Explain scope, reset evidence on thread changes and open the mobile evidence panel when a chip is tapped. |
| `/app/documents/[id]` | `(student)/app/documents/[id]/page.tsx:33–53,69–103` | 200 | P2 Source retrieval has no local failure handling. Chat opens without document scope. Include explicit document context and show retry for failed indexing. |
| `/app/documents` | `(student)/app/documents/page.tsx:42–84,105–126` | 200 | P2 Search and status filters use the first page only. Add navigation, retain filters and handle failed source opening. |
| `/app/documents/upload` | `(student)/app/documents/upload/page.tsx:83–139,250–275` | 200 | P1 Removing an item only filters the UI. Active iteration retains the old queue. Cancel or lock active rows and support retry by upload ID. |
| `/app/flashcards/[id]/review` | `(student)/app/flashcards/[id]/review/page.tsx:22–51,80–89` | 200 | P1 Signed-out review says complete (B). Separate initial, loading, unauthenticated, empty, error and finished states. Lock ratings while saving. |
| `/app/flashcards` | `(student)/app/flashcards/page.tsx:35–70,114–145` | 200 | P1 Manual deck creation ends at an empty deck with no add-card form. Connect the existing card endpoint before directing users to review. |
| `/app/notes` | `(student)/app/notes/page.tsx:39–104,191–228` | 200 | P2 Version checks exist. Deletion is immediate and Markdown is shown as plain text. Provide undo and a safe preview or label the editor as plain text. |
| `/app` | `(student)/app/page.tsx:49–56,118–174` | 200 | P2 Signed-out guidance is helpful. Recent documents are static while subjects are links. Link each document title to its existing reader. |
| `/app/planner` | `(student)/app/planner/page.tsx:43–73,128–164` | 200 | P2 A date becomes 18:00 UTC. Preserve local calendar intent. Add failure feedback and undo for removal. |
| `/app/progress` | `(student)/app/progress/page.tsx:33–66,105–110` | 200 | P1 All three periods report lifetime counts (T). Use actual event timestamps and avoid displaying zeros before loading. |
| `/app/quizzes/[id]/attempt/[attemptId]` | `(student)/app/quizzes/[id]/attempt/[attemptId]/page.tsx:39–77,98–135` | 200 | P1 Choice saves and final submission can overlap. Wait for acknowledged saves before submission. Reject stale responses and show pending changes. |
| `/app/quizzes/[id]/results/[attemptId]` | `(student)/app/quizzes/[id]/results/[attemptId]/page.tsx:42–55,73–97` | 200 | P2 Retry has no pending or error state. Handle attempt creation failure and unavailable source links without losing results. |
| `/app/quizzes/new` | `(student)/app/quizzes/new/page.tsx:48–77,109–130` | 200 | P1 Difficulty is stored without influencing generation. Requested count can silently shrink. Disclose actual count and validate quality before starting. |
| `/app/settings` | `(student)/app/settings/page.tsx:49–63,78–119,244–269` | 200 | P1 Parallel profile/preferences writes can partially succeed. Exports are partial and deletion is unprocessed. Report each outcome and keep request status. |
| `/app/subjects/[id]` | `(student)/app/subjects/[id]/page.tsx:52–57,75–103` | 200 | P2 Upload carries the subject ID. Listed documents lack reader links and the empty copy omits PPTX. Link titles and use the shared format list. |
| `/app/subjects` | `(student)/app/subjects/page.tsx:46–52,136–164,320–331` | 200 | P2 Add pagination, cancel stale searches and catch failed edit saves with the dialog still open. |
| `/onboarding` | `(student)/onboarding/page.tsx:45–60,126–155` | 200 | P2 At 320px the primary action extends beyond the screen (B). Stack actions and preserve the skip link. Explain how to sign in if session is absent. |
| `/admin/ai-usage` | `admin/ai-usage/page.tsx:53–75,85–135` | 200 | P1 Operator can update a cap record but enforcement is absent. Show effective settings and distinguish estimates from measured usage. |
| `/admin/documents-jobs` | `admin/documents-jobs/page.tsx:37–56,81–94` | 200 | P2 Failed jobs expose retry. Show the returned status, lock the row and handle rejection instead of relying only on reload. |
| `/admin` | `admin/page.tsx:29–68` | 200 | P2 A login warning coexists with zero counts. Hide metrics until authorized data arrives and provide a return-to-admin sign-in link. |
| `/admin/subscriptions` | `admin/subscriptions/page.tsx:36–57,75–85` | 200 | P2 Reconcile operates on local sandbox state. Explain the source, handle errors and display the resulting plan. |
| `/admin/users` | `admin/users/page.tsx:42–64,72–142` | 200 | P2 Search and reason-gated status change exist. Empty table has no explanation when signed out (B). Separate denied, empty and pending states and prevent duplicate changes. |
| `/dev/components` | `dev/components/page.tsx:5–12` | 404 | Production gate returned expected 404 (B). Keep the showcase gated. Development-only interactions NOT VERIFIED. |

## 4. Complete UI/UX Audit

The shared indigo palette, readable headings, restrained card borders and consistent button hierarchy work well on the public page. The 320px screenshots showed a legible four-line headline and stacked actions. The most consequential design flaws occur when the layout runs out of space or when data is unavailable.

| Priority | Evidence | Change and acceptance check |
|---|---|---|
| P2 | B 320px onboarding action row overflows its own width by 76px. Billing's first upgrade button crosses the card edge by about 8px. W `components/ui/button.tsx:6–20` forces nowrap. W `styles/globals.css` clips horizontal overflow. | Use full-width stacked CTAs on small screens, allow wrapping and test at 200% text sizing. Both labels and focus rings must be visible. |
| P2 | B 320px W `components/shells/student-shell.tsx:99–124` and `admin-shell.tsx:107–127` place three theme controls beside truncated titles. The AI settings title needs 107px more than its slot. Chat, library and other titles also truncate. | Collapse theme selection into the drawer or one labeled control, shorten redundant prefixes and let the title wrap. Keep the desktop rail. |
| P2 | B Unconfigured login and registration alerts have inner text about 101px wider than the available space. W `app/(auth)/login/page.tsx:73–81` and `register/page.tsx:86–106`. | Use a user-facing availability message and wrap diagnostic names on development builds. |
| P2 | B Mobile drawer Tab sequence reaches the page behind the drawer after Get Started. W `components/ui/drawer.tsx:24–71`. S `dialog.tsx:26–65` restores focus but does not confine it. Inline close callbacks also retrigger its effect on rerender. | Use a stable open lifecycle, contain focus, make background inert, restore trigger focus, cap panel height and scroll the content. Test typing repeatedly into destructive confirmations. |
| P2 | S W `components/ui/tabs.tsx:29–65` and chat lines 165–181. Tab semantics lack a complete arrow-key navigation pattern. W `app/(student)/app/notes/page.tsx:210–217` edit textarea lacks a label. | Add roving focus, associated tab panels and persistent form labels. Link inline field errors to inputs. Verify with keyboard and screen reader. |
| P3 | W `components/ui/table.tsx:8` contains horizontal scroll. Admin data at narrow widths was empty. Progress uses a 280px minimum inside padded cards. | Verify populated tables and chart labels with long values. Keep actions reachable and reduce inner minimum widths where needed. Actual populated overflow NOT VERIFIED. |
| P3 | W `app/layout.tsx:20–28` supplies a shared browser title across student and admin pages. Repeated tabs are hard to distinguish. | Add page-specific metadata through server wrappers, retaining the brand suffix. |

At 480, 481, 768, 769, 1024, 1366 and 1440px the automated bounding-box check found no further viewport crossings in the sampled element types. This does not establish contrast compliance, text fit inside every box, touch ergonomics or animation smoothness. Reduced-motion CSS, skip links and focus styles are present. No new decorative navigation is needed.

## 5. Buttons & Interaction Audit

This table groups failing or incomplete controls with the same cause. Exact page paths are in §3. The control index lists additional sites, including working and unverified controls.

| Page/Component | Element | Current Behavior | Expected Behavior | Problem | Recommended Fix |
|---|---|---|---|---|---|
| Public menu | Tab after last link | Focus leaves modal (B) | Stay inside | Background operable | P2 contain focus and restore on Escape |
| Pricing → register | Choose tier | Correct query and notice (B), then discarded | Retain intent | No continuation | P1 carry validated choice through onboarding without granting access |
| Registration | Terms checkbox | Requires acceptance, no linked policy | Review before accepting | Uninformed choice | P2 link approved text and version |
| Recovery | Send link | Acknowledges even if provider returns error | Honest service status | False assurance | P1 handle provider result and retries |
| Onboarding | Continue | Clipped at 320 (B) | Entire CTA visible | Fixed single row | P2 stack actions |
| Dashboard and subject | Document rows | Static title | Open reader | Extra library search | P2 link by document ID |
| Subjects, documents and pickers | Next page | Absent | Access full corpus | 20-item default | P1 pass limit and offset through client |
| Subjects | Save changes | Uncaught rejection | Retain edits and explain | Failure appears inert | P2 catch and lock save |
| Upload | Trash, retry | Hides row, ignores failed items on next run | Stop or retry that item | Queue snapshot still processes removed work | P1 cancel session, abort PUT and use explicit retry |
| Document | Open source, chat | Async window.open and unscoped link | Open source reliably, ask about this file | Popup may be blocked, scope lost | P2 accessible download link, handle failures, carry document ID |
| Document | Retry indexing | Only admin UI provides retry | Recover failed item | Student endpoint unused | P2 surface eligible retry and poll job |
| Chat | Source checkboxes, New chat | Only creation captures IDs | Show effective scope | Later changes look active | P1 mark as new-thread choices or create scoped thread explicitly |
| Chat | Thread, citation chip | Updates IDs without clearing old evidence or selecting mobile panel | Correct current excerpt visible | Old or hidden evidence | P1 reset state and switch panels |
| Chat | Feedback, New chat | No local rejection feedback | Retry safely | Unhandled failures | P2 catch, preserve prompt and show status |
| Notes and tasks | Trash | Immediate DELETE | Recover accidental removal | No undo | P2 confirm or provide reversible delete |
| Flashcards | Add card | Missing after creating manual deck | Populate deck | Review cannot begin meaningfully | P1 front/back form → POST cards |
| Review | 1–4 keys and rating buttons | Concurrent ratings can advance twice | One decision per card | Fresh timestamp on each call | P1 single pending action and stable key |
| Quiz | Difficulty and count | Stored label, count capped by chunks | Match requested practice | Output misleading | P1 validate generator and preview count |
| Quiz | Select, Submit, Retry | Independent requests | Save before grading | Race and duplicate attempt risk | P1 serialize saves, await before submit, lock retry |
| Progress | 7/30/90 days | Request changes, aggregation does not (T) | Filter by period | Misleading totals | P1 use dated events |
| Settings | Export and Confirm deletion | Subset download and memory-only receipt | Complete export and traceable purge | Incomplete privacy workflow | P1 durable job, manifest and receipt |
| Settings | Sign out | Local state clears regardless of returned provider error | Confirm sign-out outcome | Session may reappear | P2 check result before redirect |
| Billing | Upgrade, Manage Billing Portal | Toast only | Clearly marked simulation or real navigation | URL unused or displayed as text | P2 rename to preview while sandboxed |
| Admin | Save cap | Saves audit settings | Enforce cap | No runtime consumer | P1 wire enforcement or make read-only |
| Admin | Suspend, retry, reconcile | Await then reload | Per-row acknowledgement | Rejections and repeats poorly handled | P2 pending lock, reason and actionable failure |

## 6. Icons & AI-Looking Elements Audit

Lucide is consistent across shells. No strong evidence of unnecessary sparkle, wand, emoji, fake user counts or decorative AI badges was found in production JSX. AI chat and citations are core product features. The following are editorial judgments unless the underlying behavior is demonstrated.

| Priority and need | Location | Existing element and concern | Recommended replacement |
|---|---|---|---|
| P3 optional | W `app/(public)/page.tsx:78–118` | White desk illustration shows stationery but no evidence workflow | Use a permission-cleared product crop showing a cited answer and its source in Next Image. Keep the owl. |
| P3 optional | W `components/shells/auth-shell.tsx:24–38,66` | Shield and repeated infrastructure assurances compete with the sign-in task | Keep one Lucide ShieldCheck with concise privacy information and a policy link. |
| P2 necessary | W `app/(public)/pricing/page.tsx:18`, `lib/plans-config.ts:44–78` and `components/pricing-catalog.tsx:46–78` | Upgrade, priority queue and AI quiz claims outrun implementation. A checkmark suggests delivery. | Use the existing Badge for preview, retain Lucide Check only for supported features and describe current practice mode. |
| P2 necessary | W `app/(student)/app/progress/page.tsx:49–66,105–106` | “No fabricated hours” and “Verifiable study completions” sound defensive and imply verified time filtering | Use “Recorded activity” and show the actual measured period after fixing aggregation. |
| P1 necessary | V `study_tools.py:758–783` → quiz attempt | Repeated passage prompt and two generic negatives make correct answers predictable | Vary question types, generate plausible alternatives and shuffle while keeping stable option IDs. Validate against evidence. |
| P2 necessary | V `study_tools.py:565–588` → review | “Key concept #” and copied excerpts resemble unfinished cards | Label excerpt mode, use a heading-based prompt, and distinguish it from validated generated recall cards. |
| P2 necessary | W `app/(student)/app/documents/upload/page.tsx:250–257` | Trash2 means removal even on finished uploads, where it only dismisses the row | Use Lucide X with “Dismiss result” for finished rows and an explicit Cancel action for active uploads. |
| P2 necessary | W `app/(student)/app/documents/[id]/page.tsx:83–100` | Failed status shares warning styling with pending jobs | Use the existing error Badge and Lucide CircleAlert for failure, plus Retry where available. |
| P3 optional | W `components/shells/student-shell.tsx:34,56` | HelpCircle suggests help. Quizzes selection drops on attempts and results because the match starts at /new. | Use Lucide ClipboardList and match the entire quizzes subtree. |
| P3 optional | W `components/brand-logo.tsx:22–34` and W `public/images/` | Repeated logo alt beside brand text, missing favicon (B 404) | Use empty alt when adjacent text names the link. Supply an approved owl icon in the App Router icon convention. |
| P3 optional | W `components/dev-components-showcase.tsx:135` | Phase reference in placeholder chart | Keep engineering copy only in the gated gallery. No production redesign needed. |

## 7. Frontend Audit

- **P1 — Distinguish missing data from success.** W `components/auth-provider.tsx:31–70` collapses /me failures to null. Several actions use a token for disabled state but require a workspace ID in the handler, e.g. billing lines 77 and 128. An authenticated user can see apparently live buttons that return immediately. Expose profile loading, retry and denied states, disable until both prerequisites exist, and discard obsolete hydration results.
- **P1 — Prevent stale content.** W chat lines 81–85 swallow history errors and apply whichever response finishes last. Lines 133–145 append replies to the currently rendered array even after navigation. Key messages by conversation, invalidate old requests, clear stale citations and retain failed prompts. W subjects lines 43–61, documents lines 39–54 and admin users lines 38–52 similarly need request ordering and debounced search.
- **P2 — Handle unsuccessful mutations consistently.** W notes lines 39–76 and 101–104, flashcards 35–70, planner 32–73, quizzes/new 33–77, billing 55–104 and admin writes have unguarded async operations. Use shared pending/error behavior and stable operation IDs for retryable writes. Preserve drafts. W settings lines 49–63 should report partial success or use one transaction.
- **P2 — Preferences are only partly connected.** Onboarding saves level, response style and goal. V `chat.py:324–347` builds generation from question and evidence without those options. W settings lines 33–56 omit the daily goal although onboarding says it is changeable. Apply supported preferences or clarify their scope.
- **P2 — Failure and empty states.** W notes lines 210–228 display raw Markdown. Quiz results line 97 links to a source ID that can outlive a deleted document. Provide a safe renderer or explicit plain-text mode and a source-unavailable state. Avoid inserting untrusted HTML.
- **P3 — Maintainability.** W `lib/api-client.ts` centralizes transport, but pages independently declare many response models and URLs. Generate response types from FastAPI's schema for the actively changing billing, study and admin flows. Split stateful chat, subjects and settings by workflow where it helps test races. No blanket component rewrite warranted.

## 8. Backend & API Audit

### Runtime and data processing

1. **P0 — Persistence.** A `main.py:93–112` constructs `StudyNestRepository`, `InMemoryStorageAdapter`, chat, study, planner, quota, audit and sandbox billing stores. A `db/repository.py:40–57` holds dictionaries and sets. A `integrations/storage.py:63–76` stores the bytes. T A new repository produced a different personal workspace for the same synthetic user. Restart, replica changes and rolling deploys can strand data and reset suspensions, plans and audit history. Implement transactional PostgreSQL repositories and private storage behind the existing boundaries. Reject production startup with volatile adapters. Capture any existing in-memory state before retiring a running instance. Verify two replicas, cold restart and restore.
2. **P1 — Ingestion path.** W upload lines 96–127 → V `documents.py:140–214,233–303` → A `services/ingestion.py:25–201`. The API validates file size, type and content, hashes bytes, creates a revision and job, then calls ingestion directly. Duplicate detection reports a related document after creating a new record. The UI ignores that information. No automatic deduplication policy should be assumed. Show a duplicate warning and allow intentional reuse.
3. **P1 — Worker disconnect.** A `tasks/ingestion.py:35–39` creates new empty adapters and cannot find API jobs. A `tasks/celery_app.py:27–34` routes ingestion separately while `infra/docker/compose.prod.yml:41` and `compose.dev.yml:38` listen only to default. Beat has an empty schedule. After persistence, publish via the job outbox, consume the correct queue and retry bounded transient errors. Return accepted jobs and let the UI poll. Today it maps every non-ready response to failure, so change both ends together.
4. **P1 — Timeouts and responsiveness.** W `lib/api-client.ts:185,244–282` defaults to 15 seconds. A `rag/embeddings.py:63–76` makes sequential synchronous calls with 20-second timeouts. A `rag/providers.py:142,210,246` uses synchronous 30-second clients. Async handlers can block unrelated requests, and a client timeout can precede a successful write. Move CPU work to workers, use bounded async provider calls, persist operation IDs and expose status. V `chat.py:467–505` produces six-word SSE chunks only after generation completes. The UI uses the ordinary endpoint. Measure time to first useful token before claiming streaming.
5. **P1 — Retrieval and generation.** A `main.py:41–67,98–104` silently selects deterministic generation or embeddings when configuration is absent. A `rag/retrieval.py:85–122` judges semantic mode from the profile, so deterministic vectors may receive real-model treatment. A `rag/embeddings.py:24–39,57–74` lists multiple profiles but the live embedding client targets Gemini. Validate provider/profile compatibility, distinguish mock data, reject unsupported combinations and surface degraded mode. Never mix embedding spaces in one index.
6. **P1 — Source fidelity.** V `study_tools.py:283–302,385–414` reduces chunks to tuples then substitutes ordinal pages, synthetic chunk IDs and an “active” revision. Only six chunks reach the summary prompt. Unlike V `chat.py:331–348`, there is no equivalent citation filtering in this path. Retain original revision/page/section IDs and verify each reference before exposing source claims. Label partial coverage or aggregate over the whole selected material. Validate fallback card counts and nonempty pairs.
7. **P1 — Quiz integrity.** V `study_tools.py:755–802,813–825,925–951` always places the excerpt first, preserves option order, records difficulty as metadata and caps output to available chunks. This permits high marks without demonstrating knowledge. Distractors need to be plausible and source-specific, with validation, stable randomized snapshots, difficulty criteria and tests for answer-position diversity.
8. **P1 — Progress and privacy.** V `planner.py:209–249` reads all workspace tasks/attempts/notes and a lifetime review counter. Days and timezone only appear in output. Store timestamped review events and use local window boundaries. Lines 251–275 mark an export complete with two metadata lists capped at 100. Lines 277–end return 202 and a queued notice after writing a dictionary. A `tasks/` has no privacy consumer. Build resumable export and deletion jobs, with an explicit scope, counts, retention exceptions, receipt, status and error recovery. Disable misleading promises until available.
9. **P1 — Billing and quotas.** V `chat.py:317–323,401–408` reserves, commits or releases questions. No corresponding subject/document/storage enforcement appears in V `workspaces.py:170–204` or `documents.py:140–196,233–303`. A `services/quotas.py:75–93` keys buckets by workspace and metric only, so a persistent process never rolls the month. Use transactional usage records and period keys, distinct stock limits and monthly limits, with reconciliation on delete and plan changes. Billing provider choice in A `core/config.py:61` does not switch the adapter in `main.py:110`. Keep the sandbox until approved.
10. **P1 — Billing event consistency.** V `billing.py:179–220` verifies raw signatures, then coerces event fields and records deduplication before applying the event and quota. Interrupted processing can leave a recorded event without its effects. Use a typed provider-specific event schema and a transactional event state machine. Test stale, repeated and interrupted delivery against durable state.
11. **P1 — Administration.** Only test code calls A `db/repository.py:128–136` to grant admins. No startup loader for M1 platform admins was found. V `admin.py:46–60,333–395` stores settings apart from the actual router. Its provider defaults differ from A `core/config.py:51–58`. The monthly cap, allowed model list and signup setting have no observed enforcement path. Load persisted grants, audit privileged writes, expose effective configuration and enforce each advertised control at its responsible service. Browser registration goes directly to Supabase.
12. **P2 — Deployment.** `infra/docker/web.Dockerfile` runner copies package, dependencies and .next but omits public. Both JPG originals are required. Copy public into the runner and test actual image URLs in the built container. `compose.prod.yml:16–34` sets production without explicitly forwarding the required webhook configuration. Use the deployment secret manager and verify startup with the effective configuration. A `core/health.py:74–108` checks Auth configuration presence rather than a live exchange. Include adapter mode, schema readiness and worker availability in release checks.

### Performance and operational quality

- **P2** A `rag/retrieval.py:71–122` loads up to 500 ready documents before intersecting IDs, iterates chunks and sorts two rankings in Python. An older explicitly selected document can disappear outside the cutoff. Filter by workspace and selected IDs first. Use the declared lexical/vector indexes with bounded candidates and test recall before switching.
- **P2** V `workspaces.py:148–165` counts documents per subject, V `documents.py:408–435` returns all text chunks, V `admin.py:150–180,221–246` scans all users/documents and looks up metadata per document. A `db/repository.py:650–660` scans embedding keys for each deleted chunk. Batch aggregates, page large collections, bound previews and delete by indexed revision. Measure query plans and p95 with realistic corpora.
- **P2** W `lib/api-client.ts:376–387,462–472` omits pagination parameters even though V `workspaces.py:134–166` and `documents.py:326–346` return total/limit/offset. Add a shared paged picker and verify record 21 and the last record after search.
- **P3** Production build reported 103 kB shared first load, 199 kB chat and 326 kB progress. Progress alone adds 135 kB route code. Lazy-load the chart after summary content if profiling confirms benefit. The logo source is 276,116 bytes for a 36px slot and hero 429,570 bytes. Check delivered Next Image variants before optimizing originals. W `tsconfig.tsbuildinfo` is tracked generated state. Exclude it in a future maintenance change.

## 9. Database Audit

**54 declared public tables across eight SQL migrations. No database was opened or modified.** All statements here concern definitions. Applied versions, actual grants, duplicate rows, backups and query timings remain NOT VERIFIED.

| Area | Review and action |
|---|---|
| M1 identity | Profile, workspace, membership, preferences and platform roles use identity references and membership helpers. Map bootstrap to one transaction with stable user/workspace uniqueness. Test concurrent first sign-in. |
| M2–M6 relationships, P1 | Composite foreign keys use unqualified ON DELETE SET NULL while workspace_id is required. Examples M2:45, M3:29–30,88, M4:44,76,129, M5:22–23 and M6:26,44. Default behavior clears all referencing columns. Deletes with surviving children can therefore fail. A `db/repository.py:360–369` instead detaches just the subject. Use a supported column-specific action or explicit transactional detach, preserving tenant identity. Test subject, folder, revision, model-run and document removal. See [PostgreSQL foreign-key behavior](https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-FK). |
| M3 and M7 indexing | Revisions, pages, chunks, sessions, ingestion jobs, outbox, embedding profiles and fixed 1536/768-dimensional tables have lexical GIN and vector HNSW support. Map runtime profile strings to SQL UUIDs explicitly and enforce active revision consistency. The current dictionaries never exercise those indexes. |
| M4–M5 study history | Persist conversation scopes, messages, hits, citations and feedback atomically with provenance. Preserve version-checked note updates (V `study_tools.py:440–462`), immutable attempts and idempotent review events. Test deleted-source indicators after reconnect. |
| M6 usage and privacy | Tasks, daily metrics, deletion requests, plans, invoices, quota, usage, idempotency and audit structures exist. Connect them to jobs and transactions. No evidence that support tickets or sessions require new UI simply because tables exist. |
| M8 storage, P1 before rollout | Lines 14–19 omit the PPTX MIME type accepted by A `rag/parsers.py:15,95–113` and W upload lines 15,198. Bucket path convention lines 31–51 matches A `db/repository.py:451`. Align the allowlist and test private upload and deletion for every supported format. |
| Migration operations, P2 | `infra/scripts/apply_migrations.py:31–65` records versions and checksums and commits per migration. Preserve applied history. Add forward migrations, run clean install and upgrade tests in disposable CI, verify repeat runs, serialized migration execution and restore drills. |

## 10. Security Audit

Defensive implementation review and existing tests only. No active probing of deployed systems, credential testing, exploit attempts or live log inspection. No confirmed compromise. Severity describes potential impact, not evidence of exploitation.

| Severity | Evidence and impact | Recommended control |
|---|---|---|
| High · P1 | A `rag/providers.py:210–211,246–247` and `rag/embeddings.py:63–70` put provider credentials in request URLs. A `core/logging.py:10–25` sets root logging, with INFO default. [HTTPX logging](https://www.python-httpx.org/logging/) can include request URLs. Actual retention NOT VERIFIED. | Use supported credential headers, sanitize transport and access logs including signed URLs, verify with synthetic markers and review any confirmed exposure under incident procedures. |
| High · P1 | A `auth/dependencies.py:66–76` checks admin membership. A `db/models.py:14` lists three roles, but V `admin.py:182,249,307,354` uses a common guard for sensitive changes. Intended role boundaries NOT VERIFIED. Suspensions and audit entries are volatile. | Define a least-privilege action matrix with the owner, persist roles and audit events, and add denial tests per role before provisioning real staff. |
| High · P1 | W `middleware.ts:19–28` relies on cookie hints when enabled. W `lib/supabase.ts:12–28` uses browser persistence without an observed cookie bridge. Default signed-out shells rendered in Chrome. Enabling the guard may misdirect valid sessions. Shell visibility alone does not show data access. | Synchronize an SSR-compatible session or use a consistent client guard, continue authoritative API verification, test refresh, callback, logout, suspension and admin denial. |
| High · P1 | W `app/(auth)/reset-password/page.tsx:52–66` ignores the email provider's returned error. V `account.py:232–244` only returns a generic notice. A `core/rate_limit.py` is process-local. No comparable shared throttling found for costly work. | Keep neutral replies, provide service-level retry feedback, apply shared request limits and provider-side mail controls, and measure delivery failures. |
| High · P1 | V `documents.py:196–213` reads the entire body before checking actual size. Parsing and storage consume process resources. | Bound request size at ingress and during streaming, constrain archive expansion, parsing time and worker memory, expire abandoned uploads and test limits with safe fixtures. |
| Medium · P2 | W `next.config.ts:3–12` permits inline scripts and eval, and its connect list does not follow a separate custom API domain. A custom deployment can lose API access under [CSP connect-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src). | Generate exact allowed origins at build time, align CORS, use nonces or hashes for the theme bootstrap and test production policy in report-only mode first. |
| High maintenance priority · P1 | W `package-lock.json` and `apps/api/uv.lock` advisory findings below. Critical npm labels were on test tooling. | Upgrade compatible patched versions in a separate approved change, rerun both dependency scopes, CI and browser workflows. Assess reachability before assigning deployment impact. |

**Existing controls.** A `auth/jwt.py:65–80` checks audience, expiry and subject with JWKS and issuer when configured. A `auth/dependencies.py:41–86` verifies active account and membership. V `billing.py:179–188` checks webhook signatures. A `main.py:114–136` restricts CORS and adds headers. W `app/layout.tsx:35–43` injects a static theme script. Study text reviewed is rendered through JSX text nodes. Bearer requests differ from automatically attached cookie credentials. Reassess CSRF if moving write authentication to cookies. SQL-backed CRUD, deployed RLS, XSS resistance across all states, token revocation and production header behavior are NOT VERIFIED.

**Dependency checks.** npm audit reported 7 affected package entries, including transitive effects. Moderate — next and @vitest/mocker. High — jsdom, parse5 and postcss. Critical — tinypool and vitest. Omitting development dependencies left next and postcss. Consult the returned [PostCSS advisory](https://github.com/advisories/GHSA-qx2v-qp2m-jg93), [parse5 advisory](https://github.com/advisories/GHSA-wp8c-jm64-5g84), [Vitest advisory](https://github.com/advisories/GHSA-82fw-gwwq-j7x9) and [Tinypool advisory](https://github.com/advisories/GHSA-5gmw-xhrv-c9v3). uv audit found one advisory in 66 packages, [pytest temporary-directory handling](https://nvd.nist.gov/vuln/detail/CVE-2025-71176), 8.4.2 with 9.0.3 listed as fixed. These are registry matches, not seven distinct production vulnerabilities. No upgrades applied.

## 11. Feature Completion Matrix

COMPLETE is limited to the narrow behavior actually verified. All RAM-backed rows inherit the persistence blocker. BACKEND ONLY identifies an API without corresponding UI, without implying that a new screen is necessary.

| Feature | Frontend | Backend | Database | Status | Missing Work |
|---|---|---|---|---|---|
| Mobile menu to pricing and yearly Plus registration link | B navigated | Plans 200 | Static catalog | COMPLETE | Keep regression test |
| Light/dark/system preferences | B dark reload, T three modes | N/A | Browser storage | COMPLETE | No server requirement implied |
| Registration, confirmation, login, logout | Form validation B | Supabase SDK, JWT tests | External auth | NOT VERIFIED | Actual mail, callback, refresh and sign-out |
| Recovery | Request and update | Notice + SDK | External auth | PARTIALLY COMPLETE | Provider failure and expired links |
| Onboarding, preferences | Form, skip, settings | /me and onboarding tested | RAM | PARTIALLY COMPLETE | Persist and apply preferences |
| Workspace name update | No caller identified | PATCH workspace | RAM | BACKEND ONLY | Confirm whether student rename is intended |
| Dashboard and subject CRUD | Search, archive, edit | T CRUD, isolation | RAM | PARTIALLY COMPLETE | Full lists and document links |
| Folder organization | No route identified | No folder CRUD identified | M2 | NOT VERIFIED | Schema alone is insufficient to infer a requirement |
| Upload and library | Queue, filters, preview | T local ingestion | RAM objects | PARTIALLY COMPLETE | Durable storage, cancellation, paging |
| Distributed indexing | No polling | Fresh worker repository | M3 unused | BROKEN | Shared state, dispatch and queue consumer |
| Document metadata editing and user job retry | No corresponding controls found | PATCH document, POST retry | RAM | BACKEND ONLY | Expose supported actions where useful |
| Chat, feedback, citations | Threads and chips | T retrieval and abstention | RAM | PARTIALLY COMPLETE | Scope, history races, real provider evaluation |
| Subject chat, delete thread, SSE | No integrated controls found | V chat | RAM | BACKEND ONLY | Align subject scope with Features, assess other needs |
| Live Gemini/OpenAI | Generic chat | Adapters and fallback | External | NOT VERIFIED | Model availability, cost and quality |
| Notes and summaries | CRUD, generate | T note version checks and study flow | RAM | PARTIALLY COMPLETE | Provenance, edit failures and safe preview |
| Manual cards | Deck creation only | POST /decks/{deck_id}/cards | RAM | BACKEND ONLY | Card entry form |
| Generation and spaced review | Generate, reveal, rate | Due dates and ratings | RAM | PARTIALLY COMPLETE | Guard repeats and false completion |
| Difficulty selector | Select control | Value recorded only | RAM | UI ONLY | Make difficulty affect content |
| Quiz generation, attempt, grading, retry | Present | Snapshot and grading | RAM | PARTIALLY COMPLETE | Distractors, pending saves and count |
| Planner | Add, toggle, remove | Task CRUD | RAM | PARTIALLY COMPLETE | Timezone and recovery |
| Date-filtered progress | 7/30/90 | Lifetime totals | RAM | BROKEN | Event history and range filtering |
| Full workspace export | JSON download | Metadata only | RAM | BROKEN | Complete paginated manifest and files |
| Account deletion processing | Confirmation and notice | Request record only | RAM | MISSING | Durable purge consumer and status |
| Sandbox subscription and invoices | Partial interval choices | T simulated events | RAM | PARTIALLY COMPLETE | Reconciliation and durable event effects |
| Live payments | Explicitly disabled | Sandbox selected | External | NOT VERIFIED | Commercial approval and provider integration |
| Entitlements | Usage bars | Chat only, no rollover | RAM | BROKEN | Plan enforcement and period transitions |
| Admin access and operations | Five pages | T seeded roles, status, audit | RAM | PARTIALLY COMPLETE | Durable provisioning and role policy |
| Runtime AI limits | Cap editor | Detached settings | RAM | BROKEN | Enforce and show effective values |
| Health and delivery | No separate UI required | T readiness, liveness, smoke | Checks only | PARTIALLY COMPLETE | Container, worker and dependency readiness |

## 12. Testing Results

**Method.** Git reported a clean working tree before the review. The audit used a temporary archive of HEAD with installed dependencies, no copied local environment files and no live database commands. Git inventory counted 165 tracked files, including the existing report. Source inventories found 31 Next page files, 83 application HTTP handlers and 54 declared tables. No fixes or migrations were executed.

| Check | Result | Scope and qualification |
|---|---|---|
| W npm run typecheck | PASS | tsc --noEmit |
| W npm run lint | PASS | No ESLint errors/warnings. next lint itself reported deprecation. Plan CLI migration. |
| W npm run test | PASS | 9/9 across three files. Themes, pricing toggle, dialog Escape, tabs, redirect helper and API client response/error/abort. Node 26 warned about experimental localStorage. |
| W npm run build | PASS on isolated rerun | Next 15.5.31 generated 29 static outputs plus dynamic routes. A cross-drive dependency junction first caused webpack resolution failure. A physical dependency copy fixed the harness without source changes. The temporary parent had another lockfile, causing a root inference warning. |
| API ruff check . | PASS | No violations |
| API mypy app | PASS | 41 source files, strict configuration |
| API python -B -m pytest -q | PASS | 18/18 in 9.19s. Starlette warned about the HTTPX TestClient dependency transition. |
| npm audit, npm audit --omit=dev, uv audit --locked | FINDINGS | See §10. The pytest fix falls outside `apps/api/pyproject.toml:22`, so test compatibility before raising the upper bound. |
| Headless Chrome production route sweep | 30 HTTP 200, 1 expected 404 | 31 paths × 8 widths = 248 layout checks within loaded pages. Each had an h1 including the 404 page. No uncaught page exception captured in sweep. |
| Additional Chrome checks | Mixed | 375px drawer → pricing → yearly → Plus opened the expected registration query. At localhost:3000 with local test API, plans returned 200 and selected tier appeared. Empty registration showed four field errors. Dark mode survived reload. Drawer Tab escaped. Signed-out review claimed completion. |
| Network and assets | Mixed | Initial plans call failed while API was offline. A second temporary origin was excluded by default CORS. Both are harness conditions. At configured origin plans worked. Logo and hero originals returned 200, favicon 404. Gallery 404 expected. |
| Python in-memory checks | Four discrepancies | Same synthetic identity across two repositories produced different workspace IDs. A bucket with an expired period retained 25 consumed. One task created and completed 60 days earlier counted as 1 in both 7- and 90-day summaries. Export included 100 of 101 subjects. These checks exercised Python objects directly, without SQL. |

API tests included tenant isolation, JWT failures, suspended accounts, reset notices, admin RBAC and headers, dashboard and pagination, upload/deduplication/deletion, parser/chunker behavior, deterministic retrieval, citation handling, SSE, study tools, planner, sandbox billing, quotas, health and eager Celery smoke. CI currently runs only `tests/unit` for Python. Expand `.github/workflows/ci.yml` to include existing integration/security suites and separate disposable database tests. Local Node 26 differs from CI Node 22. No clean dependency reinstall was asserted.

**Browser limits.** Widths were 320, 480, 481, 768, 769, 1024, 1366 and 1440 CSS pixels. Automated geometry compared visible controls, links, headings, images and selected text elements to the viewport, excluding intentional scroll containers. A second 320px pass checked inner overflow. Six screenshots were visually reviewed at 320px, covering home, onboarding, progress, billing, chat and admin users. This is Chromium desktop emulation. It does not cover physical devices, Safari, Firefox, full zoom/contrast audits, assistive technology or every animation.

**NOT VERIFIED.** Authenticated browser interactions with real records, live registration and inbox recovery, production sessions and revocation, every button under every role, external provider outputs, merchant billing, deployed logs, dependency reachability, SQL installation, existing data quality/duplicates, RLS behavior, real Storage, Redis, cross-process Celery, image builds, deployment rollback, load and memory measurements. The suite and isolated checks cannot replace those checks. No assertions about private account contents or production incidents are made.

## 13. Prioritized Bug List

| Order | Priority | Finding | Evidence | Acceptance criterion |
|---|---|---|---|---|
| 1 | P0 Critical | Application state and uploads vanish with process replacement | §8.1 T/S | Same IDs, files, permissions and history across replicas, restart and restore |
| 2 | P1 High | Partial export and unprocessed deletion | §8.8 T/S | Export reconciles with all records, purge reaches verified terminal state |
| 3 | P1 High | Credential logging risk, broad staff permissions, advisory exposure | §10 R/S | Sanitized logs, approved role matrix, patched or documented dependency disposition |
| 4 | P1 High | Admin provisioning, detached controls, session and recovery inconsistencies | §8.11, §10 | Genuine role survives reload, cap is enforced, provider outage handled |
| 5 | P1 High | SQL detach and storage format mismatches | §9 S | Linked parent deletes preserve workspace, PPTX round trip works |
| 6 | P1 High | Indexing cannot cross processes, long calls can block API | §8.2–5 S | Independent worker finishes a queued upload, client reconnects and displays result |
| 7 | P1 High | Quota rollover and billing consistency | §8.9–10 T/S | Correct plan across retries and period boundary |
| 8 | P1 High | Wrong progress periods, quiz predictability, false review success | §§3,8 B/T/S | Dated fixtures, varied valid answers and accurate review states |
| 9 | P1 High | Corpus access, scope, missing manual card entry and summary provenance | §§5,7,8 S | Select item 21, verify correct source, create and review manual card |
| 10 | P2 Medium | Mobile clipping, focus, stale requests, false empty states and deployment gaps | §§4,7,8 B/S | Keyboard, small viewport, failed request and container checks pass |
| 11 | P3 Low | Page titles, naming, branding assets, generated file and chart costs | §§4,6,8 | Distinct titles, clear labels, valid icon and measured asset budgets |

## 14. Recommended Implementation Roadmap

- **Phase A — Critical bugs and security.** Preserve any running state, gate unsafe deployment modes and establish shared identity, document and private storage adapters first. Address logging, dependency maintenance, recovery and staff permissions. Resolve composite-key deletion behavior before writing production data. Gate release on restart and restore tests.
- **Phase B — Broken and incomplete functionality.** Wire the outbox and worker, cancellation, status and retry. Complete privacy jobs, quota rollover and billing reconciliation. Fix dated activity, quiz generation, review state, manual cards, pagination, chat scope and summary evidence. Pair each change with a regression test from §13.
- **Phase C — Frontend and UI/UX.** Introduce consistent auth, pending, empty, error and retry states. Repair mobile actions, drawer focus and dialog lifecycle. Add safe document links and confirmation or undo. Validate using long titles, populated tables and slow connections.
- **Phase D — Backend and database improvements.** Finish durable event history and reporting, query pagination, batch metadata, indexed retrieval, migration checks, worker monitoring and restore drills. Baseline query plans before adding indexes. Core persistence and required constraints already belong in Phase A.
- **Phase E — AI-looking design replacement and icon cleanup.** Correct public promises immediately where they affect consent or payment. After functionality stabilizes, use product evidence in marketing, distinguish simulation and excerpt mode, and align status and navigation icons. Keep the brand.
- **Phase F — Performance, accessibility and final polish.** Run all suites in CI, add authenticated cross-browser journeys and keyboard/screen-reader checks, measure provider latency, bundle and memory behavior, test the production images, then rehearse rollback. Require owner approval before any live merchant activation.

## 15. Final Project Health Assessment

Qualitative audit estimates out of 100, not certified measurements. Scores reflect production readiness, observed behavior and uncertainty. A high score in one area cannot offset a data-loss blocker.

| Category | Score | Basis |
|---|---:|---|
| Frontend quality | 70 | Consistent typed components and successful build, uneven request coordination |
| Backend quality | 49 | Good route separation and tests, volatile state and blocking operations |
| UI/UX quality | 68 | Clear public hierarchy and common controls, mobile clipping and misleading states |
| Feature completeness | 48 | Broad workflows, missing persistence, incomplete study and privacy actions |
| Database quality | 43 | Substantial schema design, unconnected runtime and unresolved delete behavior |
| Security | 52 | Useful JWT, tenancy and header controls, role and operational risks, live enforcement unverified |
| Performance | 51 | Manageable shared JS, heavy chart route, sequential embedding and repeated scans |
| Overall maintainability | 63 | Type checks and modular boundaries, large route modules, duplicated contracts and partial CI |

**Release decision** — retain as a development or sandbox build until the persistence and privacy gates pass. This report authorizes no changes.

## Appendix A. HTTP inventory

Paths include application prefixes. Line numbers mark decorators. A path in this list means a route was declared. Individual endpoint behavior beyond the recorded tests is NOT VERIFIED. Framework documentation routes are excluded.

| Module under apps/api/app | Method and path | Handler |
|---|---|---|
| api/v1/account.py:97 | GET `/api/v1/me` | get_me |
| api/v1/account.py:127 | PUT `/api/v1/me` | update_me |
| api/v1/account.py:149 | GET `/api/v1/me/preferences` | get_my_preferences |
| api/v1/account.py:166 | PATCH `/api/v1/me/preferences` | patch_my_preferences |
| api/v1/account.py:193 | POST `/api/v1/onboarding` | submit_onboarding |
| api/v1/account.py:232 | POST `/api/v1/auth/password-reset-request` | request_password_reset |
| api/v1/account.py:246 | GET `/api/v1/admin/ping` | admin_ping |
| api/v1/admin.py:120 | GET `/api/v1/admin/overview` | admin_overview |
| api/v1/admin.py:150 | GET `/api/v1/admin/users` | admin_list_users |
| api/v1/admin.py:182 | POST `/api/v1/admin/users/{user_id}/status` | admin_update_user_status |
| api/v1/admin.py:221 | GET `/api/v1/admin/documents` | admin_list_documents_metadata |
| api/v1/admin.py:249 | POST `/api/v1/admin/jobs/{job_id}/retry` | admin_retry_job |
| api/v1/admin.py:287 | GET `/api/v1/admin/subscriptions` | admin_list_subscriptions |
| api/v1/admin.py:307 | POST `/api/v1/admin/billing/{workspace_id}/reconcile` | admin_reconcile_billing |
| api/v1/admin.py:333 | GET `/api/v1/admin/settings` | admin_get_settings |
| api/v1/admin.py:354 | PATCH `/api/v1/admin/settings` | admin_update_settings |
| api/v1/admin.py:398 | GET `/api/v1/admin/audit` | admin_list_audit_logs |
| api/v1/billing.py:54 | GET `/api/v1/plans` | list_plans |
| api/v1/billing.py:88 | GET `/api/v1/workspaces/{workspace_id}/billing/subscription` | get_subscription |
| api/v1/billing.py:112 | GET `/api/v1/workspaces/{workspace_id}/billing/usage` | get_usage |
| api/v1/billing.py:127 | GET `/api/v1/workspaces/{workspace_id}/billing/invoices` | list_invoices |
| api/v1/billing.py:147 | POST `/api/v1/workspaces/{workspace_id}/billing/checkout` | create_checkout |
| api/v1/billing.py:160 | POST `/api/v1/workspaces/{workspace_id}/billing/portal` | create_portal |
| api/v1/billing.py:171 | POST `/api/v1/billing/webhooks/{provider}` | ingest_billing_webhook |
| api/v1/chat.py:200 | GET `/api/v1/workspaces/{workspace_id}/conversations` | list_conversations |
| api/v1/chat.py:225 | POST `/api/v1/workspaces/{workspace_id}/conversations` | create_conversation |
| api/v1/chat.py:270 | GET `/api/v1/conversations/{conversation_id}/messages` | list_messages |
| api/v1/chat.py:284 | POST `/api/v1/conversations/{conversation_id}/messages` | send_message |
| api/v1/chat.py:412 | POST `/api/v1/messages/{message_id}/feedback` | submit_feedback |
| api/v1/chat.py:428 | GET `/api/v1/citations/{citation_id}/source` | get_citation_source |
| api/v1/chat.py:454 | DELETE `/api/v1/conversations/{conversation_id}` | delete_conversation |
| api/v1/chat.py:467 | POST `/api/v1/conversations/{conversation_id}/messages/stream` | stream_message |
| api/v1/documents.py:140 | POST `/api/v1/workspaces/{workspace_id}/uploads` | create_upload_session |
| api/v1/documents.py:196 | PUT `/api/v1/storage/upload` | upload_signed_object |
| api/v1/documents.py:216 | GET `/api/v1/storage/download` | download_signed_object |
| api/v1/documents.py:233 | POST `/api/v1/uploads/{upload_id}/complete` | complete_upload |
| api/v1/documents.py:305 | DELETE `/api/v1/uploads/{upload_id}` | cancel_upload |
| api/v1/documents.py:320 | GET `/api/v1/workspaces/{workspace_id}/documents` | list_documents |
| api/v1/documents.py:348 | GET `/api/v1/documents/{document_id}` | get_document |
| api/v1/documents.py:357 | PATCH `/api/v1/documents/{document_id}` | update_document |
| api/v1/documents.py:375 | DELETE `/api/v1/documents/{document_id}` | delete_document |
| api/v1/documents.py:390 | GET `/api/v1/documents/{document_id}/source-url` | get_document_source_url |
| api/v1/documents.py:408 | GET `/api/v1/documents/{document_id}/text` | get_document_extracted_text |
| api/v1/documents.py:436 | GET `/api/v1/documents/{document_id}/jobs` | list_document_jobs |
| api/v1/documents.py:465 | GET `/api/v1/jobs/{job_id}` | get_job_status |
| api/v1/documents.py:490 | POST `/api/v1/jobs/{job_id}/retry` | retry_job |
| api/v1/planner.py:102 | GET `/api/v1/workspaces/{workspace_id}/tasks` | list_tasks |
| api/v1/planner.py:127 | POST `/api/v1/workspaces/{workspace_id}/tasks` | create_task |
| api/v1/planner.py:166 | PATCH `/api/v1/tasks/{task_id}` | update_task |
| api/v1/planner.py:197 | DELETE `/api/v1/tasks/{task_id}` | delete_task |
| api/v1/planner.py:209 | GET `/api/v1/workspaces/{workspace_id}/progress` | get_progress |
| api/v1/planner.py:251 | POST `/api/v1/account/export` | request_data_export |
| api/v1/planner.py:277 | POST `/api/v1/account/deletion` | request_account_deletion |
| api/v1/router.py:26 | GET `/api/v1/info` | api_info |
| api/v1/study_tools.py:307 | GET `/api/v1/workspaces/{workspace_id}/artifacts` | list_notes |
| api/v1/study_tools.py:333 | POST `/api/v1/workspaces/{workspace_id}/artifacts` | create_note |
| api/v1/study_tools.py:371 | POST `/api/v1/workspaces/{workspace_id}/summaries/generate` | generate_summary |
| api/v1/study_tools.py:440 | PATCH `/api/v1/artifacts/{artifact_id}` | update_note |
| api/v1/study_tools.py:476 | DELETE `/api/v1/artifacts/{artifact_id}` | delete_note |
| api/v1/study_tools.py:503 | GET `/api/v1/workspaces/{workspace_id}/decks` | list_decks |
| api/v1/study_tools.py:515 | POST `/api/v1/workspaces/{workspace_id}/decks` | create_deck |
| api/v1/study_tools.py:540 | POST `/api/v1/workspaces/{workspace_id}/decks/generate` | generate_deck |
| api/v1/study_tools.py:602 | POST `/api/v1/decks/{deck_id}/cards` | add_card |
| api/v1/study_tools.py:637 | GET `/api/v1/decks/{deck_id}/due` | get_due_cards |
| api/v1/study_tools.py:663 | POST `/api/v1/cards/{card_id}/review` | review_card |
| api/v1/study_tools.py:721 | GET `/api/v1/workspaces/{workspace_id}/quizzes` | list_quizzes |
| api/v1/study_tools.py:743 | POST `/api/v1/workspaces/{workspace_id}/quizzes/generate` | generate_quiz |
| api/v1/study_tools.py:830 | POST `/api/v1/quizzes/{quiz_id}/attempts` | start_quiz_attempt |
| api/v1/study_tools.py:857 | GET `/api/v1/attempts/{attempt_id}` | get_quiz_attempt |
| api/v1/study_tools.py:869 | PUT `/api/v1/attempts/{attempt_id}/answers/{question_id}` | save_quiz_answer |
| api/v1/study_tools.py:925 | POST `/api/v1/attempts/{attempt_id}/submit` | submit_quiz_attempt |
| api/v1/study_tools.py:951 | GET `/api/v1/attempts/{attempt_id}/results` | get_quiz_results |
| api/v1/workspaces.py:95 | GET `/api/v1/workspaces` | list_workspaces |
| api/v1/workspaces.py:107 | GET `/api/v1/workspaces/{workspace_id}` | get_workspace |
| api/v1/workspaces.py:117 | PATCH `/api/v1/workspaces/{workspace_id}` | update_workspace |
| api/v1/workspaces.py:128 | GET `/api/v1/workspaces/{workspace_id}/subjects` | list_subjects |
| api/v1/workspaces.py:170 | POST `/api/v1/workspaces/{workspace_id}/subjects` | create_subject |
| api/v1/workspaces.py:204 | GET `/api/v1/workspaces/{workspace_id}/subjects/{subject_id}` | get_subject |
| api/v1/workspaces.py:232 | PATCH `/api/v1/workspaces/{workspace_id}/subjects/{subject_id}` | update_subject |
| api/v1/workspaces.py:267 | DELETE `/api/v1/workspaces/{workspace_id}/subjects/{subject_id}` | delete_subject |
| api/v1/workspaces.py:281 | GET `/api/v1/workspaces/{workspace_id}/dashboard` | get_dashboard |
| main.py:140 | GET `/healthz` | healthz |
| main.py:153 | GET `/readyz` | readyz |

## Appendix B. UI source index

Files relative to apps/web. Each number marks a JSX opening tag. A repeated component can render many controls. Lucide entries are imports, including icons assigned through navigation arrays. This lexical inventory complements the interaction findings. Dynamic branches, native browser controls and every icon placement were not individually exercised.

| File | Control and form sites | Lucide imports |
|---|---|---|
| app/(auth)/auth/callback/page.tsx | Link 51 | — |
| app/(auth)/login/page.tsx | form 72 · Input 87,108 · Link 104,125 · Button 119 | — |
| app/(auth)/register/page.tsx | form 88 · Input 108,123,139 · input 151 · Button 164 · Link 170 | — |
| app/(auth)/reset-password/page.tsx | form 114,149 · Input 121,134,157 · Button 144,169 · Link 175 | — |
| app/(public)/features/page.tsx | Link 95,98 | BarChart3, BookMarked, CalendarDays, FileSearch, HelpCircle, Layers, Lock, MessageSquareQuote |
| app/(public)/layout.tsx | — | — |
| app/(public)/page.tsx | Link 86,93,147,174,180 | ArrowRight, BookMarked, FileSearch, FileUp, HelpCircle, Layers, MessageSquareQuote, ShieldCheck |
| app/(public)/pricing/page.tsx | — | — |
| app/(student)/app/billing/page.tsx | Button 128,131,138 | — |
| app/(student)/app/chat/page.tsx | button 167,221,267 · Button 187,280,289,313 · input 200 · form 305 · Input 306 | MessageSquarePlus, Send, ThumbsDown, ThumbsUp |
| app/(student)/app/documents/[id]/page.tsx | Link 63,74 · Button 69 | ArrowLeft, ExternalLink, MessageSquareText |
| app/(student)/app/documents/page.tsx | Input 103 · Select 113 · option 118,119,120,121 · Link 126,140,163 · Button 186,194,218,221 · Dialog 211 | ExternalLink, FileText, FileUp, Search, Trash2 |
| app/(student)/app/documents/upload/page.tsx | Select 167 · option 172,174 · input 194 · Button 202,249,267 · Link 264 | CheckCircle2, FileUp, Trash2, UploadCloud |
| app/(student)/app/flashcards/[id]/review/page.tsx | Link 89 · Button 116,119,122,125,131 | — |
| app/(student)/app/flashcards/page.tsx | Input 83,113 · Select 88 · option 93,95 · Button 100,118 · Link 144 | Layers, Play, Plus |
| app/(student)/app/notes/page.tsx | form 119 · Input 120 · textarea 126,212 · Button 133,153,187,199,219,222 · Select 141 · option 146,148 | FileText, Pencil, Plus, Trash2 |
| app/(student)/app/page.tsx | Link 51,103,107,111,124,139 | FileText, FileUp, FolderOpen, Plus |
| app/(student)/app/planner/page.tsx | form 84 · Input 85,92 · Select 100 · option 105,106,107 · Button 110,158 · button 131 | CheckCircle2, Circle, Plus, Trash2 |
| app/(student)/app/progress/page.tsx | Select 59 · option 64,65,66 | — |
| app/(student)/app/quizzes/[id]/attempt/[attemptId]/page.tsx | button 95 · Button 115,132,135 · Dialog 121 | — |
| app/(student)/app/quizzes/[id]/results/[attemptId]/page.tsx | Button 73 · Link 74,77,96 | — |
| app/(student)/app/quizzes/new/page.tsx | form 91 · Input 92,118 · Select 97,109 · option 102,104,114,115,116 · Button 127,148 | ClipboardCheck, Play |
| app/(student)/app/settings/page.tsx | form 135 · Input 140,150,264 · Select 160,177 · option 167,168,169,170,184,185,186,187 · Button 192,219,223,232,251,254 · ThemeSwitcher 206 · Dialog 244 | Download, Trash2 |
| app/(student)/app/subjects/[id]/page.tsx | Link 52,56 | ArrowLeft, FileUp |
| app/(student)/app/subjects/page.tsx | Input 134,261,273,337,342 · Select 145,284 · option 150,151,152,289,290,291,292,293,294 · input 156 · Button 164,184,188,215,227,235,298,301,315,318,358,361 · Link 200 · Dialog 250,308,351 · form 256 | Archive, FolderOpen, Pencil, Plus, Search, Trash2 |
| app/(student)/onboarding/page.tsx | form 71 · Input 78,127,137 · Select 90,108 · option 97,98,99,100,115,116,117,118 · Link 149 · Button 152 | — |
| app/admin/ai-usage/page.tsx | form 107 · Input 108,115 · Button 121 | — |
| app/admin/documents-jobs/page.tsx | Button 91 | — |
| app/admin/page.tsx | — | — |
| app/admin/subscriptions/page.tsx | Button 83 | — |
| app/admin/users/page.tsx | Input 71,140 · Button 99,127,130 · Dialog 116 | — |
| app/dev/components/page.tsx | — | — |
| app/layout.tsx | — | — |
| components/auth-provider.tsx | — | — |
| components/brand-logo.tsx | Link 15 | — |
| components/dev-components-showcase.tsx | Button 39,42,54,55,125,154,157 · Input 73,79 · Select 86 · option 87,88,89 · Tabs 114 · Dialog 147 | FolderOpen |
| components/pricing-catalog.tsx | button 89,102 · Link 178 | Check |
| components/shells/admin-shell.tsx | Link 48,68 · BrandLogo 86 · Drawer 97 · Button 109 · ThemeSwitcher 123 | Activity, ArrowLeft, Cpu, CreditCard, FileCog, Menu, ShieldAlert, Users |
| components/shells/auth-shell.tsx | BrandLogo 21,49 · ThemeSwitcher 52 | ShieldCheck, Quote, FileCheck2 |
| components/shells/public-shell.tsx | BrandLogo 29,119 · Link 35,54,57,85,95,102,126,129,132,135 · ThemeSwitcher 53,63 · Button 64 · Drawer 77 | Menu |
| components/shells/student-shell.tsx | Link 58 · BrandLogo 84 · Drawer 89 · Button 101 · ThemeSwitcher 121 | BarChart3, BookMarked, CalendarDays, CreditCard, FileText, FolderOpen, HelpCircle, Layers, LayoutDashboard, Menu, MessageSquareText, Settings |
| components/theme-provider.tsx | — | — |
| components/theme-switcher.tsx | button 25 | Monitor, Moon, Sun |
| components/ui/alert.tsx | — | AlertCircle, AlertTriangle, CheckCircle2, Info |
| components/ui/badge.tsx | — | — |
| components/ui/button.tsx | button 37 | — |
| components/ui/card.tsx | — | — |
| components/ui/chart-frame.tsx | — | — |
| components/ui/dialog.tsx | Button 78 | X |
| components/ui/drawer.tsx | Button 62 | X |
| components/ui/empty-state.tsx | — | — |
| components/ui/form-error.tsx | — | AlertCircle |
| components/ui/input.tsx | input 10 | — |
| components/ui/select.tsx | select 10 | — |
| components/ui/skeleton.tsx | — | — |
| components/ui/skip-link.tsx | a 3 | — |
| components/ui/table.tsx | — | — |
| components/ui/tabs.tsx | button 36 | — |
| components/ui/toast.tsx | button 77 | CheckCircle2, Info, X, AlertCircle |

## Appendix C. Schema inventory

Line numbers mark CREATE TABLE statements. These are declared relations, not a live catalog.

| ID | File | Relations and lines |
|---|---|---|
| M1 | supabase/migrations/20261226000100_baseline_and_identity.sql | profiles 33, workspaces 57, workspace_members 81, user_preferences 104, platform_admins 129 |
| M2 | supabase/migrations/20261226000200_subjects_and_folders.sql | subjects 9, folders 35 |
| M3 | supabase/migrations/20261226000300_documents_ingestion_and_pgvector.sql | documents 11, document_revisions 43, document_pages 92, document_chunks 107, upload_sessions 132, ingestion_jobs 149, job_outbox 178, embedding_profiles 195, workspace_embedding_config 225, chunk_embeddings_e001 235 |
| M4 | supabase/migrations/20261226000400_rag_chat_and_citations.sql | model_runs 8, conversations 31, conversation_sources 50, messages 61, retrieval_runs 82, retrieval_hits 98, citations 112, chat_feedback 134 |
| M5 | supabase/migrations/20261226000500_study_tools.sql | study_artifacts 8, artifact_sources 29, notes 38, flashcard_decks 49, flashcards 58, flashcard_review_state 72, flashcard_review_events 86, quizzes 100, quiz_questions 111, quiz_options 127, quiz_attempts 139, quiz_answers 157 |
| M6 | supabase/migrations/20261226000600_planner_progress_and_billing.sql | study_tasks 10, study_sessions 32, study_daily_metrics 47, data_deletion_requests 61, plans 73, plan_prices 83, billing_customers 94, subscriptions 105, workspace_entitlements 122, billing_webhook_events 133, invoices 147, quota_buckets 160, usage_events 173, idempotency_records 189, audit_logs 204, support_tickets 220 |
| M7 | supabase/migrations/20261226000700_gemini_embeddings_and_triggers.sql | chunk_embeddings_e002_gemini 25 |
| M8 | supabase/migrations/20261226000800_storage_bucket_rls.sql | Storage bucket and policies |

## Appendix D. Repository coverage

Git inventory at the audited revision. Counts include metadata, generated tracked files, tests, docs and assets. Paths were enumerated, not all given equal manual review. No secrets, dependency directories or local caches are reproduced.

- `.` — 6
- `.github/workflows` — 1
- `apps/api` — 2
- `apps/api/app` — 2
- `apps/api/app/api` — 1
- `apps/api/app/api/v1` — 10
- `apps/api/app/auth` — 3
- `apps/api/app/core` — 6
- `apps/api/app/db` — 3
- `apps/api/app/integrations` — 3
- `apps/api/app/rag` — 6
- `apps/api/app/services` — 3
- `apps/api/app/tasks` — 4
- `apps/api/tests/integration` — 4
- `apps/api/tests/security` — 2
- `apps/api/tests/unit` — 2
- `apps/web` — 12
- `apps/web/app` — 1
- `apps/web/app/(auth)/auth/callback` — 1
- `apps/web/app/(auth)/login` — 1
- `apps/web/app/(auth)/register` — 1
- `apps/web/app/(auth)/reset-password` — 1
- `apps/web/app/(public)` — 2
- `apps/web/app/(public)/features` — 1
- `apps/web/app/(public)/pricing` — 1
- `apps/web/app/(student)/app` — 1
- `apps/web/app/(student)/app/billing` — 1
- `apps/web/app/(student)/app/chat` — 1
- `apps/web/app/(student)/app/documents` — 1
- `apps/web/app/(student)/app/documents/[id]` — 1
- `apps/web/app/(student)/app/documents/upload` — 1
- `apps/web/app/(student)/app/flashcards` — 1
- `apps/web/app/(student)/app/flashcards/[id]/review` — 1
- `apps/web/app/(student)/app/notes` — 1
- `apps/web/app/(student)/app/planner` — 1
- `apps/web/app/(student)/app/progress` — 1
- `apps/web/app/(student)/app/quizzes/[id]/attempt/[attemptId]` — 1
- `apps/web/app/(student)/app/quizzes/[id]/results/[attemptId]` — 1
- `apps/web/app/(student)/app/quizzes/new` — 1
- `apps/web/app/(student)/app/settings` — 1
- `apps/web/app/(student)/app/subjects` — 1
- `apps/web/app/(student)/app/subjects/[id]` — 1
- `apps/web/app/(student)/onboarding` — 1
- `apps/web/app/admin` — 1
- `apps/web/app/admin/ai-usage` — 1
- `apps/web/app/admin/documents-jobs` — 1
- `apps/web/app/admin/subscriptions` — 1
- `apps/web/app/admin/users` — 1
- `apps/web/app/dev/components` — 1
- `apps/web/components` — 6
- `apps/web/components/shells` — 4
- `apps/web/components/ui` — 16
- `apps/web/lib` — 4
- `apps/web/public/images` — 2
- `apps/web/styles` — 1
- `apps/web/tests` — 4
- `docs` — 2
- `docs/adr` — 5
- `infra/docker` — 4
- `infra/scripts` — 4
- `supabase` — 1
- `supabase/migrations` — 9
