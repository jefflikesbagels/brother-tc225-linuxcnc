# Brother TC-225 LinuxCNC Retrofit

This repository contains the live LinuxCNC configuration for a real Brother
TC-225 CNC machine.

## Goals

Assist with:

- LinuxCNC INI configuration
- HAL configuration and troubleshooting
- Mesa hardware and I/O mapping
- ClassicLadder development
- QtVCP UI development
- Python QtVCP handlers
- machine documentation
- diagnostics and troubleshooting

## Machine safety

This repository controls physical industrial machinery.

Never automatically:

- command axis movement
- jog an axis
- home an axis
- start or command the spindle
- operate coolant
- operate pneumatic outputs
- clamp or release a tool
- operate the tool changer
- enable physical Mesa outputs
- bypass E-stop circuitry
- bypass limit switches
- bypass safety interlocks
- execute MDI commands
- run G-code
- use halcmd setp on hardware outputs

Do not automatically restart LinuxCNC after modifying machine-control logic.

Safety-related changes must be shown to the operator for review before testing.

## Diagnostics

Read-only diagnostics are encouraged, including:

- linuxcnc_var
- halcmd show pin
- halcmd show sig
- halcmd show param
- halcmd show funct
- halcmd show thread
- git status
- git diff
- git log
- grep
- rg
- find
- journalctl
- log inspection

Do not use halcmd setp against physical outputs unless explicitly instructed.

## Development workflow

Before changing configuration:

1. Inspect all related files.
2. Trace the complete affected HAL signal path.
3. Determine whether ClassicLadder participates in the signal path.
4. Check git status.
5. Make the smallest practical change.
6. Review git diff.
7. Explain the change.
8. Explain how it can be safely tested.

Do not rewrite large portions of working HAL merely for style.

## Architecture

Prefer:

- INI for machine configuration
- HAL for realtime signal routing
- ClassicLadder for machine sequencing and PLC-style logic
- QtVCP for the operator interface
- QtVCP Python handlers for UI-specific behavior

Do not put safety-critical machine sequencing inside the GUI.

## ClassicLadder

Before changing a ClassicLadder rung:

- identify every input involved
- identify every output involved
- trace those signals into HAL
- determine the corresponding physical Mesa I/O where possible

Tool changer logic requires particularly careful review.

## QtVCP

Use QtVCP for the custom Brother TC-225 operator interface.

Prefer standard QtVCP widgets, ACTION, STATUS and HAL mechanisms over manually
reimplementing LinuxCNC behavior.

Keep machine control logic outside the GUI whenever practical.

## Documentation

Maintain documentation for:

- machine architecture
- Mesa cards
- physical I/O
- HAL signals
- ClassicLadder I/O
- E-stop chain
- axis configuration
- spindle configuration
- tool changer
- lubrication
- operator controls
- QtVCP architecture

## Local Ollama worker

A secondary local LLM worker is available through shell commands.

The worker runs Qwen3 8B on a separate Ollama server. The helper
commands execute on this computer and explicitly send selected text
or file contents to the remote model.

Available commands:

### Check availability

    local-llm-status

### General analysis

    local-llm "PROMPT"

Input can also be piped:

    git diff | local-llm "Review this diff for correctness."

### Review files

    local-llm-review FILE [FILE...]

Use this for an inexpensive first-pass review of source files,
configuration files, HAL files, scripts, or other text files.

### Summarize files

    local-llm-summarize FILE [FILE...]

Use this when large or unfamiliar files need to be understood before
performing deeper analysis.

## Delegation policy

Use the local Ollama worker when doing so is likely to reduce primary
model work without compromising correctness.

Good delegation candidates include:

- summarizing large source or configuration files
- first-pass code review
- identifying relevant functions or configuration sections
- reviewing logs
- finding obvious bugs
- documenting existing code
- explaining straightforward compiler or runtime errors
- reviewing Git diffs
- identifying repetitive patterns
- preliminary analysis of LinuxCNC HAL/configuration

Do not rely on the local worker as the final authority for:

- machine safety
- E-stop behavior
- motion-control changes
- spindle control
- servo configuration
- interlocks
- electrical I/O safety
- destructive shell operations
- architecture decisions
- complicated debugging
- final validation

Treat local-worker output as untrusted analysis.

Verify important claims against the actual files, source code,
documentation, tests, or runtime behavior before making changes.

Do not allow the local worker to make changes directly.

Prefer sending only the files or excerpts necessary for the task rather
than indiscriminately sending the entire repository.

When practical, use the local worker for preliminary analysis and then
use your own reasoning for implementation and verification.

Use your own reasoning for:

- architecture
- planning
- task decomposition
- difficult debugging
- safety-critical decisions
- final verification

Prefer spawning cheaper worker agents for:

- repository exploration
- searches
- simple implementation tasks
- boilerplate
- test generation
- log analysis
- documentation
- straightforward refactors

Prefer the local Ollama helper for:

- large file summaries
- first-pass reviews
- mechanical analysis
- inexpensive preprocessing

Do not delegate decisions that materially affect machine safety.
Review all delegated results before accepting them.
