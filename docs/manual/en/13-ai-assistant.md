# 13. Work with an AI assistant

[← Contents](README.md)

An assistant such as Claude can operate Abaqus-Lite for you. You say what you want to know; it imports the drawing, asks for
missing values, prepares the model, starts Abaqus when you say so, and explains the result. You can watch in the window.

> **Before you start.** Abaqus-Lite keeps your data on this PC. An assistant sends what it reads (part names, dimensions,
> pictures, results) to its own service. Use it only for drawings and data you may share with that service.

## 13.1 Connect it once

1. Double-click `install-mcp.cmd` in the Abaqus-Lite folder.
2. Follow the lines it prints for your assistant. For Claude Code opened in the Abaqus-Lite folder there is nothing to enter:
   allow the server `abaqus-lite` when it asks.
3. Open Abaqus-Lite and ask: "Is Abaqus-Lite running, and are Abaqus licenses free?"

## 13.2 What you can ask

| You want to | Example |
|---|---|
| Set up a compression | "Import `seal.dxf`. The upper line is the door. Use Dense EPDM for the base and Sponge EPDM for the bulb. Close it by 6 mm. Show me a picture before meshing." |
| Move a part | "Move the door up until the gap is 1 mm and tilt it 3 degrees." |
| Clean up a drawing | "Delete the two construction lines." · "Undo that." · "Leave the body panel out of this run." |
| Run it | "Check the licenses and run it with 4 CPUs." |
| Understand a result | "What is the closing force at 5 mm, and where is the highest stress?" |
| Find a problem | "Why did the last run fail?" |
| Compare variants | "Repeat it with 5, 6 and 7 mm and make a table of the forces." |
| Place clips | "Put clips every 100 mm and match them to the holes in `panel.stp`." |
| Convert a STEP part | "Convert `corner.stp` to a rubber mesh at 2 mm and save the INP next to it." |

## 13.3 What you decide

- **Materials, strokes, fixed edges and friction.** The assistant should ask or name its assumption. Check these values
  before a run; a wrong value gives a clean-looking wrong result.
- **Starting Abaqus.** A run takes license tokens from your colleagues: 5 for 1 CPU, 8 for 4 CPUs, 12 for 8 CPUs. If too few
  are free, nothing starts unless you agree to wait.
- **Deleting and cancelling.** These need your clear request.

## 13.4 Check the answer

- Look at the picture of the mesh: the red dots are the fixed nodes.
- A completed run shows only that Abaqus solved the model. Ask for a second run with a finer mesh before you use a force.
- The assistant can misread a result. The numbers in the Abaqus-Lite window are the reference.

If a model page is open, it follows the assistant's changes within a few seconds. All tools are listed in the
[MCP guide](../../../integrations/mcp/README.md).
