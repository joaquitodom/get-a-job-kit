---
name: corrida-diaria
description: The daily job-search run - find new postings, load them into Notion, check email, prepare CVs for approved cards, and end with one batched confirmation. Use on the scheduled daily task, or when the user says "hacé la corrida", "buscá avisos nuevos", "qué hay hoy", "corrida diaria", "run the daily search", "any new jobs today".
---

# corrida-diaria

> **Tracker:** if `tracker = "sheets"` in `profile/preferences.md`, every Notion step below is done on the spreadsheet instead, with the read and write commands of the `tracker-sheets` skill (same columns and states; no file uploads, the PDF path goes in `CV`).

Order matters: nothing is marked as seen until it is safely in Notion, and nothing is submitted without their "sí" in chat.

## Steps

1. **Check the config.** If `profile/busqueda.toml` has no `terms` or no sources, stop and offer to run `armar-perfil` step 6b. Do not invent search terms.
1a. **Bumeran and ZonaJobs** (only if `profile/busqueda.toml` has `[portales]` with `sitios`, and `profile/preferences.md` records their consent with a date). Their terms forbid automated browsing and let them suspend the account; the user accepted that risk. So:
   - Volume is their choice (the user accepted the risk; the maintainer confirmed on 2026-09-28): use every term in `[portales] terminos` if set, else every term in `terms`, capped only if the user set `max_terminos`; one results page per term and site. Days: only on the days in `[portales] dias` (for example `["martes", "viernes"]`), every day if unset. Never other sites, **never LinkedIn** in the browser.
   - For each site and term: `uv run python -m tools.portales url <sitio> "<término>"` gives the URL. Open it in the built-in browser, wait for the results, run the script in `tools/portales/extraer.js` with the browser's JavaScript tool, save its result as `data/portal-<sitio>-raw.json`, and run `uv run python -m tools.portales <sitio> data/portal-<sitio>-raw.json`.
   - If the page shows a challenge or CAPTCHA (the script returns `challenge: true`, or the tool says so), **you never solve it**: a CAPTCHA exists to check that a person is there, and only the user is. Never retry with tricks, never change IP or browser.
     - If the user is at the computer (an interactive session): pause and tell them "Bumeran pide verificar que sos humano. Resolvelo en el navegador de Claude y decime 'listo'." When the user says so, run `extraer.js` again on the same page and continue.
     - If it is a scheduled run (nobody answering): skip that site for today and say so in the final message; the rest of the run continues.
   - Only read the results page. Do not open postings, do not click "Postular".
   - If `[portales]` is missing but the user asked for these sites: ask them to confirm, record `Riesgo aceptado para Bumeran y ZonaJobs: <fecha>` in `preferences.md`, and add `[portales]\nsitios = ["bumeran", "zonajobs"]` to `busqueda.toml`.
1b. **Sources outside the code search** (browser sources, job-alert emails): each writes `data/externos/<fecha>-<fuente>.json`, a JSON list of postings with at least `source`, `title`, `url` (and `company`, `location`, `description` when known). `preparar` merges them with everything else; `confirmar` moves them to `data/externos/procesados/`.
2. **Prepare the batch:** `uv run python -m tools.daily preparar`.
2a. **GPT screening** (only if `filtro_gpt = true` in `busqueda.toml`): `uv run python -m tools.gpt_filtro`. It sends their rules (`preferences.md`), their general CV and the postings to GPT through Codex (their ChatGPT plan, so it does not spend their Claude plan) and writes `filtro_gpt` into the batch: one `decision`, `puntaje`, `motivo` and `proximo_paso` per posting. If it fails, it says so and you screen as before. When it worked, in step 3 use those decisions instead of screening yourself, and only spot-check: read every `para_decidir` and 10 random `descartado`; if one is clearly wrong, fix that row and mention it in the final message (that is how the GPT prompt gets tuned). It searches, drops postings already seen, applies only their explicit deal-breakers (`[descartes]` in `busqueda.toml`) and writes `data/diario-<fecha>.json`. If a source failed, mention it in one line and continue.
3. **Load Notion** (batch the writes, per CLAUDE.md):
   - First make sure the database has every property listed in the `tracker-notion` skill; add any that are missing (older databases lack `Orden` and `Descarte automático`).
   - Before creating rows, read the database in the connector's `rows` mode (not SQL: on free Notion plans SQL queries have a usage limit) and skip every posting whose `Link` is already there. This keeps the load safe to repeat after a partial failure or a second run the same day.
   - A `select` value that is not already an option is rejected. If a posting's value does not match an existing option (for example a new `Sector`), leave that property empty rather than failing the batch.
   - Each posting in `avisos` becomes a row in state `Para decidir`, keeping the batch order in the `Orden` property. Postings with `control: true` also get `Muestra control` checked. If the batch has `control_archivo` instead (`muestra_control_destino = "archivo"`), the sample stays only in the batch file: nothing to mark in Notion.
   - **Their filtering rules** (if `profile/preferences.md` has a `Reglas de filtrado` section): apply every rule there to each new row, whether or not the cap is reached. They say which postings go to `Descartado` (with `Descarte automático` checked and the `Motivo` the rule gives), which stay with a `Próximo paso` (for example "va por referido"), and which get a high or low `Puntaje`. Give every row in `Para decidir` a `Puntaje` (0 to 100) and a one-line `Motivo` (fit and gap). When a rule and the cap disagree, the rule wins.
   - **Cap** (only if the batch has `max_para_decidir`): after loading, if more than that many rows are in `Para decidir`, screen the ones **without** `Muestra control` using their criterion in `preferences.md` (their words: do not be picky; include roles that are a bit big for them; discard only other areas, clearly junior roles, duplicates and hard formal requirements the user does not meet). Move the screened-out ones to `Descartado` with `Descarte automático` checked and a one-line `Motivo`. **Never screen out a `Muestra control` row**: that random sample is what lets the ranking evaluation measure methods without bias.
   - Each entry in `descartados` becomes a row in state `Descartado`, with its `motivo` in `Motivo` and `Descarte automático` checked, so the user can see and undo it.
   - Fill `Puesto`, `Empresa`, `Link`, `Plataforma` (the `source`), `Modalidad` (only if known), `Fecha`. If the batch has `puntaje` / `motivo` (normal mode), put them in `Puntaje` and `Motivo`; in collection mode leave both empty. If it has `sueldo_usd_mes` ([min, max]), write it in `Sueldo USD/mes` as "min a max" (or just min).
   - If the batch lists an error with source `ranking`, the ranker failed and the batch is in random order: say so in one line in the final message.
4. **Only after every row is in Notion:** `uv run python -m tools.daily confirmar` (it confirms the most recent pending batch, even after midnight). If Notion failed partway, do not confirm: the next run retries, and step 3 skips the rows already created.
5. **Email:** run the `revisar-mails` skill.
6. **Approved cards:** for each card the user moved to `Aprobado`, run `cv-para-puesto` (with `cv_fijos = true` it only picks one of their fixed CVs, so the 5-per-run cap does not apply: do all of them). With `modo_match` set, each CV follows that level (see `cv-para-puesto`), and the final message shows each CV's keyword coverage. If there are more than 5, prepare the 5 with the highest `Puntaje` (the oldest if there are no scores) and tell them the rest wait for the next run (usage budget). If the database has a salary ask column (for example `Pretensión bruta ARS/mes`), fill it from the salary section of `preferences.md` for that type of role.
7. **One message at the end**, in this order, short:
   - What needs them (`Requiere acción`), first.
   - Follow-ups due today from the `contactos` skill (if `notion_contactos_id` is set): who, what the user asked, days since the last contact.
   - Emails archived by `revisar-mails` (if any): sender, subject and one line of what each said. Always, even if it is a long list.
   - How many new postings are in `Para decidir`.
   - For every card in `CV listo`: company and role, posting link, the neutral-named PDF, and the salary ask for that type of role. The user applies personally; when the user says the user did, mark `Postulado`.
   - If `mi_email` is set, send that same summary (CVs ready, doubtful ones, counts of the rest) as the daily report **to their own address only**; the kit lets that one send through without a prompt. Never add other recipients. If `reporte = "borrador"` in `busqueda.toml`, leave it as a Gmail draft to that address instead of sending it.
8. **They apply themselves.** The kit never fills or submits application forms. If they ask, open each application page in the built-in browser and stop there; when they say they applied, mark `Postulado` with the date. Never automate LinkedIn or any "Easy Apply" flow.

## Normal mode (after the ranking evaluation)

`modo = "normal"` plus `ranking = "<A|B|C|D|E|G>"` in `busqueda.toml` orders the batch with that candidate (the same code that was evaluated, see `evaluacion/RESULTS.md`) and writes `puntaje` and `motivo` per posting. Only switch to it when the maintainer says which candidate won; until then keep collection mode.

## Label collection mode

When `max_para_decidir` caps the list, only the `Muestra control` rows are unbiased labels: export them too (`tools.labels` writes `data/etiquetas-control.json`) and tell the maintainer which file to evaluate on.

`modo = "recoleccion"` (the default while the ranking evaluation runs) shows them every new posting in random order, so no ranking method decides what the user sees. Remind them, once per run and in one line, that moving each `Para decidir` card to `Aprobado` or `Descartado` is what teaches the system their criteria.

When asked for the labels ("exportá las etiquetas"), read the whole database in `rows` mode, save the result to `data/notion-filas.json`, and run `uv run python -m tools.labels data/notion-filas.json`. It writes `data/etiquetas.json` with these rules (do not apply them by hand):
   - `si`: `Aprobado` and every state after it (`CV listo`, `Postulado`, `En proceso`, `Entrevista`, `Oferta`, `Rechazado`, `Sin respuesta`, `Retirado`). Retirado happens after applying, so the user wanted it.
   - `no`: `Descartado` **only if `Descarte automático` is unchecked** (the user discarded it themselves). Rule-based discards are the rules' decision, not their, and must not become labels.
   - Leave `Para decidir` and `Nuevo` out.

## Scheduling

Once their profile and search config are done, offer to schedule this as a daily task in Claude Desktop with the prompt "Hacé la corrida diaria". Their laptop must be on and the app open at that time; a missed run is caught up when the laptop wakes.
