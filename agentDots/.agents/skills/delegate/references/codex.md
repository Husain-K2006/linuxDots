# Codex dispatch

If the session requires explicit delegation and the user has not requested it, work serially. Use `spawn_agent` for authorized independent work, `wait_agent` when local work runs out, and follow up with the original agent for corrections. Assume a shared working tree unless isolation is confirmed. Serialize conflicting edits.

Inherit the session model and effort by default. If selection is authorized, check available models and effort levels. Use lightweight reasoning for discovery, standard reasoning for analysis and deeper reasoning for verification and complex work.

For workflow mode, coordinate the stages directly. Dispatch independent work in waves and check coverage after each stage. For documentation use Context7 (`resolve-library-id`, then `query-docs`).
