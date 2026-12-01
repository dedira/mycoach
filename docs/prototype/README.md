# Design prototype

The clickable prototype of the web app: the screens of onboarding, of daily use on a phone and of daily use on the computer, drawn before they are built. This folder is its source; the canvas on claude.ai only shows it. For the athlete and for any contributor who changes a screen.

> **TL;DR**
> - The prototype is versioned here as code: `canvas.json` lays out the screens, each `*.dc.html` file is one screen.
> - A change to the prototype is a pull request on these files; the canvas is then published again from them, from any account.
> - The files render only in the Design editor of claude.ai, which provides their runtime. Read without it, they are plain HTML and JavaScript.

## What is here

| File | Screen |
| --- | --- |
| `canvas.json` | The canvas: where each screen sits, its title, the notes between rows |
| `Main.dc.html`, `Goals.dc.html`, `Constraints.dc.html` | Onboarding, in three steps |
| `Today.dc.html`, `Chat.dc.html`, `Week.dc.html`, `Memory.dc.html`, `Facts.dc.html` | Daily use on a phone |
| `Desktop.dc.html` | Daily use on the computer, in one view |

Every name, date, race and measure in the screens is invented and generic, as in the rest of the repository. A placeholder in brackets, such as `[ZONE 2 TOP]`, stands for a value of the athlete that never goes in the repository.

## Change a screen

1. Edit the `*.dc.html` file, or add one and give it an entry in `boards` and `order` of `canvas.json`.
2. Open a pull request, as for any other change.
3. Once merged, publish the folder to the canvas again (below).

An edit made on the canvas itself is not lost, but it is not in git either: read the canvas back into this folder and open a pull request with it, so the next publish does not undo it.

<details>
<summary>Publish the folder to the canvas, or create a new canvas</summary>

The canvas is an Artifact of the "Design" type on claude.ai. Its own files live under `project/` and map one to one to this folder: `project/canvas.json` is `canvas.json`, `project/Desktop.dc.html` is `Desktop.dc.html`, and so on.

- **Update the canvas:** ask Claude Code to publish `docs/prototype/` to the canvas, each file at `project/<its name>`.
- **New account or organisation:** ask Claude Code to create a canvas from the Design type, then to publish this folder to it in one call, `canvas.json` included. Nothing else is needed: the screens hold no uploaded image or font.

The `./support.js` line at the top of each screen is the Design editor's runtime, served by the canvas; it is not in the repository and is not needed to read the files.

</details>

---

See also: [ADR 0019: the design prototype is versioned in the repository](../decisions/0019-design-prototype-in-the-repository.md), [web app technology](../decisions/0006-web-app-technology.md).
