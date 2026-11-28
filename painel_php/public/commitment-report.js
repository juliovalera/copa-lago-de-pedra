(() => {
  'use strict';
  document.querySelector('[data-report-copy]')?.addEventListener('click', async () => {
    const field = document.getElementById('report-message'), status = document.getElementById('report-copy-status');
    try { await navigator.clipboard.writeText(field.value); status.textContent = 'Mensagem copiada. Cole no WhatsApp e confira antes de enviar.'; }
    catch { field.focus(); field.select(); status.textContent = 'Selecione e copie o texto acima para colar no WhatsApp.'; }
  });
  document.querySelector('[data-report-print]')?.addEventListener('click', async () => {
    const status = document.getElementById('report-print-status');
    try {
      await Promise.all([...document.querySelectorAll('.report-header img')].map(img => img.decode()));
      status.textContent = ''; window.print();
    } catch { status.textContent = 'Não foi possível carregar os logos. Recarregue a página e tente novamente.'; }
  });
})();
