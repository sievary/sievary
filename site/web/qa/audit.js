const controls = document.createElement('aside');
const requestedTheme = new URLSearchParams(location.search).get('qa-theme');

function applyTheme(rules, theme) {
  for (const rule of rules) {
    if (rule instanceof CSSMediaRule) {
      const media = rule.conditionText.match(/^\(prefers-color-scheme: (light|dark)\)$/);
      if (media) rule.media.mediaText = media[1] === theme ? 'all' : 'not all';
    }
    if (rule.cssRules) applyTheme(rule.cssRules, theme);
  }
}

if (requestedTheme === 'light' || requestedTheme === 'dark') {
  document.documentElement.style.colorScheme = requestedTheme;
  for (const sheet of document.styleSheets) applyTheme(sheet.cssRules, requestedTheme);
}

controls.id = 'sievary-qa';
controls.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:99999;padding:12px;background:Canvas;color:CanvasText;border:2px solid;max-width:28rem';
const action = document.createElement('button');
action.type = 'button';
action.textContent = 'Run accessibility audit';
const auditStatus = document.createElement('p');
auditStatus.setAttribute('role', 'status');
controls.append(action, auditStatus);
document.body.append(controls);

action.addEventListener('click', async () => {
  action.disabled = true;
  auditStatus.textContent = 'Checking this page';
  try {
    await document.fonts.ready;
    const result = await axe.run({ exclude: [['#sievary-qa']] }, {
      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    });
    const rules = findings => findings.map(({id, impact, nodes}) => ({
      id, impact, nodes: nodes.map(({target, failureSummary}) => ({target, failureSummary})),
    }));
    const report = {
      path: location.pathname,
      theme: requestedTheme ?? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'),
      background: getComputedStyle(document.body).backgroundColor,
      viewport: [innerWidth, innerHeight],
      axe: result.testEngine.version,
      violations: rules(result.violations),
      incomplete: rules(result.incomplete),
      passCount: result.passes.length,
    };
    const response = await fetch('/__sievary_qa__/results', { method: 'POST', body: JSON.stringify(report) });
    if (!response.ok) throw new Error('The local server did not save the audit');
    auditStatus.textContent = `Audit saved. ${report.violations.length} rule violations, ${report.incomplete.length} requiring review.`;
  } catch (error) {
    auditStatus.textContent = `Audit failed. ${error.message}`;
  } finally {
    action.disabled = false;
  }
});
