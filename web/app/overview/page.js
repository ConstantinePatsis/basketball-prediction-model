import overview from "@/data/overview.json";

export const metadata = { title: "Player-prop pricing: track record" };

const L = ["EuroLeague", "NBA", "NCAA", "Domestic leagues"];
const NAME = { EuroLeague: "EuroLeague", NBA: "NBA", NCAA: "NCAA (college)", "Domestic leagues": "Greek, Spanish and Italian leagues" };
const RULE = {
  EuroLeague: "every line with a gap of 5+ points",
  NBA: "top 10 lines per game",
  NCAA: "top 10 lines per game",
  "Domestic leagues": "top 10 lines per game",
};
const fmtDate = (d) => (d ? new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "–");
const num = (n) => (n == null ? "–" : n.toLocaleString("en-GB"));
const pct = (n) => (n == null ? "–" : `${n > 0 ? "+" : ""}${n}%`);

function Chart({ data }) {
  if (!data || data.length < 2) return null;
  const W = 900, H = 240, P = { l: 56, r: 92, t: 18, b: 30 };
  const ys = data.map((d) => d.profit_eur), max = Math.max(0, ...ys), min = Math.min(0, ...ys);
  const x = (i) => P.l + (i * (W - P.l - P.r)) / (data.length - 1);
  const y = (v) => P.t + ((max - v) * (H - P.t - P.b)) / (max - min || 1);
  const path = data.map((d, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(d.profit_eur).toFixed(1)}`).join(" ");
  const area = `${path} L${x(data.length - 1).toFixed(1)},${y(0).toFixed(1)} L${x(0).toFixed(1)},${y(0).toFixed(1)} Z`;
  const last = data[data.length - 1];
  const ticks = [0, Math.round(max / 2 / 500) * 500, Math.floor(max / 500) * 500].filter((v, i, a) => a.indexOf(v) === i && v <= max);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="ov-chart" role="img"
      aria-label={`Cumulative paper result rose to €${num(Math.round(last.profit_eur))} by ${fmtDate(last.date)}`}>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} className={t === 0 ? "zero" : "grid"} />
          <text x={P.l - 10} y={y(t) + 4} textAnchor="end">€{num(t)}</text>
        </g>
      ))}
      <path d={area} className="area" />
      <path d={path} className="line" />
      <circle cx={x(data.length - 1)} cy={y(last.profit_eur)} r="5" className="dot" />
      <text x={x(data.length - 1) + 12} y={y(last.profit_eur) + 6} className="end">€{num(Math.round(last.profit_eur))}</text>
      <text x={P.l} y={H - 8}>{fmtDate(data[0].date)}</text>
      <text x={W - P.r} y={H - 8} textAnchor="end">{fmtDate(last.date)}</text>
    </svg>
  );
}

export default function Overview() {
  const o = overview || {};
  const t = o.totals || {};
  const lg = o.leagues || {};
  const bt = o.backtests || {};
  const beats = L.filter((k) => lg[k] && lg[k].brier_model < lg[k].brier_book).length;
  return (
    <div className="ov">
      <section className="ov-hero">
        <h1>Player-prop prices, logged before tip-off and graded against Stoiximan's own closing line.</h1>
        <p className="ov-lede">
          An independent model that prices basketball player props (points, rebounds, assists, threes and their combinations)
          in the EuroLeague, the NBA, US college basketball and the Greek, Spanish and Italian leagues. Since {fmtDate(t.since)} it has
          logged {num(t.graded)} graded picks against Stoiximan's prices. On those picks it was the more accurate of the two
          in {beats} of {Object.keys(lg).length} competitions.
        </p>
      </section>

      <section aria-labelledby="record">
        <h2 id="record">Live record</h2>
        <div className="board">
          <table className="ov-table">
            <thead>
              <tr className="ov-group">
                <th></th><th></th>
                <th className="n" colSpan={2}>Accuracy (lower is better)</th>
                <th className="n" colSpan={2}>Closing price moved</th>
                <th></th>
              </tr>
              <tr>
                <th>Competition</th>
                <th className="n">Graded picks</th>
                <th className="n">Model</th>
                <th className="n">Stoiximan</th>
                <th className="n">Toward pick</th>
                <th className="n">Away</th>
                <th className="n">Paper return</th>
              </tr>
            </thead>
            <tbody>
              {L.filter((k) => lg[k]).map((k) => {
                const v = lg[k];
                const better = v.brier_model < v.brier_book;
                return (
                  <tr key={k}>
                    <td><b>{NAME[k]}</b><small className="ov-sub">since {fmtDate(v.since)}, {RULE[k]}</small></td>
                    <td className="n">{num(v.graded)}</td>
                    <td className={`n ${better ? "ov-win" : ""}`}>{v.brier_model.toFixed(3)}</td>
                    <td className="n">{v.brier_book.toFixed(3)}</td>
                    <td className="n">{v.clv_toward_pct == null ? "–" : `${v.clv_toward_pct}%`}</td>
                    <td className="n">{v.clv_away_pct == null ? "–" : `${v.clv_away_pct}%`}</td>
                    <td className="n">{pct(v.roi_pct)}</td>
                  </tr>
                );
              })}
              <tr className="ov-total">
                <td><b>All competitions</b></td>
                <td className="n">{num(t.graded)}</td>
                <td className="n" colSpan={2}></td>
                <td className="n">{t.clv_toward_pct}%</td>
                <td className="n">{t.clv_away_pct}%</td>
                <td className="n">{pct(t.roi_pct)}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="ov-foot">
          Accuracy is the Brier score of the probability each side gave the outcome (lower is better; a coin flip scores 0.250).
          Stoiximan's probability is its price with the margin removed. The closing check compares each pick's logged price with
          Stoiximan's last price before tip-off: a market that moves toward the pick is the usual sign of real information.
          Return assumes a €10 paper stake per pick at the logged odds. No money is wagered.
        </p>
      </section>

      <section aria-labelledby="curve">
        <h2 id="curve">Cumulative paper result</h2>
        <div className="ov-panel"><Chart data={o.cumulative} /></div>
      </section>

      <section aria-labelledby="verify" className="ov-two">
        <div>
          <h2 id="verify">How to check it</h2>
          <ol className="ov-steps">
            <li><b>Public and timestamped before the game.</b> Every pick is committed to a <a href={o.repo}>public GitHub repository</a> before
              tip-off. The commit history shows exactly what the model said and when, and anyone can check it.</li>
            <li><b>Graded from the official box score.</b> A pick is won or lost on the player's actual stat line; players who
              don't play are void, never counted as wins.</li>
            <li><b>Closing prices from the same feed.</b> Stoiximan's price one minute before tip-off is recorded for every pick,
              from the same licensed odds source used to log it.</li>
          </ol>
        </div>
        <div>
          <h2>Backtests before going live</h2>
          <div className="board">
            <table className="ov-table">
              <thead><tr><th>Competition</th><th className="n">Lines</th><th className="n">Model</th><th className="n">Stoiximan</th></tr></thead>
              <tbody>
                {L.filter((k) => bt[k]).map((k) => (
                  <tr key={k}><td>{NAME[k]}</td><td className="n">{num(bt[k].lines)}</td>
                    <td className="n">{bt[k].brier_model?.toFixed(3) ?? "–"}</td><td className="n">{bt[k].brier_book?.toFixed(3) ?? "–"}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="ov-foot">Real Stoiximan lines priced six hours before tip-off; the model used only information available before each game.</p>
        </div>
      </section>

      <section aria-labelledby="use">
        <h2 id="use">What it can do for a sportsbook</h2>
        <dl className="ov-uses">
          <div><dt>Price the long tail</dt>
            <dd>Role players, college games and domestic leagues are where human trading time is scarcest. The model prices every
              player prop on a game in seconds, with a minutes range and a full distribution behind each line.</dd></div>
          <div><dt>Flag exposure before sharp money</dt>
            <dd>A daily list of the posted lines most likely to move, ranked by the size of the disagreement, ahead of tip-off.</dd></div>
          <div><dt>An independent second opinion</dt>
            <dd>A model built outside the book, from different data and assumptions, as a check on the main lines.</dd></div>
        </dl>
      </section>

      <section className="ov-two">
        <div>
          <h2>Method in brief</h2>
          <p className="ov-text">Separate models predict each player's minutes (with a likely range) and his production per minute,
            from ten seasons of box scores and the current injury report. Each game is simulated 8,000 times, with points, rebounds
            and assists linked so combination markets stay consistent. Probabilities are calibrated against real bookmaker lines and
            every change is tested on games the model never saw.</p>
        </div>
        <div>
          <h2>Limits, stated plainly</h2>
          <p className="ov-text">Paper trading only, against one bookmaker. The live record is weeks old, not seasons. College
            basketball has almost no public injury news, and the domestic-league record started in December. Results this good are
            expected to come down as the sample grows; the closing-line check is the number to watch.</p>
        </div>
      </section>

      <section className="ov-contact">
        <h2>Contact</h2>
        <p className="ov-text"><b>Konstantinos Patsis</b>, Economics and Computer Science, New York University.
          {" "}<a href="mailto:constantine.patsis@gmail.com">constantine.patsis@gmail.com</a>. Happy to walk a trading or pricing team through the record, or run a pilot on markets you choose.</p>
        <p className="ov-stamp">Figures update automatically after every run. Last updated {o.generated ? new Date(o.generated).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Athens" }) : "–"} (Athens).</p>
      </section>
    </div>
  );
}
