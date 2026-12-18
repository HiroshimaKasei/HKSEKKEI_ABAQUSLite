# Abaqus-Lite tools for AI assistants (MCP)

With this local server an assistant such as Claude can use every function of Abaqus-Lite: import a drawing, move parts, assign materials, mesh, start Abaqus, read results and convert STEP parts. It talks to the running application on the same PC, so it meets the same checks as a person in the window.

> **Data.** Abaqus-Lite itself sends nothing to the internet. What an assistant reads through these tools (part names, dimensions, pictures, results) goes to that assistant's service. Use it only for data you may share with that service.

User guide with example requests: [English](../../docs/manual/en/13-ai-assistant.md) · [日本語](../../docs/manual/ja/13-ai-assistant.md)

## Set up

Double-click `install-mcp.cmd` in the Abaqus-Lite folder, or run it in a terminal. It installs the MCP SDK in `.local\mcp-venv`, checks that the tools load and prints what to enter for your assistant. It changes no other program.

| Assistant | What to do |
|---|---|
| Claude Code, opened in this folder | Nothing. [.mcp.json](../../.mcp.json) registers `abaqus-lite`; allow it when Claude asks. |
| Claude Code, in any folder | Run the printed `claude mcp add --scope user …` command once. |
| Claude Desktop | Settings → Developer → Edit Config: add the printed block, restart Claude. |
| Another stdio client | Command: `.local\mcp-venv\Scripts\python.exe`. Argument: `integrations\mcp\server.py`. Use absolute paths. |

Abaqus-Lite must be open; `start_workbench` can open it. For a port other than 8765 set `ABAQUS_QOL_MCP_PORT` in the server's environment.

## Tools

| Group | Tools |
|---|---|
| Start | `workbench_status` `start_workbench` `simulation_guide` `show_in_app` |
| Models | `list_models` `import_drawing` `create_example_model` `open_model_file` `save_model` `copy_model` `inspect_model` `model_history` `restore_revision` `archive_model` `recover_model` `delete_model` `relocate_file` `add_files_to_list` `save_original_drawing` |
| See | `view_picture` (model, mesh, result, STEP part) |
| Parts | `assign_roles` `move_parts` `disable_parts` `delete_parts` `partition_region` `set_holding_walls` `seal_edges` `select_mounting_edges` |
| Settings | `change_settings` `configure_compression` |
| Clip model | `import_panel` `place_part` `list_panel_holes` `set_clips` |
| Materials | `list_materials` `read_material` `assign_material_by_name` `assign_material` `add_material` `update_material` `copy_material` `archive_material` `register_model_materials` `preview_cae_library` `import_cae_library` `export_cae_library` |
| Prepare | `check_readiness` `prepare_analysis` `generate_mesh` `mesh_report` `fix_mounting` `resolve_mounting_nodes` `set_mesh_fixture` `prepare_deck` |
| Run | `license_status` `submit_run` `wait_for_job` `job_status` `list_runs` `list_activity` `preview_running` `cancel_job` `recover_results` `model_of_run` |
| Logs | `diagnose_run` `read_log` |
| Results | `run_figures` `field_peaks` `compare_runs` `final_closing_load` `result_index` `open_results` `export_result` `save_result_file` |
| STEP to mesh | `convert_step` `step_parts` `cancel_step` `delete_step_part` |
| Application | `check_for_updates` `read_settings` `change_app_settings` `open_data_folder` `create_desktop_shortcut` |

`prepare_analysis` does mesh, fixed nodes, input deck and model file in one call and stops with the reason when something is missing. `change_settings` covers all settings of all simulation types; `inspect_model` lists their names, units and meaning.

## Safety

- **Licenses.** `submit_run` is for runs the user asked for. It first reads how many license tokens are free, which takes none. Without enough tokens nothing is submitted unless `wait_for_license=true`. Repeating the call never starts a second run.
- **Undo.** Every edit is a new revision. `restore_revision` brings back an earlier one, including deleted parts.
- **Deleting.** Deleting and cancelling tools are marked as destructive, so a client can ask first. `delete_model` needs an archived model and its exact name; without the name it only shows what would be deleted.
- **Files.** An existing file is not overwritten unless the call says so.
- **Evidence.** Tools return solver state, extraction state and figures separately, with units, thickness and reporting width.
- **License server.** Only counts are returned, not the names of colleagues or PCs.

An open model page follows the assistant's changes within a few seconds. An edit you have not saved yet is merged as with two windows.

## Develop

The modules beside [server.py](server.py) hold the tools; [bench.py](bench.py) holds the HTTP client, waiting and wording. To add a tool, write a function with `@tool()`, `@tool(READ)` or `@tool(REMOVE)`.

```powershell
.\.local\mcp-venv\Scripts\python.exe integrations\mcp\check_tools.py
```

```powershell
.\.local\mcp-venv\Scripts\python.exe integrations\mcp\check_compression_tools.py
```

`check_tools.py` starts an isolated Abaqus-Lite with a license-free stand-in for Abaqus and works through it as a real client. It fails when an app function has no tool and no stated reason in `NOT_OFFERED`. Both scripts also run inside `pytest` when the MCP environment is installed.
