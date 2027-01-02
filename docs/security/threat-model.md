# Threat model

What is protected, from whom, and which test fails if a defence is removed. Clinical hazards are in the
[risk register](../risk-register.md); where data goes is in [data flow](../data-flow.md). To report a hole, use
[SECURITY.md](../../SECURITY.md), not a public issue.

## What is protected

| Asset | Harm if lost |
|---|---|
| Pictures and scans | They show somebody's body and may carry their name |
| Worklist cases (labels, answers, outcomes) | Somebody's suspected or confirmed cancer is disclosed |
| Accounts, sessions and API keys | An attacker reads another account's cases |
| Model files | Answers change without anybody noticing |

A picture sent for analysis is held in memory and never written to disk, stored or logged. Report text, scan folders
and photographs of lab slips are read in the browser and are not sent at all.

## Trust boundaries

```mermaid
flowchart LR
  subgraph device["The clinician's device"]
    files["Reports, scan folders, lab photographs"] --> page["Web app"]
  end
  page ==>|"one picture, a few answers"| proxy["Proxy"]
  hospital(["Hospital software"]) ==>|"TLS, API key"| proxy
  subgraph private["Private network"]
    proxy --> api["API and models"]
    api --> data[("Database and cache")]
  end
  release(["Model release"]) -->|"checksum committed in git"| build(["Image build"])
  build ==> api
```

This is the compose and Terraform layout: the database and cache are on an internal network, the API publishes no
port and only the proxy does. The one-container image (`Dockerfile.vercel`) has no proxy of its own: the API also
serves the pages and relies on the host for TLS.

## The risk that matters most

**A wrong answer that is believed.** No server setting defends against a clinician trusting a picture model too much.
Defences: the app never says a person does not have cancer; it answers "unsure" instead of guessing; pictures of the
wrong kind are turned away; each model card states results on a source the model never saw, and where it fails; a
case stays open until a person records what it turned out to be.

## Threats and defences

| Threat | Defence | Test |
|---|---|---|
| SQL injection | SQLAlchemy bound parameters only; typed, bounded input | `test_sql_injection_in_login` |
| Cross-site scripting | React renders text only; Content-Security-Policy without `unsafe-eval` or inline script (WebAssembly only, for the text reader) | `test_security_headers`, `test_the_page_policy_lets_the_text_reader_run_and_nothing_looser`, `test_the_proxy_sends_the_same_page_policy` |
| Cross-site request forgery | Bearer tokens; the refresh cookie is `SameSite=Strict` and needs a custom header | `test_refresh_needs_the_csrf_header`, `test_refresh_cookie_flags` |
| A crafted picture | PNG and JPEG only; the size is checked before pixels are unpacked; byte and pixel limits | `test_a_file_that_is_not_a_usable_picture_is_explained`, `test_oversized_bodies_are_refused` |
| A crafted PDF or scan folder | Read in the browser only; the page policy forbids `eval` | code review, `npm audit` |
| Patient details leaving in a shared scan folder | Identifiers, private tags included, are written over in the copy | web test "writes over the patient's details, also private and nested ones, and nothing else" |
| Forged or altered tokens | Fixed algorithm; issuer, audience and expiry checked | `test_forged_tokens_are_rejected` |
| Stolen refresh token | Single use, stored hashed; reuse ends every session, except in the shared demo, where one visitor would sign out all the rest | `test_reusing_a_refresh_token_ends_every_session`, `test_a_reused_demo_token_ends_no_one_elses_visit` |
| Password guessing | Argon2id; limits per address and account, shared by replicas; identical errors | `test_login_is_rate_limited`, `test_unknown_user_and_wrong_password_look_the_same`, `test_every_instance_counts_sign_in_attempts_together` |
| Stolen password | Optional authenticator code (TOTP), each used once; secret encrypted at rest | `test_sign_in_asks_for_a_code_and_takes_each_once`, `test_the_secret_is_encrypted_at_rest_and_the_demo_cannot_use_it` |
| Leaked API key | Can only analyse and estimate, never read the worklist; stored as a keyed hash; deletable at once | `test_a_key_is_shown_once_and_cannot_manage_the_account`, `test_an_api_key_can_analyse_but_not_read_the_worklist` |
| Reading another account's cases, administrators included | Every query is filtered by owner on the server | `test_each_account_sees_only_its_own_cases_administrators_included`, `test_one_account_cannot_touch_anothers_case` |
| A stolen database | Case labels are encrypted at rest | `test_case_labels_are_not_readable_in_the_database` |
| Privilege escalation | Role checked on the server; unknown fields refused | `test_analyst_cannot_use_admin_routes`, `test_mass_assignment_is_rejected` |
| Floods and huge requests | Per-address and per-user limits (and the proxy's); 6 MB body cap, checked again after unpacking | `test_a_small_body_that_unpacks_to_a_huge_one_is_refused`, `test_sign_ups_are_rate_limited`, `loadtest/` |
| Tampered model file | ONNX, NPZ without pickles and JSON only; SHA-256 checked on download and at start; no upload route | `test_a_changed_model_file_is_refused`, `ml/tests/test_get_models.py` |
| Path traversal | Static files are served only from inside the web folder | `test_nothing_outside_the_web_folder_or_internal_is_served` |
| Information leaks | Errors never repeat the input or show a stack trace; answers about a patient travel in a header, not the address; `/metrics` not public; API docs off in production | `test_validation_problems_are_sentences_that_never_repeat_the_input`, `deploy/smoke_test.py` |
| Forged or replayed single sign-on | Only the hospital provider's signed ID token signs anyone in: asymmetric algorithms only, keys from the provider's published set (fetched again when it rotates), issuer, audience, expiry and nonce checked; a signed ten-minute state cookie binds the browser that started sign-in and PKCE its code exchange; codes are never put in logs | `test_callback_without_the_browser_cookie_is_refused`, `test_callback_with_a_mismatched_state_is_refused`, `test_a_token_signed_by_another_key_is_refused`, `test_an_unsigned_or_symmetric_token_is_refused`, `test_a_token_meant_for_someone_else_or_out_of_date_is_refused`, `test_a_multi_audience_token_needs_this_app_as_authorized_party` |
| Server-side request forgery | The server contacts only the configured sign-in provider's published addresses, checked against that issuer; https only in production; no user-supplied address is ever fetched | `test_discovery_must_match_the_configured_issuer_and_use_https_in_production`, `test_incomplete_or_unsafe_single_sign_on_settings_are_refused` |
| A hospital archive used to reach other servers, or leaking patient details | The archive address comes only from server settings (http(s) only, https in production, no credentials, query or fragment); request addresses are built from validated DICOM unique identifiers and that base; redirects are refused; search terms and identifiers travel in request bodies, never addresses; failures become fixed sentences; answers are size-limited and pictures must be PNG or JPEG; logs and audit rows hold no patient name, ID or UIDs | `test_incomplete_or_unsafe_archive_settings_are_refused`, `test_bad_identifiers_never_reach_the_archive`, `test_search_finds_studies_and_keeps_patient_details_out_of_logs`, `test_archive_failures_become_fixed_sentences`, `test_a_redirect_from_the_archive_is_not_followed`, `test_a_picture_that_is_not_an_image_or_too_large_is_refused` |
| Vulnerable or malicious dependencies | `pip-audit`, `npm audit`, CodeQL, Bandit, Trivy, ZAP, secret scanning, Dependabot; actions and images pinned by hash | CI |
| Container escape and lateral movement | Non-root; in compose also a read-only filesystem, no capabilities, no new privileges | CI checks that they do not run as root |
| A made-up or borrowed result saved to a worklist | Only a result the server signed for that account in the last day is kept | `test_a_result_cannot_be_borrowed_forged_or_kept_for_ever` |
| Repudiation | Audit log of sign-ins, account changes, saved, updated or deleted cases, and that a hospital archive search or picture import happened (without patient details) | `test_security_events_are_audited`, `test_search_finds_studies_and_keeps_patient_details_out_of_logs`, `test_a_rendered_png_is_returned_and_recorded` |
| Names and addresses kept for ever | Audit events are removed after 365 days, adjustable per deployment | `test_audit_events_expire` |

## Accepted risks and gaps

| Risk | Why it stands | Before real use |
|---|---|---|
| The models are wrong on some patients | No model is complete | Local validation and a prospective study ([validation plan](../validation-plan.md)); regulatory clearance |
| A name burnt into a picture's pixels is not removed | Only tags are rewritten in scan folders | Check pictures by eye before sharing |
| Firewall body rules skip picture uploads | Binary data triggers them at random | The API's own checks cover uploads; add malware scanning if other file types are ever stored |
| Model checksums sit in the same repository as the code | Detects a changed release file, not a change to both by someone who can push | Signed releases |
| Sign-up says when a name is taken | A person must be told | Five sign-ups an hour per address; close sign-up where accounts are issued |
| One secret protects tokens, case labels, authenticator secrets and API keys | Simple to run | Separate keys and a rotation procedure |
| An access token stays valid until it expires (15 minutes) after sign-out or a password change | It is not looked up in a list; a disabled or deleted account is refused at once | Add a revocation list |
| Answers and probabilities in the worklist are not encrypted | Needed to sort the list | Use database encryption as well |
| Per-address limits depend on the host passing the visitor's address | Checked on the public demo only | Check on any other host |
| Python dependencies have lower bounds, not a lock file | A small project | Lock and review |
| One Pillow advisory is excepted in CI | No fixed release; the affected function is not used | Remove the exception when fixed |
| Single sign-on trusts the hospital's identity provider | Whichever person the provider signs in gets the matching member account; only its signed assertions, optional allowed verified email domains and account disable are checked | Agree with the hospital who its provider lets in; SAML is not supported |
| The hospital archive is trusted for what it sends | Search results and rendered pictures are shown as the configured archive returns them (cleaned and length-limited); a wrong or compromised archive could send another patient's study or a misleading picture | Point the server at the hospital's own archive, review its sign-in and TLS settings, and check the patient details shown before using a picture |
| Not certified, no data protection assessment, no independent penetration test | A project before clinical use | All three, before any real patient data |
