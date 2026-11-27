# 0011: Web app UI components and styling

- **Status:** Accepted
- **Date:** 2026-11-27, accepted 2026-11-27
- **Related needs:** N-07, N-08, N-09, N-20
- **Related:** ADR 0006 (web app, React), ADR 0004 (front-end toolchain), ADR 0010 (routing and data fetching), [Front end](../architecture/frontend.md), NFR-U1, NFR-P1, NFR-P5, NFR-A1

> **TL;DR**
> - Decided: shadcn/ui, components copied into the repository and styled with Tailwind CSS 4, built on Radix primitives, with Lucide icons.
> - Why: the athlete validated a prototype drawn in its style (zinc neutrals, Inter, thin borders, one dark primary button). Its components are accessible by default and owned by the repository, so they are changed like any other code, without a library to upgrade or fight.
> - The price: Tailwind joins the toolchain, and the copied components are code to keep up; nothing loads from a third party at run time.

## Context

The web app has two screens, Today and Chat, styled by one small stylesheet. The athlete validated a prototype of the daily use on the computer: one view in three columns (Today, Chat, Memory) under a strip of the week, with intensity badges coloured by effort band and a debrief rated in one tap. Building it, and the screens after it, needs buttons, cards, badges, fields, tabs and dialogs that are accessible (keyboard, focus, screen readers) and look the same everywhere.

The forces:
- **A prototype to follow:** validated in the shadcn/ui look; the closer the components are to it, the less is redrawn.
- **Accessibility:** focus, keyboard and ARIA handled once, not on every screen (NFR-U1 depends on fast, reliable use).
- **One maintainer with agents:** well-known tools, little code of our own to keep up, components agents know.
- **Privacy:** nothing loads from or goes to a third party (NFR-P1, NFR-P5): no CDN, no hosted fonts at run time.
- **Reversible (NFR-A1):** the screens' logic must not depend on the look.

## Options considered

| Option | Pros | Cons |
| --- | --- | --- |
| **shadcn/ui** (components copied into `web/src/components/ui`, Tailwind CSS 4, Radix primitives, Lucide icons) | Matches the validated prototype; accessible primitives (Radix); the code is ours, changed like any file, no library version to follow for the components; the most used React component set, well known by agents | Tailwind joins the toolchain (a Vite plugin, a class vocabulary in the markup); the copied components are ours to keep up; class lists make markup longer |
| A component library (Mantine, Chakra UI) | Many components ready; theming built in | Its own look to override to match the prototype; a large dependency whose majors change APIs; runtime styling in some versions |
| Radix Themes | Accessible, consistent, no Tailwind | A fixed design language further from the prototype; fewer ways to change a component |
| Plain CSS with hand-written components (today) | No dependency | Accessibility, focus and keyboard written and tested by hand for each component; slow to reach the prototype |

shadcn/ui is a set of components to copy, not a package to install: its command line tool fetches their source from its registry. Here the components are written into the repository by hand from that source, reviewed like any change, so the build never reaches the registry.

## Decision

Accepted by the athlete on 2026-11-27: **shadcn/ui**, with Tailwind CSS 4 through its Vite plugin, the `radix-ui` primitives, `class-variance-authority`, `clsx` and `tailwind-merge`, and `lucide-react` icons, all pinned and installed from the lockfile. The prototype was drawn in this style, and copied components keep the look and its accessibility in code the repository owns.

## Consequences

- `web/src/components/ui/` holds the copied components (button, card, badge, input, textarea, tabs as they are needed), each with its TSDoc comments and lint rules like any file of the app; a component is added when a screen needs it, never in bulk.
- The theme (colours, radius, the Inter font) lives in one stylesheet as CSS variables; the effort bands get one colour each there (rest grey, easy blue, moderate green, high orange, maximal red), shared by every badge and button.
- The Inter font is installed as a package and served by the API with the app, never from a font host.
- The app's own stylesheet is replaced by Tailwind classes as screens move to the components.
- Reversal cost (NFR-A1): the screens' data and logic do not depend on the components; replacing them means rewriting the markup of each screen and the components folder, not the API client or the queries.
