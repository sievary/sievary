const controls = document.querySelector('#ledger-filters');
const rows = [...document.querySelectorAll('[data-candidate]')];
const count = document.querySelector('#match-count');
const noMatches = document.querySelector('#no-matches');

function updateMatches() {
  const query = controls.elements.query.value.trim().toLowerCase();
  const state = controls.elements.state.value;
  let visible = 0;
  for (const row of rows) {
    const matches = row.dataset.candidate.toLowerCase().includes(query);
    row.hidden = !matches || (state !== '' && row.dataset.state !== state);
    if (!row.hidden) visible += 1;
  }
  count.textContent = `${visible} of ${rows.length} shown`;
  noMatches.hidden = visible !== 0;
}

controls.addEventListener('submit', event => event.preventDefault());
controls.addEventListener('input', updateMatches);
controls.hidden = false;
updateMatches();
