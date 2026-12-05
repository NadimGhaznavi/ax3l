(() => {
  const snapshotUrl = new URL('https://ax3llive.osoyalce.com/dashboard.json');
  const status = document.querySelector('#live-status');
  const refresh = document.querySelector('#live-refresh');
  const statisticIds = {
    all_time_high_score: 'live-all-time-score', high_score: 'live-current-score',
    experiment_cycles: 'live-experiments', simulations_submitted: 'live-simulations',
    games_played: 'live-games', moves_made: 'live-moves',
  };
  let publishedAt;
  let plotsUrl;
  let plotlyUrl;
  let loading = false;
  let animationGeneration = 0;

  function assetUrl(value) {
    if (typeof value !== 'string') throw new Error('Invalid asset URL');
    const url = new URL(value, snapshotUrl);
    if (url.origin !== snapshotUrl.origin) throw new Error('Invalid asset origin');
    return url.href;
  }

  function readSnapshot(data) {
    if (data.schema_version !== 1 || typeof data.exported_at !== 'string'
        || Number.isNaN(new Date(data.exported_at).getTime()) || !Array.isArray(data.records)) {
      throw new Error('Invalid dashboard snapshot');
    }
    for (const field of Object.keys(statisticIds)) {
      if (data.stats[field] !== null
          && (!Number.isSafeInteger(data.stats[field]) || data.stats[field] < 0)) {
        throw new Error('Invalid dashboard statistic');
      }
    }
    for (const record of [...data.records, ...(data.best_game ? [data.best_game] : [])]) {
      if (!Number.isSafeInteger(record.simulation_number) || record.simulation_number < 1
          || !Number.isSafeInteger(record.high_score) || record.high_score < 0
          || typeof record.completed_at !== 'string'
          || Number.isNaN(new Date(record.completed_at).getTime())) {
        throw new Error('Invalid record');
      }
      for (const field of ['gif_url', 'config_url', 'simulation_url']) assetUrl(record[field]);
    }
    assetUrl(data.plots_url);
    assetUrl(data.plotly_url);
    return data;
  }

  async function loadPlotly(url) {
    if (plotlyUrl === url) return;
    await new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.charset = 'utf-8';
      script.src = url;
      script.onload = resolve;
      script.onerror = () => { script.remove(); reject(new Error('Unable to load charts')); };
      document.head.append(script);
    });
    plotlyUrl = url;
  }

  function recordRows(records) {
    const fragment = document.createDocumentFragment();
    for (const record of records) {
      const row = document.createElement('tr');
      const timestamp = new Date(record.completed_at).toISOString();
      for (const value of [timestamp.slice(0, 10), timestamp.slice(11, 19)]) {
        const cell = document.createElement('td');
        cell.textContent = value;
        row.append(cell);
      }
      for (const [label, field] of [['View configuration', 'config_url'],
                                    [`#${record.simulation_number} · Watch game`, 'simulation_url']]) {
        const cell = document.createElement('td');
        const link = document.createElement('a');
        link.href = assetUrl(record[field]);
        link.textContent = label;
        cell.append(link);
        row.append(cell);
      }
      const score = document.createElement('td');
      score.textContent = record.high_score.toLocaleString();
      row.append(score);
      fragment.append(row);
    }
    if (!records.length) {
      const row = document.createElement('tr');
      const cell = document.createElement('td');
      cell.colSpan = 5;
      cell.textContent = 'No all-time records have been recorded yet.';
      row.append(cell);
      fragment.append(row);
    }
    return fragment;
  }

  async function animateDistribution(element, frames, generation) {
    try {
      while (generation === animationGeneration) {
        await new Promise(resolve => setTimeout(resolve, 5000));
        if (generation !== animationGeneration) return;
        await Plotly.animate(element, frames.map(frame => frame.name), {
          mode: 'immediate', frame: {duration: 2000, redraw: true}, transition: {duration: 0},
        });
      }
    } catch (_) {
      // A user pausing the animation or a newer snapshot ends this playback.
    }
  }

  async function renderPlots(plots) {
    const config = {
      responsive: true, displaylogo: false, scrollZoom: false,
      modeBarButtons: [['toImage'], ['zoom2d', 'pan2d'],
                       ['zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']],
    };
    const highscores = document.querySelector('#live-highscores');
    highscores.hidden = !plots.highscores;
    document.querySelector('#live-highscores-empty').hidden = !!plots.highscores;
    if (plots.highscores) {
      await Plotly.react(highscores, plots.highscores.data, plots.highscores.layout, config);
    }
    const distribution = document.querySelector('#live-distribution');
    const generation = ++animationGeneration;
    await Plotly.newPlot(distribution, plots.distribution.data, plots.distribution.layout, config);
    await Plotly.addFrames(distribution, plots.distribution.frames);
    distribution.on('plotly_buttonclicked', () => { animationGeneration += 1; });
    void animateDistribution(distribution, plots.distribution.frames, generation);
  }

  async function loadSnapshot() {
    if (loading) return;
    loading = true;
    refresh.disabled = true;
    try {
      const response = await fetch(snapshotUrl, {
        credentials: 'omit', cache: 'no-store', signal: AbortSignal.timeout(15000),
      });
      if (!response.ok) throw new Error('Snapshot unavailable');
      const snapshot = readSnapshot(await response.json());
      if (snapshot.exported_at === publishedAt) return;
      const nextPlotsUrl = assetUrl(snapshot.plots_url);
      let plots;
      if (nextPlotsUrl !== plotsUrl) {
        const response = await fetch(nextPlotsUrl, {credentials: 'omit', signal: AbortSignal.timeout(15000)});
        if (!response.ok) throw new Error('Plots unavailable');
        plots = await response.json();
        await loadPlotly(assetUrl(snapshot.plotly_url));
      }
      let image;
      if (snapshot.best_game
          && document.querySelector('#live-game').src !== assetUrl(snapshot.best_game.gif_url)) {
        image = new Image();
        image.src = assetUrl(snapshot.best_game.gif_url);
        const timeout = setTimeout(() => image.removeAttribute('src'), 15000);
        try { await image.decode(); } finally { clearTimeout(timeout); }
        image.id = 'live-game';
        image.alt = `All-time high-score game from simulation ${snapshot.best_game.simulation_number}, score ${snapshot.best_game.high_score}`;
      }
      const rows = recordRows(snapshot.records);
      if (plots) await renderPlots(plots);
      for (const [field, id] of Object.entries(statisticIds)) {
        document.getElementById(id).textContent = snapshot.stats[field]?.toLocaleString() ?? '—';
      }
      const gameLink = document.querySelector('#live-game-link');
      gameLink.hidden = !snapshot.best_game;
      if (snapshot.best_game) {
        if (image) document.querySelector('#live-game').replaceWith(image);
        gameLink.href = assetUrl(snapshot.best_game.simulation_url);
        document.querySelector('#live-game-caption').textContent =
          `All-time best: ${snapshot.best_game.high_score} · Simulation #${snapshot.best_game.simulation_number}`;
      } else {
        document.querySelector('#live-game-caption').textContent = 'No all-time high-score game has been published yet.';
      }
      document.querySelector('#live-records').replaceChildren(rows);
      const published = document.querySelector('#live-published');
      published.dateTime = snapshot.exported_at;
      published.textContent = `${new Date(snapshot.exported_at).toISOString().replace('T', ' ').slice(0, 19)} UTC`;
      plotsUrl = nextPlotsUrl;
      publishedAt = snapshot.exported_at;
      status.textContent = '';
    } catch (_) {
      if (!publishedAt) status.textContent = 'No published dashboard is currently available.';
    } finally {
      loading = false;
      refresh.disabled = false;
    }
  }

  refresh.addEventListener('click', loadSnapshot);
  setInterval(() => { if (!document.hidden) void loadSnapshot(); }, 30000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) void loadSnapshot(); });
  void loadSnapshot();
})();
