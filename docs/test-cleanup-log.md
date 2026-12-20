# Test cleanup log

A record of tests removed from Imagi's suites and why. Each pass adds a dated
section, newest first. A test is removed only when it is for a feature that no
longer exists, repeats another test without adding a case, or checks nothing
that can catch a bug (for example, only that fixed marketing copy renders).
Tests that cover core behavior, base cases, edge cases and limits stay.

## 2026-12-20

Weekly pass over main from cd2ec63 to 11f3b86 (PRs about 322 to 401). One
backend test removed; nothing else qualified.

### Redundant (1 backend)

- `Imagi/Build/tests/test_model_defaults.py`
  `NewThreadsUseTheDefaultsTests.test_without_saved_defaults_threads_start_on_luna_fast_at_extra_high`:
  repeats `test_helper_tools.py`
  `ThreadDefaultsTests.test_luna_fast_on_extra_high_by_default_whatever_the_coordinator_runs_on`
  (same OpenAI key setting, same Sonnet coordinator, same dispatch, same three
  checks on model, effort and speed).

### Left in place for now

- The `auth_template` tests that mirror `Auth/tests.py`: the template ships to
  people's apps, so the mirror is on purpose.
- New homepage copy tests: the copy was just chosen.
- Regression guards for the removed status line and badge.

## 2026-12-13, later: Sell, Marketing and Operate removed

Before: frontend 676 tests, backend 1,180 (5 skipped). After: frontend 653,
backend 1,026 (5 skipped). The three business tools were deleted, so their
tests went with them; 2 backend tests were added for the migration that drops
their tables.

### Deleted feature (156 backend, 23 frontend)

Backend:
- `Imagi/Sell/tests.py`: all 75 tests (products, checkout, orders, Stripe
  Connect settings, the storefront API and its webhook).
- `Imagi/Marketing/tests.py`: all 37 tests (contacts, campaigns, Twilio
  sending and inbox, ad connections).
- `Imagi/Operate/tests.py`: all 37 tests (uptime checks, page views, ledger,
  invoices, tasks).
- `Imagi/Build/tests/test_reencrypt_secrets.py`: all 7 tests. The command
  re-encrypted the tools' stored keys after a secret-key change; nothing
  encrypted is left, so the command and `imagi/encryption.py` are gone too.

Frontend:
- `marketing/components/__tests__/GoogleAdPreview.spec.ts` (4) and
  `marketing/stores/__tests__/marketing.spec.ts` (3).
- `operate/views/__tests__/OperateDashboard.spec.ts` (4).
- `sell/stores/__tests__/sell.spec.ts` (4) and `sell/utils/__tests__/ui.spec.ts` (2).
- `shared/components/__tests__/ToolWorkspaceShell.spec.ts` (6): the frame the
  three tools sat in, removed with them.

Changed, not removed: `ToolCategoryCard.spec.ts` and `ProjectHub.spec.ts` now
check Build plus a stand-in tool, since Build is the only module on the hub;
`About.spec.ts` and `Legal.spec.ts` no longer expect the tools' Beta label,
copy or Twilio; `test_migrate_locked.py` no longer expects the re-encrypt step
at boot.

## 2026-12-13

Before: frontend 702 tests, backend 1,191 (5 skipped). After: frontend 676,
backend 1,180 (5 skipped). 37 fewer tests: 34 removed and 3 pairs merged into
one test each.

### Deleted feature (2, backend)

- `Payments/tests.py` `FreeTierWeeklyCapTests.test_the_old_unlimited_switch_no_longer_lifts_the_cap`:
  the `FREE_TIER_UNLIMITED` setting is no longer read anywhere, and the body
  repeats `test_refused_over_weekly_allowance`.
- `Imagi/Build/tests/test_migrate_locked.py` `test_boot_never_wipes_accounts_even_with_the_old_cutoff_set`:
  `WIPE_USERS_JOINED_BEFORE` is no longer read anywhere;
  `test_other_backends_just_migrate` already pins the boot commands.

### Redundant (6 backend, 11 frontend)

Backend:
- `Payments/tests.py` `FreeTierWeeklyCapTests.test_the_weekly_allowance_is_free_s_only_limit`:
  same checks as `PlanRegistryTests.test_no_plan_limits_projects` and
  `UsageWindowTests.test_weekly_is_the_only_window`.
- `Payments/tests.py` `FreeTierWeeklyCapTests.test_spend_older_than_a_week_frees_up`:
  same 7-day boundary as `UsageWindowTests.test_event_older_than_a_week_counts_nowhere`.
- `Imagi/Build/tests/test_agents.py` `InitialBuildAgentTests.test_chat_keeps_web_search`:
  covered by `test_helper_tools` `test_coordinator_and_threads_get_both_helpers`.
- `Imagi/Build/tests/test_agents.py` `AgentStreamEndpointTests.test_rejects_run_while_project_has_one_in_flight`:
  covered by `test_task_worktrees` `BusyGuardMatrixTests.test_second_canonical_run_is_rejected`.
- `Imagi/ProjectManager/tests.py` `InitialBuildServiceTests.test_prompt_leaves_out_the_how_it_works_section_when_blank`:
  covered by `FounderBriefTests.test_leaves_the_section_out_when_blank`.
- `Imagi/Build/tests/test_prebuilt_auth.py` `TemplateParityTests.test_template_tests_target_the_generated_app`:
  a string check on the template's tests; the generated-project run of those
  tests (`ScaffoldWiringTests`) would fail on the same mistake.

Frontend:
- `build/components/__tests__/ChatConversation.spec.ts`, 7 dispatch-card cases
  that repeat `DispatchCard.spec.ts` on the component itself (starting job,
  sign-off once complete, whole summary, empty summary, finished subagent,
  parallel take, blocked question). The wiring cases stay.
- `build/components/molecules/chat/__tests__/DispatchCard.spec.ts`
  "stopped > offers Try again and Discard": merged into "offers a stopped
  subagent another go".
- `build/stores/__tests__/agentStore.spec.ts`: the retired `minimal` and `none`
  effort cases merged into one.
- `build/components/__tests__/BuilderSidebarChat.spec.ts` "queues questions
  only; finished and stopped threads stay in the chat": covered by agentStore's
  "queues only questions and picks".
- `home/views/__tests__/Home.spec.ts`: two cases that split one Spotlight/theme
  check merged into one.

### Low value (3 backend, 15 frontend)

Backend:
- `Payments/tests.py` `FreeTierWeeklyCapTests.test_free_allowance_is_twenty_dollars_a_week`:
  pins the number 20, which `test_every_plan_keeps_frees_weekly_ai_allowance`
  already pins.
- `Payments/tests.py` `MoveExistingAccountsToFreeMigrationTests`: a one-off data
  migration (0006) that has already run.
- `Auth/tests.py` `SignEveryoneOutMigrationTests`: a one-off data migration
  that has already run (its exclusion in the template parity test is gone too).

Frontend, checks that only match fixed marketing copy and break on every copy
edit:
- `home/components/organisms/sections/__tests__/IntroSection.spec.ts` (whole file, 2)
- `DeploySection.spec.ts` "says deploying is still being built"
- `OpenSection.spec.ts` "names what sets Imagi apart", "shows open source, your own AI accounts and simple deploys"
- `HeroSection.spec.ts` "leads with the headline…", "says what Imagi does today…"
- `ClosingSection.spec.ts` "closes on the same prompt the hero opens with"
- `home/views/__tests__/About.spec.ts`: 4 heading and row-title list cases
- `payments/views/__tests__/PricingView.spec.ts`: plan bullet copy, taglines and the h1 copy

### Left in place for now

- About 25 old-preview tests pinned to `PREVIEW_V2=False`: remove at the
  preview v2 cutover, together with that code.
- Legacy code tests (site-apps migration, legacy sidecar delete, the
  delete-all-users command): remove when that code goes.
- `SandboxActiveTests` (5): skipped unless run as root with the preview user.
