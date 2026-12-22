/* Stock Analyzer Frontend — HTML/CSS/JS + Plotly.js UI
   Connects to FastAPI backend at /api/* with zero external build step. */

(() => {
  'use strict';

  const COLOR_PRIMARY = '#4F46E5';
  const COLOR_SECONDARY = '#818CF8';
  const COLOR_TEAL = '#0D9488';
  const COLOR_POSITIVE = '#059669';
  const COLOR_NEGATIVE = '#DC2626';
  const COLOR_WARNING = '#D97706';
  const COLOR_PURPLE = '#7C3AED';
  const DEFAULT_INITIAL_CAPITAL = 100000;

  const SECTION_OPTIONS = [
    'Company Overview',
    'Market Analysis',
    'Financial Health',
    'News',
    'Compare Companies',
    'Backtesting',
  ];

  const GLOSSARY_TERMS = {
    'Market Capitalization': 'Total market value of all outstanding shares (Share Price × Total Shares).',
    'Trading Volume': 'Number of shares bought and sold during the period, indicating market activity.',
    'Revenue': 'Total money generated from selling products or services before deducting expenses.',
    'Net Profit': 'Earnings left after operating expenses, interest, and taxes.',
    'Debt (Total Debt)': 'Total borrowed money owed by the company to lenders and bondholders.',
    'Profit Margin': 'Share of revenue kept as net profit (Net Profit ÷ Revenue × 100).',
    'SMA (Simple Moving Average)': 'Average closing price over N trading days (such as 20 or 50) to smooth daily noise.',
    'RSI (Relative Strength Index)': 'Momentum scale from 0 to 100; values above 70 indicate sharp recent gains, below 30 sharp drops.',
    'MACD': 'Momentum gauge comparing short-term and longer-term moving price averages.',
    'Historical Returns': 'Percentage price change from the start of a timeframe to its end.',
    'Maximum Drawdown': 'Largest historical peak-to-trough percentage decline in the selected window.',
    'Backtesting': 'Simulating a rule on historical prices to observe past behavior; not a predictor of future returns.',
  };

  const SECTION_STYLES = {
    'Company Overview': ['#4F46E5', '#EEF2FF', 'grid'],
    'Market Analysis': ['#0D9488', '#F0FDFA', 'trend'],
    'Financial Health': ['#2563EB', '#EFF6FF', 'bars'],
    'News': ['#7C3AED', '#F5F3FF', 'news'],
    'Compare Companies': ['#0891B2', '#ECFEFF', 'compare'],
    'Backtesting': ['#4338CA', '#EEF2FF', 'clock'],
  };

  const SVG_ICONS = {
    grid: "<rect x='3' y='3' width='7' height='7' rx='1.5'/><rect x='14' y='3' width='7' height='7' rx='1.5'/><rect x='3' y='14' width='7' height='7' rx='1.5'/><rect x='14' y='14' width='7' height='7' rx='1.5'/>",
    trend: "<polyline points='22 7 13.5 15.5 8.5 10.5 2 17'/><polyline points='16 7 22 7 22 13'/>",
    bars: "<line x1='18' y1='20' x2='18' y2='10'/><line x1='12' y1='20' x2='12' y2='4'/><line x1='6' y1='20' x2='6' y2='14'/>",
    news: "<path d='M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2'/><line x1='10' y1='8' x2='18' y2='8'/><line x1='10' y1='12' x2='18' y2='12'/>",
    compare: "<polyline points='16 3 21 3 21 8'/><line x1='4' y1='20' x2='21' y2='3'/><polyline points='21 16 21 21 16 21'/><line x1='15' y1='15' x2='21' y2='21'/><line x1='4' y1='4' x2='9' y2='9'/>",
    clock: "<circle cx='12' cy='12' r='9'/><polyline points='12 7 12 12 15.5 14'/>",
  };

  const VALID_TICKER_RE = /^[A-Z0-9.\-&^=/]+$/;
  const HAS_ALNUM_RE = /[A-Z0-9]/;

  // --- Application State ---
  const state = {
    activeSection: 'Company Overview',
    selectedCompany: null,
    analysisData: null,
    analysisLoading: false,
    analysisError: null,

    // Landing dashboard state
    landingData: null,
    landingLoading: false,
    landingIndexSymbol: '^NSEI',
    landingIndexPeriod: '1M',
    landingIndexHistory: null,
    landingGlossaryOpen: false,
    landingGlossaryTerm: Object.keys(GLOSSARY_TERMS)[0],

    // Market Analysis controls
    chartPeriod: '1Y',
    chartType: 'Line Chart',
    showVolume: true,
    showSma: true,
    showRsi: true,
    showMacd: true,
    useCustomDates: false,
    customStart: isoDaysAgo(365),
    customEnd: isoToday(),
    customPopoverOpen: false,
    intradayCache: {},
    benchmarkSymbol: '',
    benchmarkRollingKey: '252d',
    benchmarkCache: {},

    // Financial Health controls
    finFreq: 'Annual',

    // News filters
    newsToneFilter: 'All news',
    newsEvFilter: 'All evidence statuses',
    newsSortOrder: 'Newest First',

    // Compare Companies / Peer Benchmarking state (2 to 5 peers)
    compareSlots: [null, null],
    comparePeriod: '1Y',
    compareHypoAmount: 10000,
    compareData: null,
    compareLoading: false,
    compareError: null,

    // Backtest controls
    btCapital: DEFAULT_INITIAL_CAPITAL,
    btStartDate: isoDaysAgo(365),
    btEndDate: isoToday(),
    btLoading: false,
    btErrorMsg: null,
  };

  const searchInstances = {};

  // --- Utility & Formatting Helpers ---
  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function safeUrl(url) {
    if (!url || typeof url !== 'string') return '';
    const trimmed = url.trim();
    if (/^https?:\/\//i.test(trimmed)) return trimmed;
    return '';
  }

  function formatLocalIso(d) {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  function isoToday() {
    return formatLocalIso(new Date());
  }

  function isoDaysAgo(days) {
    const d = new Date();
    d.setDate(d.getDate() - days);
    return formatLocalIso(d);
  }

  function cleanTicker(val) {
    if (!val || typeof val !== 'string') return '';
    return val.trim().toUpperCase();
  }

  function isTickerFormatValid(ticker) {
    const c = cleanTicker(ticker);
    if (!c || c.length > 25 || /\s/.test(c)) return false;
    return VALID_TICKER_RE.test(c) && HAS_ALNUM_RE.test(c);
  }

  function formatNumber(num, decimals = 2) {
    if (num === null || num === undefined || Number.isNaN(Number(num))) return 'Data unavailable';
    return Number(num).toLocaleString('en-US', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function formatMoney(value, currency) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return 'Data unavailable';
    const f = formatNumber(value, 2);
    return currency ? `${currency} ${f}` : f;
  }

  function formatInt(num) {
    if (num === null || num === undefined || Number.isNaN(Number(num))) return 'Data unavailable';
    return Math.trunc(Number(num)).toLocaleString('en-US');
  }

  function svgIcon(name, color = COLOR_PRIMARY, size = 18) {
    const body = SVG_ICONS[name] || SVG_ICONS.grid;
    return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
  }

  function badgeHtml(text, tone = 'neutral') {
    const map = {
      positive: 'sa-badge-positive',
      negative: 'sa-badge-negative',
      warning: 'sa-badge-warning',
      info: 'sa-badge-info',
      primary: 'sa-badge-info',
      teal: 'sa-badge-teal',
    };
    const cls = map[tone] || 'sa-badge-neutral';
    return `<span class="sa-badge ${cls}">${escapeHtml(text)}</span>`;
  }

  function metricCardHtml(label, value, opts = {}) {
    const accentCls = opts.accent ? ` accent-${opts.accent}` : '';
    const titleAttr = opts.help ? ` title="${escapeHtml(opts.help)}"` : '';
    let deltaHtml = '';
    if (opts.delta !== undefined && opts.delta !== null && opts.delta !== '') {
      const dStr = String(opts.delta);
      let dCls = 'sa-delta-neu';
      if (opts.deltaTone === 'pos' || (opts.deltaTone !== 'neu' && dStr.startsWith('+'))) dCls = 'sa-delta-pos';
      else if (opts.deltaTone === 'neg' || (opts.deltaTone !== 'neu' && dStr.startsWith('-'))) dCls = 'sa-delta-neg';
      deltaHtml = `<div class="sa-metric-delta ${dCls}">${escapeHtml(dStr)}</div>`;
    }
    return `
      <div class="sa-metric${accentCls}"${titleAttr}>
        <div class="sa-metric-label">${escapeHtml(label)}</div>
        <div class="sa-metric-value">${escapeHtml(value)}</div>
        ${deltaHtml}
      </div>
    `;
  }

  function sectionHeaderHtml(title, subtitle) {
    const [accent, bgTint, iconKey] = SECTION_STYLES[title] || [COLOR_PRIMARY, '#EEF2FF', 'grid'];
    return `
      <div class="sa-section-hdr" style="background: linear-gradient(90deg, ${bgTint} 0%, #FFFFFF 100%); border-left: 4px solid ${accent};">
        <div style="display:flex; align-items:center;">${svgIcon(iconKey, accent, 20)}</div>
        <div>
          <div class="sa-section-title">${escapeHtml(title)}</div>
          <div class="sa-section-sub">${escapeHtml(subtitle)}</div>
        </div>
      </div>
    `;
  }

  function spinnerHtml(text) {
    return `<div class="sa-spinner"><span class="sa-spin-ring"></span><span>${escapeHtml(text)}</span></div>`;
  }

  function renderTableHtml(columns, rows) {
    const thead = columns.map((c) => `<th>${escapeHtml(c.label)}</th>`).join('');
    const tbody = rows
      .map(
        (r) =>
          `<tr>${columns
            .map((c) => `<td>${escapeHtml(r[c.key] ?? 'Data unavailable')}</td>`)
            .join('')}</tr>`
      )
      .join('');
    return `<div class="sa-table-wrap"><table class="sa-table"><thead><tr>${thead}</tr></thead><tbody>${tbody}</tbody></table></div>`;
  }

  function renderPillsHtml(id, options, activeVal) {
    return `<div class="sa-pills" data-pill-group="${escapeHtml(id)}">${options
      .map(
        (opt) =>
          `<button type="button" class="sa-pill${opt === activeVal ? ' active' : ''}" data-pill-val="${escapeHtml(
            opt
          )}">${escapeHtml(opt)}</button>`
      )
      .join('')}</div>`;
  }

  function stylePlotlyLayout(title, height = 410, extra = {}) {
    const layout = {
      template: 'plotly_white',
      paper_bgcolor: '#FFFFFF',
      plot_bgcolor: '#FFFFFF',
      font: { family: 'Inter, sans-serif', color: '#1E1B4B', size: 12 },
      hovermode: 'x unified',
      height,
      margin: { l: 48, r: 24, t: title ? 44 : 24, b: 36 },
      legend: {
        orientation: 'h',
        yanchor: 'bottom',
        y: 1.02,
        xanchor: 'left',
        x: 0,
        bgcolor: 'rgba(255,255,255,0.88)',
      },
      xaxis: { gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
      yaxis: { gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
      ...extra,
    };
    if (title) {
      layout.title = { text: title, font: { size: 15, color: '#1E1B4B' }, x: 0.01 };
    }
    return layout;
  }

  function plotWhenReady(elId, traces, layout) {
    const el = document.getElementById(elId);
    if (!el) return;
    if (typeof window.Plotly === 'undefined') {
      setTimeout(() => plotWhenReady(elId, traces, layout), 80);
      return;
    }
    window.Plotly.react(el, traces, layout, { responsive: true, displaylogo: false });
  }

  // --- Client-side period slicing & risk (mirrors analytics.py exactly) ---
  function filterSeriesByPeriod(series, periodKey) {
    if (!series || !series.dates || !series.dates.length) return emptySeries();
    if (periodKey === 'MAX') return series;

    const lastStr = series.dates[series.dates.length - 1];
    const lastDate = new Date(lastStr + 'T00:00:00');
    let cutoff = new Date(lastDate);

    if (periodKey === 'YTD') {
      const jan1 = new Date(lastDate.getFullYear(), 0, 1);
      cutoff = jan1;
      for (let i = series.dates.length - 1; i >= 0; i--) {
        const d = new Date(series.dates[i] + 'T00:00:00');
        if (d < jan1) {
          cutoff = d;
          break;
        }
      }
    } else if (periodKey === '1W') cutoff.setDate(cutoff.getDate() - 7);
    else if (periodKey === '1M') cutoff.setMonth(cutoff.getMonth() - 1);
    else if (periodKey === '3M') cutoff.setMonth(cutoff.getMonth() - 3);
    else if (periodKey === '6M') cutoff.setMonth(cutoff.getMonth() - 6);
    else if (periodKey === '1Y') cutoff.setFullYear(cutoff.getFullYear() - 1);
    else if (periodKey === '3Y') cutoff.setFullYear(cutoff.getFullYear() - 3);
    else if (periodKey === '5Y') cutoff.setFullYear(cutoff.getFullYear() - 5);
    else if (periodKey === '10Y') cutoff.setFullYear(cutoff.getFullYear() - 10);

    const cutoffIso = formatLocalIso(cutoff);
    return sliceSeries(series, (d) => d >= cutoffIso);
  }

  function sliceSeries(series, predicate) {
    const out = emptySeries();
    const extraKeys = ['sma_20', 'sma_50', 'rsi', 'macd', 'macd_signal', 'macd_hist'];
    for (const k of extraKeys) {
      if (Array.isArray(series[k])) out[k] = [];
    }
    for (let i = 0; i < series.dates.length; i++) {
      if (predicate(series.dates[i])) {
        out.dates.push(series.dates[i]);
        out.open.push(series.open[i]);
        out.high.push(series.high[i]);
        out.low.push(series.low[i]);
        out.close.push(series.close[i]);
        out.volume.push(series.volume[i]);
        for (const k of extraKeys) {
          if (Array.isArray(out[k])) out[k].push(series[k][i]);
        }
      }
    }
    return out;
  }

  function emptySeries() {
    return { dates: [], open: [], high: [], low: [], close: [], volume: [] };
  }

  function computeBasicRisk(series) {
    if (!series || !series.close || series.close.length < 2) return { available: false };
    const pts = [];
    for (let i = 0; i < series.close.length; i++) {
      const c = Number(series.close[i]);
      if (series.close[i] !== null && series.close[i] !== undefined && Number.isFinite(c)) {
        pts.push({ date: series.dates[i], close: c });
      }
    }
    if (pts.length < 2) return { available: false };

    const rets = [];
    for (let i = 1; i < pts.length; i++) {
      if (pts[i - 1].close !== 0) {
        rets.push({
          date: pts[i].date,
          pct: ((pts[i].close - pts[i - 1].close) / pts[i - 1].close) * 100.0,
        });
      }
    }
    if (!rets.length) return { available: false };

    const mean = rets.reduce((s, r) => s + r.pct, 0) / rets.length;
    const variance =
      rets.length > 1
        ? rets.reduce((s, r) => s + (r.pct - mean) ** 2, 0) / (rets.length - 1)
        : 0;
    const dailyVol = Math.sqrt(variance);
    const annVol = dailyVol * Math.sqrt(252);

    let maxGain = rets[0];
    let maxLoss = rets[0];
    for (const r of rets) {
      if (r.pct > maxGain.pct) maxGain = r;
      if (r.pct < maxLoss.pct) maxLoss = r;
    }

    let peak = pts[0].close;
    let maxDd = 0;
    let maxDdDate = pts[0].date;
    for (const p of pts) {
      if (p.close > peak) peak = p.close;
      const dd = ((p.close - peak) / peak) * 100.0;
      if (dd < maxDd) {
        maxDd = dd;
        maxDdDate = p.date;
      }
    }

    let fluctDesc = 'wide day-to-day price fluctuations (higher volatility)';
    if (dailyVol < 1.2) fluctDesc = 'relatively mild day-to-day price swings';
    else if (dailyVol < 2.5) fluctDesc = 'moderate day-to-day price fluctuations';

    return {
      available: true,
      daily_volatility_pct: Number(dailyVol.toFixed(2)),
      annualized_volatility_pct: Number(annVol.toFixed(2)),
      max_drawdown_pct: Number(maxDd.toFixed(2)),
      max_drawdown_date: maxDdDate,
      largest_gain_pct: Number(maxGain.pct.toFixed(2)),
      largest_gain_date: maxGain.date,
      largest_loss_pct: Number(maxLoss.pct.toFixed(2)),
      largest_loss_date: maxLoss.date,
      volatility_explanation: `On a typical trading day in this period, the stock moved about ±${dailyVol.toFixed(
        2
      )}%, indicating ${fluctDesc}.`,
      drawdown_explanation: `The stock experienced a maximum decline of ${Math.abs(maxDd).toFixed(
        2
      )}% from a previous peak (reaching its steepest drop on ${maxDdDate}).`,
      extremes_explanation: `Its biggest single-day rise was ${
        maxGain.pct >= 0 ? '+' : ''
      }${maxGain.pct.toFixed(2)}% (${maxGain.date}) and its biggest single-day drop was ${
        maxLoss.pct >= 0 ? '+' : ''
      }${maxLoss.pct.toFixed(2)}% (${maxLoss.date}).`,
    };
  }

  // --- API Helpers ---
  async function apiGet(url) {
    const res = await fetch(url);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(data.error || `Request failed (${res.status})`);
      err.status = res.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  // --- Session Persistence (survives browser tab refresh/idle seamlessly) ---
  function persistPrefs() {
    try {
      sessionStorage.setItem(
        'sa_prefs',
        JSON.stringify({
          activeSection: state.activeSection,
          selectedCompany: state.selectedCompany,
          compareSlots: state.compareSlots,
        })
      );
    } catch (_) {
      // Ignore storage quota errors
    }
  }

  function restorePrefs() {
    try {
      const raw = sessionStorage.getItem('sa_prefs');
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (parsed.activeSection && SECTION_OPTIONS.includes(parsed.activeSection)) {
        state.activeSection = parsed.activeSection;
      }
      if (parsed.selectedCompany && parsed.selectedCompany.symbol) {
        state.selectedCompany = parsed.selectedCompany;
      }
      if (Array.isArray(parsed.compareSlots) && parsed.compareSlots.length >= 2) {
        state.compareSlots = parsed.compareSlots.slice(0, 5);
      }
    } catch (_) {
      // Ignore malformed storage
    }
  }

  // --- Reusable Autocomplete Search Widget ---
  function mountSearchBox(containerId, config) {
    const mount = document.getElementById(containerId);
    if (!mount) return;

    const id = config.id;
    if (!searchInstances[id]) {
      searchInstances[id] = {
        query: config.initialCompany ? `${config.initialCompany.name} (${config.initialCompany.symbol}) — ${config.initialCompany.exchange}` : '',
        results: [],
        performed: false,
        error: null,
        directError: null,
        loading: false,
        open: false,
        selected: config.initialCompany || null,
        timer: null,
        reqSeq: 0,
      };
    }
    const inst = searchInstances[id];

    const renderWidget = () => {
      const candidateTicker = cleanTicker(inst.query);
      const validFmt = isTickerFormatValid(candidateTicker);
      const exactInResults = inst.results.some((r) => r.symbol.toUpperCase() === candidateTicker);
      const showDirect =
        !inst.selected &&
        inst.performed &&
        validFmt &&
        (Boolean(inst.error) || !inst.results.length || (candidateTicker.includes('.') && !exactInResults));

      let menuHtml = '';
      if (inst.open && (inst.loading || inst.results.length)) {
        if (inst.loading) {
          menuHtml = `<div class="sa-search-menu"><div class="sa-search-loading">Searching...</div></div>`;
        } else {
          menuHtml = `<div class="sa-search-menu">${inst.results
            .map(
              (item, idx) =>
                `<div class="sa-search-option" data-idx="${idx}">${escapeHtml(item.name)} (${escapeHtml(
                  item.symbol
                )}) — ${escapeHtml(item.exchange)}</div>`
            )
            .join('')}</div>`;
        }
      }

      let feedbackHtml = '';
      if (!inst.selected && inst.performed && !inst.loading) {
        if (inst.error) {
          feedbackHtml += `<div class="sa-alert sa-alert-error sa-search-feedback">${escapeHtml(inst.error)}</div>`;
          feedbackHtml += `<button type="button" class="sa-btn sa-btn-secondary sa-btn-block sa-mt-8" data-action="retry">Retry search</button>`;
        } else if (!inst.results.length) {
          feedbackHtml += `<div class="sa-alert sa-alert-info sa-search-feedback">No matching equities found for '${escapeHtml(
            inst.query.trim()
          )}'.</div>`;
        }
        if (showDirect) {
          feedbackHtml += `<button type="button" class="sa-btn sa-btn-secondary sa-btn-block sa-mt-8" data-action="direct" title="Verify and select this exact Yahoo Finance ticker symbol.">Use exact ticker '${escapeHtml(
            candidateTicker
          )}'</button>`;
        } else if (!inst.results.length && !validFmt) {
          feedbackHtml += `<div class="sa-caption">Enter a valid company name or ticker format (e.g., AAPL, RELIANCE.NS).</div>`;
        }
      }
      if (inst.directError) {
        feedbackHtml += `<div class="sa-alert sa-alert-error sa-search-feedback">${escapeHtml(inst.directError)}</div>`;
      }

      mount.innerHTML = `
        <div class="sa-search-wrap">
          <div class="sa-search-control">
            <input
              type="text"
              class="sa-search-input"
              placeholder="${escapeHtml(config.placeholder || 'Company or ticker')}"
              value="${escapeHtml(inst.query)}"
              autocomplete="off"
              spellcheck="false"
            />
            <div class="sa-search-actions">
              ${
                inst.query
                  ? `<button type="button" class="sa-search-icon-btn" data-action="clear" title="Clear" aria-label="Clear search">
                      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                    </button>`
                  : ''
              }
              <button type="button" class="sa-search-icon-btn" data-action="toggle" aria-label="Toggle results">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="6 9 12 15 18 9"/></svg>
              </button>
            </div>
          </div>
          ${menuHtml}
          ${feedbackHtml}
        </div>
      `;

      const input = mount.querySelector('.sa-search-input');
      const clearBtn = mount.querySelector('[data-action="clear"]');
      const toggleBtn = mount.querySelector('[data-action="toggle"]');
      const retryBtn = mount.querySelector('[data-action="retry"]');
      const directBtn = mount.querySelector('[data-action="direct"]');

      const restoreFocus = () => {
        if (input) {
          input.focus();
          const len = input.value.length;
          input.setSelectionRange(len, len);
        }
      };

      const runSearch = async (term) => {
        const cleaned = term.trim().replace(/\s+/g, ' ');
        inst.directError = null;
        if (cleaned.length < 2) {
          inst.results = [];
          inst.error = null;
          inst.performed = false;
          inst.loading = false;
          inst.open = false;
          renderWidget();
          restoreFocus();
          return;
        }
        const seq = ++inst.reqSeq;
        inst.loading = true;
        inst.open = true;
        renderWidget();
        restoreFocus();

        try {
          const data = await apiGet(`/api/search?q=${encodeURIComponent(cleaned)}`);
          if (seq !== inst.reqSeq) return;
          inst.results = data.results || [];
          inst.error = null;
          inst.performed = true;
        } catch (err) {
          if (seq !== inst.reqSeq) return;
          inst.results = [];
          inst.error = err.message || 'Unable to search Yahoo Finance right now. Please try again.';
          inst.performed = true;
        } finally {
          if (seq === inst.reqSeq) {
            inst.loading = false;
            renderWidget();
            restoreFocus();
          }
        }
      };

      input.addEventListener('input', (e) => {
        inst.query = e.target.value;
        const wasSelected = inst.selected !== null;
        inst.selected = null;
        inst.directError = null;
        if (wasSelected && config.onDeselect) {
          config.onDeselect();
        } else if (wasSelected) {
          config.onSelect(null);
        }
        clearTimeout(inst.timer);
        inst.timer = setTimeout(() => runSearch(inst.query), 450);
      });

      input.addEventListener('focus', () => {
        if (inst.results.length && !inst.selected) {
          inst.open = true;
          renderWidget();
          restoreFocus();
        }
      });

      mount.querySelectorAll('.sa-search-option').forEach((optEl) => {
        optEl.addEventListener('mousedown', (e) => {
          e.preventDefault();
          const idx = Number(optEl.getAttribute('data-idx'));
          const chosen = inst.results[idx];
          if (!chosen) return;
          inst.selected = chosen;
          inst.query = `${chosen.name} (${chosen.symbol}) — ${chosen.exchange}`;
          inst.open = false;
          inst.error = null;
          inst.directError = null;
          renderWidget();
          config.onSelect(chosen);
        });
      });

      if (clearBtn) {
        clearBtn.addEventListener('click', () => {
          clearTimeout(inst.timer);
          inst.reqSeq++;
          inst.query = '';
          inst.results = [];
          inst.performed = false;
          inst.error = null;
          inst.directError = null;
          inst.loading = false;
          inst.open = false;
          const wasSelected = inst.selected !== null;
          inst.selected = null;
          if (wasSelected && config.onDeselect) config.onDeselect();
          else config.onSelect(null);
          renderWidget();
          restoreFocus();
        });
      }

      if (toggleBtn) {
        toggleBtn.addEventListener('click', () => {
          inst.open = !inst.open;
          renderWidget();
        });
      }

      if (retryBtn) {
        retryBtn.addEventListener('click', () => runSearch(inst.query));
      }

      if (directBtn) {
        directBtn.addEventListener('click', async () => {
          const sym = cleanTicker(inst.query);
          directBtn.disabled = true;
          directBtn.textContent = `Verifying ${sym}...`;
          try {
            const data = await apiGet(`/api/verify-ticker?symbol=${encodeURIComponent(sym)}`);
            if (data.valid && data.company) {
              inst.selected = data.company;
              inst.query = `${data.company.name} (${data.company.symbol}) — ${data.company.exchange}`;
              inst.open = false;
              inst.error = null;
              inst.directError = null;
              renderWidget();
              config.onSelect(data.company);
            } else {
              inst.directError = data.error || `Unable to verify '${sym}'.`;
              renderWidget();
            }
          } catch (err) {
            inst.directError = err.message || `Unable to verify '${sym}' right now. Please try again.`;
            renderWidget();
          }
        });
      }
    };

    renderWidget();
  }

  // --- Sidebar Rendering ---
  function renderSidebarState() {
    const selBox = document.getElementById('sidebar-selected-company');
    const runBtn = document.getElementById('run-analysis-btn');
    if (selBox) {
      if (state.selectedCompany) {
        selBox.innerHTML = `
          <div class="sa-selected-box">
            <div class="sa-selected-name">${escapeHtml(state.selectedCompany.name)}</div>
            <div class="sa-selected-meta">${escapeHtml(state.selectedCompany.symbol)} · ${escapeHtml(
          state.selectedCompany.exchange
        )}</div>
          </div>`;
      } else {
        selBox.innerHTML = `<div class="sa-caption">Type 2+ characters for live stock suggestions.</div>`;
      }
    }
    if (runBtn) {
      runBtn.disabled = !state.selectedCompany || state.analysisLoading;
      runBtn.textContent = state.analysisLoading ? 'Loading...' : 'Run Analysis';
    }

    const nav = document.getElementById('sidebar-nav');
    if (nav) {
      nav.innerHTML = SECTION_OPTIONS.map((name) => {
        const [, , iconKey] = SECTION_STYLES[name];
        const active = state.activeSection === name;
        return `<button type="button" class="sa-nav-item${active ? ' active' : ''}" data-section="${escapeHtml(
          name
        )}">${svgIcon(iconKey, active ? '#FFFFFF' : COLOR_PRIMARY, 16)}<span>${escapeHtml(name)}</span></button>`;
      }).join('');

      nav.querySelectorAll('.sa-nav-item').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.activeSection = btn.getAttribute('data-section');
          persistPrefs();
          closeMobileSidebar();
          renderSidebarState();
          renderMain();
          if (state.activeSection === 'Compare Companies' && !state.compareData && !state.compareLoading) {
            maybeLoadCompare();
          }
        });
      });
    }
  }

  function initGlossary() {
    const sel = document.getElementById('sidebar-glossary-select');
    const box = document.getElementById('sidebar-glossary-def');
    if (!sel || !box) return;
    sel.innerHTML =
      `<option value="">Choose a term...</option>` +
      Object.keys(GLOSSARY_TERMS)
        .map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`)
        .join('');
    sel.addEventListener('change', () => {
      const term = sel.value;
      if (term && GLOSSARY_TERMS[term]) {
        box.innerHTML = `<strong>${escapeHtml(term)}:</strong> ${escapeHtml(GLOSSARY_TERMS[term])}`;
        box.classList.remove('hidden');
      } else {
        box.classList.add('hidden');
      }
    });
  }

  function openMobileSidebar() {
    document.getElementById('sidebar')?.classList.add('open');
    document.getElementById('sidebar-backdrop')?.classList.remove('hidden');
  }

  function closeMobileSidebar() {
    document.getElementById('sidebar')?.classList.remove('open');
    document.getElementById('sidebar-backdrop')?.classList.add('hidden');
  }

  // --- Data Loaders ---
  async function loadLanding(refresh = false) {
    state.landingLoading = true;
    renderMain();
    try {
      const data = await apiGet(`/api/market/landing${refresh ? '?refresh=true' : ''}`);
      state.landingData = data;
      state.landingIndexSymbol = data.default_index || '^NSEI';
      state.landingIndexPeriod = data.default_period || '1M';
      state.landingIndexHistory = data.default_history || { dates: [], close: [] };
    } catch (_) {
      state.landingData = {
        indices: [],
        headlines: [],
        market_indices: [
          { label: 'NIFTY 50 (^NSEI)', name: 'NIFTY 50', symbol: '^NSEI' },
          { label: 'SENSEX (^BSESN)', name: 'SENSEX', symbol: '^BSESN' },
          { label: 'NASDAQ Composite (^IXIC)', name: 'NASDAQ Composite', symbol: '^IXIC' },
          { label: 'S&P 500 (^GSPC)', name: 'S&P 500', symbol: '^GSPC' },
        ],
      };
      state.landingIndexHistory = { dates: [], close: [] };
    } finally {
      state.landingLoading = false;
      renderMain();
    }
  }

  async function loadLandingIndexHistory(symbol, period) {
    state.landingIndexSymbol = symbol;
    state.landingIndexPeriod = period;
    try {
      const data = await apiGet(
        `/api/market/index-history?symbol=${encodeURIComponent(symbol)}&period=${encodeURIComponent(period)}`
      );
      state.landingIndexHistory = data;
    } catch (_) {
      state.landingIndexHistory = { dates: [], close: [] };
    }
    if (state.activeSection === 'Company Overview' && !state.analysisData) {
      renderLandingChart();
    }
  }

  async function runCompanyAnalysis(refresh = false) {
    if (!state.selectedCompany) return;
    const company = state.selectedCompany;
    state.analysisLoading = true;
    state.analysisError = null;
    renderSidebarState();
    renderMain();

    const params = new URLSearchParams({
      symbol: company.symbol,
      name: company.name || '',
      exchange: company.exchange || '',
      start_date: refresh && state.analysisData ? state.btStartDate : isoDaysAgo(365),
      end_date: refresh && state.analysisData ? state.btEndDate : isoToday(),
      initial_capital: String(state.btCapital || DEFAULT_INITIAL_CAPITAL),
    });
    if (refresh) params.set('refresh', 'true');

    try {
      const data = await apiGet(`/api/analyze?${params.toString()}`);
      state.analysisData = data;
      state.btStartDate = data.bt_start_date;
      state.btEndDate = data.bt_end_date;
      state.btCapital = data.initial_capital;
      state.btErrorMsg = null;
      if (refresh) {
        delete state.intradayCache[data.symbol];
        Object.keys(state.benchmarkCache)
          .filter((k) => k.startsWith(`${data.symbol}|`))
          .forEach((k) => delete state.benchmarkCache[k]);
      }
      persistPrefs();
    } catch (err) {
      state.analysisData = null;
      state.analysisError = err.message || 'Unable to retrieve market data. Please try again.';
    } finally {
      state.analysisLoading = false;
      renderSidebarState();
      renderMain();
    }
  }

  async function fetchIntradayForActive(symbol) {
    if (state.intradayCache[symbol]) return state.intradayCache[symbol];
    try {
      const data = await apiGet(`/api/intraday?symbol=${encodeURIComponent(symbol)}`);
      state.intradayCache[symbol] = data.series || emptySeries();
      return state.intradayCache[symbol];
    } catch (_) {
      return emptySeries();
    }
  }

  async function updateBacktest() {
    if (!state.analysisData) return;
    if (!state.btStartDate || !state.btEndDate || state.btStartDate >= state.btEndDate) {
      state.btErrorMsg = 'Start date must be before end date.';
      renderMain();
      return;
    }
    state.btErrorMsg = null;
    state.btLoading = true;
    renderMain();
    try {
      const params = new URLSearchParams({
        symbol: state.analysisData.symbol,
        start_date: state.btStartDate,
        end_date: state.btEndDate,
        initial_capital: String(Math.max(1000, Math.min(10000000, Number(state.btCapital) || DEFAULT_INITIAL_CAPITAL))),
      });
      const res = await apiGet(`/api/backtest?${params.toString()}`);
      state.analysisData.backtest = res;
      state.analysisData.bt_start_date = state.btStartDate;
      state.analysisData.bt_end_date = state.btEndDate;
      state.analysisData.initial_capital = Number(state.btCapital);
    } catch (err) {
      state.analysisData.backtest = { error: err.message || 'Unable to update backtest.' };
    } finally {
      state.btLoading = false;
      renderMain();
    }
  }

  function getEffectiveComparePeers() {
    const out = [];
    for (let i = 0; i < state.compareSlots.length; i++) {
      let c = state.compareSlots[i];
      if (!c && i === 0 && state.selectedCompany) c = state.selectedCompany;
      if (c && c.symbol) out.push(c);
    }
    return out;
  }

  async function maybeLoadCompare() {
    const peers = getEffectiveComparePeers();
    if (peers.length < 2) {
      state.compareData = null;
      state.compareError = null;
      renderMain();
      return;
    }

    const seen = new Set();
    for (const p of peers) {
      const s = p.symbol.toUpperCase();
      if (seen.has(s)) {
        state.compareData = null;
        state.compareError = `Duplicate listing '${s}' selected. Choose distinct companies for peer benchmarking.`;
        renderMain();
        return;
      }
      seen.add(s);
    }

    state.compareLoading = true;
    state.compareError = null;
    renderMain();

    try {
      const params = new URLSearchParams({
        symbols: peers.map((p) => p.symbol).join(','),
        names: peers.map((p) => p.name || '').join('|'),
        exchanges: peers.map((p) => p.exchange || '').join('|'),
        period: state.comparePeriod,
        hypo_amount: String(state.compareHypoAmount || 0),
      });
      state.compareData = await apiGet(`/api/compare?${params.toString()}`);
    } catch (err) {
      state.compareData = null;
      state.compareError = err.message || 'Unable to load peer benchmarking data.';
    } finally {
      state.compareLoading = false;
      renderMain();
    }
  }

  // --- Shared Company Header ---
  function renderCompanyHeaderHtml(stored) {
    const hdr = stored.header;
    const ov = stored.overview;
    const sector = ov.sector || 'Sector unavailable';
    const chg = hdr.change_pct;
    let changeHtml = `<span style="color:#64748B;">Session change unavailable</span>`;
    if (chg !== null && chg !== undefined) {
      if (chg > 0) changeHtml = `<span style="color:${COLOR_POSITIVE};">▲ +${chg.toFixed(2)}% vs previous close</span>`;
      else if (chg < 0) changeHtml = `<span style="color:${COLOR_NEGATIVE};">▼ ${chg.toFixed(2)}% vs previous close</span>`;
      else changeHtml = `<span style="color:#475569;">0.00% unchanged</span>`;
    }
    const ms = hdr.market_state_label || 'Status unavailable';
    const stateTone = ms.includes('Open')
      ? 'positive'
      : ms.includes('Pre') || ms.includes('After')
      ? 'warning'
      : 'neutral';

    return `
      <div class="sa-company-header">
        <div class="sa-header-top">
          <div>
            <div class="sa-company-name">${escapeHtml(stored.company_name)}</div>
            <div class="sa-company-meta">
              ${badgeHtml(stored.symbol, 'info')}
              ${badgeHtml(stored.exchange, 'teal')}
              ${badgeHtml(ms, stateTone)}
              <span>${escapeHtml(sector)}</span>
            </div>
          </div>
          <div class="sa-price-block">
            <div class="sa-price-main">${escapeHtml(hdr.price_text)}</div>
            <div class="sa-price-change">${changeHtml}</div>
          </div>
        </div>
        <div class="sa-timestamps">
          <span><strong>Quote time:</strong> ${escapeHtml(hdr.quote_timestamp)}</span>
          <span><strong>Last refreshed:</strong> ${escapeHtml(hdr.fetched_at)}</span>
        </div>
      </div>
    `;
  }

  // --- Landing Dashboard ---
  function renderLanding(root) {
    const idxThemes = [
      ['linear-gradient(135deg, #EEF2FF 0%, #E0E7FF 100%)', '#A5B4FC'],
      ['linear-gradient(135deg, #F0FDFA 0%, #CCFBF1 100%)', '#5EEAD4'],
      ['linear-gradient(135deg, #EFF6FF 0%, #DBEAFE 100%)', '#93C5FD'],
      ['linear-gradient(135deg, #F5F3FF 0%, #EDE9FE 100%)', '#C4B5FD'],
    ];

    let bodyHtml = `
      <div class="sa-welcome-banner">
        <div class="sa-welcome-title">Explore. Analyze. Compare.</div>
        <div class="sa-welcome-desc">
          Track major market benchmarks, research global equities, verify financial news, and test historical strategies in one workspace.
        </div>
      </div>
      <div class="sa-row sa-mb-8">
        <h3 style="margin:0;">Global Market Snapshot</h3>
        <button id="refresh-market-btn" class="sa-btn sa-btn-secondary" type="button">Refresh Market</button>
      </div>
    `;

    if (state.landingLoading && !state.landingData) {
      root.innerHTML = bodyHtml + spinnerHtml('Loading market snapshot and headlines...');
      return;
    }

    const d = state.landingData || { indices: [], headlines: [], market_indices: [] };
    const indices = d.indices || [];
    const cardsHtml = indices
      .map((entry, i) => {
        const [bgGrad, borderCol] = idxThemes[i % idxThemes.length];
        let valTxt = 'Unavailable';
        let deltaHtml = '<span style="color:#64748B;">Data unavailable</span>';
        let dateHtml = '';
        if (entry.available && entry.price !== null && entry.price !== undefined) {
          valTxt = formatNumber(entry.price, 2);
          if (entry.change_pct !== null && entry.change !== null) {
            const pos = entry.change_pct >= 0;
            const sign = pos ? '+' : '';
            const arrow = entry.change_pct > 0 ? '▲' : entry.change_pct < 0 ? '▼' : '■';
            deltaHtml = `<span style="color:${pos ? COLOR_POSITIVE : COLOR_NEGATIVE}; font-weight:600;">${arrow} ${sign}${formatNumber(
              entry.change,
              2
            )} (${sign}${entry.change_pct.toFixed(2)}%)</span>`;
          } else {
            deltaHtml = '<span style="color:#64748B;">Change unavailable</span>';
          }
          dateHtml = `<span style="color:#475569;">${escapeHtml(entry.as_of || '')}</span>`;
        }
        return `
          <div class="sa-idx-card" style="background:${bgGrad}; border:1px solid ${borderCol};">
            <div class="sa-idx-top">
              <span class="sa-idx-name">${escapeHtml(entry.name)}</span>
              <span class="sa-idx-sym">${escapeHtml(entry.symbol)}</span>
            </div>
            <div class="sa-idx-val">${escapeHtml(valTxt)}</div>
            <div class="sa-idx-meta">${deltaHtml}${dateHtml}</div>
          </div>`;
      })
      .join('');

    bodyHtml += `<div class="sa-grid-4 sa-mb-12">${cardsHtml}</div>`;
    if (!indices.some((x) => x.available)) {
      bodyHtml += `<div class="sa-alert sa-alert-warning">Live market index quotes are temporarily unavailable. You can still search and analyze any company in the sidebar.</div>`;
    }

    const marketOptions = (d.market_indices || [])
      .map(
        (m) =>
          `<option value="${escapeHtml(m.symbol)}"${m.symbol === state.landingIndexSymbol ? ' selected' : ''}>${escapeHtml(
            m.label
          )}</option>`
      )
      .join('');

    const headlines = d.headlines || [];
    const headlinesHtml = !headlines.length
      ? `<div class="sa-alert sa-alert-info">Recent market headlines are temporarily unavailable.</div>`
      : headlines
          .slice(0, 6)
          .map((item) => {
            const link = safeUrl(item.Link);
            const titleEl = link
              ? `<a href="${escapeHtml(link)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.Headline)}</a>`
              : escapeHtml(item.Headline);
            return `<div class="sa-headline-item"><div class="sa-headline-title">${titleEl}</div><div class="sa-caption">${escapeHtml(
              item.Publisher
            )} · ${escapeHtml(item.Published)}</div></div>`;
          })
          .join('');

    const glossaryOpts = Object.keys(GLOSSARY_TERMS)
      .map((t) => `<option value="${escapeHtml(t)}"${t === state.landingGlossaryTerm ? ' selected' : ''}>${escapeHtml(t)}</option>`)
      .join('');

    bodyHtml += `
      <div class="sa-grid-landing sa-mb-12">
        <div class="sa-card">
          <h3 style="margin-top:0;">Market Performance</h3>
          <div class="sa-grid-mkt-ctrl">
            <div>
              <label class="sa-label" for="landing-index-select">Market Index</label>
              <select id="landing-index-select" class="sa-select">${marketOptions}</select>
            </div>
            <div>
              <label class="sa-label">Period</label>
              ${renderPillsHtml('landing-period', ['1D', '1W', '1M', '1Y'], state.landingIndexPeriod)}
            </div>
          </div>
          <div id="landing-chart-area"></div>
        </div>
        <div class="sa-card">
          <h3 style="margin-top:0;">Recent Market Headlines</h3>
          ${headlinesHtml}
        </div>
      </div>

      <h3>Quick Actions</h3>
      <div class="sa-grid-3">
        <button id="qa-compare-btn" class="sa-btn sa-btn-secondary sa-btn-block" type="button">Compare Companies</button>
        <button id="qa-market-btn" class="sa-btn sa-btn-secondary sa-btn-block" type="button">Explore Market Analysis</button>
        <button id="qa-glossary-btn" class="sa-btn sa-btn-secondary sa-btn-block" type="button">Financial Glossary</button>
      </div>
      ${
        state.landingGlossaryOpen
          ? `<div class="sa-card sa-mt-12">
              <label class="sa-label" for="landing-glossary-select">Select a Financial Term</label>
              <select id="landing-glossary-select" class="sa-select">${glossaryOpts}</select>
              <p id="landing-glossary-text" class="sa-mt-8" style="margin-bottom:0;">${escapeHtml(
                GLOSSARY_TERMS[state.landingGlossaryTerm]
              )}</p>
            </div>`
          : ''
      }
    `;

    root.innerHTML = bodyHtml;

    document.getElementById('refresh-market-btn')?.addEventListener('click', () => loadLanding(true));
    document.getElementById('landing-index-select')?.addEventListener('change', (e) => {
      loadLandingIndexHistory(e.target.value, state.landingIndexPeriod);
    });
    root.querySelectorAll('[data-pill-group="landing-period"] .sa-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        const period = btn.getAttribute('data-pill-val');
        root.querySelectorAll('[data-pill-group="landing-period"] .sa-pill').forEach((b) =>
          b.classList.toggle('active', b === btn)
        );
        loadLandingIndexHistory(state.landingIndexSymbol, period);
      });
    });

    document.getElementById('qa-compare-btn')?.addEventListener('click', () => {
      state.activeSection = 'Compare Companies';
      persistPrefs();
      renderSidebarState();
      renderMain();
    });
    document.getElementById('qa-market-btn')?.addEventListener('click', () => {
      state.activeSection = 'Market Analysis';
      persistPrefs();
      renderSidebarState();
      renderMain();
    });
    document.getElementById('qa-glossary-btn')?.addEventListener('click', () => {
      state.landingGlossaryOpen = !state.landingGlossaryOpen;
      renderMain();
    });
    document.getElementById('landing-glossary-select')?.addEventListener('change', (e) => {
      state.landingGlossaryTerm = e.target.value;
      const p = document.getElementById('landing-glossary-text');
      if (p) p.textContent = GLOSSARY_TERMS[state.landingGlossaryTerm] || '';
    });

    renderLandingChart();
  }

  function renderLandingChart() {
    const area = document.getElementById('landing-chart-area');
    if (!area) return;
    const h = state.landingIndexHistory;
    const mkt = (state.landingData?.market_indices || []).find((m) => m.symbol === state.landingIndexSymbol);
    const label = mkt ? mkt.label : state.landingIndexSymbol;

    if (!h || !h.dates || !h.dates.length) {
      area.innerHTML = `<div class="sa-alert sa-alert-info">Historical ${escapeHtml(
        state.landingIndexPeriod
      )} chart data is currently unavailable for ${escapeHtml(label)}.</div>`;
      return;
    }

    area.innerHTML = `<div id="landing-plotly" style="width:100%; height:320px;"></div>`;
    const startV = Number(h.close[0]);
    const endV = Number(h.close[h.close.length - 1]);
    const lineColor = endV >= startV ? COLOR_PRIMARY : COLOR_NEGATIVE;
    const fillColor = endV >= startV ? 'rgba(79, 70, 229, 0.12)' : 'rgba(220, 38, 38, 0.10)';

    plotWhenReady(
      'landing-plotly',
      [
        {
          x: h.dates,
          y: h.close,
          type: 'scatter',
          mode: 'lines',
          name: label,
          line: { color: lineColor, width: 2.2 },
          fill: 'tozeroy',
          fillcolor: fillColor,
        },
      ],
      stylePlotlyLayout(`${label} · ${state.landingIndexPeriod}`, 320, {
        yaxis: { title: 'Index Level', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
        xaxis: { title: 'Date', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
      })
    );
  }

  // --- Section 1: Company Overview ---
  function renderCompanyOverview(stored) {
    const ov = stored.overview;
    const sum = stored.overall_summary;
    const emp = ov.employees !== null && ov.employees !== undefined ? formatInt(ov.employees) : 'Data unavailable';

    const biz = ov.business_summary || '';
    let bizHtml = `<div class="sa-alert sa-alert-info">Business description unavailable from Yahoo Finance.</div>`;
    if (biz) {
      if (biz.length > 360) {
        const cut = biz.slice(0, 360);
        const shortText = cut.slice(0, Math.max(cut.lastIndexOf(' '), 280)) + '...';
        bizHtml = `<p>${escapeHtml(shortText)}</p>
          <details class="sa-details"><summary>Read full business description</summary><div class="sa-details-body"><p style="margin-top:8px;">${escapeHtml(
            biz
          )}</p></div></details>`;
      } else {
        bizHtml = `<p>${escapeHtml(biz)}</p>`;
      }
    }
    const site = safeUrl(ov.website);
    if (site) {
      bizHtml += `<div class="sa-caption sa-mt-8">Official Website: <a href="${escapeHtml(
        site
      )}" target="_blank" rel="noopener noreferrer">${escapeHtml(site)}</a></div>`;
    }

    const posHtml = (sum.positives || []).length
      ? sum.positives.map((p) => `<div class="sa-obs-item sa-obs-pos">${escapeHtml(p)}</div>`).join('')
      : `<div class="sa-alert sa-alert-info">No standout positive highlights from available metrics.</div>`;

    const riskHtml = (sum.concerns || []).length
      ? sum.concerns.map((c) => `<div class="sa-obs-item sa-obs-warn">${escapeHtml(c)}</div>`).join('')
      : `<div class="sa-alert sa-alert-info">No major risks flagged from available metrics.</div>`;

    const missHtml = (sum.missing_info || []).length
      ? `<details class="sa-details"><summary>Data availability notes</summary><div class="sa-details-body"><ul>${sum.missing_info
          .map((m) => `<li>${escapeHtml(m)}</li>`)
          .join('')}</ul></div></details>`
      : '';

    return `
      ${sectionHeaderHtml('Company Overview', 'Business profile, market size, and overall observations synthesized from live data.')}
      <div class="sa-grid-4 sa-mb-12">
        ${metricCardHtml('Market Capitalization', stored.market_cap_formatted, { help: 'Total stock-market value of all company shares (Share Price × Total Shares).' })}
        ${metricCardHtml('Industry', ov.industry || 'Data unavailable', { accent: 2 })}
        ${metricCardHtml('Country', ov.country || 'Data unavailable', { accent: 3 })}
        ${metricCardHtml('Employees', emp, { accent: 4 })}
      </div>
      <div class="sa-grid-overview sa-mb-12">
        <div class="sa-card">
          <h3 style="margin-top:0;">Business Profile</h3>
          ${bizHtml}
        </div>
        <div class="sa-card">
          <h3 style="margin-top:0;">Overall Summary</h3>
          <ul>${(sum.summary_points || []).map((pt) => `<li>${escapeHtml(pt)}</li>`).join('')}</ul>
          <div class="sa-caption">Synthesized strictly from retrieved data; informational only.</div>
        </div>
      </div>
      <div class="sa-grid-2">
        <div><h4>Positive Observations</h4>${posHtml}</div>
        <div><h4>Potential Risks</h4>${riskHtml}</div>
      </div>
      ${missHtml}
    `;
  }

  // --- Section 2: Market Analysis ---
  function renderMarketAnalysis(root, stored) {
    const html = `
      ${sectionHeaderHtml('Market Analysis', 'Interactive price charts, SMA/RSI/MACD indicators, historical returns, and risk metrics.')}
      <div class="sa-grid-ctrl">
        <div>
          <label class="sa-label">Time Period</label>
          ${renderPillsHtml('chart-period', ['1D', '1W', '1M', '3M', '6M', 'YTD', '1Y', '3Y', '5Y', '10Y', 'MAX'], state.chartPeriod)}
        </div>
        <div>
          <label class="sa-label">Chart Type</label>
          ${renderPillsHtml('chart-type', ['Line Chart', 'Candlestick Chart'], state.chartType)}
        </div>
      </div>

      <div class="sa-grid-opts">
        <label class="sa-check"><input type="checkbox" id="chk-volume"${state.showVolume ? ' checked' : ''} /> Volume</label>
        <label class="sa-check" title="20-day and 50-day Simple Moving Averages."><input type="checkbox" id="chk-sma"${state.showSma ? ' checked' : ''} /> SMA (20/50)</label>
        <label class="sa-check" title="14-day Relative Strength Index (0–100 momentum)."><input type="checkbox" id="chk-rsi"${state.showRsi ? ' checked' : ''} /> RSI (14)</label>
        <label class="sa-check" title="Moving Average Convergence Divergence momentum lines."><input type="checkbox" id="chk-macd"${state.showMacd ? ' checked' : ''} /> MACD</label>
        <div class="sa-popover-wrap">
          <button type="button" id="custom-dates-toggle" class="sa-btn sa-btn-secondary sa-btn-block">Custom Dates</button>
          <div id="custom-dates-panel" class="sa-popover-panel${state.customPopoverOpen ? '' : ' hidden'}">
            <label class="sa-check"><input type="checkbox" id="chk-custom-dates"${state.useCustomDates ? ' checked' : ''} /> Use custom dates</label>
            <div>
              <label class="sa-label" for="custom-start">From</label>
              <input type="date" id="custom-start" class="sa-input" value="${escapeHtml(state.customStart)}" />
            </div>
            <div>
              <label class="sa-label" for="custom-end">To</label>
              <input type="date" id="custom-end" class="sa-input" value="${escapeHtml(state.customEnd)}" />
            </div>
            <div id="custom-date-err"></div>
          </div>
        </div>
      </div>

      <div id="ma-chart-section"></div>

      <hr class="sa-section-divider" />
      <h3>Technical Indicators</h3>
      <div class="sa-caption">Calculated as of <code>${escapeHtml(stored.indicator_explanations?.as_of_date || 'N/A')}</code>. Historical descriptions only, not investment signals.</div>
      ${renderIndicatorCardsHtml(stored.indicator_explanations || {})}

      <hr class="sa-section-divider" />
      <h3>Historical Returns &amp; Risk</h3>
      <div class="sa-caption">Price basis: ${escapeHtml(stored.price_adjustment)}.</div>
      <div class="sa-grid-returns sa-mt-8 sa-mb-12">
        <div id="ma-returns-table"></div>
        <div class="sa-chart-box"><div id="ma-yearly-chart" style="width:100%; height:320px;"></div></div>
      </div>
      <div id="ma-risk-section"></div>

      <hr class="sa-section-divider" />
      <div id="ma-benchmark-section"></div>
    `;

    root.innerHTML += html;

    // Bind controls
    root.querySelectorAll('[data-pill-group="chart-period"] .sa-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.chartPeriod = btn.getAttribute('data-pill-val');
        root.querySelectorAll('[data-pill-group="chart-period"] .sa-pill').forEach((b) =>
          b.classList.toggle('active', b === btn)
        );
        updateMarketChartAndRisk(stored);
      });
    });
    root.querySelectorAll('[data-pill-group="chart-type"] .sa-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.chartType = btn.getAttribute('data-pill-val');
        root.querySelectorAll('[data-pill-group="chart-type"] .sa-pill').forEach((b) =>
          b.classList.toggle('active', b === btn)
        );
        updateMarketChartAndRisk(stored);
      });
    });

    document.getElementById('chk-volume')?.addEventListener('change', (e) => {
      state.showVolume = e.target.checked;
      updateMarketChartAndRisk(stored);
    });
    document.getElementById('chk-sma')?.addEventListener('change', (e) => {
      state.showSma = e.target.checked;
      updateMarketChartAndRisk(stored);
    });
    document.getElementById('chk-rsi')?.addEventListener('change', (e) => {
      state.showRsi = e.target.checked;
      updateMarketChartAndRisk(stored);
    });
    document.getElementById('chk-macd')?.addEventListener('change', (e) => {
      state.showMacd = e.target.checked;
      updateMarketChartAndRisk(stored);
    });

    document.getElementById('custom-dates-toggle')?.addEventListener('click', () => {
      state.customPopoverOpen = !state.customPopoverOpen;
      document.getElementById('custom-dates-panel')?.classList.toggle('hidden', !state.customPopoverOpen);
    });
    document.getElementById('chk-custom-dates')?.addEventListener('change', (e) => {
      state.useCustomDates = e.target.checked;
      updateMarketChartAndRisk(stored);
    });
    document.getElementById('custom-start')?.addEventListener('change', (e) => {
      state.customStart = e.target.value;
      updateMarketChartAndRisk(stored);
    });
    document.getElementById('custom-end')?.addEventListener('change', (e) => {
      state.customEnd = e.target.value;
      updateMarketChartAndRisk(stored);
    });

    // Returns table & yearly chart
    const retTblEl = document.getElementById('ma-returns-table');
    if (retTblEl) {
      const retRows = (stored.period_returns || []).map((r) => ({
        Period: r.Period,
        'Reference Date': r['Reference Date'],
        Performance:
          r['Return (%)'] !== null && r['Return (%)'] !== undefined
            ? `${Number(r['Return (%)']) >= 0 ? '+' : ''}${Number(r['Return (%)']).toFixed(2)}%`
            : r.Status,
      }));
      retTblEl.innerHTML = retRows.length
        ? renderTableHtml(
            [
              { key: 'Period', label: 'Period' },
              { key: 'Reference Date', label: 'Reference Date' },
              { key: 'Performance', label: 'Performance' },
            ],
            retRows
          )
        : `<div class="sa-alert sa-alert-info">Period return history unavailable.</div>`;
    }

    const yrRows = stored.yearly_perf || [];
    const yrEl = document.getElementById('ma-yearly-chart');
    if (yrEl) {
      if (!yrRows.length) {
        yrEl.parentElement.innerHTML = `<div class="sa-alert sa-alert-info" style="margin:8px;">At least two calendar years of data are needed for yearly bars.</div>`;
      } else {
        plotWhenReady(
          'ma-yearly-chart',
          [
            {
              type: 'bar',
              x: yrRows.map((r) => r.Year),
              y: yrRows.map((r) => r['Return (%)']),
              marker: {
                color: yrRows.map((r) => (r['Return (%)'] >= 0 ? COLOR_POSITIVE : COLOR_NEGATIVE)),
              },
              text: yrRows.map((r) => `${r['Return (%)'] >= 0 ? '+' : ''}${Number(r['Return (%)']).toFixed(1)}%`),
              textposition: 'outside',
              name: 'Annual Return (%)',
            },
          ],
          stylePlotlyLayout('Calendar Year Returns (%)', 320, {
            yaxis: { title: 'Return (%)', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
            xaxis: { title: 'Year', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
          })
        );
      }
    }

    updateMarketChartAndRisk(stored);
  }

  function renderIndicatorCardsHtml(indExp) {
    const sma = indExp.sma || {};
    const rsi = indExp.rsi || {};
    const macd = indExp.macd || {};

    let smaBody = badgeHtml('Insufficient Data', 'warning');
    if (sma.available && sma.sma50 !== null && sma.sma50 !== undefined) {
      const pct = ((sma.sma20 - sma.sma50) / sma.sma50) * 100;
      smaBody =
        badgeHtml(sma.sma20 > sma.sma50 ? 'Uptrend (20 > 50)' : 'Soft Trend (20 < 50)', sma.sma20 > sma.sma50 ? 'positive' : 'negative') +
        `<div class="sa-mt-8">${metricCardHtml('SMA 20', formatNumber(sma.sma20, 2), {
          delta: `${pct >= 0 ? '+' : ''}${pct.toFixed(2)}% vs SMA 50`,
        })}</div>`;
    } else if (sma.available) {
      smaBody = metricCardHtml('SMA 20', formatNumber(sma.sma20, 2));
    }

    let rsiBody = badgeHtml('Insufficient Data', 'warning');
    if (rsi.available && rsi.value !== null && rsi.value !== undefined) {
      const clamped = Math.max(0, Math.min(100, Number(rsi.value)));
      const zone = clamped >= 70 ? 'Overbought' : clamped <= 30 ? 'Oversold' : 'Neutral';
      rsiBody = `
        <div class="sa-rsi-wrap">
          <div class="sa-rsi-labels">
            <span>0 (Oversold)</span>
            <span>RSI ${clamped.toFixed(1)} · ${zone}</span>
            <span>(Overbought) 100</span>
          </div>
          <div class="sa-rsi-track"><div class="sa-rsi-marker" style="left:${clamped.toFixed(1)}%;"></div></div>
        </div>
      `;
    }

    let macdBody = badgeHtml('Insufficient Data', 'warning');
    if (macd.available) {
      macdBody =
        badgeHtml(macd.macd > macd.signal ? 'Above Signal' : 'Below Signal', macd.macd > macd.signal ? 'positive' : 'negative') +
        `<div class="sa-mt-8">${metricCardHtml('MACD Line', Number(macd.macd).toFixed(3), {
          delta: `Signal ${Number(macd.signal).toFixed(3)}`,
          deltaTone: 'neu',
        })}</div>`;
    }

    return `
      <div class="sa-grid-3 sa-mt-8">
        <div class="sa-card"><h4 style="margin-top:0;">Moving Averages (SMA 20/50)</h4>${smaBody}<p class="sa-mt-8" style="margin-bottom:0;">${escapeHtml(sma.plain_english || 'N/A')}</p></div>
        <div class="sa-card"><h4 style="margin-top:0;">RSI (14-Day)</h4>${rsiBody}<p class="sa-mt-8" style="margin-bottom:0;">${escapeHtml(rsi.plain_english || 'N/A')}</p></div>
        <div class="sa-card"><h4 style="margin-top:0;">MACD (12/26/9)</h4>${macdBody}<p class="sa-mt-8" style="margin-bottom:0;">${escapeHtml(macd.plain_english || 'N/A')}</p></div>
      </div>
    `;
  }

  async function updateMarketChartAndRisk(stored) {
    const chartSection = document.getElementById('ma-chart-section');
    const riskSection = document.getElementById('ma-risk-section');
    const dateErrEl = document.getElementById('custom-date-err');
    if (!chartSection || !riskSection) return;

    const isIntraday1D = !state.useCustomDates && state.chartPeriod === '1D';
    let plotSeries = emptySeries();

    if (dateErrEl) dateErrEl.innerHTML = '';

    if (state.useCustomDates) {
      if (!state.customStart || !state.customEnd || state.customStart >= state.customEnd) {
        const msg = 'Start date must be before end date.';
        if (dateErrEl) dateErrEl.innerHTML = `<div class="sa-alert sa-alert-error">${msg}</div>`;
        chartSection.innerHTML = `<div class="sa-alert sa-alert-error">${msg}</div>`;
        renderRiskSection(riskSection, stored.risk_full);
        return;
      }
      plotSeries = sliceSeries(stored.series, (d) => d >= state.customStart && d <= state.customEnd);
      if (!plotSeries.dates.length) {
        chartSection.innerHTML = `<div class="sa-alert sa-alert-info">No trading sessions found in that custom range.</div>`;
        renderRiskSection(riskSection, stored.risk_full);
        return;
      }
    } else if (isIntraday1D) {
      chartSection.innerHTML = spinnerHtml(`Loading intraday session for ${stored.symbol}...`);
      plotSeries = await fetchIntradayForActive(stored.symbol);
      if (!plotSeries.dates.length) {
        chartSection.innerHTML = `<div class="sa-alert sa-alert-warning">Intraday 1D data is unavailable for '${escapeHtml(
          stored.symbol
        )}'. Select 1W or another period.</div>`;
        renderRiskSection(riskSection, stored.risk_full);
        return;
      }
    } else {
      plotSeries = filterSeriesByPeriod(stored.series, state.chartPeriod);
    }

    const fr = stored.full_readiness || {};
    const notes = [];
    if (!isIntraday1D) {
      if (state.showSma && !fr.sma_20) notes.push(`SMA (20) requires at least 20 trading days (${fr.total_rows || 0} available).`);
      if (state.showSma && !fr.sma_50) notes.push(`SMA (50) requires at least 50 trading days (${fr.total_rows || 0} available).`);
      if (state.showRsi && !fr.rsi_14) notes.push(`RSI (14) requires at least 15 trading days (${fr.total_rows || 0} available).`);
      if (state.showMacd && !fr.macd) notes.push(`MACD requires at least 26 trading days (${fr.total_rows || 0} available).`);
    }
    for (const [k, v] of Object.entries(stored.indicator_errors || {})) {
      notes.push(`${k.toUpperCase()} calculation error: ${v}`);
    }

    const canRsi = !isIntraday1D && state.showRsi && fr.rsi_14 && Array.isArray(plotSeries.rsi);
    const canMacd = !isIntraday1D && state.showMacd && fr.macd && Array.isArray(plotSeries.macd);

    const rowsNeeded = 1 + (state.showVolume ? 1 : 0) + (canRsi ? 1 : 0) + (canMacd ? 1 : 0);
    const rowHeights =
      rowsNeeded === 1
        ? [1.0]
        : rowsNeeded === 2
        ? [0.7, 0.3]
        : rowsNeeded === 3
        ? [0.54, 0.23, 0.23]
        : [0.48, 0.17, 0.17, 0.18];

    const height = rowsNeeded >= 3 ? 560 : 450;

    // Compute domains top-down with vertical spacing 0.04
    const vGap = rowsNeeded > 1 ? 0.04 : 0;
    const avail = 1 - vGap * (rowsNeeded - 1);
    const domains = [];
    let cursor = 1;
    for (let i = 0; i < rowsNeeded; i++) {
      const h = rowHeights[i] * avail;
      const top = cursor;
      const bot = Math.max(0, top - h);
      domains.push([bot, top]);
      cursor = bot - vGap;
    }

    const traces = [];
    if (state.chartType === 'Candlestick Chart') {
      traces.push({
        type: 'candlestick',
        x: plotSeries.dates,
        open: plotSeries.open,
        high: plotSeries.high,
        low: plotSeries.low,
        close: plotSeries.close,
        increasing: { line: { color: COLOR_POSITIVE } },
        decreasing: { line: { color: COLOR_NEGATIVE } },
        name: 'Price (OHLC)',
        xaxis: 'x',
        yaxis: 'y',
      });
    } else {
      traces.push({
        type: 'scatter',
        mode: 'lines',
        x: plotSeries.dates,
        y: plotSeries.close,
        name: 'Close Price',
        line: { color: COLOR_PRIMARY, width: 2.2 },
        xaxis: 'x',
        yaxis: 'y',
      });
    }

    if (!isIntraday1D && state.showSma) {
      if (Array.isArray(plotSeries.sma_20)) {
        traces.push({
          type: 'scatter',
          mode: 'lines',
          x: plotSeries.dates,
          y: plotSeries.sma_20,
          name: 'SMA 20',
          line: { color: COLOR_TEAL, width: 1.5 },
          xaxis: 'x',
          yaxis: 'y',
        });
      }
      if (Array.isArray(plotSeries.sma_50)) {
        traces.push({
          type: 'scatter',
          mode: 'lines',
          x: plotSeries.dates,
          y: plotSeries.sma_50,
          name: 'SMA 50',
          line: { color: COLOR_PURPLE, width: 1.5 },
          xaxis: 'x',
          yaxis: 'y',
        });
      }
    }

    const extraLayout = {
      xaxis: { gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false, anchor: `y${rowsNeeded > 1 ? rowsNeeded : ''}`, rangeslider: { visible: false } },
      yaxis: { domain: domains[0], gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
    };
    const shapes = [];

    let curRow = 2;
    if (state.showVolume) {
      const yKey = `yaxis${curRow}`;
      const yRef = `y${curRow}`;
      traces.push({
        type: 'bar',
        x: plotSeries.dates,
        y: plotSeries.volume,
        name: 'Volume',
        marker: { color: 'rgba(129, 140, 248, 0.55)' },
        xaxis: 'x',
        yaxis: yRef,
      });
      extraLayout[yKey] = { domain: domains[curRow - 1], gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false };
      curRow++;
    }

    if (canRsi) {
      const yKey = `yaxis${curRow}`;
      const yRef = `y${curRow}`;
      traces.push({
        type: 'scatter',
        mode: 'lines',
        x: plotSeries.dates,
        y: plotSeries.rsi,
        name: 'RSI (14)',
        line: { color: COLOR_PURPLE, width: 1.6 },
        xaxis: 'x',
        yaxis: yRef,
      });
      extraLayout[yKey] = { domain: domains[curRow - 1], gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false };
      shapes.push(
        { type: 'line', xref: 'paper', x0: 0, x1: 1, yref: yRef, y0: 70, y1: 70, line: { color: COLOR_NEGATIVE, dash: 'dash', width: 1 } },
        { type: 'line', xref: 'paper', x0: 0, x1: 1, yref: yRef, y0: 30, y1: 30, line: { color: COLOR_POSITIVE, dash: 'dash', width: 1 } }
      );
      curRow++;
    }

    if (canMacd) {
      const yKey = `yaxis${curRow}`;
      const yRef = `y${curRow}`;
      traces.push(
        {
          type: 'scatter',
          mode: 'lines',
          x: plotSeries.dates,
          y: plotSeries.macd,
          name: 'MACD',
          line: { color: COLOR_PRIMARY, width: 1.5 },
          xaxis: 'x',
          yaxis: yRef,
        },
        {
          type: 'scatter',
          mode: 'lines',
          x: plotSeries.dates,
          y: plotSeries.macd_signal,
          name: 'Signal',
          line: { color: COLOR_TEAL, width: 1.5 },
          xaxis: 'x',
          yaxis: yRef,
        },
        {
          type: 'bar',
          x: plotSeries.dates,
          y: plotSeries.macd_hist,
          name: 'MACD Hist',
          marker: { color: 'rgba(129, 140, 248, 0.55)' },
          xaxis: 'x',
          yaxis: yRef,
        }
      );
      extraLayout[yKey] = { domain: domains[curRow - 1], gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false };
    }

    if (shapes.length) extraLayout.shapes = shapes;

    const pLast = Number(plotSeries.close[plotSeries.close.length - 1]);
    const pFirst = Number(plotSeries.close[0]);
    const pPct = pFirst !== 0 ? ((pLast - pFirst) / pFirst) * 100 : 0;
    const validHighs = plotSeries.high.filter((v) => v !== null && v !== undefined).map(Number);
    const validLows = plotSeries.low.filter((v) => v !== null && v !== undefined).map(Number);
    const validVols = plotSeries.volume.filter((v) => v !== null && v !== undefined).map(Number);
    const avgVol = validVols.length ? validVols.reduce((a, b) => a + b, 0) / validVols.length : null;
    const curr = stored.currency;

    chartSection.innerHTML = `
      ${notes.length ? `<div class="sa-alert sa-alert-info">${escapeHtml(notes.join(' '))}</div>` : ''}
      <div class="sa-chart-box sa-mb-12"><div id="ma-main-plotly" style="width:100%; height:${height}px;"></div></div>
      <div class="sa-grid-4">
        ${metricCardHtml('Window End Close', formatMoney(pLast, curr), { delta: `${pPct >= 0 ? '+' : ''}${pPct.toFixed(2)}%` })}
        ${metricCardHtml('Window High', validHighs.length ? formatMoney(Math.max(...validHighs), curr) : 'N/A', { accent: 2 })}
        ${metricCardHtml('Window Low', validLows.length ? formatMoney(Math.min(...validLows), curr) : 'N/A', { accent: 3 })}
        ${metricCardHtml('Avg Volume (Window)', avgVol !== null ? formatInt(avgVol) : 'N/A', { accent: 4 })}
      </div>
    `;

    plotWhenReady('ma-main-plotly', traces, stylePlotlyLayout(null, height, extraLayout));

    const riskWin = !isIntraday1D && plotSeries.dates.length >= 2 ? computeBasicRisk(plotSeries) : stored.risk_full;
    renderRiskSection(riskSection, riskWin);
    loadAndRenderBenchmark(stored);
  }

  async function loadAndRenderBenchmark(stored) {
    const container = document.getElementById('ma-benchmark-section');
    if (!container) return;

    const isIntraday1D = !state.useCustomDates && state.chartPeriod === '1D';
    const benchPeriod = state.useCustomDates ? 'CUSTOM' : isIntraday1D ? '1Y' : state.chartPeriod;

    const headerHtml = `
      <h3>Benchmark Comparison &amp; Risk Intelligence</h3>
      <div class="sa-caption">Compare ${escapeHtml(stored.symbol)} against a broad market index over identical adjusted trading dates to understand market-relative returns, volatility, and drawdown recovery.</div>
    `;

    if (state.useCustomDates && (!state.customStart || !state.customEnd || state.customStart >= state.customEnd)) {
      container.innerHTML = headerHtml + `<div class="sa-alert sa-alert-info">Enter a valid custom date range to compute benchmark-relative performance.</div>`;
      return;
    }

    const cacheKey = `${stored.symbol}|${state.benchmarkSymbol || 'AUTO'}|${benchPeriod}|${state.useCustomDates ? state.customStart : ''}|${state.useCustomDates ? state.customEnd : ''}`;

    const benchOptions = [
      { label: 'Auto-matched Benchmark (Recommended)', value: '' },
      { label: 'S&P 500 Total Return (^SP500TR)', value: '^SP500TR' },
      { label: 'NASDAQ Composite Total Return (^XCMP)', value: '^XCMP' },
      { label: 'S&P 500 — Price Only (^GSPC)', value: '^GSPC' },
      { label: 'NASDAQ Composite — Price Only (^IXIC)', value: '^IXIC' },
      { label: 'NIFTY 50 — Price Only (^NSEI)', value: '^NSEI' },
      { label: 'SENSEX — Price Only (^BSESN)', value: '^BSESN' },
    ];

    const ctrlHtml = `
      <div class="sa-grid-bench-ctrl">
        <div>
          <label class="sa-label" for="ma-bench-select">Market Benchmark</label>
          <select id="ma-bench-select" class="sa-select">
            ${benchOptions
              .map(
                (o) =>
                  `<option value="${escapeHtml(o.value)}"${o.value === state.benchmarkSymbol ? ' selected' : ''}>${escapeHtml(
                    o.label
                  )}</option>`
              )
              .join('')}
          </select>
        </div>
        <div class="sa-caption" style="margin-bottom:6px;">
          ${
            isIntraday1D
              ? '1D intraday view selected — showing 1Y daily benchmark intelligence below.'
              : state.useCustomDates
              ? `Synced to custom window: <strong>${escapeHtml(state.customStart)}</strong> to <strong>${escapeHtml(state.customEnd)}</strong>.`
              : `Synced to active period: <strong>${escapeHtml(benchPeriod)}</strong>.`
          }
        </div>
      </div>
    `;

    let data = state.benchmarkCache[cacheKey];
    if (!data) {
      container.innerHTML = headerHtml + ctrlHtml + spinnerHtml('Calculating benchmark comparison and drawdown recovery...');
      document.getElementById('ma-bench-select')?.addEventListener('change', (e) => {
        state.benchmarkSymbol = e.target.value;
        loadAndRenderBenchmark(stored);
      });
      try {
        const params = new URLSearchParams({
          symbol: stored.symbol,
          exchange: stored.exchange || '',
          period: benchPeriod,
        });
        if (state.benchmarkSymbol) params.set('benchmark', state.benchmarkSymbol);
        if (benchPeriod === 'CUSTOM') {
          params.set('start_date', state.customStart);
          params.set('end_date', state.customEnd);
        }
        data = await apiGet(`/api/benchmark-analysis?${params.toString()}`);
        state.benchmarkCache[cacheKey] = data;
      } catch (err) {
        container.innerHTML =
          headerHtml +
          ctrlHtml +
          `<div class="sa-alert sa-alert-warning">Benchmark analysis unavailable: ${escapeHtml(err.message)}</div>`;
        document.getElementById('ma-bench-select')?.addEventListener('change', (e) => {
          state.benchmarkSymbol = e.target.value;
          loadAndRenderBenchmark(stored);
        });
        return;
      }
    }

    // Abort rendering if user navigated away during fetch
    if (!document.getElementById('ma-benchmark-section')) return;

    if (!data || !data.available) {
      container.innerHTML =
        headerHtml +
        ctrlHtml +
        `<div class="sa-alert sa-alert-info">${escapeHtml(data?.reason || 'Benchmark comparison unavailable for this period.')}</div>`;
      document.getElementById('ma-bench-select')?.addEventListener('change', (e) => {
        state.benchmarkSymbol = e.target.value;
        loadAndRenderBenchmark(stored);
      });
      return;
    }

    const k = data.kpis;
    const rec = k.recovery || {};
    const rolling = data.rolling || {};
    const rollKeys = Object.keys(rolling);
    const activeRollKey = rolling[state.benchmarkRollingKey]
      ? state.benchmarkRollingKey
      : rollKeys.includes('252d')
      ? '252d'
      : rollKeys[0] || '';

    const pComp = data.period_comparison || { rows: [], granularity: 'Calendar Year' };
    const pRowsHtml = (pComp.rows || [])
      .map((r) => {
        const tone = r.Status === 'Outperformed' ? 'positive' : r.Status === 'Underperformed' ? 'negative' : 'neutral';
        return `<tr>
          <td>${escapeHtml(r.Period)}</td>
          <td>${r['Stock Return (%)'] >= 0 ? '+' : ''}${Number(r['Stock Return (%)']).toFixed(2)}%</td>
          <td>${r['Benchmark Return (%)'] >= 0 ? '+' : ''}${Number(r['Benchmark Return (%)']).toFixed(2)}%</td>
          <td>${r['Excess Return (pp)'] >= 0 ? '+' : ''}${Number(r['Excess Return (pp)']).toFixed(2)} pp</td>
          <td>${badgeHtml(r.Status, tone)}</td>
        </tr>`;
      })
      .join('');

    const discHtml = (data.disclosures || []).length
      ? `<div class="sa-alert sa-alert-info sa-mb-12"><strong>Comparability &amp; Return Basis</strong><ul style="margin:6px 0 0 0;">${data.disclosures
          .map((d) => `<li>${escapeHtml(d)}</li>`)
          .join('')}</ul></div>`
      : '';

    const rollSectionHtml = rollKeys.length
      ? `
        <div class="sa-row sa-mt-12 sa-mb-8">
          <h4 style="margin:0;">Rolling Historical Returns</h4>
          ${renderPillsHtml(
            'ma-roll-key',
            rollKeys.map((rk) => (rk === '63d' ? '3M (63d)' : '1Y (252d)')),
            activeRollKey === '63d' ? '3M (63d)' : '1Y (252d)'
          )}
        </div>
        <div id="ma-roll-stats" class="sa-caption"></div>
        <div class="sa-chart-box sa-mb-12"><div id="ma-rolling-chart" style="width:100%; height:300px;"></div></div>
      `
      : `<div class="sa-alert sa-alert-info sa-mt-12">Rolling returns require at least 68 overlapping trading days. Choose a longer period (e.g., 6M, 1Y, 3Y, 5Y) to inspect rolling consistency.</div>`;

    container.innerHTML = `
      ${headerHtml}
      ${ctrlHtml}
      ${discHtml}

      <div class="sa-grid-6 sa-mb-12">
        ${metricCardHtml(
          `${data.stock_symbol} Cumulative Return`,
          `${k.stock_return_pct >= 0 ? '+' : ''}${k.stock_return_pct.toFixed(2)}%`,
          { delta: `${data.start_date} to ${data.end_date}`, deltaTone: 'neu' }
        )}
        ${metricCardHtml(
          `${data.benchmark_name} Return`,
          `${k.benchmark_return_pct >= 0 ? '+' : ''}${k.benchmark_return_pct.toFixed(2)}%`,
          { accent: 2, delta: data.benchmark_symbol, deltaTone: 'neu' }
        )}
        ${metricCardHtml(
          'Excess Return vs. Benchmark',
          `${k.excess_return_pct >= 0 ? '+' : ''}${k.excess_return_pct.toFixed(2)} pp`,
          {
            accent: 3,
            delta: k.excess_return_pct > 0 ? 'Outperformed market' : k.excess_return_pct < 0 ? 'Trailed market' : 'Matched market',
            deltaTone: k.excess_return_pct > 0 ? 'pos' : k.excess_return_pct < 0 ? 'neg' : 'neu',
          }
        )}
        ${metricCardHtml(
          'Annualized Volatility',
          k.stock_ann_vol_pct !== null ? `${k.stock_ann_vol_pct.toFixed(2)}%` : 'N/A',
          {
            accent: 4,
            delta: k.benchmark_ann_vol_pct !== null ? `${data.benchmark_name}: ${k.benchmark_ann_vol_pct.toFixed(2)}%` : null,
            deltaTone: 'neu',
          }
        )}
        ${metricCardHtml(
          'Max Drawdown (Peak → Trough)',
          `${k.max_drawdown_pct.toFixed(2)}%`,
          {
            accent: 5,
            delta: `${k.peak_date} → ${k.trough_date} (${k.peak_to_trough_days}d)`,
            deltaTone: 'neu',
          }
        )}
        ${metricCardHtml(
          'Drawdown Recovery Duration',
          rec.recovered ? (rec.has_drawdown ? `${rec.trough_to_recovery_days} days` : 'No decline') : 'Unrecovered',
          {
            delta: rec.recovered ? (rec.recovery_date ? `Recovered ${rec.recovery_date}` : null) : `${rec.ongoing_days_since_peak}d since peak`,
            deltaTone: rec.recovered ? 'neu' : 'neg',
          }
        )}
      </div>

      <div class="sa-grid-2 sa-mb-12">
        <div class="sa-chart-box"><div id="ma-bench-norm-chart" style="width:100%; height:340px;"></div></div>
        <div class="sa-chart-box"><div id="ma-bench-dd-chart" style="width:100%; height:340px;"></div></div>
      </div>

      ${rollSectionHtml}

      <h4>Outperformance &amp; Underperformance by ${escapeHtml(pComp.granularity)}</h4>
      <div class="sa-caption sa-mb-8">
        ${escapeHtml(data.stock_symbol)} outperformed in <strong>${pComp.outperformed_count || 0}</strong> period(s), underperformed in <strong>${pComp.underperformed_count || 0}</strong>, and roughly matched (±0.25 pp) in <strong>${pComp.matched_count || 0}</strong>.
      </div>
      ${
        pRowsHtml
          ? `<div class="sa-table-wrap sa-mb-12"><table class="sa-table"><thead><tr>
              <th>Period</th>
              <th>${escapeHtml(data.stock_symbol)} Return</th>
              <th>${escapeHtml(data.benchmark_name)} Return</th>
              <th>Excess Return</th>
              <th>Result</th>
            </tr></thead><tbody>${pRowsHtml}</tbody></table></div>`
          : `<div class="sa-alert sa-alert-info">Not enough sub-period data in this window.</div>`
      }

      <div class="sa-card">
        <h3 style="margin-top:0;">What This Means (Beginner Insights)</h3>
        <ul>${(data.insights || []).map((ins) => `<li>${escapeHtml(ins)}</li>`).join('')}</ul>
        <details class="sa-details">
          <summary>Plain-English Risk &amp; Benchmark Guide</summary>
          <div class="sa-details-body">
            <ul>${Object.entries(data.definitions || {})
              .map(([kDef, vDef]) => `<li><strong>${escapeHtml(kDef)}:</strong> ${escapeHtml(vDef)}</li>`)
              .join('')}</ul>
          </div>
        </details>
      </div>
    `;

    // Bind benchmark selector
    document.getElementById('ma-bench-select')?.addEventListener('change', (e) => {
      state.benchmarkSymbol = e.target.value;
      loadAndRenderBenchmark(stored);
    });

    // Plot normalized Stock vs Benchmark (base 100)
    plotWhenReady(
      'ma-bench-norm-chart',
      [
        {
          type: 'scatter',
          mode: 'lines',
          x: data.series.dates,
          y: data.series.norm_stock,
          name: `${data.stock_symbol} (Base 100)`,
          line: { color: COLOR_PRIMARY, width: 2.2 },
        },
        {
          type: 'scatter',
          mode: 'lines',
          x: data.series.dates,
          y: data.series.norm_bench,
          name: `${data.benchmark_name} (Base 100)`,
          line: { color: COLOR_TEAL, width: 2.0, dash: 'dot' },
        },
      ],
      stylePlotlyLayout(`${data.stock_symbol} vs. ${data.benchmark_name} (Start = 100)`, 340, {
        yaxis: { title: 'Indexed Value (Start = 100)', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
        xaxis: { gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
      })
    );

    // Plot Drawdown History (%)
    plotWhenReady(
      'ma-bench-dd-chart',
      [
        {
          type: 'scatter',
          mode: 'lines',
          x: data.series.dates,
          y: data.series.drawdown_pct,
          name: `${data.stock_symbol} Drawdown`,
          line: { color: COLOR_NEGATIVE, width: 1.8 },
          fill: 'tozeroy',
          fillcolor: 'rgba(220, 38, 38, 0.12)',
        },
        {
          type: 'scatter',
          mode: 'lines',
          x: data.series.dates,
          y: data.series.bench_drawdown_pct,
          name: `${data.benchmark_name} Drawdown`,
          line: { color: COLOR_SECONDARY, width: 1.5, dash: 'dot' },
        },
      ],
      stylePlotlyLayout('Drawdown From Peak (%)', 340, {
        yaxis: { title: 'Drawdown (%)', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: true, zerolinecolor: '#94A3B8' },
        xaxis: { gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
      })
    );

    // Rolling return chart + pill switcher
    const drawRolling = (rk) => {
      const rObj = rolling[rk];
      if (!rObj) return;
      const stEl = document.getElementById('ma-roll-stats');
      if (stEl) {
        const s = rObj.stats;
        stEl.innerHTML = `${escapeHtml(rObj.label)} · Avg: <strong>${s.avg_stock >= 0 ? '+' : ''}${s.avg_stock.toFixed(
          2
        )}%</strong> · Best: <strong>${s.best_stock >= 0 ? '+' : ''}${s.best_stock.toFixed(
          2
        )}%</strong> · Worst: <strong>${s.worst_stock >= 0 ? '+' : ''}${s.worst_stock.toFixed(
          2
        )}%</strong> · Outperformed ${escapeHtml(data.benchmark_name)} in <strong>${s.outperform_pct.toFixed(
          1
        )}%</strong> of windows (${s.outperform_windows}/${s.total_windows}).`;
      }
      plotWhenReady(
        'ma-rolling-chart',
        [
          {
            type: 'scatter',
            mode: 'lines',
            x: rObj.dates,
            y: rObj.stock,
            name: data.stock_symbol,
            line: { color: COLOR_PRIMARY, width: 2.0 },
          },
          {
            type: 'scatter',
            mode: 'lines',
            x: rObj.dates,
            y: rObj.benchmark,
            name: data.benchmark_name,
            line: { color: COLOR_TEAL, width: 1.7, dash: 'dot' },
          },
        ],
        stylePlotlyLayout(`${rObj.label} Return (%)`, 300, {
          yaxis: { title: 'Rolling Return (%)', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: true, zerolinecolor: '#94A3B8' },
          xaxis: { gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
        })
      );
    };

    if (activeRollKey) {
      drawRolling(activeRollKey);
      container.querySelectorAll('[data-pill-group="ma-roll-key"] .sa-pill').forEach((btn) => {
        btn.addEventListener('click', () => {
          const val = btn.getAttribute('data-pill-val');
          const rk = val.includes('63d') ? '63d' : '252d';
          state.benchmarkRollingKey = rk;
          container.querySelectorAll('[data-pill-group="ma-roll-key"] .sa-pill').forEach((b) =>
            b.classList.toggle('active', b === btn)
          );
          drawRolling(rk);
        });
      });
    }
  }

  function renderRiskSection(el, rw) {
    if (!rw || !rw.available) {
      el.innerHTML = `<div class="sa-alert sa-alert-info">Not enough daily observations in this window to compute risk metrics.</div>`;
      return;
    }
    el.innerHTML = `
      <div class="sa-grid-4 sa-mb-8">
        ${metricCardHtml('Daily Volatility', `±${rw.daily_volatility_pct.toFixed(2)}%`, { help: 'Average magnitude of daily price swings.' })}
        ${metricCardHtml('Max Drawdown', `${rw.max_drawdown_pct.toFixed(2)}%`, { accent: 2, help: 'Worst historical peak-to-bottom drop in this window.' })}
        ${metricCardHtml('Best Single Day', `${rw.largest_gain_pct >= 0 ? '+' : ''}${rw.largest_gain_pct.toFixed(2)}%`, { accent: 3, delta: rw.largest_gain_date, deltaTone: 'neu' })}
        ${metricCardHtml('Worst Single Day', `${rw.largest_loss_pct >= 0 ? '+' : ''}${rw.largest_loss_pct.toFixed(2)}%`, { accent: 4, delta: rw.largest_loss_date, deltaTone: 'neu' })}
      </div>
      <ul>
        <li>${escapeHtml(rw.volatility_explanation)}</li>
        <li>${escapeHtml(rw.drawdown_explanation)}</li>
        <li>${escapeHtml(rw.extremes_explanation)}</li>
      </ul>
    `;
  }

  // --- Section 3: Financial Health ---
  function renderFinancialHealth(root, stored) {
    const finCurrency = stored.fin_currency || stored.currency;
    const isQ = state.finFreq === 'Quarterly';
    const finData = isQ ? stored.quarterly_fin : stored.annual_fin;

    let body = `
      ${sectionHeaderHtml('Financial Health', `Periodic accounting statements in reporting currency: ${finCurrency || 'Data unavailable'}.`)}
      <div class="sa-mb-8">
        <label class="sa-label">Reporting Frequency</label>
        ${renderPillsHtml('fin-freq', ['Annual', 'Quarterly'], state.finFreq)}
      </div>
      ${isQ ? `<div class="sa-caption sa-mb-8">Quarterly figures cover ~3-month periods and differ from 12-month annual totals.</div>` : ''}
    `;

    if (!finData || !finData.available) {
      body += `<div class="sa-alert sa-alert-warning">${escapeHtml(state.finFreq)} financial statements are unavailable from Yahoo Finance for '${escapeHtml(
        stored.symbol
      )}'.</div>`;
      root.innerHTML += body;
    } else {
      const latest = finData.latest;
      const dRows = finData.display_table || [];
      const revIdx = dRows.length - 1;
      const latestDisp = dRows[revIdx] || {};

      body += `
        <div class="sa-grid-3 sa-mb-12">
          ${metricCardHtml(`Revenue (${latest['Period Ending']})`, latestDisp.Revenue || 'Data unavailable', {
            delta: latest['Revenue Growth (%)'] !== null && latest['Revenue Growth (%)'] !== undefined
              ? `${latest['Revenue Growth (%)'] >= 0 ? '+' : ''}${Number(latest['Revenue Growth (%)']).toFixed(2)}%`
              : null,
            help: 'Total business revenue before expenses.',
          })}
          ${metricCardHtml('Net Profit / Loss', latestDisp['Net Profit / Loss'] || 'Data unavailable', {
            accent: 2,
            delta: latest['Profit Growth (%)'] !== null && latest['Profit Growth (%)'] !== undefined
              ? `${latest['Profit Growth (%)'] >= 0 ? '+' : ''}${Number(latest['Profit Growth (%)']).toFixed(2)}%`
              : null,
            help: 'Bottom-line profit after all expenses and taxes.',
          })}
          ${metricCardHtml('Profit Margin', latestDisp['Profit Margin (%)'] || 'Data unavailable', {
            accent: 3,
            help: 'Percentage of revenue converted into net profit.',
          })}
        </div>
        <div class="sa-grid-3 sa-mb-12">
          ${metricCardHtml('Total Debt', latestDisp['Total Debt'] || 'Data unavailable')}
          ${metricCardHtml('Total Assets', latestDisp['Total Assets'] || 'Data unavailable', { accent: 2 })}
          ${metricCardHtml('Latest Period End', latest['Period Ending'], { accent: 3 })}
        </div>
        <div class="sa-chart-box sa-mb-12"><div id="fin-bar-chart" style="width:100%; height:360px;"></div></div>
        <h3>Key Financial Observations</h3>
        <ul>${(finData.observations || []).map((o) => `<li>${escapeHtml(o)}</li>`).join('')}</ul>
        <div class="sa-mt-8">
          ${renderTableHtml(
            [
              { key: 'Period Ending', label: 'Period Ending' },
              { key: 'Revenue', label: 'Revenue' },
              { key: 'Net Profit / Loss', label: 'Net Profit / Loss' },
              { key: 'Total Debt', label: 'Total Debt' },
              { key: 'Total Assets', label: 'Total Assets' },
              { key: 'Profit Margin (%)', label: 'Profit Margin (%)' },
              { key: 'Revenue Growth (%)', label: 'Revenue Growth (%)' },
              { key: 'Profit Growth (%)', label: 'Profit Growth (%)' },
            ],
            dRows
          )}
        </div>
      `;
      root.innerHTML += body;

      const rawTbl = finData.table || [];
      const periods = rawTbl.map((r) => r['Period Ending']);
      const traces = [];
      if (rawTbl.some((r) => r.Revenue !== null && r.Revenue !== undefined)) {
        traces.push({ type: 'bar', x: periods, y: rawTbl.map((r) => r.Revenue), name: 'Revenue', marker: { color: COLOR_PRIMARY } });
      }
      if (rawTbl.some((r) => r['Net Profit / Loss'] !== null && r['Net Profit / Loss'] !== undefined)) {
        traces.push({ type: 'bar', x: periods, y: rawTbl.map((r) => r['Net Profit / Loss']), name: 'Net Profit / Loss', marker: { color: COLOR_POSITIVE } });
      }
      if (rawTbl.some((r) => r['Total Debt'] !== null && r['Total Debt'] !== undefined)) {
        traces.push({ type: 'bar', x: periods, y: rawTbl.map((r) => r['Total Debt']), name: 'Total Debt', marker: { color: COLOR_WARNING } });
      }
      plotWhenReady(
        'fin-bar-chart',
        traces,
        stylePlotlyLayout(`${state.finFreq} Revenue, Profit & Debt (${finCurrency || 'Local Currency'})`, 360, {
          barmode: 'group',
          xaxis: { title: 'Fiscal Period', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
          yaxis: { title: `Amount (${finCurrency || 'Currency'})`, gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
        })
      );
    }

    root.querySelectorAll('[data-pill-group="fin-freq"] .sa-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.finFreq = btn.getAttribute('data-pill-val');
        renderMain();
      });
    });
  }

  // --- Section 4: News & Verification ---
  function renderNews(root, stored) {
    const n = stored.news || {};
    const articles = n.articles || [];
    let body = sectionHeaderHtml(
      'News',
      'Headline wording tone paired separately with evidence verification across official and independent sources.'
    );

    if (n.error) {
      body += `<div class="sa-alert sa-alert-warning">News sentiment unavailable: ${escapeHtml(n.error)}</div>`;
      root.innerHTML += body;
      return;
    }
    if (!articles.length) {
      body += `<div class="sa-alert sa-alert-info">No recent news headlines available from Yahoo Finance for '${escapeHtml(stored.symbol)}'.</div>`;
      root.innerHTML += body;
      return;
    }

    const evOptions = [
      'All evidence statuses',
      'With supporting evidence only',
      'Official confirmation found',
      'Supported by multiple independent sources',
      'Reported but not officially confirmed',
      'Conflicting information found',
      'Unable to verify',
    ];

    const c = n.counts || {};
    let sentBanner = `<div class="sa-alert sa-alert-info">Sentiment data could not be computed.</div>`;
    if (n.avg_polarity !== null && n.avg_polarity !== undefined) {
      if (n.avg_polarity > n.positive_threshold) {
        sentBanner = `<div class="sa-alert sa-alert-success">Overall Sentiment: ${escapeHtml(n.summary)}</div>`;
      } else if (n.avg_polarity < n.negative_threshold) {
        sentBanner = `<div class="sa-alert sa-alert-error">Overall Sentiment: ${escapeHtml(n.summary)}</div>`;
      } else {
        sentBanner = `<div class="sa-alert sa-alert-warning">Overall Sentiment: ${escapeHtml(n.summary)}</div>`;
      }
    }

    body += `
      <div class="sa-grid-news-filters">
        <div>
          <label class="sa-label" for="news-tone-filter">Tone</label>
          <select id="news-tone-filter" class="sa-select">
            ${['All news', 'Positive', 'Negative', 'Neutral']
              .map((t) => `<option value="${escapeHtml(t)}"${t === state.newsToneFilter ? ' selected' : ''}>${escapeHtml(t)}</option>`)
              .join('')}
          </select>
        </div>
        <div>
          <label class="sa-label" for="news-ev-filter">Evidence Status</label>
          <select id="news-ev-filter" class="sa-select">
            ${evOptions
              .map((t) => `<option value="${escapeHtml(t)}"${t === state.newsEvFilter ? ' selected' : ''}>${escapeHtml(t)}</option>`)
              .join('')}
          </select>
        </div>
        <div>
          <label class="sa-label" for="news-sort-order">Sort</label>
          <select id="news-sort-order" class="sa-select">
            ${['Newest First', 'Oldest First']
              .map((t) => `<option value="${escapeHtml(t)}"${t === state.newsSortOrder ? ' selected' : ''}>${escapeHtml(t)}</option>`)
              .join('')}
          </select>
        </div>
      </div>

      <div class="sa-grid-5 sa-mb-12">
        ${metricCardHtml('Articles Analyzed', String(c.total || 0))}
        ${metricCardHtml('Positive', `${c.pos_pct || 0}%`, { accent: 2 })}
        ${metricCardHtml('Negative', `${c.neg_pct || 0}%`, { accent: 3 })}
        ${metricCardHtml('Neutral', `${c.neu_pct || 0}%`, { accent: 4 })}
        ${metricCardHtml('Corroborated', `${c.corroborated || 0} / ${c.total || 0}`, { accent: 5 })}
      </div>

      ${sentBanner}
      <div class="sa-chart-box sa-mb-12"><div id="news-tone-chart" style="width:100%; height:280px;"></div></div>
      <div id="news-articles-area"></div>
    `;

    root.innerHTML += body;

    // Sentiment distribution bar chart
    const counts = {};
    for (const a of articles) counts[a.Sentiment] = (counts[a.Sentiment] || 0) + 1;
    const labels = Object.keys(counts);
    const colourMap = { Positive: COLOR_POSITIVE, Negative: COLOR_NEGATIVE, Neutral: COLOR_SECONDARY };
    plotWhenReady(
      'news-tone-chart',
      [
        {
          type: 'bar',
          x: labels,
          y: labels.map((l) => counts[l]),
          marker: { color: labels.map((l) => colourMap[l] || COLOR_SECONDARY) },
          name: 'Count',
        },
      ],
      stylePlotlyLayout('Headline Tone Distribution', 280, {
        xaxis: { title: 'Sentiment', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
        yaxis: { title: 'Count', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
        showlegend: false,
      })
    );

    const drawArticles = () => {
      const area = document.getElementById('news-articles-area');
      if (!area) return;
      let filtered = [...articles];
      if (state.newsToneFilter !== 'All news') {
        filtered = filtered.filter((r) => r.Sentiment === state.newsToneFilter);
      }
      if (state.newsEvFilter === 'With supporting evidence only') {
        filtered = filtered.filter(
          (r) =>
            r.EvidenceStatus === 'Official confirmation found' ||
            r.EvidenceStatus === 'Supported by multiple independent sources'
        );
      } else if (state.newsEvFilter !== 'All evidence statuses') {
        filtered = filtered.filter((r) => r.EvidenceStatus === state.newsEvFilter);
      }
      if (state.newsSortOrder === 'Oldest First') filtered.reverse();

      if (!filtered.length) {
        area.innerHTML = `<h3>Articles (0 showing)</h3><div class="sa-alert sa-alert-info">No articles match the selected filters.</div>`;
        return;
      }

      area.innerHTML =
        `<h3>Articles (${filtered.length} showing)</h3>` +
        filtered
          .map((row) => {
            const sTag = row.Sentiment;
            const sVar = sTag === 'Positive' ? 'positive' : sTag === 'Negative' ? 'negative' : 'neutral';
            const ev = row.EvidenceStatus || 'Unable to verify';
            const evVar =
              ev === 'Official confirmation found'
                ? 'positive'
                : ev === 'Supported by multiple independent sources'
                ? 'info'
                : ev === 'Reported but not officially confirmed'
                ? 'neutral'
                : 'warning';
            const link = safeUrl(row.Link);
            const titleHtml = link
              ? `<a href="${escapeHtml(link)}" target="_blank" rel="noopener noreferrer">${escapeHtml(row.Headline)}</a>`
              : escapeHtml(row.Headline);
            const pol = Number(row.polarity || 0);
            const links = (row.SupportingLinks || [])
              .filter((pair) => Array.isArray(pair) && pair.length >= 2 && safeUrl(pair[1]))
              .map(([lbl, url]) => `<a href="${escapeHtml(safeUrl(url))}" target="_blank" rel="noopener noreferrer">${escapeHtml(lbl)}</a>`)
              .join(' · ');

            return `
              <div class="sa-news-card">
                <div class="sa-headline-title">${titleHtml}</div>
                <div class="sa-news-meta">
                  ${badgeHtml(`${sTag} (${pol >= 0 ? '+' : ''}${pol.toFixed(2)})`, sVar)}
                  ${badgeHtml(ev, evVar)}
                  <span style="font-size:12px; color:#475569;">· ${escapeHtml(row.Publisher || 'Unknown')} · ${escapeHtml(row.Published || 'Date unavailable')}</span>
                </div>
                <div class="sa-caption">${escapeHtml(row.SentimentExplanation || '')} | ${escapeHtml(row.EvidenceExplanation || '')}</div>
                ${links ? `<div style="font-size:13px; margin-top:4px;">Supporting sources: ${links}</div>` : ''}
              </div>`;
          })
          .join('');
    };

    document.getElementById('news-tone-filter')?.addEventListener('change', (e) => {
      state.newsToneFilter = e.target.value;
      drawArticles();
    });
    document.getElementById('news-ev-filter')?.addEventListener('change', (e) => {
      state.newsEvFilter = e.target.value;
      drawArticles();
    });
    document.getElementById('news-sort-order')?.addEventListener('change', (e) => {
      state.newsSortOrder = e.target.value;
      drawArticles();
    });

    drawArticles();
  }

  // --- Section 5: Financial Health & Peer Benchmarking (2 to 5 companies) ---
  function renderCompare(root) {
    const PEER_COLORS = [COLOR_PRIMARY, COLOR_TEAL, '#2563EB', COLOR_PURPLE, COLOR_WARNING];
    const badgeTones = ['info', 'teal', 'info', 'neutral', 'warning'];
    const effectivePeers = getEffectiveComparePeers();

    const slotsHtml = state.compareSlots
      .map((slot, idx) => {
        const label = `Peer ${idx + 1}`;
        const canRemove = state.compareSlots.length > 2;
        const badgeContent = slot
          ? badgeHtml(`${slot.name} (${slot.symbol}) · ${slot.exchange}`, badgeTones[idx % badgeTones.length])
          : idx === 0 && state.selectedCompany
          ? `<div class="sa-caption">Using analyzed company: ${escapeHtml(state.selectedCompany.name)} (${escapeHtml(
              state.selectedCompany.symbol
            )})</div>`
          : '';
        return `
          <div class="sa-card">
            <div class="sa-row sa-mb-8">
              <h4 style="margin:0;">${escapeHtml(label)}</h4>
              ${
                canRemove
                  ? `<button type="button" class="sa-chip-remove" data-remove-slot="${idx}" title="Remove peer">Remove</button>`
                  : ''
              }
            </div>
            <div id="cmp-slot-search-${idx}"></div>
            <div id="cmp-slot-badge-${idx}" class="sa-mt-8">${badgeContent}</div>
          </div>`;
      })
      .join('');

    let body = `
      ${sectionHeaderHtml('Compare Companies', 'Financial Health & Peer Benchmarking — compare 2 to 5 companies on growth, margins, debt, cash flow, and peer-group medians.')}
      <div class="sa-caption sa-mb-8">Tip: For the most meaningful benchmark, choose companies operating in the <strong>same industry</strong> (e.g., AAPL, MSFT, GOOGL or TCS.NS, INFY.NS, WIPRO.NS).</div>
      <div class="sa-grid-peers">${slotsHtml}</div>
      ${
        state.compareSlots.length < 5
          ? `<div class="sa-mt-8"><button type="button" id="cmp-add-peer-btn" class="sa-btn sa-btn-secondary">+ Add Peer (${state.compareSlots.length}/5)</button></div>`
          : `<div class="sa-caption sa-mt-8">Maximum of 5 companies selected.</div>`
      }

      <div class="sa-grid-cmp-ctrl">
        <div>
          <label class="sa-label">Comparison Period</label>
          ${renderPillsHtml('cmp-period', ['1M', '3M', '6M', 'YTD', '1Y', '3Y', '5Y', '10Y'], state.comparePeriod)}
        </div>
        <div>
          <label class="sa-label" for="cmp-hypo-amount" title="Illustrates how an equal starting amount in each stock's local currency would have changed historically.">Hypothetical Starting Amount</label>
          <input type="number" id="cmp-hypo-amount" class="sa-input" min="0" max="10000000" step="1000" value="${escapeHtml(state.compareHypoAmount)}" />
        </div>
      </div>
    `;

    if (effectivePeers.length < 2) {
      body += `<div class="sa-alert sa-alert-info">Select at least 2 companies above (up to 5) to generate a Financial Health &amp; Peer Benchmarking report.</div>`;
    } else if (state.compareError) {
      body += `<div class="sa-alert sa-alert-warning">${escapeHtml(state.compareError)}</div>`;
    } else if (state.compareLoading) {
      body += spinnerHtml(`Benchmarking ${effectivePeers.map((p) => p.symbol).join(', ')}...`);
    } else if (state.compareData) {
      const d = state.compareData;
      const syms = d.symbols || [];
      const cmp = d.comparison || {};
      const bm = d.benchmark || {};
      const symCols = syms.map((s) => ({ key: s, label: s }));

      // Disclosures (currency, industry, fiscal period, missing data)
      const disclosures = bm.disclosures || [];
      if (disclosures.length) {
        body += `<div class="sa-alert sa-alert-warning sa-mb-12"><strong>Data Quality &amp; Comparability Notes</strong><ul style="margin:6px 0 0 0;">${disclosures
          .map((x) => `<li>${escapeHtml(x)}</li>`)
          .join('')}</ul></div>`;
      } else if (bm.same_industry) {
        body += `<div class="sa-alert sa-alert-success sa-mb-12">All selected companies share the same industry classification and reporting basis for direct comparison.</div>`;
      }

      // 1. Peer Benchmarking KPI Table with Peer-Group Median
      body += `<h3>Peer Benchmarking KPIs vs. Median</h3>`;
      body += `<div class="sa-caption">Uses each company's latest annual income statement, balance sheet, and cash flow statement. Missing fields remain "Unavailable" and are never replaced with 0.</div>`;
      body += renderTableHtml(
        [{ key: 'KPI', label: 'KPI' }, ...symCols, { key: 'Peer Median', label: 'Peer Median' }],
        bm.kpi_table || []
      );

      // 2. Performance Gaps vs Peer Median Chart & Table
      body += `<h3 class="sa-mt-12">Performance Gaps vs. Peer-Group Median</h3>`;
      body += `<div class="sa-caption">Measured in percentage points (pp) = Company KPI − Peer Median. Note: For Debt-to-Assets, negative values indicate lower debt reliance than the middle peer.</div>`;
      body += `<div class="sa-chart-box sa-mb-12"><div id="cmp-gap-chart" style="width:100%; height:360px;"></div></div>`;
      body += renderTableHtml(
        [{ key: 'KPI', label: 'KPI' }, ...symCols, { key: 'Higher Better', label: 'Interpretation' }],
        bm.gap_table || []
      );

      // 3. Strengths, Watchouts & Unusual Trends
      body += `<div class="sa-grid-3 sa-mt-12">
        <div>
          <h4>Financial Strengths</h4>
          ${
            (bm.strengths || []).length
              ? bm.strengths.map((s) => `<div class="sa-obs-item sa-obs-pos">${escapeHtml(s)}</div>`).join('')
              : `<div class="sa-alert sa-alert-info">No standout leader gaps (≥1.5 pp) identified yet.</div>`
          }
        </div>
        <div>
          <h4>Watchouts &amp; Weaknesses</h4>
          ${
            (bm.weaknesses || []).length
              ? bm.weaknesses.map((w) => `<div class="sa-obs-item sa-obs-warn">${escapeHtml(w)}</div>`).join('')
              : `<div class="sa-alert sa-alert-info">No significant laggard gaps (≥1.5 pp) identified.</div>`
          }
        </div>
        <div>
          <h4>Unusual Trends</h4>
          ${
            (bm.trends || []).length
              ? bm.trends.map((t) => `<div class="sa-obs-item">${escapeHtml(t)}</div>`).join('')
              : `<div class="sa-alert sa-alert-info">No abrupt YoY margin or debt swings detected.</div>`
          }
        </div>
      </div>`;

      // 4. Beginner-Friendly Insights
      body += `<div class="sa-card sa-mt-12">
        <h3 style="margin-top:0;">What These Numbers Mean (Beginner Guide)</h3>
        <ul>${(bm.insights || []).map((ins) => `<li>${escapeHtml(ins)}</li>`).join('')}</ul>
        <details class="sa-details">
          <summary>Plain-English KPI Definitions</summary>
          <div class="sa-details-body">
            <ul>${Object.entries(bm.kpi_definitions || {})
              .map(([k, v]) => `<li><strong>${escapeHtml(k)}:</strong> ${escapeHtml(v)}</li>`)
              .join('')}</ul>
          </div>
        </details>
      </div>`;

      // 5. Normalized Historical Performance (Base = 100)
      body += `<h3 class="sa-mt-12">Normalized Historical Performance (Start = 100)</h3>`;
      if (!cmp.available) {
        body += `<div class="sa-alert sa-alert-warning">${escapeHtml(cmp.reason || 'Historical comparison unavailable.')}</div>`;
      } else {
        body += `<div class="sa-caption">${cmp.overlapping_days} overlapping trading days (${escapeHtml(cmp.start_date)} to ${escapeHtml(
          cmp.end_date
        )}) · ${escapeHtml(cmp.return_basis || 'Total Return (dividend- and split-adjusted)')}${
          cmp.dropped_unmatched_days ? ` · ${cmp.dropped_unmatched_days} unmatched holiday/calendar day(s) excluded` : ''
        }.</div>
        <div class="sa-chart-box sa-mb-12"><div id="cmp-norm-chart" style="width:100%; height:380px;"></div></div>
        <div class="sa-grid-${Math.min(Math.max(syms.length, 2), 5)} sa-mb-8">
          ${syms
            .map((sym, i) => {
              const ret = cmp.returns?.[sym];
              const dd = cmp.risks?.[sym]?.max_drawdown_pct;
              return metricCardHtml(
                `${sym} (${d.period})`,
                ret !== null && ret !== undefined ? `${ret >= 0 ? '+' : ''}${Number(ret).toFixed(2)}%` : 'N/A',
                {
                  accent: (i % 5) + 1,
                  delta: dd !== null && dd !== undefined ? `Max DD ${Number(dd).toFixed(2)}%` : null,
                  deltaTone: 'neu',
                }
              );
            })
            .join('')}
        </div>`;

        if (cmp.hypothetical?.end_values) {
          const items = (d.peers || [])
            .map((p) => {
              const endV = cmp.hypothetical.end_values[p.symbol];
              const ret = cmp.returns?.[p.symbol];
              return `<strong>${escapeHtml(p.symbol)}:</strong> ${escapeHtml(p.currency || '')} ${formatNumber(endV, 2)} (${
                ret >= 0 ? '+' : ''
              }${Number(ret).toFixed(2)}%)`;
            })
            .join(' · ');
          body += `<div class="sa-alert sa-alert-info"><strong>Historical Illustration:</strong> Starting with ${formatNumber(
            cmp.hypothetical.start,
            2
          )} units in each stock's local currency on ${escapeHtml(cmp.start_date)} → ${items} by ${escapeHtml(cmp.end_date)}.</div>`;
        }
      }

      // 6. Company Profile, Financial Statements & News Sentiment Tables
      body += `<h3 class="sa-mt-12">Company Profile</h3>`;
      body += renderTableHtml([{ key: 'Attribute', label: 'Attribute' }, ...symCols], d.profile_table || []);

      body += `<h3 class="sa-mt-12">Latest Annual Financial Statements (Local Currency)</h3>`;
      body += renderTableHtml([{ key: 'Metric', label: 'Metric' }, ...symCols], d.financial_table || []);

      body += `<h3 class="sa-mt-12">News Sentiment Comparison</h3>`;
      body += renderTableHtml([{ key: 'News Metric', label: 'News Metric' }, ...symCols], d.news_table || []);

      if ((d.takeaways || []).length) {
        body += `<h3 class="sa-mt-12">Price &amp; Risk Takeaways</h3><ul>${d.takeaways
          .map((t) => `<li>${escapeHtml(t)}</li>`)
          .join('')}</ul>`;
      }
    }

    root.innerHTML = body;

    // Bind dynamic search slots
    state.compareSlots.forEach((slot, idx) => {
      mountSearchBox(`cmp-slot-search-${idx}`, {
        id: `compare_slot_${idx}`,
        placeholder: 'Company or ticker',
        initialCompany: slot,
        onSelect: (c) => {
          state.compareSlots[idx] = c;
          persistPrefs();
          maybeLoadCompare();
        },
        onDeselect: () => {
          state.compareSlots[idx] = null;
          state.compareData = null;
          state.compareError = null;
          persistPrefs();
          const b = document.getElementById(`cmp-slot-badge-${idx}`);
          if (b) {
            b.innerHTML =
              idx === 0 && state.selectedCompany
                ? `<div class="sa-caption">Using analyzed company: ${escapeHtml(state.selectedCompany.name)} (${escapeHtml(
                    state.selectedCompany.symbol
                  )})</div>`
                : '';
          }
        },
      });
    });

    document.getElementById('cmp-add-peer-btn')?.addEventListener('click', () => {
      if (state.compareSlots.length < 5) {
        state.compareSlots.push(null);
        persistPrefs();
        renderMain();
      }
    });

    root.querySelectorAll('[data-remove-slot]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const idx = Number(btn.getAttribute('data-remove-slot'));
        if (state.compareSlots.length > 2) {
          delete searchInstances[`compare_slot_${idx}`];
          // Shift cached search instance keys cleanly
          const nextSlots = state.compareSlots.filter((_, i) => i !== idx);
          Object.keys(searchInstances)
            .filter((k) => k.startsWith('compare_slot_'))
            .forEach((k) => delete searchInstances[k]);
          state.compareSlots = nextSlots;
          persistPrefs();
          maybeLoadCompare();
        }
      });
    });

    root.querySelectorAll('[data-pill-group="cmp-period"] .sa-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.comparePeriod = btn.getAttribute('data-pill-val');
        maybeLoadCompare();
      });
    });

    let hypoTimer = null;
    document.getElementById('cmp-hypo-amount')?.addEventListener('change', (e) => {
      state.compareHypoAmount = Math.max(0, Math.min(10000000, Number(e.target.value) || 0));
      clearTimeout(hypoTimer);
      hypoTimer = setTimeout(() => maybeLoadCompare(), 200);
    });

    // Plot Gap vs Peer Median chart
    if (state.compareData?.benchmark?.gap_chart?.labels?.length) {
      const d = state.compareData;
      const gc = d.benchmark.gap_chart;
      const gapTraces = (d.symbols || []).map((sym, i) => ({
        type: 'bar',
        x: gc.labels,
        y: gc.series[sym] || [],
        name: sym,
        marker: { color: PEER_COLORS[i % PEER_COLORS.length] },
      }));
      plotWhenReady(
        'cmp-gap-chart',
        gapTraces,
        stylePlotlyLayout('Gap vs. Peer-Group Median (percentage points)', 360, {
          barmode: 'group',
          yaxis: { title: 'Gap (pp)', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: true, zerolinecolor: '#94A3B8' },
          xaxis: { gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
        })
      );
    }

    // Plot multi-company normalized performance chart
    if (state.compareData?.comparison?.available) {
      const d = state.compareData;
      const cmp = d.comparison;
      const nameMap = Object.fromEntries((d.peers || []).map((p) => [p.symbol, p.name]));
      const traces = (cmp.symbols || []).map((sym, i) => ({
        type: 'scatter',
        mode: 'lines',
        x: cmp.dates,
        y: cmp.series[sym] || [],
        name: `${nameMap[sym] || sym} (${sym})`,
        line: { color: PEER_COLORS[i % PEER_COLORS.length], width: 2.2 },
      }));
      plotWhenReady(
        'cmp-norm-chart',
        traces,
        stylePlotlyLayout(`Relative Performance (${d.period})`, 380, {
          yaxis: { title: 'Indexed Value (Start = 100)', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
          xaxis: { title: 'Date', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
        })
      );
    }
  }

  // --- Section 6: Backtesting ---
  function renderBacktesting(root, stored) {
    const bt = stored.backtest || {};
    const curr = stored.currency;

    let body = `
      ${sectionHeaderHtml('Backtesting', 'SMA 20/50 crossover simulation (100% invested when SMA 20 > SMA 50, zero fees, daily close execution).')}
      <div class="sa-grid-bt-ctrl">
        <div>
          <label class="sa-label" for="bt-capital-input">Starting Capital</label>
          <input type="number" id="bt-capital-input" class="sa-input" min="1000" max="10000000" step="1000" value="${escapeHtml(
            Number(state.btCapital).toFixed(2)
          )}" />
        </div>
        <div>
          <label class="sa-label" for="bt-start-date">Backtest Start Date</label>
          <input type="date" id="bt-start-date" class="sa-input" value="${escapeHtml(state.btStartDate)}" />
        </div>
        <div>
          <label class="sa-label" for="bt-end-date">Backtest End Date</label>
          <input type="date" id="bt-end-date" class="sa-input" value="${escapeHtml(state.btEndDate)}" />
        </div>
      </div>
    `;

    if (state.btErrorMsg) {
      body += `<div class="sa-alert sa-alert-error">Invalid backtest date range: ${escapeHtml(state.btErrorMsg)}</div>`;
    } else if (state.btLoading) {
      body += spinnerHtml(`Updating backtest window for ${stored.symbol}...`);
    } else if (bt.error) {
      body += `<div class="sa-alert sa-alert-warning">Backtest cannot be completed: ${escapeHtml(bt.error)}</div>`;
    } else if (bt.metrics) {
      const m = bt.metrics;
      body += `
        <div class="sa-grid-5 sa-mb-12">
          ${metricCardHtml('Starting Capital', formatMoney(m.initial_capital, curr))}
          ${metricCardHtml('Final Portfolio Value', formatMoney(m.final_value, curr), {
            accent: 2,
            delta: `${m.strategy_return_pct >= 0 ? '+' : ''}${Number(m.strategy_return_pct).toFixed(2)}%`,
          })}
          ${metricCardHtml('Strategy Return', `${m.strategy_return_pct >= 0 ? '+' : ''}${Number(m.strategy_return_pct).toFixed(2)}%`, { accent: 3 })}
          ${metricCardHtml('Buy-and-Hold Return', `${m.buy_hold_return_pct >= 0 ? '+' : ''}${Number(m.buy_hold_return_pct).toFixed(2)}%`, { accent: 4 })}
          ${metricCardHtml('Simulated Trades', String(m.total_trades), { accent: 5 })}
        </div>
        <div class="sa-chart-box sa-mb-12"><div id="bt-chart" style="width:100%; height:420px;"></div></div>
        <h3>Trade Log</h3>
        ${
          (bt.trades || []).length
            ? renderTableHtml(
                [
                  { key: 'Date', label: 'Date' },
                  { key: 'Action', label: 'Action' },
                  { key: 'Price', label: 'Price' },
                  { key: 'Shares', label: 'Shares' },
                  { key: 'Value', label: 'Value' },
                ],
                bt.trades
              )
            : `<div class="sa-alert sa-alert-info">No buy/sell crossover signals occurred during the selected period.</div>`
        }
      `;
    }

    root.innerHTML += body;

    let capTimer = null;
    document.getElementById('bt-capital-input')?.addEventListener('change', (e) => {
      state.btCapital = Math.max(1000, Math.min(10000000, Number(e.target.value) || DEFAULT_INITIAL_CAPITAL));
      clearTimeout(capTimer);
      capTimer = setTimeout(updateBacktest, 150);
    });
    document.getElementById('bt-start-date')?.addEventListener('change', (e) => {
      state.btStartDate = e.target.value;
      updateBacktest();
    });
    document.getElementById('bt-end-date')?.addEventListener('change', (e) => {
      state.btEndDate = e.target.value;
      updateBacktest();
    });

    if (!state.btErrorMsg && !state.btLoading && !bt.error && bt.portfolio) {
      const traces = [
        {
          type: 'scatter',
          mode: 'lines',
          x: bt.portfolio.dates,
          y: bt.portfolio.values,
          name: 'Portfolio Value',
          line: { color: '#2962FF', width: 2 },
          yaxis: 'y',
        },
      ];
      const hasPrice = bt.price && bt.price.dates && bt.price.dates.length;
      if (hasPrice) {
        traces.push({
          type: 'scatter',
          mode: 'lines',
          x: bt.price.dates,
          y: bt.price.close,
          name: 'Stock Price',
          line: { color: '#90A4AE', width: 1.5, dash: 'dot' },
          yaxis: 'y2',
        });
      }
      const markerY = hasPrice ? 'y2' : 'y';
      const buys = (bt.trades || []).filter((t) => t.Action === 'BUY');
      const sells = (bt.trades || []).filter((t) => t.Action === 'SELL');
      if (buys.length) {
        traces.push({
          type: 'scatter',
          mode: 'markers',
          x: buys.map((t) => t.Date),
          y: buys.map((t) => t.Price),
          name: 'Buy Signal',
          marker: { symbol: 'triangle-up', size: 11, color: '#00C853' },
          yaxis: markerY,
        });
      }
      if (sells.length) {
        traces.push({
          type: 'scatter',
          mode: 'markers',
          x: sells.map((t) => t.Date),
          y: sells.map((t) => t.Price),
          name: 'Sell Signal',
          marker: { symbol: 'triangle-down', size: 11, color: '#D50000' },
          yaxis: markerY,
        });
      }

      const layout = stylePlotlyLayout('Portfolio Value vs. Stock Price & Signals', 420, {
        xaxis: { title: 'Date', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
        yaxis: { title: 'Portfolio Value', gridcolor: '#EEF2FF', linecolor: '#C7D2FE', zeroline: false },
      });
      if (hasPrice) {
        layout.yaxis2 = {
          title: 'Stock Price',
          overlaying: 'y',
          side: 'right',
          showgrid: false,
        };
        layout.margin.r = 56;
      }
      plotWhenReady('bt-chart', traces, layout);
    }
  }

  // --- Main Render Router ---
  function renderMain() {
    const root = document.getElementById('main-content');
    if (!root) return;

    if (state.activeSection === 'Compare Companies') {
      renderCompare(root);
      return;
    }

    if (state.analysisLoading) {
      root.innerHTML = spinnerHtml(
        `Loading market, financial, and news data for ${state.selectedCompany?.symbol || ''}...`
      );
      return;
    }

    if (state.analysisError) {
      root.innerHTML = `<div class="sa-alert sa-alert-error">${escapeHtml(state.analysisError)}</div>`;
      return;
    }

    const stored = state.analysisData;
    if (!stored) {
      if (state.activeSection === 'Company Overview') {
        renderLanding(root);
      } else {
        root.innerHTML = `
          ${sectionHeaderHtml(
            state.activeSection,
            `Search a company in the sidebar and click Run Analysis to load ${state.activeSection}.`
          )}
          <div class="sa-alert sa-alert-info">
            No company has been analyzed yet. Use the sidebar search to select a stock and click <strong>Run Analysis</strong> to view ${escapeHtml(
              state.activeSection
            )}.
          </div>
          <button id="back-to-market-btn" class="sa-btn sa-btn-secondary sa-mt-8" type="button">Back to Market Overview</button>
        `;
        document.getElementById('back-to-market-btn')?.addEventListener('click', () => {
          state.activeSection = 'Company Overview';
          persistPrefs();
          renderSidebarState();
          renderMain();
        });
      }
      return;
    }

    const currentSym = state.selectedCompany ? state.selectedCompany.symbol : null;
    const inputsChanged = currentSym !== stored.symbol;

    if (inputsChanged) {
      const msg = !currentSym
        ? `Displayed header belongs to previous analysis (<strong>${escapeHtml(stored.company_name)} (<code>${escapeHtml(
            stored.symbol
          )}</code>)</strong>). Select a company and click <strong>Run Analysis</strong> to continue.`
        : `Selected company changed to <strong>${escapeHtml(state.selectedCompany.name)} (<code>${escapeHtml(
            currentSym
          )}</code>)</strong>. Previous analysis was for <strong>${escapeHtml(stored.company_name)} (<code>${escapeHtml(
            stored.symbol
          )}</code>)</strong>. Click <strong>Run Analysis</strong> to load fresh results.`;
      root.innerHTML = `${renderCompanyHeaderHtml(stored)}<div class="sa-alert sa-alert-warning">${msg}</div>`;
      return;
    }

    root.innerHTML = `
      <div class="sa-grid-hdr-btn">
        ${renderCompanyHeaderHtml(stored)}
        <div>
          <button id="refresh-company-btn" class="sa-btn sa-btn-secondary sa-btn-block" type="button" title="Fetch latest quotes, financial statements, and news headlines.">Refresh</button>
        </div>
      </div>
      ${!stored.currency ? `<div class="sa-caption">Trading currency unavailable from provider for this listing.</div>` : ''}
      <div id="section-body"></div>
    `;

    document.getElementById('refresh-company-btn')?.addEventListener('click', () => runCompanyAnalysis(true));

    const bodyEl = document.getElementById('section-body');
    if (state.activeSection === 'Company Overview') {
      bodyEl.innerHTML = renderCompanyOverview(stored);
    } else if (state.activeSection === 'Market Analysis') {
      renderMarketAnalysis(bodyEl, stored);
    } else if (state.activeSection === 'Financial Health') {
      renderFinancialHealth(bodyEl, stored);
    } else if (state.activeSection === 'News') {
      renderNews(bodyEl, stored);
    } else if (state.activeSection === 'Backtesting') {
      renderBacktesting(bodyEl, stored);
    }
  }

  // --- Bootstrap ---
  function init() {
    restorePrefs();
    initGlossary();

    mountSearchBox('main-search-mount', {
      id: 'main_search',
      placeholder: 'Company or ticker',
      initialCompany: state.selectedCompany,
      onSelect: (company) => {
        state.selectedCompany = company;
        state.analysisError = null;
        persistPrefs();
        renderSidebarState();
        if (state.analysisData) renderMain();
      },
    });

    document.getElementById('run-analysis-btn')?.addEventListener('click', () => {
      closeMobileSidebar();
      runCompanyAnalysis(false);
    });
    document.getElementById('mobile-menu-btn')?.addEventListener('click', openMobileSidebar);
    document.getElementById('sidebar-backdrop')?.addEventListener('click', closeMobileSidebar);

    document.addEventListener('click', (e) => {
      if (!e.target.closest('.sa-search-wrap')) {
        Object.values(searchInstances).forEach((inst) => {
          if (inst.open) inst.open = false;
        });
        document.querySelectorAll('.sa-search-menu').forEach((m) => m.classList.add('hidden'));
      }
      if (!e.target.closest('.sa-popover-wrap') && state.customPopoverOpen) {
        state.customPopoverOpen = false;
        document.getElementById('custom-dates-panel')?.classList.add('hidden');
      }
    });

    renderSidebarState();
    loadLanding(false);
    if (state.activeSection === 'Compare Companies' && getEffectiveComparePeers().length >= 2) {
      maybeLoadCompare();
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
