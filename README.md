# Basketball player-prop pricing model

An independent model that prices basketball player props (points, rebounds, assists, threes and their combinations)
in the **EuroLeague, the NBA, US college basketball (NCAA) and the Greek, Spanish and Italian leagues**, and compares
every price with Stoiximan's.

Every pick is committed to this repository **before tip-off**, graded from the official box score afterwards, and
checked against Stoiximan's closing price. The commit history is the audit trail: anyone can see what the model said
and when. **Paper trading only; no money is wagered.**

Track record: https://model.konstantinospatsis.com/overview (guest login on request)
Contact: Konstantinos Patsis, constantine.patsis@gmail.com

## How to verify the record

| What | Where |
|---|---|
| Picks as logged before each game (time, line, odds, model and Stoiximan probability) | `engine/runner/*paper_log.csv` |
| When each pick was logged | the commit that added it (`git log -p engine/runner/nba_paper_log.csv`) and the `logged_at` column |
| Result of each pick | `actual`, `result` columns, filled from official box scores after the game |
| Closing price (Stoiximan, one minute before tip-off) | `close_over_odds`, `close_under_odds`, `clv` columns |
| Every line the model priced, not only the picks | `engine/runner/*scored*.csv` |

Logs: `paper_log.csv` (EuroLeague), `nba_paper_log.csv`, `ncaa_paper_log.csv`, `dom_paper_log.csv` (Greek, Spanish and Italian leagues).

## How the model works

1. **Minutes.** Gradient-boosted models predict each player's minutes and a likely range, from his recent and season
   minutes, role, rest, the opponent, the expected margin and which teammates are out (official injury reports).
2. **Production per minute.** Separate models predict points, rebounds, assists and threes per minute from recent and
   long-run rates and the opponent's defence.
3. **Simulation.** Each game is simulated 8,000 times, drawing minutes from their range and stats from overdispersed
   count distributions, with points, rebounds and assists linked so combination markets stay consistent.
4. **Calibration.** Probabilities are calibrated against real bookmaker lines; in the NBA and NCAA the final probability
   blends the model with the bookmaker's no-margin price, which was more accurate than either alone.
5. **Testing.** Every change is tested out of time: tuned on earlier games, judged only on later ones.

Data: official EuroLeague and domestic-league box scores, ESPN's public NBA and college data, official NBA injury
reports, and Stoiximan prices from the licensed OddsPapi feed.

## Backtests (real Stoiximan lines, priced six hours before tip-off)

| Competition | Lines | Games | Accuracy: model | Accuracy: Stoiximan |
|---|---|---|---|---|
| EuroLeague | 6,438 | 129 | 0.247 | 0.251 |
| NBA | 25,029 | 253 | 0.251 | 0.251 |
| NCAA | 2,856 | 95 | 0.254 | 0.250 |
| Greek, Spanish, Italian leagues | 1,190 | 53 | 0.240 | 0.249 |

Accuracy is the Brier score (lower is better; a coin flip scores 0.250). The live record is on the track-record page
and updates after every run.

## Repository layout

- `engine/` – data collectors, trained models, injury readers, odds feed, paper logs
  - `runner/daily_run.py` – the pipeline (`picks`, `grade`, `nba_picks`, `nba_grade`)
  - `nba/`, `ncaa/`, `dom/` – league-specific models, predictors and backtests
- `web/` – the Next.js site (Vercel)
- `.github/workflows/model.yml` – runs the pipeline; started on schedule by cron-job.org

## Limits

One bookmaker, a live record measured in weeks, paper stakes only. College basketball has almost no public injury
news. Results this strong are expected to come down as the sample grows; the closing-price check is the better guide.
