# 0019: The design prototype is versioned in the repository

- **Status:** Accepted
- **Date:** 2026-12-01
- **Related needs:** N-14, N-20

> **TL;DR**
> - The source of the clickable prototype lives in `docs/prototype/`: one file per screen and the canvas layout.
> - A change to it is a pull request; the canvas on claude.ai is published again from the folder, from any account.
> - Its screens still render only in the Design editor of claude.ai. Making the built web app the prototype, with invented data, is left for later.

## Context

The screens are drawn on a canvas on claude.ai before they are built. That canvas belonged to one account: switching account meant losing access to it, every change lived only in the canvas history, and the design could not be reviewed with the code it describes.

## Options considered

1. **Keep the canvas only.** Nothing to do; but the design stays tied to one account and outside review.
2. **Version the canvas files in the repository (chosen).** The canvas is a handful of text files: a layout and one HTML file per screen. In git, any account can publish them to a new canvas, and a change to a screen goes through a pull request like code. The files still need the Design editor to render.
3. **Make the built web app the prototype.** A demo mode serving the real screens with invented data needs no account and cannot drift from the product. It no longer lets a screen be drawn before it is coded, and it is more work; it can come later, screen by screen.

## Decision

The canvas files are copied into `docs/prototype/`, under their canvas names. The folder is their source: a screen changes there first, then the canvas is published again from it. Like the rest of the repository, the screens are in English and hold only invented, generic data. How to publish and how to recreate a canvas is in the folder's README.

## Consequences

- Switching account or organisation costs one publish of the folder to a new canvas.
- A design change is reviewed in a pull request, next to the code and acceptance criteria it leads to.
- An edit made directly on the canvas must be read back into the folder, or the next publish undoes it.
- The screens render only in the Design editor; reading them without it is reading HTML and JavaScript. Option 3 stays open.
