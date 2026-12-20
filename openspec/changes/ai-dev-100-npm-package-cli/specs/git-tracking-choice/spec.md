## ADDED Requirements

### Requirement: Wizard asks separately whether to track the notes folder
During `ai-dev init` (interactive mode, when neither `--track-notes` nor `--gitignore` is supplied), the wizard SHALL ask:
`"Track the project notes folder in git? [Y/n]: "`. Pressing Enter or typing `y`/`Y` defaults to tracked. Typing `n`/`N`
selects not-tracked. The choice SHALL be persisted in `InstallLock`.

#### Scenario: Interactive default tracks notes
- **WHEN** the user presses Enter at the notes-tracking prompt without typing anything
- **THEN** the notes folder is treated as tracked (no exclude entry written)

#### Scenario: Interactive opt-out excludes notes locally
- **WHEN** the user types `n` at the notes-tracking prompt
- **THEN** `ai-dev/projects-dev-notes/<project>/` is added to the managed block of `.git/info/exclude` and NOT added to `.gitignore`

### Requirement: Wizard asks separately whether to track the ai-dev/ runtime folder
During `ai-dev init` (interactive mode, when neither `--track-ai-dev` nor `--gitignore` is supplied), the wizard SHALL ask:
`"Track the rest of the ai-dev/ folder in git? [Y/n]: "`. Same default-yes and opt-out mechanics as the notes prompt.
The choice SHALL be persisted in `InstallLock`.

#### Scenario: Interactive default tracks ai-dev/
- **WHEN** the user presses Enter at the ai-dev/ tracking prompt without typing anything
- **THEN** the rendered `ai-dev/` artifact paths are treated as tracked (no additional exclude entry written)

#### Scenario: Interactive opt-out excludes ai-dev/ locally
- **WHEN** the user types `n` at the ai-dev/ tracking prompt
- **THEN** every rendered artifact path under `ai-dev/` (excluding the notes folder) is added to the managed block of `.git/info/exclude` and NOT added to `.gitignore`

### Requirement: --track-notes and --track-ai-dev flags bypass the interactive prompts
The CLI SHALL accept `--track-notes {yes,no}` and `--track-ai-dev {yes,no}` flags on `init` and `update`. When either
flag is supplied, the corresponding interactive prompt SHALL be skipped and the flag value used directly.

#### Scenario: --track-notes no skips the prompt and excludes notes
- **WHEN** `ai-dev init --track-notes no --yes` is run
- **THEN** the notes-tracking prompt is not shown, and `ai-dev/projects-dev-notes/<project>/` is added to `.git/info/exclude`

#### Scenario: --track-ai-dev yes skips the prompt and tracks ai-dev/
- **WHEN** `ai-dev init --track-ai-dev yes --yes` is run
- **THEN** the ai-dev/ tracking prompt is not shown, and no exclude entry is written for the runtime artifacts

### Requirement: "Not tracked" always uses .git/info/exclude, never .gitignore
When either tracking choice resolves to "not tracked" (interactively or via flag), the system SHALL write the
corresponding paths into `.git/info/exclude` only. The system SHALL NOT write any ai-dev-managed tracking patterns from
these two new choices into `.gitignore`.

#### Scenario: Opting out of both does not modify .gitignore
- **WHEN** `ai-dev init --track-notes no --track-ai-dev no --yes` is run
- **THEN** `.gitignore` is not modified by the new tracking choices (the existing backup/state exclusions already in `.gitignore` are unaffected)

#### Scenario: .git/info/exclude is created if absent
- **WHEN** `.git/info/exclude` does not exist and a tracking choice is "not tracked"
- **THEN** the file is created with the managed block containing the excluded paths

### Requirement: --gitignore and --track-* flags are mutually exclusive
Passing the legacy `--gitignore` flag together with either `--track-notes` or `--track-ai-dev` in the same invocation
SHALL cause the wizard to raise `WizardError` with a message stating the flags are mutually exclusive.

#### Scenario: Combined usage raises WizardError
- **WHEN** `ai-dev init --gitignore local --track-notes no` is run
- **THEN** the command exits with code 1 and prints an error naming `--gitignore` and `--track-notes` as mutually exclusive

### Requirement: Tracking choices are persisted in InstallLock and re-applied on update
Both tracking choices (`track_notes`, `track_ai_dev`) SHALL be stored as fields in `InstallLock`. On `ai-dev update` or
`ai-dev verify`, if neither `--track-notes` nor `--track-ai-dev` is passed, the stored values are reused and the prompts
are not shown again.

#### Scenario: update reuses stored tracking choices without re-prompting
- **WHEN** a project was initialised with `--track-notes no` and `ai-dev update` is run interactively with no tracking flags
- **THEN** the notes folder remains excluded without any new prompt being shown

#### Scenario: update with explicit flag overrides stored choice
- **WHEN** a project was initialised with `--track-notes no` and `ai-dev update --track-notes yes` is run
- **THEN** the notes folder exclude entry is removed from `.git/info/exclude` and the lock is updated to `track_notes=yes`

### Requirement: Omitting both new flags and --gitignore preserves today's default behavior
When `ai-dev init` is run non-interactively (`--yes`) with no tracking flags and no `--gitignore` flag, both tracking
choices SHALL default to "tracked" (no exclude entries written), matching today's behavior exactly.

#### Scenario: --yes with no tracking flags defaults both to tracked
- **WHEN** `ai-dev init --yes` is run with no `--track-notes`, `--track-ai-dev`, or `--gitignore` flags
- **THEN** no entries are added to `.git/info/exclude` for either the notes folder or the ai-dev/ artifacts (same behavior as today)
