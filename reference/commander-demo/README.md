# Commander's demo – copy (БППЗ Скопје, shift schedule)

Copied on 2026-11-13 from the published AI Studio site.

| File | What it is |
|---|---|
| `index.html` | The page as served |
| `assets/index-DBEYIe-K.js` | The compiled app (React + Firebase), minified, 1.1 MB |
| `assets/index-DU5tIPsd.css` | Styles (Tailwind) |
| `assets/bppz_official_emblem_…jpg` | Emblem, 1024×1024 |
| `app-readable.js` | The same app reformatted so it can be read (56k lines; libraries included) |

This is the **built** output, not the original source: no source maps were published,
so component names and comments are gone. For the original `.tsx` files, export the
project from AI Studio (Download / Export code → zip).

## What the code shows

- Absences ("leaves") are stored in **Firebase Firestore**, collection `leaves`
  (project `lucid-shine-jlvvl`). Employees appear to be generated in the app itself.
- The app has **no login**: it reads, writes and deletes `leaves` without signing in.
  So the Firestore rules must allow access without a login, which means anyone with the link can
  probably read, change or delete absence records, sick leave included.
- The logo is broken because the code points to `/src/assets/images/…`, a path that only
  exists in development. The built file is `/assets/bppz_official_emblem_…-B5bSN0_P.jpg`.
