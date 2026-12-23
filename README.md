# ACCIDENTIQ - US Accident Severity Prediction: Multi-Agent ML System

**Student:** M. Muzammil - CMS 512767 - Department: AI (3rd semester)
**Build stamp:** GUI v9 - TACTICAL FUSION - CHAT AGENT - 2026-12-13

## V9 — TACTICAL FUSION (2026-12-13): OVERGLASS-style HUD theme, working unchanged

User asked for the GUI to look like a tactical "fusion intelligence center"
reference screenshot (near-black background, cyan neon glow) — **theme only,
the working/functionality is exactly the same as v8**: same pages, buttons,
chat commands, map controls, model and results.

- **Tactical HUD shell:** near-black background, cyan/teal glow, thin cyan
  corner-bracket panels, monospace data, uppercase micro-labels.
- **ALERTS ticker** under the top bar scrolling real project facts (model,
  F1, dataset size, most dangerous city, peak hour) + a live clock.
- **Left rail:** INTERCEPT FEED (real entries from the project data; your
  predictions and routes are appended as you act) and LAYERS navigation.
- **Right rail:** THREATCON composite risk panel, CONDITIONS panel (recorded
  weather in the real data) and SITREP — every number grounded in
  metrics.json / hotspots.json, nothing invented.
- **Dark tactical map by default** (dark-styled real streets, glowing
  hotspot circles, safest route glowing cyan) with a **MAP STYLE toggle:
  DARK / LIGHT** — LIGHT is the white map from v8. Selection sidebar, arrow
  buttons, USA reset and zoom all work exactly as before, plus MAP LAYERS
  checkboxes to show/hide hotspot circles and routes.
- **Chat terminal:** black/cyan monospace panel; short city forms and
  English replies unchanged.

The model, metrics and hotspots are byte-identical to v5/v6/v7/v8.

## V8 — AESTHETIC + UX FIX (2026-12-13): navy / cream / coral, white map, smarter chat

User-requested fixes after running v7:

- **New theme everywhere:** cream background, deep navy header and text,
  coral accents (buttons, active tab, SAFEST PATH badge, chat button).
  Clean cards, soft shadows, big readable text on every page.
- **White, user-friendly live map:** standard light OpenStreetMap tiles
  (the v6/v7 dark filter is gone), so the map looks like Google Maps.
  Drag to move, scroll to zoom, big +/- zoom buttons, on-screen arrow
  buttons (up / down / left / right) plus a "USA" reset-view button.
  Hotspot circles and routes were re-coloured to stay clear on white
  (safest route = coral).
- **Selection sidebar ON the map:** From / To search, quick-pick cities,
  travel hour, FIND SAFEST PATH and USE MY LOCATION all live in a panel
  overlaid on the map (collapsible with the x / "Route Options" button),
  so you choose everything while looking at the map. Route cards still
  appear below the map.
- **Chat understands short city forms:** LA, NYC, SF, DC, MIA, HOU, CHI,
  ATL, DAL, PHX, SEA, BOS, DEN, Vegas, SD, SA, KC, STL, NOLA, Philly,
  airport codes (LAX, JFK, ORD, DFW, MCO, IAH, SFO, LAS, SAN, AUS, CLT,
  DTW, MSP, BNA, PDX...), partial names ("orlan", "houst") and forgiving
  phrasing: `LA to SF safest path`, `route MIA to ORL`, `NYC to BOS
  route`, `Miami Orlando route`, `safest path Miami Orlando` all work.
- **All information in English:** every label, chip and chat reply is
  English. Roman Urdu commands are still understood (for example
  `Miami se Orlando safest path batao`), but the assistant always
  replies in English.

The model, metrics and hotspots are byte-identical to v5/v6/v7.

## V7 — CHAT AGENT (2026-12-13): built-in assistant that explains AND does the work

Tap **AI Chat** (bottom-right, on every page). The ACCIDENTIQ Assistant
understands English and Roman Urdu commands and always replies in English (v8) and,
when you give it a job, it does the work itself using the project's own
agents - the result appears in the chat AND on the relevant page (routes
drawn on the live map, Predict form filled with the result shown).

**Honest design:** this is a built-in intent engine, NOT an LLM, and it
needs **no API key**. It understands a documented set of commands; every
number in its replies is read at answer time from the real project files
(`models/metrics.json`, `models/hotspots.json`) or from the live services
(Nominatim, OSRM, Open-Meteo). An unknown question gets an honest fallback
listing what it can do - it never invents a number.

Example commands (English; Roman Urdu input is understood too):

- Detail: `What is this project?` · `Model results` ·
  `How many agents?` · `Dataset details` · `Why the balanced model?` ·
  `Why F1, not accuracy?` · `How is the safest path decided?` · `Viva help`
- Route (real roads + live weather + SAFEST PATH, drawn on the map):
  `Miami to Orlando safest path` · `LA to SF safest path` ·
  `route MIA to ORL` ·
  any two real places work (known cities or free-text address search)
- Predict (form filled + result shown): `Predict at night in rain` ·
  `Predict severity at night in rain in PA` · conditions understood:
  raat/din, subah/shaam/dopahar, rush hour, barish, dhund, barf, junction,
  signal, crossing, kam/zyada visibility, hour numbers (e.g. `5 baje`,
  `11 pm`), state codes/names and known cities
- Compare: `Compare day and night rain`
- Hotspots: `Most dangerous city?` · `Miami details` ·
  `State with the most accidents`
- Live weather: `Weather in Miami` · `MIA weather`
- Follow-ups keep a small context: after a route, `and Orlando to Tampa?`;
  after a prediction, `now at night`. Type `Help` for the full list.

Route/weather chat actions need internet (same live services as the Map
page); detail, prediction, compare and hotspot answers work offline.
The model, metrics and hotspots are byte-identical to v5/v6. Backend:
`backend/agents/chat_agent.py` + `POST /api/chat`. The Chat Agent is the
11th node in the Command Center agent network.

## V6 — LIVE MAP (2026-12-13): real street map, real road routes, live weather

The Map & Safe Route page is now usable in real life. **Live map, real roads
and live weather. Accident risk is scored from real accident history
(2016-2023). Live traffic is not included** (that needs a paid API key; this
project does not fake it).

- **Live street map:** Leaflet (library vendored in `frontend/vendor/leaflet/`,
  works offline) with real OpenStreetMap street tiles in their standard
  light/white style (v8 removed the v6/v7 dark CSS filter), attribution "© OpenStreetMap contributors" on the map. Zoom
  and pan freely. The 60 real hotspot cities are overlaid as circles (size =
  accident count; colour = serious share: red 25%+, orange 19-25%, yellow
  13-19%, green under 13%); click a city for total accidents, serious % and
  peak (rush) hour. (CARTO's dark basemap was tested first; its tiles now say
  "API KEY REQUIRED", so free OSM tiles are used instead.)
- **Address search + My Location:** type any real place in From/To
  (autocomplete via the backend proxy `GET /api/geocode`, Nominatim /
  OpenStreetMap geocoding, cached and throttled to ~1 request/second per its
  fair-use policy), use the quick-pick city dropdowns, or tap **USE MY
  LOCATION** (browser geolocation; denial is handled gracefully).
- **Real road routes:** `POST /api/live-route` asks the OSRM public router
  for up to 3 real driving alternatives (real road geometry, distance,
  driving time), draws them on the live map, and marks exactly one
  **SAFEST PATH**.
- **Live weather + risk scoring:** current weather at each route's midpoint
  comes from Open-Meteo (temperature, humidity, precipitation, wind,
  pressure, visibility), converted to the model's units and trained weather
  labels. Risk per route = 70% real accident history sampled along the
  actual route geometry (~20 points, nearest hotspot city, distance-weighted
  serious share) + 30% the trained model's expected severity under the live
  weather and chosen travel hour. Formula documented in
  `backend/agents/live_agent.py`. If live weather is unreachable, routes still
  return with the model part scored on neutral weather and labelled as such.
- **Internet requirement + offline fallback:** the live map, address search,
  routing and weather need internet. The v5 offline SVG map and city-dropdown
  planner remain as the **Offline Map** toggle on the same page, and the GUI
  falls back to it with a clear notice if live services cannot be reached.
  Everything else (Predict, Training Lab, Hotspots, Dataset) works offline.
- **Model unchanged:** the shipped Balanced LightGBM `best_model.pkl`,
  `metrics.json` and `hotspots.json` are byte-identical to v5. No new Python
  dependencies (live calls use the standard library).
- **Services used (all free, no API keys):** OpenStreetMap tiles +
  Nominatim geocoding (© OpenStreetMap contributors), OSRM routing
  (router.project-osrm.org), Open-Meteo weather (api.open-meteo.com).
  Public fair-use limits apply - this is a single-user student project, not a
  bulk/commercial service.

## V5 — SUPER (2026-12-03): 1.5M-row super training, user-selected balanced LightGBM, Map & Safe Route, scenario compare

- **Super training:** the shipped model was trained on a **1,500,000-row stratified
  sample** of the full 7,728,394-row Kaggle US Accidents dataset (80/20 stratified
  split, random_state 42: 1,200,000 train / 300,000 test). Nine experiments were
  run across six model families (Logistic Regression, Decision Tree, Random Forest,
  Gradient Boosting, XGBoost, LightGBM — plain and balanced-weighted versions).
  Full table: EXPERIMENTS-v5.md. Total training time 58.7 minutes.
- **Final model — a deliberate, documented choice:** plain LightGBM had the top
  F1-macro by only 0.0008 (0.3535 vs 0.3527), but it almost never predicts the
  most dangerous class (Severity 4 F1 0.0414). The user selected the **balanced
  LightGBM** instead: accuracy 0.5293, F1-macro 0.3527, Severity 3 F1 0.5041,
  Severity 4 F1 0.1683. The shipped `best_model.pkl` is that exact experiment
  model (preprocessing pipeline + classifier in one file); it was re-verified
  after packaging and reproduced the experiment confusion matrix exactly.
  Note: v5 F1 (0.3527) is NOT directly comparable to v4's 0.3872 — v5 was tested
  on a much bigger and stricter 300,000-row test set from a different sample.
- **More features, no leakage:** v5 adds 10 pre-accident road flags (Amenity,
  Bump, Give_Way, No_Exit, Railway, Roundabout, Station, Stop, Traffic_Calming,
  Turning_Loop), Wind_Chill(F) and Wind_Direction. Nothing derived from End_Time,
  Distance or Description is used.
- **Prediction-time defaults** for features the Predict form does not ask about
  (fixed, documented): the 10 road flags = 0 (not present; each occurs in under
  3% of real accidents), Wind_Chill(F) = the chosen Temperature, Wind_Direction =
  "CALM" (most common value), Start_Lat/Lng = a fixed central-US point
  (39.0, -98.0) — the Route Agent passes real city coordinates instead.
- **Map & Safe Route page (new):** a fully offline US map (no internet tiles)
  with the top 60 hotspot cities computed from ALL 7,728,394 rows — dot size =
  accident count, colour = serious-accident share (red = most dangerous), click
  a city for its total accidents, severe % and peak (rush) hour. The Safest
  Route planner compares 2-3 routes through real cities: risk = 70% historical
  severe-accident share of the route cities + 30% the trained model's expected
  severity for the chosen hour/weather; the lowest-risk route gets the
  SAFEST PATH badge. **Based on real accident history 2016-2023 — not live
  traffic.** Distances are straight-line (haversine) approximations.
- **Predict page additions:** "Compare two scenarios" (side-by-side results with
  a plain-language verdict) and "Biggest influences on THIS prediction" —
  the winning model's global feature importances filtered to factors that are
  risky/active in the specific case (honestly labelled; it is not SHAP).
- **Documents:** docs/PROJECT-REPORT.docx and docs/VIVA-PREP.docx are included.
- The v4 dropdown-only Predict form and the easy-to-read result card are
  unchanged. Runtime needs `lightgbm` (in requirements.txt); XGBoost is only
  needed if you retrain from the Training Lab.

## V4 — EASY INPUTS (2026-12-02): dropdown-only Predict form + easy-to-read result (model UNCHANGED)
Requested after v3 was confirmed running: typing numbers into the Predict
form allowed impossible values (the user's own test typed Precipitation = 10
and Pressure = 300, which do not occur in the real data). V4 is a
**frontend-only** change — the trained model, `models/metrics.json`,
`models/hotspots.json`, the data CSV and all backend logic are byte-identical
to v3 (only the BUILD stamp text changed in `backend/app.py`).

- **Every Predict input is now a dropdown** — no typing, no checkboxes:
  State (all 49 state codes from the training data), Weather (the trained
  top-10 labels), Temperature, Visibility, Precipitation, Wind Speed,
  Humidity and Pressure (realistic value ranges only, with friendly labels
  like "10 miles - Clear View", "0 - No Rain", "17 - 5 PM (Rush Hour)"),
  Hour (0-23 with rush-hour hints), Weekday, Day/Night, and Crossing /
  Junction / Traffic Signal as simple Yes/No dropdowns. The values sent to
  `/api/predict` keep exactly the same field names and types as v3.
- **The result card is now easy to understand:** the big "Severity N - Risk"
  headline, one plain-English sentence explaining what that severity means,
  a green-to-red **risk meter** (Low / Medium / High / Critical) with a marker
  on the predicted level, the model's confidence as **4 labelled bars**
  ("Severity 1 - Very Small" ... "Severity 4 - Very Dangerous") instead of a
  one-line percentage list, the reasons in plain words, and the model's top
  factors with friendly names ("Time of Year", "Location of Accident",
  "Air Pressure"...) instead of raw column names.
- **Model and metrics are UNCHANGED from v3:** Random Forest (40 trees,
  depth 21, leaf 6) — **accuracy 0.6444 / F1-macro 0.3872**, still the best
  model; Logistic Regression 0.3952 / 0.2710 · Decision Tree 0.5822 / 0.3470 ·
  Gradient Boosting 0.8085 / 0.3231, all on the same 79,721-row real test set.

## V3 — FINAL (2026-12-02): experiment-tuned model, everything else verified page by page
This is the final version. The shipped model **changed** — honestly earned, not
for novelty: 14 controlled experiments were run on the *same* data, *same*
train/test split and *same* preprocessor as v2 (full table in `EXPERIMENTS.md`).
Re-running v2's exact Random Forest config first reproduced v2's numbers
exactly (acc 0.5875 / F1-macro 0.3627), so the comparison is fair.

- **Adopted:** Random Forest re-tuned to **40 trees, max depth 21,
  min_samples_leaf 6** (class_weight `balanced_subsample`, as in v2). Deeper
  trees helped; tree count saturated early, so fewer, deeper trees keep the
  model file at **62.7 MB** (inside the ~80 MB cap). Two stronger-on-paper
  configs were rejected on size alone (F1 0.3861 at 143 MB; F1 0.3881 at 94 MB).
- **New real results** (same 79,721-row test set, from the v3 pipeline run in
  `models/metrics.json` / `training_log.txt`): **Random Forest acc 0.6444 /
  F1-macro 0.3872 — BEST (+0.0245 F1 over v2)** · Logistic Regression 0.3952 /
  0.2710 · Decision Tree 0.5822 / 0.3470 · Gradient Boosting 0.8085 / 0.3231 —
  the other three models are unchanged from v2 and reproduced their v2
  numbers exactly, as expected.
- **Rejected by the data, honestly:** ExtraTrees balanced (F1 0.3178),
  class-weighted Gradient Boosting (0.3527 / 0.3591), a tuned Decision Tree
  (0.3490), and a feature variant dropping Month + Start_Lat + Start_Lng
  (0.3309 — those features genuinely help on this split, so they were kept).
- Retraining from the GUI (Training Lab → TRAIN) uses this same v3 config in
  `backend/agents/training_agent.py`, so a retrain reproduces this model.
- All 5 GUI pages were screenshot-checked in this final build, and the
  prediction endpoint was live-tested with low-risk and high-risk scenarios.
- **Prediction-form fix found during the v3 polish check:** the Predict page
  offered weather labels ("Rain", "Snow", "Fog"...) that are not categories
  the model was trained on, so they were silently one-hot encoded as all-zero
  and blunted predictions. The form now offers exactly the trained top-10
  weather labels (Fair, Clear, Mostly Cloudy, ..., Light Rain, Light Snow,
  Other), and the Prediction Agent maps common synonyms (Rain → Light Rain,
  Snow → Light Snow, Fog/Thunderstorm/etc → Other) for API callers. The
  trained model and its metrics are untouched by this fix.

## V2 — TRAINED ON REAL DATA (2026-12-02) — history (model superseded by V3 above)
This v2 copy is **already trained on real data** — just run START.bat and the
results are there (Training Lab + Hotspots pages show the real numbers).

- **Dataset source:** Kaggle **US Accidents (2016-2023)** by **Sobhan Moosavi**
  (kaggle_id `sobhanmoosavi/us-accidents`), obtained via its Hugging Face mirror
  `yuvidhepe/us-accidents-updated` (the mirror's metadata carries the same
  kaggle_id; verified before use). All 7 parquet shards were downloaded:
  **7,728,394 real accident rows**, 46 columns, **2016-01-14 to 2023-03-31**,
  49 states. Full-dataset Severity mix: 1 = 67,366 · 2 = 6,156,981 ·
  3 = 1,299,337 · 4 = 204,710.
- **Training sample:** a 400,001-row random sample drawn proportionally from
  all 7 shards (natural Severity mix kept, not balanced artificially) is in
  `data/US_Accidents_March23.csv` in this zip, so you can retrain yourself.
  After cleaning, **398,604 rows** were analysed (318,883 train / 79,721 test,
  stratified split).
- **Real results** (test set, computed by the run saved in `models/metrics.json`):
  Logistic Regression acc 0.3952 / F1-macro 0.2710 · Decision Tree 0.5822 / 0.3470 ·
  **Random Forest 0.5875 / 0.3627 — BEST, saved as `models/best_model.pkl` (52 MB)** ·
  Gradient Boosting 0.8085 / 0.3231 (highest accuracy but mostly by predicting
  the majority class — that is why the best model is picked by F1-macro).
  Severe accidents (Severity 3+4) = **19.5%**. Top state: **CA**, top city: **Miami**.
  Honest context: Severity 2 is ~80% of all accidents, so F1-macro is modest —
  these are the real numbers, not inflated ones.
- **Two v2 code fixes, both found by training on the real data:** (1) the
  preprocessor now forces dense one-hot output — with 49 states the combined
  matrix is sparse and Gradient Boosting refused to train on it; (2) Random
  Forest is capped at 60 trees / depth 18 / min leaf 8 so the saved model file
  stays laptop-friendly (an uncapped forest on 320k rows grows to GBs; the
  metrics above are from a full re-train with exactly this config).
  Full agent log of the training run: `training_log.txt`.
- **Retrain with your own full Kaggle CSV:** replace `data/US_Accidents_March23.csv`
  with the full file from Kaggle (Step 1 below), then Training Lab → pick a
  sample size → TRAIN ALL MODELS. The GUI will overwrite metrics/model with
  your new real run.

A multi-agent machine learning system that trains real ML models on the real
Kaggle **US Accidents (2016-2023)** dataset by **Sobhan Moosavi** (7.7 million
records, 49 US states, Severity 1-4) and predicts how severe an accident
scenario is likely to be.

## Agents (real backend modules in backend/agents/)
- **Boss** - orchestrates the whole pipeline and reports live progress
- **Data Agent** - finds/loads the real CSV, reports rows, columns, date range
- **Cleaning Agent** - duplicates, invalid rows, missing-value handling
- **Feature Agent** - hour, weekday, month, weekend, rush hour, night, road flags
- **Training Agent** - trains Logistic Regression, Decision Tree, Random Forest, Gradient Boosting, XGBoost, LightGBM
- **Evaluation Agent** - accuracy, precision/recall/F1 (macro), confusion matrix; best model wins by F1
- **Prediction Agent** - loads the saved best model and predicts a new scenario with reasons
- **Hotspot Agent** - top states/cities/hours/weather and severe % from the real data

All metrics shown in the GUI come from an actual training run saved in
`models/metrics.json`. Before training, the GUI honestly shows "Not trained yet".
No synthetic dataset and no fabricated metrics are shipped.

## Step 1 - Dataset (a real sample is already inside - this step is OPTIONAL)
A 400,001-row real sample of the dataset is already in the `data` folder, and
the model in `models` is already trained on it - you can skip straight to
Step 2. Only if you want to retrain on the FULL dataset (the full CSV is
about 1.5 GB, so it is not inside this zip) do you need these Kaggle steps:

1. Go to https://www.kaggle.com/datasets/sobhanmoosavi/us-accidents
2. Sign in with a free Kaggle account.
3. Click **Download**, then unzip the downloaded file.
4. Copy **US_Accidents_March23.csv** into this project's **data** folder.
   (Any file named `US_Accidents*.csv` in data/ also works.)
5. Optional helper: run `python download_data.py` - it tries the Kaggle API
   and otherwise prints these same manual steps.

## Step 2 - Run the project (Windows)
1. Double-click **START.bat** (top folder). It creates `.venv`, installs
   requirements, kills any old server on port 8000, and opens the browser.
2. Or manually: `python run.py`
3. Open http://127.0.0.1:8000

## Step 3 - Train and use
1. Open **Training Lab**, pick a sample size (300,000 recommended for a laptop;
   training uses a stratified sample of real rows so the Severity mix is kept,
   and the exact size used is recorded in metrics.json and shown in the GUI).
2. Press **TRAIN ALL MODELS** and watch the agents work in Mission Control.
3. See the model comparison table, confusion matrix and feature importance.
4. Open **Predict Severity**, fill a scenario, and get a prediction from the
   saved best model. Open **Hotspots & Insights** for real data charts.

## Notes / honest limits
- Severity 2 dominates the real dataset, so models use class weighting and
  F1-macro (not accuracy alone) to pick the best model.
- XGBoost is not a hard dependency; Gradient Boosting uses scikit-learn's
  HistGradientBoosting, which installs cleanly everywhere.
- Prediction uses average US coordinates as a fixed location input; the
  scenario fields in the form are the ones that change the prediction.


## v10 CLEAR (2026-12-13) - clear map, easy output, falling text
- **Hideable route panel:** after a route is found (panel or chat) the
  location-selection panel hides itself so the full map and route are clear.
  Tap **ROUTE PANEL** on the map to bring it back (your From/To stay filled),
  or **HIDE PANEL** inside it to hide it anytime. The City Details card also
  has a close (x) button and hides when a route is drawn.
- **Easy output:** route results now start with a plain verdict
  ("SAFEST ROUTE: A -> B - take the glowing cyan route..."), a simple
  comparison table (Route | Distance | Driving Time | Risk Level | Verdict,
  safest row highlighted), and labelled rows with risk explained in plain
  words. Predict and Compare start with a "Simple answer:" line. All numbers
  are the same real values as before - presentation only.
- **Falling text:** new results cascade in from above with a cyan glow -
  intercept-feed entries, route verdict/table/cards, prediction results,
  chat messages, and Mission Control status changes.

## v11 FIX (2026-12-13) - Training Lab retrain bug fix
- **Bug:** pressing TRAIN ALL MODELS failed with `ERROR: ['Severity']` and the
  Cleaning Agent stayed stuck on WORKING. Root cause: the stratified sampler
  used `groupby("Severity").apply(...)`; in pandas 3.x that silently drops
  the grouping column, so the sample lost its Severity column.
- **Fix:** the sampler now samples each Severity class explicitly (keeps every
  column, every pandas version), column names are normalised
  (strip/case-insensitive), and every failure shows a plain-English message.
  On any failure all agent statuses reset cleanly - no agent stays stuck on
  WORKING - and TRAIN can simply be pressed again without restarting.
- **Shipped-model protection:** before a retrain, the shipped
  model/metrics/hotspots are backed up to `models/backup_shipped/`. The
  retrain candidate is saved separately (`retrain_candidate.pkl` +
  `retrain_metrics.json`) and only becomes the active model if its best
  F1-macro beats the shipped model's (0.3527). Otherwise the shipped model
  stays active and the GUI says so. **RESTORE SHIPPED MODEL** (Training Lab)
  brings the shipped trio back in one click. Map hotspots from the full
  7.7 million-row analysis are never overwritten by a sample retrain.
- Sample sizes larger than the shipped 400,001-row CSV simply use all rows
  in the file (the log says so honestly).

## v12 CHATFIX (2026-12-15) - chatbot weather wrong-city fix
- **Bug:** asking the chat agent for one city's weather could answer for a
  different city. Three causes: (1) the route parser ran before the
  weather intent and hijacked queries containing two place-like words
  ("weather in Seattle Washington" became a Seattle-to-Washington route;
  ordinary words like "day"/"sat" matched Dayton/San Antonio airport
  aliases); (2) fuzzy matching used the first word of multi-word city
  names, so "Santa Fe"/"San Marcos" became San Diego, "Fort Collins"
  became Fort Lauderdale and "Saint Louis" became Saint Paul; (3) state
  qualifiers were ignored ("Portland ME" answered Portland OR,
  "Columbia MO" answered Columbia SC), and the state table was missing
  AK/HI/ME/NH.
- **Fix:** weather intent is checked before route parsing; fuzzy matching
  only applies to partial/misspelled single-word city names, never to
  generic prefixes (san/santa/fort/new/saint/grand/long...); a state or
  country qualifier written after a city is attached to that city and
  geocoded exactly as asked; common non-hotspot cities (Boston, Santa Fe,
  Fort Collins, Saint Louis...) resolve with their correct state;
  geocode results are verified against the asked name. Two cities, a bare
  state, or an unverifiable place now get an honest clarification naming
  what was understood - never a silent answer for a different city.
- The same fixed matcher is used for route, hotspot-detail and predict
  place parsing. Shipped model/metrics/hotspots are unchanged.

## v13 SPEED (2026-12-16) - map + chat speed fix
- **Problem:** the Map page and the Chat Agent had become slow.
- **Causes found by profiling:** the dark-map CSS filter repainted the
  whole screen on every pan/zoom frame; the radar canvas redrew at 60fps
  even on other pages; the GUI rebuilt every table/bar/feed every 8 seconds;
  `/api/dataset/info` re-read the 158 MB CSV header with pandas on every
  poll; chat weather for known cities waited on a Nominatim geocode call
  before the weather call; route alternatives were scored one after
  another; prediction ran the model twice (predict + predict_proba).
- **Fixes (theme and working unchanged):** dark filter moved onto each
  cached tile bitmap + Leaflet canvas renderer for hotspot circles/routes;
  radar at ~30fps and paused off-page/hidden tab; refresh is parallel,
  light (status+agents) every 8s and heavy only every 60s/on change, with
  render-on-change; dataset info + metrics/hotspots JSON cached by mtime;
  known cities use built-in coordinates (no geocode wait), route places
  resolve in parallel, route alternatives score in parallel, shorter
  service timeouts; model/chat warm up in the background at startup;
  single-pass prediction; falling-text uses transform/opacity only.
- **Measured (same VM, before -> after):** map drag-pan ~43 -> ~50 fps
  (headless), refresh() 86 -> 11 ms, chat weather Santa Fe 3.17 s -> 0.97 s
  and Lahore 1.55 s -> 0.90 s (first ask; repeats ~5 ms from cache),
  predict median 85 -> 22 ms, dataset/info 7.5 -> 1.5 ms. Live weather /
  routing still need internet, so first-ask times vary with the network.
- Shipped model/metrics/hotspots are unchanged (byte-identical).
