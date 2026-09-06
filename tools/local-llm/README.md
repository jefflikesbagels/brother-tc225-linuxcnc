# Local Ollama analysis helpers

These are versioned copies of the helpers installed in `~/.local/bin`.
Dependencies: Bash, curl, jq, and GNU coreutils. Defaults are
`OLLAMA_URL=http://bagelgpt.lan:11434` and `OLLAMA_MODEL=qwen3:8b`;
both can be overridden in the environment.

Install with:

```sh
mkdir -p ~/.local/bin
install -m 755 tools/local-llm/local-llm tools/local-llm/local-llm-status tools/local-llm/local-review tools/local-llm/local-summarize ~/.local/bin/
```

Add `~/.local/bin` to PATH for bare command names. Review and summarize find their
sibling `local-llm` helper independently of PATH. Prompt arguments and piped text
are combined, so `git diff | local-llm "Review this diff"` sends both.

These commands send selected text/files to the configured server. Outputs are
untrusted analysis; the worker never edits files. The review helper defaults to
100000 input bytes and summarize to 150000, adjustable with LOCAL_LLM_MAX_BYTES.

Validation covered argument-only, stdin-only and combined input, literal shell
characters, missing files, empty prompts, and wrapper lookup without ~/.local/bin
on PATH. Live tests confirmed qwen3:8b availability, combined-input delivery,
file review and summarization. Review severity can be overstated.
