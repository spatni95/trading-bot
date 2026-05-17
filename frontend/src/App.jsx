import { useEffect, useState } from 'react'
import './App.css'

const API_BASE = 'http://127.0.0.1:8000'

const today = new Date()
const monthAgo = new Date(today)
monthAgo.setDate(today.getDate() - 30)

const defaultBacktest = {
  startDate: dateInputValue(monthAgo),
  endDate: dateInputValue(today),
  capital: 500,
  targetCapital: 700,
  riskPercent: 1,
  rewardMultiple: 1.5,
  openingMinutes: 5,
  sessionMinutes: 60,
  maxLeverage: 4,
  strategy: 'momentum_scalp',
  profitTargetPercent: 15,
  minWinRate: 0,
  instrument: 'options',
  optionStructure: 'debit_spread',
  targetDelta: 0.4,
  spreadWidth: 2,
  optionDte: 0,
  maxContracts: 1,
}

function dateInputValue(value) {
  return value.toISOString().slice(0, 10)
}

function currency(value, decimals = 2) {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: decimals,
    minimumFractionDigits: decimals,
  }).format(Number.isFinite(value) ? value : 0)
}

function percent(value, decimals = 2) {
  return `${(Number.isFinite(value) ? value : 0).toFixed(decimals)}%`
}

function clampNumber(value, fallback) {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : fallback
}

function Stat({ label, value, tone }) {
  return (
    <div className={`stat ${tone ? `stat-${tone}` : ''}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}

function backtestPayload(settings) {
  return {
    symbol: 'SPY',
    start_date: settings.startDate,
    end_date: settings.endDate,
    capital: settings.capital,
    target_capital: settings.targetCapital,
    risk_percent: settings.riskPercent,
    opening_minutes: settings.openingMinutes,
    session_minutes: settings.sessionMinutes,
    reward_multiple: settings.rewardMultiple,
    max_leverage: settings.maxLeverage,
    strategy: settings.strategy,
    min_win_rate: settings.minWinRate,
    instrument: settings.instrument,
    option_structure: settings.optionStructure,
    target_delta: settings.targetDelta,
    spread_width: settings.spreadWidth,
    option_dte: settings.optionDte,
    max_contracts: settings.maxContracts,
    profit_target_percent: settings.profitTargetPercent,
  }
}

function applyPresetToSettings(preset, current) {
  if (!preset) return current
  return {
    ...current,
    capital: preset.capital,
    targetCapital: preset.target_capital,
    instrument: preset.instrument,
    optionStructure: preset.option_structure,
    strategy: preset.strategy,
    riskPercent: preset.risk_percent,
    rewardMultiple: preset.reward_multiple,
    openingMinutes: preset.opening_minutes,
    sessionMinutes: preset.session_minutes,
    targetDelta: preset.target_delta,
    spreadWidth: preset.spread_width,
    optionDte: preset.option_dte,
    maxContracts: preset.max_contracts,
    profitTargetPercent: preset.profit_target_percent ?? current.profitTargetPercent,
  }
}

function App() {
  const [settings, setSettings] = useState(defaultBacktest)
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [presets, setPresets] = useState(null)
  const [account, setAccount] = useState(null)
  const [accountStatus, setAccountStatus] = useState('Not connected')
  const [backtest, setBacktest] = useState(null)
  const [comparison, setComparison] = useState(null)
  const [backtestStatus, setBacktestStatus] = useState('Ready')

  const resultIsOptions = backtest?.instrument === 'options'
  const isMomentum = settings.strategy === 'momentum_scalp'

  function updateSetting(field, value) {
    setSettings((current) => ({
      ...current,
      [field]: [
        'startDate',
        'endDate',
        'instrument',
        'strategy',
        'optionStructure',
      ].includes(field)
        ? value
        : clampNumber(value, defaultBacktest[field]),
    }))
  }

  function applyRecommendedPreset() {
    setSettings((current) =>
      applyPresetToSettings(presets?.recommended, current) ?? defaultBacktest,
    )
  }

  function applyMomentumPreset() {
    setSettings((current) =>
      applyPresetToSettings(presets?.momentum_scalp, current),
    )
  }

  async function requestJson(path, options = {}) {
    const response = await fetch(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
    const data = await response.json()
    if (!response.ok) {
      throw new Error(
        typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail),
      )
    }
    return data
  }

  useEffect(() => {
    requestJson('/backtest/presets')
      .then((data) => {
        setPresets(data)
        const preset = data?.momentum_scalp ?? data?.recommended
        if (!preset) return
        setSettings((current) => applyPresetToSettings(preset, current))
      })
      .catch(() => setPresets(null))
  }, [])

  async function loadPaperAccount() {
    setAccountStatus('Connecting')
    try {
      const data = await requestJson('/broker/paper-account')
      setAccount(data)
      setAccountStatus('Connected')
    } catch (error) {
      setAccount(null)
      setAccountStatus(error.message)
    }
  }

  async function runBacktest() {
    setBacktestStatus('Running backtest on Alpaca SPY bars')
    setBacktest(null)
    setComparison(null)
    try {
      const data = await requestJson('/backtest/orb', {
        method: 'POST',
        body: JSON.stringify(backtestPayload(settings)),
      })
      setBacktest(data)
      setBacktestStatus('Complete')
    } catch (error) {
      setBacktestStatus(error.message)
    }
  }

  async function compareStrategies() {
    setBacktestStatus('Comparing all strategies on the same dates')
    setComparison(null)
    setBacktest(null)
    try {
      const data = await requestJson('/backtest/compare', {
        method: 'POST',
        body: JSON.stringify(backtestPayload(settings)),
      })
      setComparison(data)
      setBacktestStatus('Comparison complete')
    } catch (error) {
      setBacktestStatus(error.message)
    }
  }

  return (
    <main className="app-shell">
      <section className="hero-panel">
        <div>
          <p className="eyebrow">SPY options · first hour</p>
          <h1>Backtest toward $500 → $700 per month.</h1>
          <p>
            You do not need to tune delta or reward math manually. Use the
            recommended preset, run a backtest, then compare strategies. Results
            are historical research only — not a profit guarantee.
          </p>
        </div>
        <div className="account-card">
          <span>Alpaca paper account</span>
          <strong>{accountStatus}</strong>
          {account && (
            <div className="account-grid">
              <small>Equity {currency(account.equity)}</small>
              <small>Cash {currency(account.cash)}</small>
            </div>
          )}
          <button type="button" onClick={loadPaperAccount}>
            Connect paper account
          </button>
        </div>
      </section>

      <section className="goal-banner">
        <div>
          <strong>Your goal</strong>
          <p>
            Grow {currency(settings.capital, 0)} toward {currency(settings.targetCapital, 0)}{' '}
            this month (+{percent(((settings.targetCapital - settings.capital) / settings.capital) * 100, 0)}).
            Recommended: SPY <em>debit spreads</em>, 1% risk per trade, first 60 minutes only.
          </p>
        </div>
        <div className="goal-actions">
          <button type="button" className="secondary" onClick={applyMomentumPreset}>
            Use momentum scalp preset
          </button>
          <button type="button" className="secondary" onClick={applyRecommendedPreset}>
            Use ORB combo preset
          </button>
        </div>
      </section>

      <section className="backtest-layout">
        <form className="settings-panel" onSubmit={(event) => event.preventDefault()}>
          <div className="panel-heading">
            <p className="eyebrow">Step 1</p>
            <h2>Run a backtest</h2>
          </div>

          <label>
            <span>Start date</span>
            <input
              type="date"
              value={settings.startDate}
              onChange={(event) => updateSetting('startDate', event.target.value)}
            />
          </label>

          <label>
            <span>End date</span>
            <input
              type="date"
              value={settings.endDate}
              onChange={(event) => updateSetting('endDate', event.target.value)}
            />
          </label>

          <label>
            <span>Starting capital ($)</span>
            <input
              type="number"
              min="1"
              value={settings.capital}
              onChange={(event) => updateSetting('capital', event.target.value)}
            />
          </label>

          <label>
            <span>Monthly target ($)</span>
            <input
              type="number"
              min="1"
              value={settings.targetCapital}
              onChange={(event) => updateSetting('targetCapital', event.target.value)}
            />
          </label>

          <label>
            <span>Strategy</span>
            <select
              value={settings.strategy}
              onChange={(event) => updateSetting('strategy', event.target.value)}
            >
              <option value="momentum_scalp">Momentum scalp (enter with the move)</option>
              <option value="combo_confluence">ORB + VWAP combo</option>
              <option value="orb_breakout">Simple opening range breakout</option>
              <option value="orb_vwap_trend">ORB + VWAP trend</option>
              <option value="vwap_pullback">VWAP pullback</option>
              <option value="range_reversal">Failed breakout reversal</option>
            </select>
          </label>

          {isMomentum && (
            <label>
              <span>Exit when premium profit reaches</span>
              <div className="profit-target-row">
                {[10, 15, 20].map((target) => (
                  <button
                    key={target}
                    type="button"
                    className={
                      settings.profitTargetPercent === target ? 'active' : 'secondary'
                    }
                    onClick={() => updateSetting('profitTargetPercent', target)}
                  >
                    {target}%
                  </button>
                ))}
              </div>
              <p className="field-hint">
                Enter on 3-bar momentum + volume above VWAP. Take profit at{' '}
                {settings.profitTargetPercent}% on premium; stop if premium drops ~30%.
              </p>
            </label>
          )}

          <div className="action-row">
            <button type="button" onClick={runBacktest}>
              Run backtest
            </button>
            <button type="button" className="secondary" onClick={compareStrategies}>
              Compare all (+ momentum 10/15/20%)
            </button>
          </div>

          <button
            type="button"
            className="link-button"
            onClick={() => setShowAdvanced((value) => !value)}
          >
            {showAdvanced ? 'Hide advanced settings' : 'Show advanced settings'}
          </button>

          {showAdvanced && (
            <div className="advanced-block">
              <label>
                <span>Instrument</span>
                <select
                  value={settings.instrument}
                  onChange={(event) => updateSetting('instrument', event.target.value)}
                >
                  <option value="options">SPY options (default)</option>
                  <option value="stock">SPY shares</option>
                </select>
              </label>

              {settings.instrument === 'options' && (
                <>
                  <label>
                    <span>Option structure</span>
                    <select
                      value={settings.optionStructure}
                      onChange={(event) => updateSetting('optionStructure', event.target.value)}
                    >
                      <option value="debit_spread">Debit spread (safer)</option>
                      <option value="long_option">Long call / put</option>
                    </select>
                  </label>
                  <label>
                    <span>Delta (leave at 0.40 unless you know options)</span>
                    <input
                      type="number"
                      min="0.2"
                      max="0.6"
                      step="0.05"
                      value={settings.targetDelta}
                      onChange={(event) => updateSetting('targetDelta', event.target.value)}
                    />
                  </label>
                  <label>
                    <span>Spread width ($)</span>
                    <input
                      type="number"
                      min="0.5"
                      max="10"
                      step="0.5"
                      value={settings.spreadWidth}
                      onChange={(event) => updateSetting('spreadWidth', event.target.value)}
                    />
                  </label>
                  <label>
                    <span>Max contracts</span>
                    <input
                      type="number"
                      min="1"
                      max="5"
                      value={settings.maxContracts}
                      onChange={(event) => updateSetting('maxContracts', event.target.value)}
                    />
                  </label>
                </>
              )}

              <label>
                <span>Risk per trade ({percent(settings.riskPercent, 1)} ≈ {currency(settings.capital * settings.riskPercent / 100)} max loss)</span>
                <input
                  type="range"
                  min="0.5"
                  max="5"
                  step="0.5"
                  value={settings.riskPercent}
                  onChange={(event) => updateSetting('riskPercent', event.target.value)}
                />
              </label>
              <label>
                <span>Reward multiple (win vs risk on SPY move)</span>
                <input
                  type="number"
                  min="1"
                  max="3"
                  step="0.25"
                  value={settings.rewardMultiple}
                  onChange={(event) => updateSetting('rewardMultiple', event.target.value)}
                />
              </label>
              <label>
                <span>Opening range (minutes after 9:30 ET)</span>
                <input
                  type="number"
                  min="1"
                  max="15"
                  value={settings.openingMinutes}
                  onChange={(event) => updateSetting('openingMinutes', event.target.value)}
                />
              </label>
              <label>
                <span>Trading window (minutes, default 60 = until 10:30)</span>
                <input
                  type="number"
                  min="15"
                  max="120"
                  value={settings.sessionMinutes}
                  onChange={(event) => updateSetting('sessionMinutes', event.target.value)}
                />
              </label>
            </div>
          )}
        </form>

        <section className="results-panel">
          <div className="panel-heading">
            <p className="eyebrow">Step 2</p>
            <h2>Results</h2>
            <p>{backtestStatus}</p>
          </div>

          {comparison && (
            <div className="candidate-panel">
              <h3>Strategy comparison (same dates, options settings)</h3>
              {comparison.best && (
                <p className="best-line">
                  Best in this window: <strong>{comparison.best.strategy}</strong> — ended at{' '}
                  {currency(comparison.best.ending_capital)} ({comparison.best.target_reached ? 'target hit' : 'target not hit'})
                </p>
              )}
              <div className="trade-table-wrap compact">
                <table>
                  <thead>
                    <tr>
                      <th>Strategy</th>
                      <th>Ending</th>
                      <th>P/L</th>
                      <th>Return</th>
                      <th>Trades</th>
                      <th>Win rate</th>
                      <th>Drawdown</th>
                      <th>Target?</th>
                      <th>Exit %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.results?.map((row) => (
                      <tr key={row.strategy_key}>
                        <td>{row.strategy}</td>
                        <td>{currency(row.ending_capital)}</td>
                        <td className={row.pnl < 0 ? 'negative' : 'positive'}>{currency(row.pnl)}</td>
                        <td>{percent(row.return_percent)}</td>
                        <td>{row.trade_count}</td>
                        <td>{percent(row.win_rate)}</td>
                        <td>{percent(row.max_drawdown_percent)}</td>
                        <td>{row.target_reached ? 'Yes' : 'No'}</td>
                        <td>
                          {row.profit_target_percent
                            ? `${row.profit_target_percent}%`
                            : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {backtest && (
            <>
              <div className="metrics-grid">
                <Stat label="Strategy" value={backtest.strategy} />
                <Stat label="Starting" value={currency(backtest.starting_capital)} />
                <Stat label="Target" value={currency(backtest.target_capital)} />
                <Stat label="Ending" value={currency(backtest.ending_capital)} />
                <Stat
                  label="P/L"
                  value={currency(backtest.pnl)}
                  tone={backtest.pnl < 0 ? 'danger' : 'good'}
                />
                <Stat
                  label="Goal reached?"
                  value={backtest.target_reached ? 'Yes' : 'No'}
                  tone={backtest.target_reached ? 'good' : 'danger'}
                />
                <Stat label="Trades" value={backtest.trade_count ?? 0} />
                <Stat label="Win rate" value={percent(backtest.win_rate)} />
              </div>

              {backtest.trade_count === 0 && (
                <div className="empty-state warn">
                  No trades fired in this date range. Try a longer range, or check that Alpaca
                  keys are set and the backend can fetch IEX minute bars.
                </div>
              )}

              {backtest.trades?.length > 0 && (
                <div className="trade-table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Date</th>
                        <th>Side</th>
                        <th>Contracts</th>
                        <th>Debit</th>
                        <th>SPY entry</th>
                      <th>Exit</th>
                      <th>Reason</th>
                      <th>P/L</th>
                      </tr>
                    </thead>
                    <tbody>
                      {backtest.trades.map((trade) => (
                        <tr key={`${trade.date}-${trade.side}-${trade.entry_price}`}>
                          <td>{trade.date}</td>
                          <td>{trade.side}</td>
                          <td>{trade.contracts ?? trade.qty}</td>
                          <td>{resultIsOptions ? currency(trade.entry_debit ?? 0) : '—'}</td>
                          <td>{currency(trade.entry_price)}</td>
                          <td>{currency(trade.exit_price)}</td>
                          <td>{trade.exit_reason}</td>
                          <td className={trade.pnl < 0 ? 'negative' : 'positive'}>
                            {currency(trade.pnl)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}

          {!backtest && !comparison && (
            <div className="empty-state">
              Click <strong>Apply recommended settings</strong>, then <strong>Compare all strategies</strong>{' '}
              to see which setup worked best on past data — or <strong>Run backtest</strong> for one strategy.
            </div>
          )}
        </section>
      </section>

      <section className="guide-panel">
        <div>
          <p className="eyebrow">Plain English</p>
          <h2>What the settings mean</h2>
        </div>
        <div className="guide-grid">
          {(presets?.parameter_guide ?? FALLBACK_GUIDE).map((item) => (
            <article key={item.name} className="guide-card">
              <h3>{item.name}</h3>
              <p>{item.plain}</p>
              <p className="guide-value">
                <strong>Use:</strong> {item.beginner_value}
              </p>
              <p className="guide-example">{item.example}</p>
            </article>
          ))}
        </div>
      </section>
    </main>
  )
}

const FALLBACK_GUIDE = [
  {
    name: 'Risk per trade',
    plain: 'Max you lose if the trade hits stop.',
    beginner_value: '1%',
    example: 'On $500, about $5 per trade.',
  },
  {
    name: 'Monthly target',
    plain: 'Research goal, not a promise.',
    beginner_value: '$700',
    example: 'From $500 that is +40% in a month.',
  },
  {
    name: 'Reward multiple',
    plain: 'Target profit vs risk on the SPY move.',
    beginner_value: '1.5',
    example: 'Risk $1 on structure → aim for $1.50.',
  },
  {
    name: 'Opening range',
    plain: 'Minutes after open to set high/low before trading.',
    beginner_value: '5',
    example: '9:30–9:35 ET range, then trade breakouts.',
  },
  {
    name: 'Trading window',
    plain: 'How long you stay in trades after the open.',
    beginner_value: '60',
    example: 'Flat by 10:30 ET for options.',
  },
]

export default App
