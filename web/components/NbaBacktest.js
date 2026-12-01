const sign = (x) => (x == null ? "–" : `${x > 0 ? "+" : ""}${x}%`);
function Table({ rows }) {
  rows = Object.fromEntries(Object.entries(rows || {}).map(([k, v]) => [k, { ...v, "win %": v["win %"], "break-even win %": v["break-even win %"] ?? v["needed %"], "ROI 95% range %": v["ROI 95% range %"] ?? v.range }]));
  return (<div className="board"><table><thead><tr><th></th><th className="n">Picks</th><th className="n">Win rate</th><th className="n">Needed</th><th className="n">Return per pick</th><th className="n">Likely range</th></tr></thead>
    <tbody>{Object.entries(rows || {}).map(([k, v]) => (<tr key={k}><td><b>{k}</b></td><td className="n">{v.bets}</td><td className="n">{v["win %"]}%</td>
      <td className="n dim">{v["break-even win %"]}%</td><td className={`n ${v["ROI %"] >= 0 ? "pos" : "neg"}`}>{sign(v["ROI %"])}</td>
      <td className="n dim">{v["ROI 95% range %"]?.map(sign).join(" to ")}</td></tr>))}</tbody></table></div>);
}
export default function NbaBacktest({ b, league = "NBA" }) {
  if (!b || !b["lines graded"]) return (<><h1>{league} backtest</h1><p className="lede">The backtest appears here once it has run.</p></>);
  const acc = b["accuracy (Brier, lower=better)"] || {};
  const upKey = Object.keys(b).find((k) => k.startsWith("upgrade test"));
  return (<>
    <h1>{league} backtest against Stoiximan</h1>
    <p className="lede">{b["lines graded"].toLocaleString("en-GB")} real Stoiximan {league} player-prop lines from {b.games} games ({b.from} to {b.to}), priced 6 hours before tip-off. Stoiximan's average margin on these lines is {b["bookmaker margin %"]}%. The model only used information available before each game.</p>
    <Table rows={b.strategies} />
    {upKey && (<>
      <h2>Upgrade: blending the model with Stoiximan's price</h2>
      <p className="lede">{b.upgrade_lede || "The model on its own was overconfident. The blend was tuned on games up to 5 November and tested only on the 132 games after it."} Accuracy score on those games: model alone {b["upgrade accuracy (Brier, test period)"]["model alone"]}, blended {b["upgrade accuracy (Brier, test period)"].blended}, Stoiximan {b["upgrade accuracy (Brier, test period)"].Stoiximan} (lower is better).</p>
      <Table rows={b[upKey]} />
    </>)}
    <h2>Accuracy score (lower is better)</h2>
    <div className="stats">
      <div className="stat"><strong>{acc.model}</strong><span>model</span></div>
      <div className="stat"><strong>{acc["Stoiximan at bet time"]}</strong><span>Stoiximan</span></div>
      <div className="stat"><strong>{acc["blend 55/45"]}</strong><span>model and Stoiximan blended</span></div>
      <div className="stat"><strong>{acc["coin flip"]}</strong><span>coin flip</span></div>
    </div>
    <h2>Week by week (top 10 per game)</h2><Table rows={b["by week (top 10 per game)"]} />
    <h2>By stat (gap 5+)</h2><Table rows={b["by stat (gap 5+)"]} />
    <h2>Over or under (gap 5+)</h2><Table rows={b["by side (gap 5+)"]} />
    <div className="note">{b.note ? b.note + " " : ""}Blind bets lose: always under {sign(b["always under ROI %"])}, always over {sign(b["always over ROI %"])}. The likely range resamples whole games, because lines in the same game tend to win or lose together. {league === "NBA" ? "Since 28 November the live picks use the blended chance, with at most one line per player. Also tested and not used: the game's spread and total as inputs (no gain) and Pinnacle as a second opinion (on the lines it prices, Pinnacle's props were no sharper than Stoiximan's, and picks it agreed with did worse). Betting every clear Stoiximan underdog blindly makes about +3% to +5%, so part of the edge is that pricing habit; the model's picks do much better than that. Without injury news (assuming everyone from the last three games plays) the top-10 strategy still returned about +16%. The model is overconfident at the extremes: when it says 75%+, those picks won about 60%. Points and points-combo lines roughly break even; the gains come from assists, rebounds and threes. " : ""}{b.limits || "Limits: one bookmaker and five weeks of one season, so treat the paper log as the real test."}</div>
  </>);
}
