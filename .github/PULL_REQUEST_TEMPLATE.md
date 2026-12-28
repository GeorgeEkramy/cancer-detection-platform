## Problem

<!-- What is wrong or missing, and for whom. Link the issue. -->

## Changes

<!-- File by file or area by area. A table helps when there are several. -->

| Area | Change |
|---|---|
| | |

## Design choices

<!-- What you chose, what you rejected, and why. -->

## Evidence

<!-- Numbers with how they were measured, screenshots of made-up or bundled data, links to sources.
     "Not measured" is a fine answer; an unsupported claim is not. -->

## Testing

<!-- Commands run and what they showed. What you could not test. -->

## Safety and privacy

- [ ] Nothing here can tell a person they do not have cancer, or advise a treatment
- [ ] An uncertain answer is still shown as uncertain
- [ ] A model change reports results on data it never saw, and where it fails, in its model card
- [ ] Patient images and text are not logged, stored or sent anywhere new (if the flow changed, `docs/data-flow.md` is updated)
- [ ] All external input is validated (types, ranges, size, file names); errors do not echo it
- [ ] No secrets, personal data, patient data or model weights in the diff, logs or screenshots
- [ ] New dependencies are needed, maintained and bounded

## Accessibility and languages

- [ ] New or changed text goes through `t()` or `msg()` and is in all nine non-English locale files
- [ ] Usable by keyboard; names, roles and focus are right; targets are at least 44 px; fine in Arabic right to left and on a phone
- [ ] No user interface change

## Limits

<!-- What this does not do, where it can fail, what is assumed. -->

## Follow-ups

<!-- Work left for later, with issue numbers. -->

Closes #
