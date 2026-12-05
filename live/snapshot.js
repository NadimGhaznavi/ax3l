(() => {
  const snapshotUrl = new URL('https://ax3llive.osoyalce.com/golden.json');
  const status = document.querySelector('#live-status');
  const refresh = document.querySelector('#live-refresh');
  const result = document.querySelector('#live-result');

  function readSnapshot(data) {
    const gif = new URL(data.gif_url, snapshotUrl);
    const published = new Date(data.exported_at);
    if (data.schema_version !== 1
        || !Number.isSafeInteger(data.simulation_number) || data.simulation_number < 1
        || !Number.isSafeInteger(data.high_score) || data.high_score < 0
        || typeof data.gif_url !== 'string' || gif.origin !== snapshotUrl.origin
        || typeof data.exported_at !== 'string' || Number.isNaN(published.getTime())) {
      throw new Error('Invalid golden-game snapshot');
    }
    return {simulation: data.simulation_number, score: data.high_score, published, gif};
  }

  async function loadSnapshot() {
    refresh.disabled = true;
    status.textContent = 'Loading the latest published game…';
    try {
      const response = await fetch(snapshotUrl, {
        credentials: 'omit', cache: 'no-store', signal: AbortSignal.timeout(15000),
      });
      if (response.status === 404) {
        status.textContent = result.hidden
          ? 'No golden game has been published yet.'
          : 'The latest snapshot is unavailable. Showing the previously loaded snapshot.';
        return;
      }
      if (!response.ok) throw new Error(`Snapshot HTTP ${response.status}`);
      const snapshot = readSnapshot(await response.json());
      const image = new Image();
      image.src = snapshot.gif.href;
      const timeout = setTimeout(() => image.removeAttribute('src'), 15000);
      try {
        await image.decode();
      } finally {
        clearTimeout(timeout);
      }
      image.id = 'live-game';
      image.alt = `High-score game from simulation ${snapshot.simulation}, score ${snapshot.score}`;
      image.style.cssText = 'max-width: 100%; height: auto;';
      document.querySelector('#live-game').replaceWith(image);
      document.querySelector('#live-simulation').textContent = `#${snapshot.simulation}`;
      document.querySelector('#live-score').textContent = snapshot.score.toLocaleString();
      const published = document.querySelector('#live-published');
      published.dateTime = snapshot.published.toISOString();
      published.textContent = snapshot.published.toLocaleString();
      result.hidden = false;
      status.textContent = '';
    } catch (error) {
      console.error('Unable to load the golden-game snapshot', error);
      status.textContent = result.hidden
        ? 'The published game is currently unavailable. Please try again later.'
        : 'Unable to refresh. Showing the previously loaded snapshot.';
    } finally {
      refresh.disabled = false;
    }
  }

  refresh.addEventListener('click', loadSnapshot);
  loadSnapshot();
})();
