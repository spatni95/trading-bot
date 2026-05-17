import { useState } from 'react'
import './App.css'

const API_BASE = 'http://127.0.0.1:8000'

const today = new Date()
const monthAgo = new Date(today)
monthAgo.setDate(today.getDate() - 30)

const defaultBacktest = {
  startDate: dateInputValue(monthAgo),
  endDate: dateInputValue(today),
  capital: 500,
  targetCapital: 1500,
  riskPercent: 1,
  rewardMultiple: 1.5,
  openingMinutes: 5,
  sessionMinutes: 60,
  maxLeverage: 4,
  strategy: 'combo_confluence',
  minWinRate: 0,
  instrument: 'stock',
  optionStructure: 'debit_spread',
  targetDelta: 0.4,
  spreadWidth: 2,
  optionDte: 0,
  maxContracts: 2,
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

function App() {
  const [settings, setSettings] = useState(defaultBacktest)
  const [account, setAccount] = useState(null)
  const [accountStatus, setAccountStatus] = useState('Not connected')
  const [backtest, setBacktest] = useState(null)
  const [backtestStatus, setBacktestStatus] = useState('Ready')

  const isOptions = settings.instrument === 'options'
  const resultIsOptions = backtest?.instrument === 'options'

  function updateSetting(field, value) {
    setSettings((current) => ({
      ...current,
      [field]: ['startDate', 'endDate', 'instrument', 'strategy', 'optionStructure'].includes(
        field,
      )
        ? value
        : clampNumber(value, defaultBacktest[field]),
    }))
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
    setBacktestStatus('Running actual Alpaca minute bars')
    setBacktest(null)
    try {
      const data = await requestJson('/backtest/orb', {
        method: 'POST',
        body: JSON.stringify({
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
        }),
      })
      setBacktest(data)
      setBacktestStatus('Complete')
    } catch (error) {
      setBacktestStatus(error.message)
    }
  }

  return (
    <main className="app-shell">
      <section className="hero-panel">
        <div>
          <p className="eyebrow">SPY intraday backtester</p>
          <h1>Test first-hour ORB on stocks or SPY options.</h1>
          <p>
            Pull historical one-minute SPY bars from Alpaca, run disciplined
            opening-range strategies, and compare stock shares versus defined-risk
            options with premium-based sizing and theta estimates.
          </p>
        </div>
        <div className="account-card">
          <span>Alpaca paper account</span>
          <strong>{accountStatus}</strong>
          {account && (
            <div className="account-grid">
              <small>Equity {currency(account.equity)}</small>
              <small>Cash {currency(account.cash)}</small>
              <small>Buying power {currency(account.buying_power)}</small>
            </div>
          )}
          <button type="button" onClick={loadPaperAccount}>
            Connect paper account
          </button>
        </div>
      </section>

      <section className="backtest-layout">
        <form className="settings-panel">
          <div className="panel-heading">
            <p className="eyebrow">Inputs</p>
            <h2>Backtest settings</h2>
          </div>

          <label>
            <span>Instrument</span>
            <div className="instrument-toggle">
              <button
                type="button"
                className={settings.instrument === 'stock' ? 'active' : ''}
                onClick={() => updateSetting('instrument', 'stock')}
              >
                SPY shares
              </button>
              <button
                type="button"
                className={settings.instrument === 'options' ? 'active' : ''}
                onClick={() => updateSetting('instrument', 'options')}
              >
                SPY options
              </button>
            </div>
          </label>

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
            <span>Starting capital</span>
            <input
              type="number"
              min="1"
              value={settings.capital}
              onChange={(event) => updateSetting('capital', event.target.value)}
            />
          </label>

          <label>
            <span>One-month target</span>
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
              <option value="combo_confluence">Disciplined combo strategy</option>
              <option value="optimizer">Optimizer: choose best result</option>
              <option value="orb_vwap_trend">ORB + VWAP trend filter</option>
              <option value="vwap_pullback">VWAP pullback</option>
              <option value="orb_breakout">Opening range breakout</option>
              <option value="range_reversal">Opening range reversal</option>
            </select>
          </label>

          {isOptions && (
            <>
              <label>
                <span>Option structure</span>
                <select
                  value={settings.optionStructure}
                  onChange={(event) => updateSetting('optionStructure', event.target.value)}
                >
                  <option value="debit_spread">Debit spread (defined risk)</option>
                  <option value="long_option">Long call / put</option>
                </select>
              </label>

              <label>
                <span>Target delta</span>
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
                <span>Days to expiry (0 = same day)</span>
                <input
                  type="number"
                  min="0"
                  max="5"
                  value={settings.optionDte}
                  onChange={(event) => updateSetting('optionDte', event.target.value)}
                />
              </label>

              <label>
                <span>Max contracts</span>
                <input
                  type="number"
                  min="1"
                  max="10"
                  value={settings.maxContracts}
                  onChange={(event) => updateSetting('maxContracts', event.target.value)}
                />
              </label>
            </>
          )}

          <label>
            <span>Risk per trade</span>
            <div className="range-row">
              <input
                type="range"
                min="0.25"
                max="100"
                step="0.25"
                value={settings.riskPercent}
                onChange={(event) => updateSetting('riskPercent', event.target.value)}
              />
              <strong>{percent(settings.riskPercent, 2)}</strong>
            </div>
          </label>

          <label>
            <span>Minimum win rate filter</span>
            <div className="range-row">
              <input
                type="range"
                min="0"
                max="90"
                step="5"
                value={settings.minWinRate}
                onChange={(event) => updateSetting('minWinRate', event.target.value)}
              />
              <strong>{percent(settings.minWinRate, 0)}</strong>
            </div>
          </label>

          {!isOptions && (
            <label>
              <span>Max leverage cap</span>
              <input
                type="number"
                min="1"
                max="4"
                step="0.5"
                value={settings.maxLeverage}
                onChange={(event) => updateSetting('maxLeverage', event.target.value)}
              />
            </label>
          )}

          <label>
            <span>Reward multiple</span>
            <input
              type="number"
              min="0.25"
              max="10"
              step="0.25"
              value={settings.rewardMultiple}
              onChange={(event) => updateSetting('rewardMultiple', event.target.value)}
            />
          </label>

          <label>
            <span>Opening range minutes</span>
            <input
              type="number"
              min="1"
              max="30"
              value={settings.openingMinutes}
              onChange={(event) => updateSetting('openingMinutes', event.target.value)}
            />
          </label>

          <label>
            <span>Trading window minutes</span>
            <input
              type="number"
              min="10"
              max="120"
              value={settings.sessionMinutes}
              onChange={(event) => updateSetting('sessionMinutes', event.target.value)}
            />
          </label>

          <button type="button" onClick={runBacktest}>
            Run actual-data backtest
          </button>
        </form>

        <section className="results-panel">
          <div className="panel-heading">
            <p className="eyebrow">Results</p>
            <h2>Monthly performance</h2>
            <p>{backtestStatus}</p>
          </div>

          {backtest ? (
            <>
              <div className="metrics-grid">
                <Stat
                  label="Instrument"
                  value={backtest.instrument_label ?? backtest.instrument ?? 'SPY'}
                />
                <Stat label="Strategy" value={backtest.strategy} />
                {backtest.option_structure && (
                  <Stat label="Structure" value={backtest.option_structure.replace('_', ' ')} />
                )}
                <Stat label="Starting capital" value={currency(backtest.starting_capital)} />
                <Stat label="Target" value={currency(backtest.target_capital)} />
                <Stat label="Ending capital" value={currency(backtest.ending_capital)} />
                <Stat
                  label="Monthly P/L"
                  value={currency(backtest.pnl)}
                  tone={backtest.pnl < 0 ? 'danger' : 'good'}
                />
                <Stat label="Return" value={percent(backtest.return_percent)} />
                <Stat
                  label="Target reached"
                  value={backtest.target_reached ? 'Yes' : 'No'}
                  tone={backtest.target_reached ? 'good' : 'danger'}
                />
                <Stat label="Trades" value={backtest.trade_count ?? 0} />
                <Stat label="Win rate" value={percent(backtest.win_rate)} />
                <Stat label="Max drawdown" value={percent(backtest.max_drawdown_percent)} />
              </div>

              {backtest.optimizer_candidates && (
                <div className="candidate-panel">
                  <h3>Top tested strategy variants</h3>
                  <div className="trade-table-wrap compact">
                    <table>
                      <thead>
                        <tr>
                          <th>Strategy</th>
                          <th>Open min</th>
                          <th>Reward</th>
                          <th>Ending</th>
                          <th>P/L</th>
                          <th>Win rate</th>
                          <th>Drawdown</th>
                          <th>Trades</th>
                        </tr>
                      </thead>
                      <tbody>
                        {backtest.optimizer_candidates.map((candidate) => (
                          <tr
                            key={`${candidate.strategy}-${candidate.opening_minutes}-${candidate.reward_multiple}`}
                          >
                            <td>{candidate.strategy}</td>
                            <td>{candidate.opening_minutes}</td>
                            <td>{candidate.reward_multiple}</td>
                            <td>{currency(candidate.ending_capital)}</td>
                            <td className={candidate.pnl < 0 ? 'negative' : 'positive'}>
                              {currency(candidate.pnl)}
                            </td>
                            <td>{percent(candidate.win_rate)}</td>
                            <td>{percent(candidate.max_drawdown_percent)}</td>
                            <td>{candidate.trade_count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              <div className="trade-table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Side</th>
                      <th>Setup</th>
                      <th>{resultIsOptions ? 'Contracts' : 'Qty'}</th>
                      {resultIsOptions && <th>Debit</th>}
                      <th>{resultIsOptions ? 'SPY entry' : 'Entry'}</th>
                      <th>Stop</th>
                      <th>Target</th>
                      <th>{resultIsOptions ? 'SPY exit' : 'Exit'}</th>
                      <th>Reason</th>
                      <th>P/L</th>
                    </tr>
                  </thead>
                  <tbody>
                    {backtest.trades?.map((trade) => (
                      <tr key={`${trade.date}-${trade.side}-${trade.entry_price}`}>
                        <td>{trade.date}</td>
                        <td>{trade.side}</td>
                        <td>{trade.setup}</td>
                        <td>{trade.contracts ?? trade.qty}</td>
                        {resultIsOptions && <td>{currency(trade.entry_debit ?? 0)}</td>}
                        <td>{currency(trade.entry_price)}</td>
                        <td>{currency(trade.stop_price)}</td>
                        <td>{currency(trade.target_price)}</td>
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
            </>
          ) : (
            <div className="empty-state">
              Select dates and instrument type, then run the backtest. Options mode
              simulates premium P/L with delta, theta, and spread slippage on the same
              ORB entries as stock mode.
            </div>
          )}
        </section>
      </section>

      <section className="guide-panel">
        <div>
          <p className="eyebrow">Current strategy</p>
          <h2>First-hour ORB rules</h2>
        </div>
        <ol>
          <li>Use actual SPY one-minute bars from Alpaca.</li>
          <li>Default combo: ORB breakout + VWAP + momentum in the opening hour.</li>
          <li>Stocks: hard stop and target with risk-percent position sizing.</li>
          <li>Options: map the same signal to calls/puts or debit spreads; flat by window end.</li>
          <li>Backtest results include slippage and theta for options — not a forecast.</li>
        </ol>
      </section>
    </main>
  )
}

export default App
