# My Egeria

My Egeria is a terminal-style (Textual) view of your own presence in Egeria — profile, roles, teams, and actions — running as a browser-hosted TUI rather than a web page.

Access it from the portal tile.

---

## What it shows

A profile-centred view of the connected Egeria user: personal details, roles (press Enter on a team role to see the team), collections, blogs, journal and to-do actions. From there you can also:

- work with your **projects**, and find others. If you lead a project (your assignment is Leader or ProjectManager), you can also edit it, record its progress, manage its members and its own roles, and delete it;
- work with **communities**, and find others;
- browse catalogs and **shop for data**, and see your **subscriptions**;
- see **My Network**, your **bookmarks**, **technology types** and your **feedback**.

## Who you are in My Egeria

Opened from the Portal, My Egeria runs as the persona you picked there. If you pick another one, open My Egeria from the Portal again. You can also use **Change User** in My Egeria.

If you haven't picked a persona, it runs as the one the Portal was set up with (`QUICKSTART_PERSONA_USER`, which is Peter Profile by default). After about 12 hours, or when My Egeria has restarted, it asks you to open it from the Portal again.

On a demo site, My Egeria opens after you sign in to the Portal and pick a persona. When you sign out, or your sign-in to the Portal ends, My Egeria closes within about half a minute.

---

## Early-stage tool

My Egeria is newer and less polished than the other portal tools — it's a terminal UI streamed into the browser (via `textual-serve`) rather than a native web app, so interactions (scrolling, clicking) feel a little different from the rest of the portal. Some personas may occasionally hit a permissions error loading the profile; if the screen doesn't render, try reloading, and if that doesn't help, it's a known rough edge rather than something you're doing wrong.

---

## Bookmarking

Not currently available on this tool.

---

## Further resources

- [Egeria Explorer](egeria-explorer.md) — the web-based equivalent for browsing actors, roles, and communities in more depth
