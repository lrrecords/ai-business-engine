type Props = {
  onOpenTrading: () => void
}

export function TradingHubCard({ onOpenTrading }: Props) {
  return (
    <article className="panel trading">
      <h3>Trading Hub</h3>
      <p>
        Mode: <span className="pill neutral">Paper</span>
      </p>
      <p>Strategies: 6 | Alerts: 3 | PnL (sim): +2.1%</p>
      <p className="mini-note">Target blend: Intellectia + OctoBot + TradingView behavior</p>
      <button className="btn primary wide" onClick={onOpenTrading}>Open Trading Section</button>
    </article>
  )
}
