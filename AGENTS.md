# Working on Blender Agent Workshop

- Read README.md and docs/workflows.md before running scene scripts.
- Use `python3 workshop.py list` and `show ID` to inspect the selected operation.
- Initialize a new workspace outside the source repository. Copy input assets into it.
- Run one reviewed script at a time. `archive/` is a set of project-specific experiments, not an ordered migration and not a batch repair command.
- Use `--dry-run` to inspect argv. Keep original `.blend` files, photographs and unrelated projects outside the workspace.
- Do not run every `temp_`, `delete_`, `fix_` or `rebuild_` script in sequence. Many are alternative approaches to the same model.
- Never upload photos, user models, chats, absolute home paths, tokens or generated private reports as examples.
- Read docs/mcp-setup.md before configuring a connection. Do not overwrite the user's existing client configuration.
- Keep third-party provenance explicit. The MIT BlenderMCP snapshot is vendored with a manifest and compatibility patches; it is not part of the 139 original Python scripts.
- Keep root documentation focused on Blender creation workflows. Put provenance and historical experiment notes in technical references.
- Run `python3 tools/check_release.py` and `python3 -m unittest discover -s tests -v` before a public commit.
- Report which scripts were actually executed and which were only syntax checked. A successful demo does not validate every historical script.
